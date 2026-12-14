"""End-to-end tests for JARVIS v6.0.0 Unified AI OS: Multi-Session Chat, Agentic IDE Workspace, 7-Agent Office & Directives."""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any

import httpx
from brain.api.protocol import SynapseEnvelope, SynapseEventType
from brain.api.server import create_app
from brain.config import BrainSettings
from brain.tests.test_studio_mcp_and_openai import _make_git_sample_repo, _StudioStubHippocampus
from fastapi.testclient import TestClient


def _make_v6_app(tmp_path: Path):
    repo_dir = tmp_path / "sample_repo"
    _make_git_sample_repo(repo_dir)
    # Give sample_repo a minimal pytest test so /run-check succeeds cleanly
    (repo_dir / "test_app.py").write_text(
        "from app import greet\n\ndef test_greet():\n    assert greet('JARVIS') == 'Hello JARVIS'\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "add test_app"], cwd=repo_dir, check=True, capture_output=True)

    cfg = BrainSettings(
        hmac_secret_path=tmp_path / ".hmac_secret",
        hud_token_path=tmp_path / ".hud_token",
        runtime_dir=tmp_path / "rt",
        company_projects_dir=tmp_path / "projects",
        company_worktrees_dir=tmp_path / "worktrees",
        enable_voice=False,
        ai_mode="local_only",
        enable_fast_llm=True,
        enable_nightly_rnd=False,
    )
    app = create_app(cfg)
    stub = _StudioStubHippocampus()
    app.state.runtime.hippocampus = stub
    app.state.runtime.company._hippocampus = stub
    app.state.runtime.loop._hippocampus = stub

    seen_llm_bodies: list[dict[str, Any]] = []

    async def primary_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_llm_bodies.append(body)
        joined = "\n".join(str(m.get("content") or "") for m in body.get("messages", []))

        if "FILE_WRITE" in joined or "TEKIL GOREV" in joined or "SOLO" in joined:
            content = (
                '<<<FILE_WRITE path="app.py">>>\n'
                'def greet(name: str) -> str:\n'
                '    """Return greeting."""\n'
                '    return f"Hello {name}"\n\n\n'
                'def farewell(name: str) -> str:\n'
                '    """Return farewell."""\n'
                '    return f"Bye {name}"\n'
                "<<<END_FILE_WRITE>>>"
            )
        else:
            content = "ATLAS teknik yaniti: Mimari ve direktifler dogrulandi."

        if body.get("stream"):
            sse = (
                f'data: {{"id":"p1","object":"chat.completion.chunk","model":"{body.get("model")}",'
                f'"choices":[{{"index":0,"delta":{{"content":{json.dumps(content)}}},"finish_reason":"stop"}}]}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={
                "id": "p1",
                "object": "chat.completion",
                "model": body.get("model"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            },
        )

    async def fast_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_llm_bodies.append(body)
        joined = "\n".join(str(m.get("content") or "") for m in body.get("messages", []))
        if "sohbet basligi" in joined.lower():
            text = "Mimari ve Test Ozeti"
        else:
            text = "1.7B hizli yanit tamamlandi."
        if body.get("stream"):
            sse = (
                f'data: {{"id":"f1","object":"chat.completion.chunk","model":"{body.get("model")}",'
                f'"choices":[{{"index":0,"delta":{{"content":{json.dumps(text)}}},"finish_reason":"stop"}}]}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={
                "id": "f1",
                "object": "chat.completion",
                "model": body.get("model"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
            },
        )

    mock_primary = httpx.AsyncClient(base_url="http://mock-primary/v1", transport=httpx.MockTransport(primary_handler))
    mock_fast = httpx.AsyncClient(base_url="http://mock-fast/v1", transport=httpx.MockTransport(fast_handler))
    app.state.runtime.loop._llm = mock_primary
    app.state.runtime.loop._fast_llm = mock_fast
    app.state.runtime.company._llm = mock_primary
    app.state.runtime.company._fast_llm = mock_fast

    return app, repo_dir, seen_llm_bodies


def test_sessions_crud_chat_modes_and_autotitle(tmp_path: Path) -> None:
    app, _, seen = _make_v6_app(tmp_path)
    with TestClient(app) as client:
        c_res = client.post("/v1/sessions", json={"channel": "studio", "title": ""})
        assert c_res.status_code == 200
        sid = c_res.json()["session"]["id"]

        # Fast mode chat + auto-titling via 1.7B
        r_fast = client.post(
            "/v1/chat",
            json={"session_id": sid, "message": "Selam, hizli ozet ver", "mode": "fast", "channel": "studio"},
        )
        assert r_fast.status_code == 200
        assert r_fast.json()["mode"] == "fast"
        assert "1.7B" in r_fast.json()["response"]

        # Verify session got auto-titled and messages stored
        s_list = client.get("/v1/sessions").json()["sessions"]
        assert any(s["id"] == sid and s["title"] == "Mimari ve Test Ozeti" for s in s_list)

        msgs = client.get(f"/v1/sessions/{sid}/messages").json()["messages"]
        assert len(msgs) == 2
        assert msgs[1]["metadata"]["mode"] == "fast"

        # Pin + search + delete
        p_res = client.patch(f"/v1/sessions/{sid}", json={"pinned": True, "title": "Ozel Oturum"})
        assert p_res.status_code == 200
        assert p_res.json()["session"]["pinned"] is True

        q_res = client.get("/v1/sessions?q=Ozel").json()["sessions"]
        assert len(q_res) == 1 and q_res[0]["id"] == sid

        # Deep research mode attaches instruction to LLM prompt
        r_deep = client.post(
            "/v1/chat",
            json={
                "session_id": sid,
                "message": "bwrap hakkinda derin analiz yap",
                "mode": "deep_research",
                "workspace_context": {"project_slug": "demo", "active_file": "app.py"},
            },
        )
        assert r_deep.status_code == 200
        assert any("Derin Arastirma Modu" in str(m.get("content")) for m in seen[-1]["messages"])
        assert any("app.py" in str(m.get("content")) for m in seen[-1]["messages"])

        del_res = client.delete(f"/v1/sessions/{sid}")
        assert del_res.status_code == 200 and del_res.json()["deleted"] is True


def test_workspace_ide_api_and_security(tmp_path: Path) -> None:
    app, repo_dir, _ = _make_v6_app(tmp_path)
    with TestClient(app) as client:
        imp = client.post(
            "/v1/workspace/projects/import",
            json={
                "slug": "ide_demo",
                "repo_path": str(repo_dir),
                "test_cmd": ["pytest", "-q"],
                "lint_cmd": [],
            },
        )
        assert imp.status_code == 200

        tree = client.get("/v1/workspace/ide_demo/tree")
        assert tree.status_code == 200
        paths = {e["path"] for e in tree.json()["entries"]}
        assert "app.py" in paths

        f_ok = client.get("/v1/workspace/ide_demo/file", params={"path": "app.py"})
        assert f_ok.status_code == 200
        assert "def greet" in f_ok.json()["content"]

        # Path traversal & .git guard
        assert client.get("/v1/workspace/ide_demo/file", params={"path": "../../etc/passwd"}).status_code == 403
        assert client.get("/v1/workspace/ide_demo/file", params={"path": ".git/config"}).status_code == 403

        st = client.get("/v1/workspace/ide_demo/git-status")
        assert st.status_code == 200
        assert "main" in st.json()["branch"]

        # Ephemeral sandbox check cleans up temporary worktree automatically
        chk = client.post("/v1/workspace/ide_demo/run-check", json={"kind": "test"})
        assert chk.status_code == 200
        assert chk.json()["passed"] is True
        assert list((tmp_path / "worktrees").glob("*check*")) == []

        # Dispatch IDE agent-task in background -> poll until awaiting_ceo -> CEO approve merges to main
        atask = client.post(
            "/v1/workspace/ide_demo/agent-task",
            json={
                "prompt": "app.py icine farewell(name) fonksiyonunu ekle",
                "active_file": "app.py",
                "agent_id": "nova",
                "background": True,
            },
        )
        assert atask.status_code == 200
        mid = atask.json()["mission_id"]

        mission = {}
        for _ in range(80):
            mission = client.get(f"/v1/company/missions/{mid}").json()
            if mission.get("status") in {"awaiting_ceo", "failed"}:
                break
            time.sleep(0.05)

        assert mission.get("status") == "awaiting_ceo", mission
        assert "farewell" in mission["final_diff"]

        app_res = client.post(f"/v1/company/missions/{mid}/approve", json={"approved": True})
        assert app_res.status_code == 200
        for _ in range(40):
            m_after = client.get(f"/v1/company/missions/{mid}").json()
            if m_after.get("status") == "merged":
                break
            time.sleep(0.05)
        assert "def farewell" in (repo_dir / "app.py").read_text(encoding="utf-8")


def test_company_7_agents_directives_consult_and_solo_task(tmp_path: Path) -> None:
    app, repo_dir, seen = _make_v6_app(tmp_path)

    captured_events: list[SynapseEnvelope] = []
    orig_pub = app.state.runtime.bus.publish

    async def spy_publish(env: SynapseEnvelope) -> None:
        captured_events.append(env)
        await orig_pub(env)

    app.state.runtime.bus.publish = spy_publish  # type: ignore[method-assign]
    app.state.runtime.company._emit_fn = spy_publish

    with TestClient(app) as client:
        client.post(
            "/v1/workspace/projects/import",
            json={"slug": "hq_proj", "repo_path": str(repo_dir), "lint_cmd": [], "test_cmd": ["pytest", "-q"]},
        )

        roster = client.get("/v1/company/agents").json()["agents"]
        assert {a["agent_id"] for a in roster} == {
            "kurgu",
            "etkin",
            "ocak",
            "keskin",
            "kalkan",
            "ulak",
            "altan",
        }

        # Global directive + Project directive + Agent custom directive
        d1 = client.put(
            "/v1/company/directives",
            json={"scope": "global", "title": "Tip Kurali", "content": "Her fonksiyonda strict type hints kullan."},
        )
        assert d1.status_code == 200
        did = d1.json()["directive"]["id"]
        client.patch("/v1/company/agents/kurgu", json={"custom_directive": "Mimari riskleri ayri maddede listele."})

        c_res = client.post(
            "/v1/company/agents/kurgu/consult",
            json={"message": "Bu proje nasil olceklenir?", "project_slug": "hq_proj"},
        )
        assert c_res.status_code == 200
        c_json = c_res.json()
        assert c_json["callsign"] == "KURGU"
        assert c_json["directives_applied"] is True
        # Legacy alias (atlas -> kurgu) resolves seamlessly
        c_alias = client.post(
            "/v1/company/agents/atlas/consult",
            json={"message": "Kisa mimari ozet?", "project_slug": "hq_proj"},
        )
        assert c_alias.status_code == 200
        assert c_alias.json()["callsign"] == "KURGU"
        last_sys = seen[-1]["messages"][0]["content"]
        assert "strict type hints" in last_sys
        assert "Mimari riskleri" in last_sys

        # Solo task for ETKIN emits COMPANY_AGENT_ACTIVITY events and awaits CEO approval
        solo = client.post(
            "/v1/company/agents/etkin/solo-task",
            json={
                "project_slug": "hq_proj",
                "title": "farewell ekle",
                "brief": "app.py dosyasina farewell fonksiyonu ekle",
                "target_files": ["app.py"],
                "background": True,
            },
        )
        assert solo.status_code == 200
        solo_mid = solo.json()["mission_id"]

        solo_mission = {}
        for _ in range(80):
            solo_mission = client.get(f"/v1/company/missions/{solo_mid}").json()
            if solo_mission.get("status") in {"awaiting_ceo", "failed"}:
                break
            time.sleep(0.05)
        assert solo_mission.get("status") == "awaiting_ceo", solo_mission

        activity_events = [e for e in captured_events if e.event_type == SynapseEventType.COMPANY_AGENT_ACTIVITY]
        assert any(e.payload.get("agent_id") == "etkin" and e.payload.get("state") == "coding" for e in activity_events)

        etkin_act = client.get("/v1/company/agents/etkin/activity")
        assert etkin_act.status_code == 200 and len(etkin_act.json()["events"]) >= 2

        client.post(f"/v1/company/missions/{solo_mid}/approve", json={"approved": False, "reason": "test cleanup"})

        del_dir = client.delete(f"/v1/company/directives/{did}")
        assert del_dir.status_code == 200 and del_dir.json()["deleted"] is True


def test_studio_v6_modular_pwa_assets(tmp_path: Path) -> None:
    app, _, _ = _make_v6_app(tmp_path)
    with TestClient(app) as client:
        for asset in (
            "/studio/index.html",
            "/studio/manifest.json",
            "/studio/icon.svg",
            "/studio/style.css",
            "/studio/app.js",
            "/studio/js/markdown.js",
            "/studio/js/i18n_and_help.js",
            "/studio/js/chat_view.js",
            "/studio/js/workspace_view.js",
            "/studio/js/office_game.js",
            "/studio/js/company_hq.js",
            "/studio/js/settings_view.js",
        ):
            r = client.get(asset)
            assert r.status_code == 200, f"Missing static asset: {asset}"
        idx = client.get("/studio/index.html").text
        assert "STUDIO MISSION CONTROL" in idx
        assert "data-help=" in idx
        assert 'data-nav-tab="settings"' in idx
        office_js = client.get("/studio/js/office_game.js").text
        assert "pixel" in office_js and "cyber" in office_js


def test_runtime_settings_get_and_patch(tmp_path: Path) -> None:
    app, _, _ = _make_v6_app(tmp_path)
    with TestClient(app) as client:
        g = client.get("/v1/settings")
        assert g.status_code == 200
        assert g.json()["settings"]["ai_mode"] == "local_only"

        p = client.patch(
            "/v1/settings",
            json={
                "max_react_steps": 8,
                "company_min_review_score": 90,
                "nightly_max_cpu_temp_c": 60.0,
            },
        )
        assert p.status_code == 200
        s = p.json()["settings"]
        assert s["max_react_steps"] == 8
        assert s["company_min_review_score"] == 90
        assert s["nightly_max_cpu_temp_c"] == 60.0
        assert app.state.runtime.settings.max_react_steps == 8

        bad = client.patch("/v1/settings", json={"company_min_review_score": 20})
        assert bad.status_code == 422
