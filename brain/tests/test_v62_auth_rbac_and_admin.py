"""End-to-end tests for JARVIS v6.2.0 Multi-User Auth, RBAC Isolation, Gemini User Portal & Admin Analytics."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from brain.api.protocol import SynapseEnvelope
from brain.api.server import create_app
from brain.config import BrainSettings
from brain.core.cortex_router import CortexRouter
from brain.core.executive_loop import ExecutiveLoop
from brain.security.bwrap_sandbox import BwrapSandbox
from brain.security.policy_engine import PolicyEngine
from brain.tests.test_studio_mcp_and_openai import _StudioStubHippocampus
from brain.tools.fs_git_ops import WORKSPACE_FS_GIT_TOOL
from brain.tools.hardware_ops import HARDWARE_TOOL
from brain.tools.registry import ToolRegistry
from brain.tools.web_research import WEB_RESEARCH_TOOL, _looks_turkish_query
from fastapi.testclient import TestClient


def _make_v62_app(tmp_path: Path):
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
    app.state.runtime.auth.hippocampus = stub

    async def fast_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream"):
            sse = (
                'data: {"choices":[{"index":0,"delta":{"content":"Hizli yanit hazir."},"finish_reason":null}]}\n\n'
                'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"timings":{"predicted_n":6,"predicted_ms":240,"predicted_per_second":25.0}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})
        return httpx.Response(
            200,
            json={"choices": [{"index": 0, "message": {"role": "assistant", "content": "Sohbet Basligi"}}]},
        )

    async def primary_handler(request: httpx.Request) -> httpx.Response:
        sse = (
            'data: {"choices":[{"index":0,"delta":{"content":"Birincil model yaniti tamamlandi."},"finish_reason":null}]}\n\n'
            'data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"timings":{"predicted_n":10,"predicted_ms":900,"predicted_per_second":11.1}}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    app.state.runtime.loop._fast_llm = httpx.AsyncClient(
        base_url="http://127.0.0.1:8084/v1",
        transport=httpx.MockTransport(fast_handler),
    )
    app.state.runtime.loop._llm = httpx.AsyncClient(
        base_url="http://127.0.0.1:8081/v1",
        transport=httpx.MockTransport(primary_handler),
    )
    return app


def test_v62_registration_bootstrap_preferences_and_password_rotation(tmp_path: Path) -> None:
    app = _make_v62_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated /v1/auth/me must return 401 even on loopback so /studio shows login/register
        assert client.get("/v1/auth/me").status_code == 401

        st0 = client.get("/v1/auth/status")
        assert st0.status_code == 200
        assert st0.json()["has_admin"] is False
        assert st0.json()["allow_registration"] is True

        # First registered account becomes admin
        reg_admin = client.post(
            "/v1/auth/register",
            json={"username": "cagri_admin", "password": "secret-admin-pw", "display_name": "Cagri"},
        )
        assert reg_admin.status_code == 200
        admin_tok = reg_admin.json()["token"]
        assert reg_admin.json()["user"]["role"] == "admin"
        assert admin_tok.startswith("jvs1.")

        # Second registered account becomes standard user
        reg_user = client.post(
            "/v1/auth/register",
            json={"username": "alice_user", "password": "user-pass-123", "display_name": "Alice"},
        )
        assert reg_user.status_code == 200
        alice_tok = reg_user.json()["token"]
        assert reg_user.json()["user"]["role"] == "user"

        # Invalid login rejected
        bad_login = client.post("/v1/auth/login", json={"username": "alice_user", "password": "wrong"})
        assert bad_login.status_code == 401

        # Preferences persisted on user profile
        pref_res = client.patch(
            "/v1/auth/me/preferences",
            headers={"X-Jarvis-Token": alice_tok},
            json={"lang": "en", "theme": "arc-cyan", "scale": "large"},
        )
        assert pref_res.status_code == 200
        assert pref_res.json()["preferences"] == {"lang": "en", "theme": "arc-cyan", "scale": "large"}

        # Password rotation invalidates old jvs1 token and returns valid new token
        pw_res = client.post(
            "/v1/auth/me/password",
            headers={"X-Jarvis-Token": alice_tok},
            json={"current_password": "user-pass-123", "new_password": "alice-new-pw-456"},
        )
        assert pw_res.status_code == 200
        new_alice_tok = pw_res.json()["token"]
        assert new_alice_tok != alice_tok
        assert client.get("/v1/auth/me", headers={"X-Jarvis-Token": alice_tok}).status_code == 401
        assert client.get("/v1/auth/me", headers={"X-Jarvis-Token": new_alice_tok}).status_code == 200

        # Admin disables public registration -> next registration gets 403
        patch_cfg = client.patch(
            "/v1/settings",
            headers={"X-Jarvis-Token": admin_tok},
            json={"allow_user_registration": False},
        )
        assert patch_cfg.status_code == 200
        blocked_reg = client.post(
            "/v1/auth/register",
            json={"username": "bob_blocked", "password": "bob-password"},
        )
        assert blocked_reg.status_code == 403


def test_v62_rbac_isolation_multi_user_sessions_and_admin_analytics(tmp_path: Path) -> None:
    app = _make_v62_app(tmp_path)
    with TestClient(app) as client:
        # 1. Static /studio assets include Auth Portal, Gemini topbar, Users tab & JS modules
        for path in ("/studio/index.html", "/studio/js/auth_portal.js", "/studio/js/users_admin_view.js"):
            resp = client.get(path)
            assert resp.status_code == 200
        idx_html = client.get("/studio/index.html").text
        assert "STUDIO MISSION CONTROL" in idx_html
        assert "auth-gate-overlay" in idx_html
        assert "user-gemini-topbar" in idx_html
        assert 'data-nav-tab="users"' in idx_html

        # 2. Bootstrap 1 admin + 2 standard users
        admin_tok = client.post(
            "/v1/auth/register",
            json={"username": "admin1", "password": "admin-password", "display_name": "Boss"},
        ).json()["token"]
        r_a = client.post(
            "/v1/auth/register",
            json={"username": "user_a", "password": "user-a-pass", "display_name": "User A"},
        ).json()
        tok_a, uid_a = r_a["token"], r_a["user"]["id"]
        r_b = client.post(
            "/v1/auth/register",
            json={"username": "user_b", "password": "user-b-pass", "display_name": "User B"},
        ).json()
        tok_b, uid_b = r_b["token"], r_b["user"]["id"]

        # 3. Standard user blocked (403) from admin / system / company / workspace / memory routes
        for forbidden_ep in (
            "/health",
            "/v1/settings",
            "/v1/company/agents",
            "/v1/workspace/projects",
            "/v1/admin/users",
        ):
            assert client.get(forbidden_ep, headers={"X-Jarvis-Token": tok_a}).status_code == 403
        assert (
            client.post(
                "/v1/memory/graph",
                headers={"X-Jarvis-Token": tok_a},
                json={"action": "recall", "query": "secret"},
            ).status_code
            == 403
        )

        # 4. User A creates session & chats; User B cannot list, read, rename, or delete it
        s_a = client.post("/v1/sessions", headers={"X-Jarvis-Token": tok_a}, json={"channel": "studio"}).json()["session"]
        sid_a = s_a["id"]
        c_a = client.post(
            "/v1/chat",
            headers={"X-Jarvis-Token": tok_a},
            json={"session_id": sid_a, "message": "Selam JARVIS, hizli test", "mode": "fast"},
        )
        assert c_a.status_code == 200
        assert c_a.json()["response"]

        assert client.get("/v1/sessions", headers={"X-Jarvis-Token": tok_b}).json()["sessions"] == []
        assert client.get(f"/v1/sessions/{sid_a}/messages", headers={"X-Jarvis-Token": tok_b}).status_code == 403
        assert (
            client.patch(f"/v1/sessions/{sid_a}", headers={"X-Jarvis-Token": tok_b}, json={"title": "hacked"}).status_code
            == 403
        )
        assert client.delete(f"/v1/sessions/{sid_a}", headers={"X-Jarvis-Token": tok_b}).status_code == 403

        # 5. Admin views user analytics + inspects User A's transcript
        adm_users = client.get("/v1/admin/users", headers={"X-Jarvis-Token": admin_tok})
        assert adm_users.status_code == 200
        data_u = adm_users.json()
        assert data_u["summary"]["total_users"] == 3
        row_a = next(u for u in data_u["users"] if u["id"] == uid_a)
        assert row_a["session_count"] >= 1
        assert row_a["user_messages"] >= 1
        assert row_a["total_tokens"] >= 1

        detail_a = client.get(f"/v1/admin/users/{uid_a}", headers={"X-Jarvis-Token": admin_tok})
        assert detail_a.status_code == 200
        assert any(s["id"] == sid_a for s in detail_a.json()["sessions"])

        tr_a = client.get(
            f"/v1/admin/users/{uid_a}/sessions/{sid_a}/messages",
            headers={"X-Jarvis-Token": admin_tok},
        )
        assert tr_a.status_code == 200
        assert len(tr_a.json()["messages"]) == 2
        assert "Selam JARVIS" in tr_a.json()["messages"][0]["content"]

        # 6. Suspending User B revokes token immediately; Last-admin guard blocks demoting/deleting sole admin
        susp = client.patch(
            f"/v1/admin/users/{uid_b}",
            headers={"X-Jarvis-Token": admin_tok},
            json={"is_active": False},
        )
        assert susp.status_code == 200
        assert client.get("/v1/auth/me", headers={"X-Jarvis-Token": tok_b}).status_code == 401
        assert client.post("/v1/auth/login", json={"username": "user_b", "password": "user-b-pass"}).status_code == 401

        admin_uid = next(u["id"] for u in data_u["users"] if u["username"] == "admin1")
        assert (
            client.patch(f"/v1/admin/users/{admin_uid}", headers={"X-Jarvis-Token": admin_tok}, json={"role": "user"}).status_code
            == 400
        )
        assert client.delete(f"/v1/admin/users/{admin_uid}", headers={"X-Jarvis-Token": admin_tok}).status_code == 400


@pytest.mark.asyncio
async def test_v62_executive_loop_strips_privileged_tools_for_standard_user(tmp_path: Path) -> None:
    seen_payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        seen_payloads.append(body)
        sse = (
            'data: {"choices":[{"index":0,"delta":{"content":"Yalnizca genel sohbet ve web arama izni mevcut."},"finish_reason":"stop"}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    mock_client = httpx.AsyncClient(base_url="http://mock-llm/v1", transport=httpx.MockTransport(handler))
    settings = BrainSettings(runtime_dir=tmp_path, workspace_dir=tmp_path)
    reg = ToolRegistry()
    reg.register(HARDWARE_TOOL)
    reg.register(WORKSPACE_FS_GIT_TOOL)
    reg.register(WEB_RESEARCH_TOOL)
    policy = PolicyEngine(hmac_secret=b"x" * 32, allowed_write_roots=(str(tmp_path),))
    loop = ExecutiveLoop(
        settings=settings,
        registry=reg,
        policy=policy,
        sandbox=BwrapSandbox(runtime_dir=tmp_path),
        llm_client=mock_client,
    )

    events: list[SynapseEnvelope] = []

    async def emit(env: SynapseEnvelope) -> None:
        events.append(env)

    # Prompt mentions CPU temperature + editing a file -> standard user must NOT get hardware/workspace tools
    await loop.run_turn(
        "CPU sicakligini oku, /etc/hosts dosyasini degistir ve son durumu internette arastir.",
        emit=emit,
        user_role="user",
        user_id="std-u-1",
    )
    await mock_client.aclose()

    assert seen_payloads
    exposed_tools = [t["function"]["name"] for t in seen_payloads[0].get("tools", [])]
    assert "hardware_telemetry" not in exposed_tools
    assert "workspace_fs_git" not in exposed_tools
    if exposed_tools:
        assert exposed_tools == ["search_web_local"]


@pytest.mark.asyncio
async def test_v621_web_grounding_routing_user_persona_and_turkish_searxng(tmp_path: Path) -> None:
    router = CortexRouter()
    prompt = "yarın aydında dolaşmak istiyorum sence nerelere uğramalıyım şu an efelerdeyim"
    decision = router.route(prompt, ai_mode="local_only", mode="auto")
    assert decision.gear == 2
    assert decision.needs_web_grounding is True
    assert "search_web_local" in decision.tool_names

    assert _looks_turkish_query("aydın efelerde gezilecek yerler") is True
    assert _looks_turkish_query("python asyncio gather docs") is False

    seen_payloads: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_payloads.append(json.loads(request.content.decode("utf-8")))
        sse = (
            'data: {"choices":[{"index":0,"delta":{"content":"Beyza icin Efeler rotasi hazir."},"finish_reason":"stop"}]}\n\n'
            "data: [DONE]\n\n"
        )
        return httpx.Response(200, content=sse.encode("utf-8"), headers={"content-type": "text/event-stream"})

    mock_client = httpx.AsyncClient(base_url="http://mock-llm/v1", transport=httpx.MockTransport(handler))
    settings = BrainSettings(runtime_dir=tmp_path, workspace_dir=tmp_path)
    reg = ToolRegistry()
    reg.register(HARDWARE_TOOL)
    reg.register(WORKSPACE_FS_GIT_TOOL)
    reg.register(WEB_RESEARCH_TOOL)
    policy = PolicyEngine(hmac_secret=b"y" * 32, allowed_write_roots=(str(tmp_path),))
    loop = ExecutiveLoop(
        settings=settings,
        registry=reg,
        policy=policy,
        sandbox=BwrapSandbox(runtime_dir=tmp_path),
        llm_client=mock_client,
    )

    async def emit(_env: SynapseEnvelope) -> None:
        return None

    await loop.run_turn(
        prompt,
        emit=emit,
        user_role="user",
        user_id="beyza-uid",
        user_display_name="Beyza",
    )
    await mock_client.aclose()

    assert seen_payloads
    req_msgs = seen_payloads[0]["messages"]
    sys_msg = req_msgs[0]["content"]
    usr_msg = req_msgs[-1]["content"]
    assert 'Kullaniciya "Cagri" diye hitap' not in sys_msg
    assert "### Cagri'nin mesaji" not in usr_msg
    assert "Aktif Kullanici: Beyza" in usr_msg
    assert "### Beyza mesaji" in usr_msg
    assert "ZORUNLU WEB DOGRULAMASI" in usr_msg
    assert [t["function"]["name"] for t in seen_payloads[0]["tools"]] == ["search_web_local"]

