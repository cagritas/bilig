"""Unit and integration tests for Phase 5 v5.1.0: /studio UI, RepoMap/Memory REST, OpenAI Gateway, and stdio MCP Server."""

from __future__ import annotations

import io
import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.api.server import create_app
from brain.config import BrainSettings
from brain.mcp.jarvis_mcp_server import (
    JarvisMcpServer,
    read_stdio_message,
    serve_stdio,
    write_stdio_message,
)
from fastapi.testclient import TestClient


@dataclass
class _StubFact:
    id: str
    category: str
    subject: str
    fact_text: str
    confidence: float
    valid_from: datetime
    valid_until: datetime | None
    superseded_by: str | None
    similarity: float


@dataclass
class _StubMemoryCtx:
    facts: list[_StubFact]
    episodes: list[dict[str, Any]]


class _StudioStubHippocampus:
    def __init__(self) -> None:
        self.facts: list[dict[str, Any]] = []
        self.projects: dict[str, dict[str, Any]] = {}
        self.missions: dict[str, dict[str, Any]] = {}

        class _Embedder:
            async def embed(self, text: str) -> list[float]:
                return [0.0] * 1024

            async def close(self) -> None:
                return None

        self._embedder = _Embedder()

    async def connect(self, schema_path: Path | None = None) -> None:
        return None

    async def close(self) -> None:
        return None

    async def ensure_session(self, session_id: str | None = None, channel: str = "cli") -> str:
        return session_id or "00000000-0000-0000-0000-000000000510"

    def _require_pool(self):
        raise RuntimeError("stub_no_db")

    async def upsert_temporal_fact(
        self,
        category: str,
        subject: str,
        fact_text: str,
        confidence: float = 0.92,
    ) -> dict[str, Any]:
        entry = {
            "id": f"fact-{len(self.facts) + 1}",
            "category": category,
            "subject": subject,
            "fact_text": fact_text,
            "confidence": confidence,
            "superseded_count": 0,
        }
        self.facts.append(entry)
        return entry

    async def recall_context(
        self,
        query: str,
        top_facts: int = 6,
        top_episodes: int = 3,
        include_history: bool = False,
    ) -> _StubMemoryCtx:
        matched = [
            _StubFact(
                id=f["id"],
                category=f["category"],
                subject=f["subject"],
                fact_text=f["fact_text"],
                confidence=f["confidence"],
                valid_from=datetime.now(UTC),
                valid_until=None,
                superseded_by=None,
                similarity=0.95,
            )
            for f in self.facts
            if query.lower() in f["fact_text"].lower() or query.lower() in f["subject"].lower()
        ]
        return _StubMemoryCtx(facts=matched[:top_facts], episodes=[])

    async def upsert_company_project(
        self,
        slug: str,
        repo_path: str,
        default_branch: str = "main",
        test_cmd: list[str] | None = None,
        lint_cmd: list[str] | None = None,
    ) -> dict[str, Any]:
        proj = {
            "slug": slug,
            "repo_path": repo_path,
            "default_branch": default_branch,
            "test_cmd": test_cmd or ["pytest", "-q"],
            "lint_cmd": lint_cmd or ["ruff", "check", "."],
        }
        self.projects[slug] = proj
        return proj

    async def get_company_project(self, slug: str) -> dict[str, Any] | None:
        return self.projects.get(slug)

    async def list_company_projects(self) -> list[dict[str, Any]]:
        return list(self.projects.values())


def _make_git_sample_repo(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-b", "main"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "jarvis-test"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@jarvis.local"], cwd=path, check=True, capture_output=True)
    (path / "app.py").write_text(
        'def greet(name: str) -> str:\n    """Return greeting."""\n    return f"Hello {name}"\n',
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=path, check=True, capture_output=True)


def _make_test_app(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    _make_git_sample_repo(repo_dir)

    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_projects_dir=tmp_path / "projects",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        ai_mode="local_only",
        enable_fast_llm=True,
    )
    app = create_app(cfg)
    stub = _StudioStubHippocampus()
    app.state.runtime.hippocampus = stub
    app.state.runtime.company._hippocampus = stub
    app.state.runtime.loop._hippocampus = stub

    seen_requests: list[tuple[str, dict[str, Any]]] = []

    async def gateway_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_requests.append((str(request.url), body))
        if str(request.url).endswith("/embeddings"):
            return httpx.Response(
                200,
                json={"object": "list", "data": [{"object": "embedding", "index": 0, "embedding": [0.1, 0.2, 0.3]}]},
            )
        if body.get("stream"):
            sse = (
                f'data: {{"id":"cmpl-1","object":"chat.completion.chunk","model":"{body.get("model")}","choices":[{{"index":0,"delta":{{"content":"Stream OK"}},"finish_reason":"stop"}}]}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={
                "id": "cmpl-proxy",
                "object": "chat.completion",
                "model": body.get("model"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": f"From {body.get('model')}"}, "finish_reason": "stop"}],
            },
        )

    app.state.runtime.gateway_http = httpx.AsyncClient(transport=httpx.MockTransport(gateway_handler))
    return app, repo_dir, seen_requests


