"""End-to-end tests for BILIG v8.0.0 Public Showcase Portal, Zero-Trust Cloudflare Tunnel & Mobile BYOS APIs."""

from __future__ import annotations

from pathlib import Path

from brain.api.server import create_app
from brain.config import BrainSettings
from brain.tests.test_studio_mcp_and_openai import _StudioStubHippocampus
from fastapi.testclient import TestClient


def _make_v8_app(tmp_path: Path, **overrides):
    defaults = {
        "hmac_secret_path": tmp_path / ".hmac_secret",
        "hud_token_path": tmp_path / ".hud_token",
        "invite_key_path": tmp_path / ".invite_key",
        "runtime_dir": tmp_path / "rt",
        "company_projects_dir": tmp_path / "projects",
        "company_worktrees_dir": tmp_path / "worktrees",
        "enable_voice": False,
        "ai_mode": "local_only",
        "enable_fast_llm": True,
        "enable_nightly_rnd": False,
        "public_base_url": "https://bilig.example.com",
        "allowed_public_hosts": (),
        "auth_rate_limit_per_minute": 5,
    }
    defaults.update(overrides)
    cfg = BrainSettings(**defaults)
    app = create_app(cfg)
    stub = _StudioStubHippocampus()
    app.state.runtime.hippocampus = stub
    app.state.runtime.company._hippocampus = stub
    app.state.runtime.loop._hippocampus = stub
    app.state.runtime.auth.hippocampus = stub
    return app


def test_v8_showcase_portal_and_byos_discovery(tmp_path: Path) -> None:
    app = _make_v8_app(tmp_path)
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "BILIG" in root.text
        assert "/showcase/app.js" in root.text

        assert client.get("/showcase/app.js").status_code == 200
        assert client.get("/showcase/style.css").status_code == 200

        # Non-proxied LAN discovery vs proxied tunnel discovery
        disc_lan = client.get("/v1/discovery")
        assert disc_lan.status_code == 200
        assert disc_lan.json()["brand"] == "BILIG"
        assert disc_lan.json()["version"] == "8.2.0"
        assert disc_lan.json()["auth"]["invite_required"] is False

        disc_tun = client.get("/v1/discovery", headers={"CF-Connecting-IP": "198.51.100.7"})
        assert disc_tun.status_code == 200
        assert disc_tun.json()["auth"]["invite_required"] is True


def test_v8_proxy_zero_trust_strips_loopback_and_locks_studio_hud(tmp_path: Path) -> None:
    app = _make_v8_app(tmp_path)
    cf_headers = {"CF-Connecting-IP": "203.0.113.42", "CF-Ray": "8f1abc123456"}
    with TestClient(app) as client:
        # Unauthenticated proxied callers NEVER receive loopback admin privilege
        assert client.get("/health", headers=cf_headers).status_code == 403
        assert client.get("/v1/company/agents", headers=cf_headers).status_code == 403
        assert client.get("/v1/auth/me", headers=cf_headers).status_code == 401
        assert client.get("/hud", headers=cf_headers).status_code == 403

        # Unauthenticated proxied /studio redirects back to public showcase
        studio_res = client.get("/studio", headers=cf_headers, follow_redirects=False)
        assert studio_res.status_code == 307
        assert studio_res.headers["location"] == "/"

        # Local non-proxied /studio remains reachable directly
        assert client.get("/studio").status_code == 200

        # Proxied WebSocket without token must be rejected
        try:
            with client.websocket_connect("/ws/synapse?mode=session", headers=cf_headers):
                raise AssertionError("Expected proxied anonymous WebSocket to fail")
        except Exception:
            pass


