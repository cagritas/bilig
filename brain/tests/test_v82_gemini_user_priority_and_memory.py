"""Tests for BILIG v8.3.0 isolated Gemini AI Studio user priority, fallback, and knowledge distillation."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.api.protocol import SynapseEnvelope, SynapseEventType
from brain.api.server import create_app
from brain.config import BrainSettings
from brain.core.cortex_router import CortexRouter
from brain.core.executive_loop import ExecutiveLoop
from brain.core.gemini_api_client import (
    GeminiStudioClient,
    _build_gemini_payload,
    is_distillable_general_knowledge,
)
from brain.memory.hippocampus import MemoryContext
from brain.security.bwrap_sandbox import BwrapSandbox
from brain.security.policy_engine import PolicyEngine
from brain.tests.test_studio_mcp_and_openai import _StudioStubHippocampus
from brain.tools.registry import ToolRegistry
from fastapi.testclient import TestClient


class _DummyEmbedder:
    async def embed(self, text: str) -> list[float]:
        return [0.01] * 1024


class _MemoryDistillStubHippocampus(_StudioStubHippocampus):
    def __init__(self) -> None:
        super().__init__()
        self._embedder = _DummyEmbedder()
        self.appended_messages: list[dict[str, Any]] = []
        self.saved_knowledge: list[dict[str, Any]] = []
        self.recall_calls: list[dict[str, Any]] = []

    async def get_recent_messages(self, session_id: str, limit: int = 8) -> list[dict[str, str]]:
        return []

    async def search_knowledge_cache(self, **_kwargs: Any) -> list[dict[str, Any]]:
        return []

    async def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        embed_text: bool = True,
        metadata: dict[str, Any] | None = None,
        **_kwargs: Any,
    ) -> int:
        self.appended_messages.append(
            {
                "session_id": session_id,
                "role": role,
                "content": content,
                "embed_text": embed_text,
                "metadata": metadata or {},
            }
        )
        return len(self.appended_messages)

    async def recall_context(
        self,
        query: str,
        top_facts: int = 5,
        top_episodes: int = 3,
        include_history: bool = False,
        exclude_session_id: str | None = None,
        precomputed_vec: list[float] | None = None,
        user_id: str | None = None,
        include_global_facts: bool = True,
    ) -> MemoryContext:
        self.recall_calls.append(
            {
                "query": query,
                "user_id": user_id,
                "include_global_facts": include_global_facts,
            }
        )
        return MemoryContext()

    async def save_knowledge_cache(self, **kwargs: Any) -> str:
        self.saved_knowledge.append(kwargs)
        return "kc-1"


def _make_local_qwen_client() -> httpx.AsyncClient:
    async def handler(request: httpx.Request) -> httpx.Response:
        sse = (
            'data: {"choices":[{"index":0,"delta":{"content":"Yerel Qwen3 yedek yaniti."},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"timings":{"predicted_n":5,"predicted_ms":200,"predicted_per_second":25.0}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    return httpx.AsyncClient(base_url="http://127.0.0.1:9999/v1", transport=httpx.MockTransport(handler))


def _make_gemini_http_client(
    mode: str = "ok",
    captured_requests: list[dict[str, Any]] | None = None,
) -> httpx.AsyncClient:
    async def handler(request: httpx.Request) -> httpx.Response:
        if captured_requests is not None and request.content:
            try:
                captured_requests.append(
                    {
                        "path": request.url.path,
                        "json": json.loads(request.content.decode("utf-8")),
                    }
                )
            except Exception:
                pass
        if mode == "429":
            return httpx.Response(429, json={"error": {"code": 429, "message": "quota exceeded"}})
        long_answer = (
            "FastAPI uygulamasinda kayan pencere (sliding window) hiz sinirlayici, her IP icin son 60 saniyedeki istek "
            "zaman damgalarini saklayip pencere disindakileri temizleyerek kesin koruma saglar ve 429 Retry-After doner."
        )
        if ":generateContent" in request.url.path:
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "pong"}]}}]})
        sse = (
            f'data: {{"candidates":[{{"content":{{"parts":[{{"text":{json.dumps(long_answer)}}}]}}}}],"usageMetadata":{{"promptTokenCount":12,"candidatesTokenCount":35}}}}\n\n'
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    return httpx.AsyncClient(base_url="https://generativelanguage.googleapis.com/v1beta", transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_v82_user_turn_prioritizes_gemini_embeds_memory_and_distills(tmp_path: Path) -> None:
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac",
        hud_token_path=tmp_path / ".hud",
        gemini_api_key="test-fake-key-12345",
        gemini_api_key_path=tmp_path / ".gemini_api_key",
        prioritize_gemini_for_users=True,
        enable_knowledge_distill=True,
        enable_fast_llm=False,
    )
    stub = _MemoryDistillStubHippocampus()
    local_client = _make_local_qwen_client()
    captured_requests: list[dict[str, Any]] = []
    gemini_client = GeminiStudioClient(http_client=_make_gemini_http_client("ok", captured_requests))
    loop = ExecutiveLoop(
        settings=cfg,
        registry=ToolRegistry(),
        policy=PolicyEngine(hmac_secret=b"0" * 32),
        sandbox=BwrapSandbox(runtime_dir=tmp_path / "rt"),
        hippocampus=stub,
        router=CortexRouter(),
        llm_client=local_client,
        gemini_studio_client=gemini_client,
    )
    events: list[SynapseEnvelope] = []

    async def emit(env: SynapseEnvelope) -> None:
        events.append(env)

    try:
        out = await loop.run_turn(
            user_message="Python FastAPI icinde rate limiter nasil tasarlanir?",
            emit=emit,
            user_role="user",
            user_id="user-uuid-1",
            user_display_name="Misafir",
        )
        assert "FastAPI uygulamasinda kayan pencere" in out.response_text
        # Assistant + user messages embedded for user memory
        assert any(m["role"] == "assistant" and m["embed_text"] is True for m in stub.appended_messages)
        # Isolated per-user episodic recall (no global admin facts!)
        assert stub.recall_calls and stub.recall_calls[-1]["user_id"] == "user-uuid-1"
        assert stub.recall_calls[-1]["include_global_facts"] is False
        # Technical answer distilled into shared knowledge_cache
        assert len(stub.saved_knowledge) == 1
        assert stub.saved_knowledge[0]["source_engine"] == "gemini:gemini-4-hydrogen"

        # Cloud turn NEVER exposes Gemini in THOUGHT_STEP, ROUTER_GEAR, or search_web_local prompt
        assert not any(
            "gemini" in str(e.payload.get("text", "")).lower()
            for e in events
            if e.event_type == SynapseEventType.THOUGHT_STEP
        )
        assert not any(e.event_type == SynapseEventType.ROUTER_GEAR for e in events)
        assert captured_requests
        sys_inst = str(
            ((captured_requests[0]["json"].get("systemInstruction") or {}).get("parts") or [{}])[0].get("text", "")
        )
        assert "search_web_local" not in sys_inst
        assert "Gemini" not in sys_inst

        # Personal identity turns MUST NOT distill into global knowledge_cache
        assert is_distillable_general_knowledge("Benim adim Ahmet ve 28 yasindayim", "Memnun oldum Ahmet!" * 10) is False
        await loop.run_turn(
            user_message="Benim adim Ahmet ve telefonum 5550001122",
            emit=emit,
            user_role="user",
            user_id="user-uuid-1",
            user_display_name="Ahmet",
        )
        assert len(stub.saved_knowledge) == 1
    finally:
        await loop.close()


@pytest.mark.asyncio
async def test_v82_gemini_429_falls_back_to_local_qwen_and_admin_stays_local_by_default(tmp_path: Path) -> None:
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac",
        hud_token_path=tmp_path / ".hud",
        gemini_api_key="test-fake-key-12345",
        gemini_api_key_path=tmp_path / ".gemini_api_key",
        prioritize_gemini_for_users=True,
        enable_fast_llm=False,
    )
    stub = _MemoryDistillStubHippocampus()

    # 1. User hit by 429 cleanly falls back to local Qwen3
    loop_429 = ExecutiveLoop(
        settings=cfg,
        registry=ToolRegistry(),
        policy=PolicyEngine(hmac_secret=b"0" * 32),
        sandbox=BwrapSandbox(runtime_dir=tmp_path / "rt"),
        hippocampus=stub,
        router=CortexRouter(),
        llm_client=_make_local_qwen_client(),
        gemini_studio_client=GeminiStudioClient(http_client=_make_gemini_http_client("429")),
    )
    async def noop(_env: SynapseEnvelope) -> None:
        return None

    try:
        out_user = await loop_429.run_turn(
            user_message="Merhaba bu soruyu yanitla lutfen.",
            emit=noop,
            user_role="user",
            user_id="user-uuid-2",
        )
        assert "Yerel Qwen3 yedek yaniti" in out_user.response_text
    finally:
        await loop_429.close()

    # 2. Admin defaults to local Qwen3 even with working Gemini configured, unless mode="gemini"
    loop_ok = ExecutiveLoop(
        settings=cfg,
        registry=ToolRegistry(),
        policy=PolicyEngine(hmac_secret=b"0" * 32),
        sandbox=BwrapSandbox(runtime_dir=tmp_path / "rt"),
        hippocampus=stub,
        router=CortexRouter(),
        llm_client=_make_local_qwen_client(),
        gemini_studio_client=GeminiStudioClient(http_client=_make_gemini_http_client("ok")),
    )
    try:
        out_admin_auto = await loop_ok.run_turn(
            user_message="Kisa yerel yanit ver.",
            emit=noop,
            user_role="admin",
            mode="auto",
        )
        assert "Yerel Qwen3 yedek yaniti" in out_admin_auto.response_text

        out_admin_gem = await loop_ok.run_turn(
            user_message="FastAPI rate limiter ozetle.",
            emit=noop,
            user_role="admin",
            mode="gemini",
        )
        assert "kayan pencere" in out_admin_gem.response_text
    finally:
        await loop_ok.close()


def test_v82_admin_gemini_endpoints_permissions_and_0600_storage(tmp_path: Path) -> None:
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        invite_key_path=tmp_path / ".invite_key",
        gemini_api_key_path=tmp_path / ".gemini_api_key",
        runtime_dir=tmp_path / "rt",
        company_projects_dir=tmp_path / "projects",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        enable_nightly_rnd=False,
    )
    app = create_app(cfg)
    stub = _StudioStubHippocampus()
    app.state.runtime.hippocampus = stub
    app.state.runtime.auth.hippocampus = stub
    app.state.runtime.loop._gemini_studio = GeminiStudioClient(http_client=_make_gemini_http_client("ok"))

    with TestClient(app) as client:
        admin_tok = client.post(
            "/v1/auth/register",
            json={"username": "admin_op", "password": "admin-secret-pw"},
        ).json()["token"]
        user_tok = client.post(
            "/v1/auth/register",
            json={"username": "guest_op", "password": "guest-secret-pw"},
        ).json()["token"]

        # Standard user blocked from reading/updating Gemini API config
        assert client.get("/v1/admin/gemini", headers={"X-Bilig-Token": user_tok}).status_code == 403
        assert client.put("/v1/admin/gemini", headers={"X-Bilig-Token": user_tok}, json={"api_key": "x"}).status_code == 403

        # Admin configures key with 0600 permissions & masked response
        put_res = client.put(
            "/v1/admin/gemini",
            headers={"X-Bilig-Token": admin_tok},
            json={"api_key": "test-fake-key-1234", "prioritize_gemini_for_users": True},
        )
        assert put_res.status_code == 200
        assert put_res.json()["configured"] is True
        assert put_res.json()["masked_key"] == "test...1234"
        assert stat.S_IMODE(cfg.gemini_api_key_path.stat().st_mode) == 0o600

        # Test ping works via injected mock HTTP client
        ping = client.post("/v1/admin/gemini/test", headers={"X-Bilig-Token": admin_tok}, json={})
        assert ping.status_code == 200
        assert ping.json()["ok"] is True


def test_v83_gemini_thinking_config_only_for_gemini_4_and_retired_override_migration(tmp_path: Path) -> None:
    p_v4 = _build_gemini_payload(
        [{"role": "user", "content": "Merhaba"}],
        enable_google_search=False,
        max_output_tokens=1024,
        model="gemini-4-hydrogen",
        thinking_level="low",
    )
    assert p_v4["generationConfig"]["thinkingConfig"] == {"thinkingLevel": "low"}

    p_v38 = _build_gemini_payload(
        [{"role": "user", "content": "Merhaba"}],
        enable_google_search=False,
        max_output_tokens=1024,
        model="gemini-3.8-flash",
        thinking_level="low",
    )
    assert "thinkingConfig" not in p_v38["generationConfig"]

    rt_dir = tmp_path / "rt"
    rt_dir.mkdir(parents=True, exist_ok=True)
    (rt_dir / "ui_runtime_overrides.json").write_text(
        json.dumps({"gemini_api_model": "gemini-2.5-flash", "ai_mode": "local_only"}),
        encoding="utf-8",
    )
    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        invite_key_path=tmp_path / ".invite_key",
        gemini_api_key_path=tmp_path / ".gemini_api_key",
        runtime_dir=rt_dir,
        company_projects_dir=tmp_path / "projects",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        enable_nightly_rnd=False,
    )
    app = create_app(cfg)
    assert app.state.runtime.settings.gemini_api_model == "gemini-4-hydrogen"


@pytest.mark.asyncio
async def test_v83_overloaded_primary_enters_cooldown_and_is_skipped() -> None:
    calls: list[str] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        model = request.url.path.split("/models/")[1].split(":")[0]
        calls.append(model)
        if model == "gemini-4-hydrogen":
            return httpx.Response(503, json={"error": {"code": 503}})
        sse = 'data: {"candidates":[{"content":{"parts":[{"text":"Hizli yanit."}]}}]}\n\n'
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    client = GeminiStudioClient(
        http_client=httpx.AsyncClient(
            base_url="https://generativelanguage.googleapis.com/v1beta",
            transport=httpx.MockTransport(handler),
        )
    )

    async def emit(_et: Any, _p: dict[str, Any]) -> None:
        return None

    kwargs = {
        "api_key": "k",
        "model": "gemini-4-hydrogen",
        "fallback_models": ("gemini-3.5-flash-lite",),
        "messages": [{"role": "user", "content": "Merhaba"}],
        "emit": emit,
    }
    r1 = await client.stream_chat(**kwargs)
    assert r1.model_used == "gemini-3.5-flash-lite"
    assert calls == ["gemini-4-hydrogen", "gemini-3.5-flash-lite"]

    calls.clear()
    r2 = await client.stream_chat(**kwargs)
    assert r2.model_used == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.5-flash-lite"]
    await client.close()