def test_studio_static_assets_and_lan_auth_matrix(tmp_path: Path) -> None:
    app_local, repo_dir, _ = _make_test_app(tmp_path / "local")
    with TestClient(app_local) as client:
        for asset in ("/studio/index.html", "/studio/style.css", "/studio/app.js"):
            r = client.get(asset)
            assert r.status_code == 200
        assert "STUDIO MISSION CONTROL" in client.get("/studio/index.html").text

        # Project registration + RepoMap + Memory Graph REST
        p_res = client.post("/v1/company/projects", json={"slug": "demo", "repo_path": str(repo_dir)})
        assert p_res.status_code == 200

        rm = client.get("/v1/company/projects/demo/repo-map")
        assert rm.status_code == 200
        rm_json = rm.json()
        assert rm_json["slug"] == "demo"
        assert "greet" in rm_json["repo_map"]

        rem = client.post(
            "/v1/memory/graph",
            json={"action": "remember", "category": "rule", "subject": "ci", "fact_text": "Run ruff before pytest"},
        )
        assert rem.status_code == 200
        rec = client.post("/v1/memory/graph", json={"action": "recall", "query": "ruff"})
        assert rec.status_code == 200
        assert len(rec.json()["facts"]) == 1
        assert "ruff" in rec.json()["facts"][0]["fact_text"]

    # Non-loopback LAN client can load /studio UI shell without token, but API calls require X-Jarvis-Token / Bearer
    app_lan, _, _ = _make_test_app(tmp_path / "lan")
    with TestClient(app_lan, client=("192.168.1.50", 51234)) as lan_client:
        assert lan_client.get("/studio/index.html").status_code == 200
        assert lan_client.get("/v1/models").status_code == 403
        tok = app_lan.state.runtime.hud_token
        assert lan_client.get("/v1/models", headers={"Authorization": f"Bearer {tok}"}).status_code == 200

    # External IP is strictly blocked even on /studio
    app_ext, _, _ = _make_test_app(tmp_path / "ext")
    with TestClient(app_ext, client=("8.8.8.8", 51234)) as ext_client:
        assert ext_client.get("/studio/index.html").status_code == 403


def test_openai_gateway_models_chat_streaming_and_embeddings(tmp_path: Path) -> None:
    app, _, seen = _make_test_app(tmp_path)

    class _FakeLoop:
        async def run_turn(self, **kwargs):
            class _Out:
                response_text = f"Agent answered: {kwargs['user_message']}"

            return _Out()

        async def close(self) -> None:
            return None

    app.state.runtime.loop = _FakeLoop()

    with TestClient(app) as client:
        models_res = client.get("/v1/models")
        assert models_res.status_code == 200
        ids = [m["id"] for m in models_res.json()["data"]]
        assert "qwen3-coder-30b-a3b" in ids
        assert "qwen3-1.7b-fast" in ids
        assert "bilig-agent" in ids
        assert "jarvis-agent" in ids
        assert "bge-m3" in ids

        # Fast sidecar non-streaming proxy
        r_fast = client.post(
            "/v1/chat/completions",
            json={"model": "qwen3-1.7b-fast", "messages": [{"role": "user", "content": "hi"}], "stream": False},
        )
        assert r_fast.status_code == 200
        assert r_fast.json()["choices"][0]["message"]["content"] == "From qwen3-1.7b-fast"
        assert seen[-1][0].startswith("http://127.0.0.1:8084/v1")

        # Primary streaming proxy
        r_stream = client.post(
            "/v1/chat/completions",
            json={"model": "qwen3-coder-30b-a3b", "messages": [{"role": "user", "content": "code"}], "stream": True},
        )
        assert r_stream.status_code == 200
        assert "Stream OK" in r_stream.text
        assert "data: [DONE]" in r_stream.text
        assert seen[-1][0].startswith("http://127.0.0.1:8081/v1")

        # jarvis-agent routed turn (non-stream + stream)
        r_agent = client.post(
            "/v1/chat/completions",
            json={"model": "jarvis-agent", "messages": [{"role": "user", "content": "check status"}]},
        )
        assert r_agent.status_code == 200
        assert r_agent.json()["choices"][0]["message"]["content"] == "Agent answered: check status"

        r_agent_sse = client.post(
            "/v1/chat/completions",
            json={"model": "jarvis-agent", "messages": [{"role": "user", "content": "stream test"}], "stream": True},
        )
        assert r_agent_sse.status_code == 200
        assert "Agent answered: stream test" in r_agent_sse.text
        assert "data: [DONE]" in r_agent_sse.text

        # Embeddings proxy
        r_emb = client.post("/v1/embeddings", json={"model": "bge-m3", "input": "hello world"})
        assert r_emb.status_code == 200
        assert r_emb.json()["data"][0]["embedding"] == [0.1, 0.2, 0.3]