def test_v8_tunnel_invite_key_rotation_rate_limit_and_host_allowlist(tmp_path: Path) -> None:
    app = _make_v8_app(tmp_path, allowed_public_hosts=("bilig.example.com",))
    cf_headers = {"CF-Connecting-IP": "203.0.113.10", "Host": "bilig.example.com"}
    with TestClient(app) as client:
        invite_key = app.state.runtime.invite_key
        assert invite_key.startswith("blg-")

        # Wrong public Host rejected over proxy
        assert (
            client.get(
                "/v1/discovery",
                headers={"CF-Connecting-IP": "203.0.113.10", "Host": "evil.example.net"},
            ).status_code
            == 403
        )

        # Proxied registration denied without valid Invite Key (even for bootstrap!)
        no_inv = client.post(
            "/v1/auth/register",
            headers=cf_headers,
            json={"username": "stranger", "password": "pw-stranger"},
        )
        assert no_inv.status_code == 403

        bad_inv = client.post(
            "/v1/auth/register",
            headers=cf_headers,
            json={"username": "stranger", "password": "pw-stranger", "invite_code": "blg-wrong"},
        )
        assert bad_inv.status_code == 403

        # Valid Invite Key succeeds
        ok_admin = client.post(
            "/v1/auth/register",
            headers=cf_headers,
            json={
                "username": "owner",
                "password": "owner-secret-pw",
                "display_name": "Owner",
                "invite_code": invite_key,
            },
        )
        assert ok_admin.status_code == 200
        admin_tok = ok_admin.json()["token"]

        # Admin fetches & rotates Invite Key
        inv_resp = client.get("/v1/admin/invite", headers={"X-Bilig-Token": admin_tok})
        assert inv_resp.status_code == 200
        assert inv_resp.json()["invite_key"] == invite_key
        assert "bilig://connect?" in inv_resp.json()["pairing_uri"]

        rot_resp = client.post("/v1/admin/invite/rotate", headers={"X-Bilig-Token": admin_tok})
        assert rot_resp.status_code == 200
        new_key = rot_resp.json()["invite_key"]
        assert new_key != invite_key

        # Old invite key no longer accepted over tunnel
        stale_inv = client.post(
            "/v1/auth/register",
            headers=cf_headers,
            json={"username": "late_user", "password": "pw-user-123", "invite_code": invite_key},
        )
        assert stale_inv.status_code == 403

        # New key works for standard user
        ok_user = client.post(
            "/v1/auth/register",
            headers=cf_headers,
            json={"username": "guest1", "password": "pw-user-123", "invite_code": new_key},
        )
        assert ok_user.status_code == 200
        user_tok = ok_user.json()["token"]
        assert ok_user.json()["user"]["role"] == "user"

        # Standard user cannot read admin invite key
        assert client.get("/v1/admin/invite", headers={"X-Bilig-Token": user_tok}).status_code == 403

        # Sliding-window brute-force limiter returns 429
        bf_ip = {"CF-Connecting-IP": "198.51.100.88", "Host": "bilig.example.com"}
        codes = [
            client.post(
                "/v1/auth/login",
                headers=bf_ip,
                json={"username": "owner", "password": "wrong-password"},
            ).status_code
            for _ in range(6)
        ]
        assert codes[:5] == [401, 401, 401, 401, 401]
        assert codes[5] == 429


def test_v8_self_service_account_deletion_app_store_compliance(tmp_path: Path) -> None:
    app = _make_v8_app(tmp_path)
    with TestClient(app) as client:
        # Bootstrap 1 admin + 1 standard user on local LAN
        admin_tok = client.post(
            "/v1/auth/register",
            json={"username": "admin1", "password": "admin-password-1"},
        ).json()["token"]
        user_tok = client.post(
            "/v1/auth/register",
            json={"username": "mobile_user", "password": "mobile-password-1"},
        ).json()["token"]

        # Sole active admin cannot self-delete
        del_admin = client.delete("/v1/auth/me", headers={"X-Bilig-Token": admin_tok})
        assert del_admin.status_code == 400

        # Standard user can self-delete cleanly and token is immediately invalidated
        del_user = client.delete("/v1/auth/me", headers={"X-Bilig-Token": user_tok})
        assert del_user.status_code == 200
        assert del_user.json()["deleted"] is True

        assert client.get("/v1/auth/me", headers={"X-Bilig-Token": user_tok}).status_code == 401


def test_v8_uvicorn_proxy_headers_rewritten_ip_vs_forged_external_tcp(tmp_path: Path) -> None:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    app = _make_v8_app(tmp_path)
    wrapped = ProxyHeadersMiddleware(app, trusted_hosts=["testclient", "127.0.0.1"])
    proxied_headers = {
        "X-Forwarded-For": "198.51.100.42",
        "CF-Connecting-IP": "198.51.100.42",
        "CF-Ray": "a6a89fe5-TEST",
    }
    with TestClient(wrapped) as proxy_client:
        # Uvicorn rewrites client to (198.51.100.42, 0) from trusted loopback proxy
        assert proxy_client.get("/", headers=proxied_headers).status_code == 200
        disc = proxy_client.get("/v1/discovery", headers=proxied_headers)
        assert disc.status_code == 200
        assert disc.json()["auth"]["invite_required"] is True

        studio = proxy_client.get("/studio", headers=proxied_headers, follow_redirects=False)
        assert studio.status_code == 307
        assert studio.headers["location"] == "/"

        assert proxy_client.get("/health", headers=proxied_headers).status_code == 403

    # Direct external TCP peer with non-zero ephemeral port forging proxy headers MUST be rejected
    with TestClient(app, client=("198.51.100.99", 54321)) as external_client:
        res = external_client.get("/v1/discovery", headers=proxied_headers)
        assert res.status_code == 403
        assert "Yetkisiz IP erisimi engellendi" in res.json()["detail"]