@pytest.mark.asyncio
async def test_mcp_server_protocol_tools_resources_and_framing(tmp_path: Path) -> None:
    app, repo_dir, _ = _make_test_app(tmp_path)
    mcp_http = httpx.AsyncClient(base_url="http://127.0.0.1:8000", transport=httpx.ASGITransport(app=app))
    srv = JarvisMcpServer(client=mcp_http, token=app.state.runtime.hud_token)

    # 1. initialize & notifications/initialized
    init = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}}
    )
    assert init is not None
    assert init["result"]["protocolVersion"] == "2025-03-26"
    assert init["result"]["serverInfo"]["name"] == "bilig-mcp"

    assert await srv.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert (await srv.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"}))["result"] == {}

    # 2. tools/list has all 16 tools
    tlist = await srv.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    tool_names = {t["name"] for t in tlist["result"]["tools"]}
    assert len(tool_names) == 16
    assert {
        "bilig_health",
        "bilig_ask",
        "company_list_projects",
        "company_register_project",
        "company_repo_map",
        "company_start_mission",
        "company_get_mission",
        "company_approve_mission",
        "memory_graph",
        "company_autonomy_analytics",
        "company_run_nightly_rnd",
        "company_review_nightly",
        "company_list_agents",
        "company_consult_agent",
        "company_assign_solo_task",
        "company_manage_directives",
    } == tool_names

    # 3. tools/call end-to-end (new + legacy alias)
    h_call = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "bilig_health", "arguments": {}}}
    )
    assert h_call["result"]["isError"] is False
    assert '"status": "ok"' in h_call["result"]["content"][0]["text"]
    h_legacy = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 40, "method": "tools/call", "params": {"name": "jarvis_health", "arguments": {}}}
    )
    assert h_legacy["result"]["isError"] is False

    reg_call = await srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "company_register_project",
                "arguments": {"slug": "mcp_proj", "repo_path": str(repo_dir)},
            },
        }
    )
    assert reg_call["result"]["isError"] is False, reg_call

    rm_call = await srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "company_repo_map", "arguments": {"slug": "mcp_proj"}},
        }
    )
    assert rm_call["result"]["isError"] is False, rm_call
    assert "greet" in rm_call["result"]["content"][0]["text"]

    mem_call = await srv.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "memory_graph",
                "arguments": {
                    "action": "remember",
                    "category": "project",
                    "subject": "mcp",
                    "fact_text": "MCP stdio bridge active in v5.1.0",
                },
            },
        }
    )
    assert mem_call["result"]["isError"] is False, mem_call

    bad_tool = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "nonexistent_tool", "arguments": {}}}
    )
    assert bad_tool["result"]["isError"] is True

    unknown_method = await srv.handle_message({"jsonrpc": "2.0", "id": 9, "method": "unknown/method"})
    assert unknown_method["error"]["code"] == -32601

    # 4. resources/list & resources/read
    rlist = await srv.handle_message({"jsonrpc": "2.0", "id": 10, "method": "resources/list"})
    uris = {r["uri"] for r in rlist["result"]["resources"]}
    assert uris == {
        "bilig://health",
        "bilig://company/projects",
        "bilig://company/missions",
        "bilig://company/autonomy",
        "bilig://company/agents",
    }

    rread = await srv.handle_message(
        {"jsonrpc": "2.0", "id": 11, "method": "resources/read", "params": {"uri": "bilig://company/projects"}}
    )
    assert "mcp_proj" in rread["result"]["contents"][0]["text"]

    # 5. Stdio framing round-trip (JSONL + Content-Length)
    in_buf = io.BytesIO()
    write_stdio_message(in_buf, {"jsonrpc": "2.0", "id": 20, "method": "ping"}, framing="jsonl")
    write_stdio_message(in_buf, {"jsonrpc": "2.0", "id": 21, "method": "ping"}, framing="lsp")
    in_buf.seek(0)
    out_buf = io.BytesIO()
    await serve_stdio(srv, in_stream=in_buf, out_stream=out_buf)
    out_buf.seek(0)

    first = read_stdio_message(out_buf)
    second = read_stdio_message(out_buf)
    assert first is not None and first[1] == "jsonl" and first[0]["id"] == 20
    assert second is not None and second[1] == "lsp" and second[0]["id"] == 21
    await mcp_http.aclose()
    await app.state.runtime.stop()
