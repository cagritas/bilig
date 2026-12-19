"""FastAPI + SynapseBus real-time WebSocket, Voice Engine (/ws/voice), & REST server for JARVIS Brain."""

from __future__ import annotations

import asyncio
import base64
import hmac
import ipaddress
import json
import uuid
from collections import defaultdict
from collections.abc import Mapping
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from brain import __version__
from brain.api.auth_routes import build_auth_router
from brain.api.openai_gateway import build_openai_router
from brain.api.protocol import (
    ApprovalResolutionPayload,
    ChatRequest,
    SynapseEnvelope,
    SynapseEventType,
)
from brain.api.workspace_routes import build_workspace_router
from brain.company.code_intel import build_repo_map
from brain.company.nightly_rnd import NightlyRnDEngine
from brain.company.orchestrator import CompanyOrchestrator
from brain.company.specs import CompanyMissionRequest, CompanyProjectRequest
from brain.config import (
    RETIRED_GEMINI_MODELS,
    BrainSettings,
    ensure_hmac_secret,
    ensure_hud_token,
    ensure_invite_key,
    get_settings,
    load_gemini_api_key,
    rotate_invite_key,
)
from brain.core.cortex_router import CortexRouter
from brain.core.executive_loop import ExecutiveLoop
from brain.core.proprioception import get_cached_telemetry
from brain.memory.embedder import LocalEmbedder
from brain.memory.hippocampus import Hippocampus
from brain.security.bwrap_sandbox import BwrapSandbox
from brain.security.policy_engine import PolicyEngine
from brain.security.user_auth import AuthRateLimiter, UserAuthManager
from brain.tools.antigravity_bridge import ANTIGRAVITY_TOOL
from brain.tools.code_intel_ops import CODE_INTEL_TOOL
from brain.tools.fs_git_ops import WORKSPACE_FS_GIT_TOOL
from brain.tools.gemini_research import GEMINI_CLI_TOOL
from brain.tools.hardware_ops import HARDWARE_TOOL
from brain.tools.memory_ops import MEMORY_GRAPH_TOOL, execute_memory_graph
from brain.tools.registry import ToolRegistry
from brain.tools.web_research import WEB_RESEARCH_TOOL


class VoiceEnrollRequest(BaseModel):
    """REST /v1/voice/enroll payload."""

    speaker_id: str = "cagri"
    samples_b64: list[str] = Field(min_length=1)
    replace: bool = False


class VoiceTTSRequest(BaseModel):
    """REST /v1/voice/tts payload."""

    text: str
    mode: str | None = None


class DeviceHeartbeatRequest(BaseModel):
    """REST /v1/devices/heartbeat payload from Android HUD / mobile clients."""

    device_id: str
    model: str = "unknown"
    battery_pct: int | None = None
    charging: bool | None = None
    temp_c: float | None = None
    has_ir: bool = False
    mode: str = "hud"


class HudEffectRequest(BaseModel):
    """REST /v1/hud/effect payload to trigger boot/shutdown/standby HUD animations."""

    phase: str = Field(pattern="^(boot|shutdown|standby|wake)$")
    message: str | None = None


class MemoryGraphRequest(BaseModel):
    """REST /v1/memory/graph payload for Studio and MCP clients."""

    action: Literal["remember", "recall"] = "recall"
    category: str = "preference"
    subject: str = ""
    fact_text: str = ""
    confidence: float = 0.92
    query: str = ""
    include_history: bool = False


class NightlyRunRequest(BaseModel):
    """REST /v1/company/nightly/run payload."""

    project_slug: str | None = None
    force: bool = True


class NightlyReviewRequest(BaseModel):
    """REST /v1/company/nightly/{run_id}/review payload."""

    approved: bool = True
    reason: str | None = None


class SessionCreateRequest(BaseModel):
    """REST /v1/sessions create payload."""

    title: str = ""
    channel: str = "studio"
    agent_id: str | None = None
    project_slug: str | None = None


class SessionPatchRequest(BaseModel):
    """REST /v1/sessions/{session_id} update payload."""

    title: str | None = None
    pinned: bool | None = None
    archived: bool | None = None
    project_slug: str | None = None


class AgentPatchRequest(BaseModel):
    """REST /v1/company/agents/{agent_id} patch payload."""

    custom_directive: str | None = None


class AgentConsultRequest(BaseModel):
    """REST /v1/company/agents/{agent_id}/consult payload."""

    message: str = Field(min_length=1)
    project_slug: str | None = None
    history: list[dict[str, str]] = Field(default_factory=list)


class AgentSoloTaskRequest(BaseModel):
    """REST /v1/company/agents/{agent_id}/solo-task payload."""

    project_slug: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=2, max_length=200)
    brief: str = Field(min_length=3)
    target_files: list[str] = Field(default_factory=list)
    background: bool = True


class DirectiveUpsertRequest(BaseModel):
    """REST /v1/company/directives PUT payload."""

    id: str | None = None
    scope: Literal["global", "project", "agent"] = "global"
    target_id: str = ""
    title: str = Field(min_length=1, max_length=160)
    content: str = Field(min_length=1)
    active: bool = True


class RuntimeSettingsPatchRequest(BaseModel):
    """REST /v1/settings PATCH payload for live runtime tuning."""

    ai_mode: Literal["local_only", "hybrid"] | None = None
    max_react_steps: int | None = Field(default=None, ge=2, le=12)
    telemetry_interval_s: float | None = Field(default=None, ge=2.0, le=30.0)
    company_max_parallel_coders: int | None = Field(default=None, ge=1, le=2)
    company_max_qa_rounds: int | None = Field(default=None, ge=1, le=6)
    company_min_review_score: int | None = Field(default=None, ge=60, le=100)
    enable_nightly_rnd: bool | None = None
    nightly_rnd_hour_utc: int | None = Field(default=None, ge=0, le=23)
    nightly_max_cpu_temp_c: float | None = Field(default=None, ge=45.0, le=75.0)
    allow_user_registration: bool | None = None
    instance_name: str | None = Field(default=None, min_length=2, max_length=60)
    public_tunnel_enabled: bool | None = None
    public_base_url: str | None = Field(default=None, max_length=200)
    require_invite_for_registration: bool | None = None
    require_invite_for_tunnel_login: bool | None = None
    prioritize_gemini_for_users: bool | None = None
    gemini_api_model: str | None = Field(default=None, max_length=64)


_PROXY_INDICATOR_HEADERS = (
    "CF-Connecting-IP",
    "CF-Ray",
    "X-Forwarded-For",
    "X-Real-IP",
    "Forwarded",
)


def _extract_proxy_context(headers: Mapping[str, str], client_host: str | None) -> tuple[bool, str | None]:
    has_proxy = any(bool((headers.get(h) or "").strip()) for h in _PROXY_INDICATOR_HEADERS)
    if not has_proxy:
        return False, client_host
    cf_ip = (headers.get("CF-Connecting-IP") or "").strip()
    if cf_ip:
        return True, cf_ip
    xff = (headers.get("X-Forwarded-For") or "").strip()
    if xff:
        return True, xff.split(",")[0].strip()
    x_real = (headers.get("X-Real-IP") or "").strip()
    if x_real:
        return True, x_real
    return True, client_host


def _extract_request_hostname(headers: Mapping[str, str]) -> str:
    raw = (headers.get("X-Forwarded-Host") or headers.get("Host") or "").strip()
    if not raw:
        return ""
    return raw.split(",")[0].strip().split(":")[0].lower()


def _is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    if host == "testclient":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host in {"localhost"}


def _is_allowed_lan_host(host: str | None, cidrs: tuple[str, ...]) -> bool:
    if _is_loopback_host(host):
        return True
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False
    for cidr in cidrs:
        try:
            if addr in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue
    return False


def _is_trusted_origin_or_proxy(
    client_host: str | None,
    client_port: int | None,
    is_proxied: bool,
    cidrs: tuple[str, ...],
) -> bool:
    if _is_allowed_lan_host(client_host, cidrs):
        return True
    # Uvicorn's ProxyHeadersMiddleware replaces scope["client"] with (xff_ip, 0)
    # ONLY when the real socket peer was a trusted loopback proxy (127.0.0.1).
    # Direct external TCP peers always carry a non-zero OS ephemeral port.
    return bool(is_proxied and client_port == 0)


def _extract_supplied_token(
    headers: Mapping[str, str],
    query_params: Mapping[str, str],
) -> str | None:
    direct = (
        headers.get("X-Bilig-Token")
        or headers.get("X-Jarvis-Token")
        or query_params.get("token")
    )
    if direct:
        return direct
    auth = headers.get("Authorization") or ""
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()
    return None


def _authorize_client(
    host: str | None,
    supplied_token: str | None,
    allowed_cidrs: tuple[str, ...],
    expected_token: str,
    require_token_on_lan: bool = True,
) -> tuple[bool, str]:
    if not _is_allowed_lan_host(host, allowed_cidrs):
        return False, f"Yetkisiz IP erisimi engellendi: {host}"
    if _is_loopback_host(host) or not require_token_on_lan:
        return True, "ok"
    token = (supplied_token or "").strip()
    if not token or not hmac.compare_digest(token, expected_token):
        return False, "Gecersiz veya eksik X-Jarvis-Token."
    return True, "ok"


class SynapseBus:
    """In-memory pub/sub hub pushing SynapseEnvelopes to active WebSocket clients and HUD mirrors."""

    def __init__(self) -> None:
        self._by_session: dict[str, set[WebSocket]] = defaultdict(set)
        self._hud_sockets: set[WebSocket] = set()
        self._all_sockets: set[WebSocket] = set()
        self._socket_meta: dict[WebSocket, dict[str, Any]] = {}

    def connect(
        self,
        ws: WebSocket,
        session_id: str | None = None,
        hud_mirror: bool = False,
        user_id: str | None = None,
        role: str = "admin",
    ) -> None:
        self._all_sockets.add(ws)
        self._socket_meta[ws] = {"user_id": user_id, "role": role, "hud": hud_mirror}
        if hud_mirror:
            self._hud_sockets.add(ws)
        if session_id:
            self._by_session[session_id].add(ws)

    def bind_session(self, ws: WebSocket, session_id: str) -> None:
        self._by_session[session_id].add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._all_sockets.discard(ws)
        self._hud_sockets.discard(ws)
        self._socket_meta.pop(ws, None)
        for subs in self._by_session.values():
            subs.discard(ws)

    async def publish(self, env: SynapseEnvelope) -> None:
        raw = env.model_dump(mode="json")
        if env.event_type in {
            SynapseEventType.TELEMETRY_TICK,
            SynapseEventType.SYSTEM_LIFECYCLE,
            SynapseEventType.COMPANY_STAGE,
            SynapseEventType.COMPANY_AGENT_ACTIVITY,
        }:
            targets = {
                ws
                for ws in self._all_sockets
                if self._socket_meta.get(ws, {}).get("role", "admin") == "admin"
                or self._socket_meta.get(ws, {}).get("hud")
            }
        elif env.event_type == SynapseEventType.SESSION_UPDATED:
            targets = set(self._by_session.get(env.session_id, ())) | set(self._hud_sockets)
        else:
            targets = set(self._by_session.get(env.session_id, ())) | set(self._hud_sockets)
        for ws in list(targets):
            try:
                await ws.send_json(raw)
            except Exception:
                self.disconnect(ws)


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(HARDWARE_TOOL)
    reg.register(GEMINI_CLI_TOOL)
    reg.register(WEB_RESEARCH_TOOL)
    reg.register(WORKSPACE_FS_GIT_TOOL)
    reg.register(CODE_INTEL_TOOL)
    reg.register(MEMORY_GRAPH_TOOL)
    reg.register(ANTIGRAVITY_TOOL)
    return reg


class BrainRuntime:
    """Holds initialized Brain and Voice subsystems attached to FastAPI app.state."""

    def __init__(self, settings: BrainSettings) -> None:
        self.settings = settings
        self.hud_token = ensure_hud_token(settings.hud_token_path)
        self.invite_key = ensure_invite_key(settings.invite_key_path)
        self.auth_limiter = AuthRateLimiter(
            max_attempts=settings.auth_rate_limit_per_minute,
            window_s=60.0,
        )
        self.device_states: dict[str, dict[str, Any]] = {}
        self.bus = SynapseBus()
        self.embedder = LocalEmbedder(
            base_url=settings.embed_base_url,
            model_name=settings.embed_model_name,
            expected_dim=settings.embed_dim,
        )
        self.hippocampus = Hippocampus(settings.postgres_dsn, self.embedder)
        secret = ensure_hmac_secret(settings.hmac_secret_path)
        self.hmac_secret = secret
        self.policy = PolicyEngine(
            hmac_secret=secret,
            allowed_write_roots=settings.allowed_write_roots,
            tier1_timeout_s=settings.tier1_timeout_s,
            tier2_timeout_s=settings.tier2_timeout_s,
        )
        self.sandbox = BwrapSandbox(
            runtime_dir=settings.runtime_dir,
            default_timeout_s=settings.bwrap_timeout_s,
        )
        self.registry = build_default_registry()
        self.loop = ExecutiveLoop(
            settings=settings,
            registry=self.registry,
            policy=self.policy,
            sandbox=self.sandbox,
            hippocampus=self.hippocampus,
            router=CortexRouter(),
        )
        self.company = CompanyOrchestrator(
            settings=settings,
            policy=self.policy,
            sandbox=self.sandbox,
            hippocampus=self.hippocampus,
            emit=self.bus.publish,
        )
        self.nightly = NightlyRnDEngine(
            settings=settings,
            company=self.company,
            sandbox=self.sandbox,
            hippocampus=self.hippocampus,
            emit=self.bus.publish,
        )
        self.voice: Any = None
        if settings.enable_voice:
            from brain.voice.session_controller import VoiceRuntime

            self.voice = VoiceRuntime(settings)
        self.gateway_http = httpx.AsyncClient(
            timeout=httpx.Timeout(max(120.0, settings.llm_timeout_s), connect=10.0),
        )
        self._telemetry_task: asyncio.Task[None] | None = None
        self._nightly_task: asyncio.Task[None] | None = None
        self._last_nightly_day: str = ""
        self._overrides_path = settings.runtime_dir / "ui_runtime_overrides.json"
        self._fallback_sessions: dict[str, dict[str, Any]] = {}
        self._fallback_messages: dict[str, list[dict[str, Any]]] = defaultdict(list)
        self.auth = UserAuthManager(
            hippocampus=self.hippocampus,
            hmac_secret=self.hmac_secret,
            fallback_sessions=self._fallback_sessions,
            fallback_messages=self._fallback_messages,
        )

    def public_settings_dict(self) -> dict[str, Any]:
        """Return safe, non-secret runtime settings snapshot for /studio Settings UI."""
        s = self.settings
        return {
            "version": __version__,
            "ai_mode": s.ai_mode,
            "max_react_steps": s.max_react_steps,
            "telemetry_interval_s": s.telemetry_interval_s,
            "company_max_parallel_coders": s.company_max_parallel_coders,
            "company_max_qa_rounds": s.company_max_qa_rounds,
            "company_min_review_score": s.company_min_review_score,
            "enable_nightly_rnd": s.enable_nightly_rnd,
            "nightly_rnd_hour_utc": s.nightly_rnd_hour_utc,
            "nightly_max_cpu_temp_c": s.nightly_max_cpu_temp_c,
            "allow_user_registration": s.allow_user_registration,
            "instance_name": s.instance_name,
            "public_tunnel_enabled": s.public_tunnel_enabled,
            "public_base_url": s.public_base_url,
            "require_invite_for_registration": s.require_invite_for_registration,
            "require_invite_for_tunnel_login": s.require_invite_for_tunnel_login,
            "prioritize_gemini_for_users": s.prioritize_gemini_for_users,
            "gemini_api_model": s.gemini_api_model,
            "gemini_configured": bool(load_gemini_api_key(s)),
            "llm_model_name": s.llm_model_name,
            "fast_llm_model_name": s.fast_llm_model_name,
            "embed_model_name": s.embed_model_name,
            "enable_fast_llm": s.enable_fast_llm,
        }

    def rotate_invite_key(self) -> str:
        """Rotate and persist the Server Invite Key in memory and on disk."""
        self.invite_key = rotate_invite_key(self.settings.invite_key_path)
        return self.invite_key

    def load_persisted_overrides(self) -> None:
        """Apply persisted non-secret UI settings overrides if present on disk."""
        if not self._overrides_path.exists():
            return
        try:
            raw = json.loads(self._overrides_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                validated = RuntimeSettingsPatchRequest(**raw).model_dump(exclude_none=True)
                if validated.get("gemini_api_model") in RETIRED_GEMINI_MODELS:
                    validated.pop("gemini_api_model", None)
                for k, v in validated.items():
                    setattr(self.settings, k, v)
        except Exception:
            pass

    def apply_runtime_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        """Validate, apply in-memory, persist JSON overrides, and adjust nightly loop if needed."""
        allowed_keys = {
            "ai_mode",
            "max_react_steps",
            "telemetry_interval_s",
            "company_max_parallel_coders",
            "company_max_qa_rounds",
            "company_min_review_score",
            "enable_nightly_rnd",
            "nightly_rnd_hour_utc",
            "nightly_max_cpu_temp_c",
            "allow_user_registration",
            "instance_name",
            "public_tunnel_enabled",
            "public_base_url",
            "require_invite_for_registration",
            "require_invite_for_tunnel_login",
            "prioritize_gemini_for_users",
            "gemini_api_model",
        }
        prev_nightly = bool(self.settings.enable_nightly_rnd)
        for k, v in patch.items():
            if k in allowed_keys and v is not None:
                if k == "gemini_api_model" and v in RETIRED_GEMINI_MODELS:
                    continue
                setattr(self.settings, k, v)

        new_nightly = bool(self.settings.enable_nightly_rnd)
        if prev_nightly != new_nightly:
            if new_nightly and (self._nightly_task is None or self._nightly_task.done()):
                try:
                    asyncio.get_running_loop()
                    self._nightly_task = asyncio.create_task(self._nightly_scheduler_loop())
                except RuntimeError:
                    pass
            elif not new_nightly and self._nightly_task is not None:
                self._nightly_task.cancel()
                self._nightly_task = None

        try:
            self._overrides_path.parent.mkdir(parents=True, exist_ok=True)
            persisted = {k: getattr(self.settings, k) for k in allowed_keys}
            self._overrides_path.write_text(json.dumps(persisted, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
        return self.public_settings_dict()

    async def start(self) -> None:
        self.load_persisted_overrides()
        schema_path = Path(__file__).resolve().parent.parent / "memory" / "schema.sql"
        await self.hippocampus.connect(schema_path=schema_path)
        await self.company.seed_roster()
        self._telemetry_task = asyncio.create_task(self._telemetry_loop())
        if self.settings.enable_nightly_rnd:
            self._nightly_task = asyncio.create_task(self._nightly_scheduler_loop())

    async def stop(self) -> None:
        if self.bus._all_sockets:
            try:
                await self.bus.publish(
                    SynapseEnvelope(
                        session_id="global",
                        event_type=SynapseEventType.SYSTEM_LIFECYCLE,
                        payload={
                            "phase": "shutdown",
                            "message": "BILIG cekirdegi guvenli kapatiliyor...",
                        },
                    )
                )
                await asyncio.sleep(0.35)
            except Exception:
                pass
        for task in (self._telemetry_task, self._nightly_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        await self.nightly.close()
        await self.company.close()
        await self.loop.close()
        await self.gateway_http.aclose()
        await self.hippocampus.close()
        await self.embedder.close()

    async def _telemetry_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(self.settings.telemetry_interval_s)
                if not self.bus._all_sockets:
                    continue
                snap = await get_cached_telemetry(self.settings.telemetry_interval_s)
                await self.bus.publish(
                    SynapseEnvelope(
                        session_id="global",
                        event_type=SynapseEventType.TELEMETRY_TICK,
                        payload=snap,
                    )
                )
            except asyncio.CancelledError:
                break
            except Exception:
                pass

    async def _nightly_scheduler_loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(max(30.0, self.settings.nightly_check_interval_s))
                now_utc = datetime.now(UTC)
                today_key = now_utc.strftime("%Y-%m-%d")
                if now_utc.hour != self.settings.nightly_rnd_hour_utc or today_key == self._last_nightly_day:
                    continue
                if not await self.company.list_projects():
                    continue
                self._last_nightly_day = today_key
                await self.nightly.run_cycle(trigger_source="scheduled", force=False)
            except asyncio.CancelledError:
                break
            except Exception:
                pass


def create_app(settings: BrainSettings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    runtime = BrainRuntime(cfg)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await runtime.start()
        try:
            yield
        finally:
            await runtime.stop()

    app = FastAPI(title=f"BILIG Brain v{__version__}", version=__version__, lifespan=lifespan)
    app.state.runtime = runtime

    @app.middleware("http")
    async def _lan_zero_trust_guard(request: Request, call_next):
        client_host = request.client.host if request.client else None
        client_port = request.client.port if request.client else None
        path = request.url.path
        is_proxied, effective_ip = _extract_proxy_context(request.headers, client_host)
        request.state.is_proxied = is_proxied
        request.state.effective_ip = effective_ip

        if not _is_trusted_origin_or_proxy(client_host, client_port, is_proxied, cfg.allowed_lan_cidrs):
            return JSONResponse(status_code=403, content={"detail": f"Yetkisiz IP erisimi engellendi: {client_host}"})

        if is_proxied:
            if not cfg.public_tunnel_enabled:
                return JSONResponse(status_code=403, content={"detail": "Genel tunel erisimi devre disi."})
            if cfg.allowed_public_hosts:
                req_host = _extract_request_hostname(request.headers)
                allowed_hosts = {h.strip().lower() for h in cfg.allowed_public_hosts if h.strip()}
                if req_host not in allowed_hosts:
                    return JSONResponse(status_code=403, content={"detail": f"Yetkisiz alan adi (Host): {req_host}"})

        is_showcase = path == "/" or path.startswith("/showcase/") or path in {"/favicon.ico", "/robots.txt"}
        is_public_discovery = path == "/v1/discovery"
        is_public_auth = path in {"/v1/auth/status", "/v1/auth/login", "/v1/auth/register"}
        if is_showcase or is_public_discovery or is_public_auth:
            return await call_next(request)

        is_studio = path == "/studio" or path.startswith("/studio/")
        is_hud = path == "/hud" or path.startswith("/hud/")
        if not is_proxied and (is_studio or is_hud):
            return await call_next(request)

        supplied = _extract_supplied_token(request.headers, request.query_params)
        token = (supplied or "").strip()
        principal: dict[str, Any] | None = None

        if token.startswith("jvs1."):
            user = await runtime.auth.resolve_token(token)
            if user is None:
                if is_proxied and is_studio:
                    return RedirectResponse(url="/", status_code=307)
                return JSONResponse(status_code=401, content={"detail": "Oturum suresi doldu veya gecersiz kullanici tokeni."})
            principal = {
                "kind": "user",
                "user_id": user["id"],
                "username": user["username"],
                "display_name": user["display_name"],
                "role": user["role"],
                "user": user,
            }
        elif token and hmac.compare_digest(token, runtime.hud_token):
            principal = {
                "kind": "system",
                "user_id": None,
                "username": "system",
                "display_name": "System Admin",
                "role": "admin",
                "user": None,
            }
        elif token:
            if is_proxied and is_studio:
                return RedirectResponse(url="/", status_code=307)
            return JSONResponse(status_code=403, content={"detail": "Gecersiz veya eksik X-Bilig-Token."})
        elif is_proxied and is_studio:
            return RedirectResponse(url="/", status_code=307)
        elif is_proxied and is_hud:
            return JSONResponse(status_code=403, content={"detail": "HUD ekrani genel tunelden kapalidir."})
        elif path == "/v1/auth/me":
            return JSONResponse(status_code=401, content={"detail": "Oturum acilmadi."})
        elif _is_loopback_host(client_host) and not is_proxied:
            principal = {
                "kind": "loopback",
                "user_id": None,
                "username": "local",
                "display_name": "Local Operator",
                "role": "admin",
                "user": None,
            }
        else:
            return JSONResponse(status_code=403, content={"detail": "Giris gerekli (Kullanici oturumu veya X-Bilig-Token)."})

        request.state.principal = principal

        if principal["role"] != "admin":
            if is_studio:
                return RedirectResponse(url="/", status_code=307)
            if is_hud:
                return JSONResponse(status_code=403, content={"detail": "HUD ekrani yalnizca yonetici yetkisine aciktir."})
            allowed_user_paths = (
                path in {"/v1/auth/me", "/v1/auth/me/preferences", "/v1/auth/me/password", "/v1/auth/logout", "/v1/chat"}
                or path == "/v1/sessions"
                or path.startswith("/v1/sessions/")
            )
            if not allowed_user_paths:
                return JSONResponse(status_code=403, content={"detail": "Bu alan yalnizca yonetici (admin) yetkisine aciktir."})

        return await call_next(request)

    @app.get("/v1/discovery")
    async def public_discovery(request: Request) -> dict[str, Any]:
        """Public BYOS discovery descriptor for mobile/desktop BILIG apps."""
        is_proxied = bool(getattr(request.state, "is_proxied", False))
        return {
            "brand": "BILIG",
            "instance_name": cfg.instance_name,
            "version": __version__,
            "capabilities": [
                "chat",
                "deep_research",
                "ws_synapse",
                "company_operator",
                "multi_user",
            ],
            "auth": {
                "allow_registration": bool(cfg.allow_user_registration),
                "invite_required": (
                    bool(cfg.require_invite_for_registration)
                    if is_proxied
                    else bool(cfg.require_invite_on_lan)
                ),
                "tunnel_invite_required": bool(cfg.require_invite_for_tunnel_login),
            },
            "endpoints": {
                "chat": "/v1/chat",
                "sessions": "/v1/sessions",
                "ws": "/ws/synapse",
                "login": "/v1/auth/login",
                "register": "/v1/auth/register",
            },
        }

    @app.get("/health")
    async def health() -> dict[str, Any]:
        telemetry = await get_cached_telemetry(cfg.telemetry_interval_s)
        deps: dict[str, str] = {"postgres": "unknown", "llm": "unknown", "embed": "unknown", "searxng": "unknown"}
        try:
            pool = runtime.hippocampus._require_pool()
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            deps["postgres"] = "ok"
        except Exception as exc:
            deps["postgres"] = f"err: {exc}"

        async with httpx.AsyncClient(timeout=2.5) as client:
            probes = [
                ("llm", f"{cfg.llm_base_url.removesuffix('/v1')}/health"),
                ("embed", f"{cfg.embed_base_url.removesuffix('/v1')}/health"),
                ("searxng", f"{cfg.searxng_url.rstrip('/')}/healthz"),
            ]
            if cfg.enable_fast_llm:
                probes.insert(1, ("fast_llm", f"{cfg.fast_llm_base_url.removesuffix('/v1')}/health"))
            for name, url in probes:
                try:
                    r = await client.get(url)
                    deps[name] = "ok" if r.status_code < 400 else f"http_{r.status_code}"
                except Exception as exc:
                    deps[name] = f"err: {type(exc).__name__}"

        return {
            "status": "ok",
            "version": __version__,
            "ai_mode": cfg.ai_mode,
            "models": {
                "primary": cfg.llm_model_name,
                "fast": cfg.fast_llm_model_name if cfg.enable_fast_llm else None,
                "embed": cfg.embed_model_name,
            },
            "dependencies": deps,
            "voice": runtime.voice.status() if runtime.voice is not None else {"enabled": False, "paused": True},
            "devices": runtime.device_states,
            "telemetry": telemetry,
        }

    @app.post("/v1/devices/heartbeat")
    async def device_heartbeat(req: DeviceHeartbeatRequest) -> dict[str, Any]:
        entry = {
            **req.model_dump(),
            "last_seen": datetime.now(UTC).isoformat(),
        }
        runtime.device_states[req.device_id] = entry
        return {"status": "ok", "device": entry}

    @app.post("/v1/hud/effect")
    async def trigger_hud_effect(req: HudEffectRequest) -> dict[str, Any]:
        env = SynapseEnvelope(
            session_id="global",
            event_type=SynapseEventType.SYSTEM_LIFECYCLE,
            payload={
                "phase": req.phase,
                "message": req.message or f"JARVIS {req.phase.upper()} sekansi tetiklendi.",
            },
        )
        await runtime.bus.publish(env)
        return {"status": "broadcast", "phase": req.phase}

    @app.get("/v1/settings")
    async def get_runtime_settings_endpoint() -> dict[str, Any]:
        return {"settings": runtime.public_settings_dict()}

    @app.patch("/v1/settings")
    async def patch_runtime_settings_endpoint(req: RuntimeSettingsPatchRequest) -> dict[str, Any]:
        patch = req.model_dump(exclude_none=True)
        return {"settings": runtime.apply_runtime_settings(patch)}

    async def _ensure_fallback_session(
        session_id: str | None,
        channel: str = "studio",
        title: str = "",
        agent_id: str | None = None,
        project_slug: str | None = None,
        user_id: str | None = None,
    ) -> dict[str, Any]:
        sid = session_id or str(uuid.uuid4())
        now = datetime.now(UTC).isoformat()
        existing = runtime._fallback_sessions.get(sid)
        if existing:
            return existing
        rec = {
            "id": sid,
            "channel": channel,
            "title": title[:160],
            "pinned": False,
            "archived": False,
            "agent_id": agent_id,
            "project_slug": project_slug,
            "user_id": user_id,
            "metadata": {},
            "started_at": now,
            "updated_at": now,
            "message_count": 0,
            "preview": "",
        }
        runtime._fallback_sessions[sid] = rec
        return rec

    async def _get_session_record_safe(session_id: str) -> dict[str, Any] | None:
        if hasattr(runtime.hippocampus, "get_session") and getattr(runtime.hippocampus, "_pool", None) is not None:
            try:
                return await runtime.hippocampus.get_session(session_id)
            except Exception:
                pass
        return runtime._fallback_sessions.get(session_id)

    async def _assert_session_access(session_id: str, principal: dict[str, Any] | None) -> dict[str, Any] | None:
        sess = await _get_session_record_safe(session_id)
        if sess is None or not principal or principal.get("role") == "admin":
            return sess
        uid = principal.get("user_id")
        if sess.get("user_id") != uid:
            raise HTTPException(status_code=403, detail="Bu sohbet oturumuna erisim yetkiniz yok.")
        return sess

    async def _list_sessions_safe(
        limit: int = 40,
        q: str = "",
        include_archived: bool = False,
        principal: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        uid = principal.get("user_id") if principal else None
        is_admin = (not principal) or principal.get("role") == "admin"
        include_unowned = is_admin
        if hasattr(runtime.hippocampus, "list_sessions"):
            try:
                return await runtime.hippocampus.list_sessions(
                    limit=limit,
                    query=q,
                    include_archived=include_archived,
                    user_id=uid,
                    include_unowned=include_unowned,
                )
            except TypeError:
                try:
                    return await runtime.hippocampus.list_sessions(
                        limit=limit,
                        query=q,
                        include_archived=include_archived,
                    )
                except Exception:
                    pass
            except Exception:
                pass
        rows = list(runtime._fallback_sessions.values())
        if uid is not None:
            if include_unowned:
                rows = [r for r in rows if r.get("user_id") in {uid, None}]
            else:
                rows = [r for r in rows if r.get("user_id") == uid]
        if not include_archived:
            rows = [r for r in rows if not r.get("archived")]
        ql = q.strip().lower()
        if ql:
            rows = [
                r for r in rows
                if ql in (r.get("title") or "").lower()
                or any(ql in (m.get("content") or "").lower() for m in runtime._fallback_messages.get(r["id"], []))
            ]
        rows.sort(key=lambda r: (bool(r.get("pinned")), r.get("updated_at", "")), reverse=True)
        return rows[:limit]

    async def _get_session_messages_safe(session_id: str, limit: int = 120) -> list[dict[str, Any]]:
        if hasattr(runtime.hippocampus, "get_session_messages"):
            try:
                return await runtime.hippocampus.get_session_messages(session_id, limit=limit)
            except Exception:
                pass
        return list(runtime._fallback_messages.get(session_id, []))[-limit:]

    async def _autotitle_and_sync(session_id: str, user_msg: str) -> None:
        fb = runtime._fallback_sessions.get(session_id)
        if fb and fb.get("title"):
            return
        title = await runtime.loop.maybe_autotitle_session(session_id, user_msg, runtime.bus.publish)
        if title and fb is not None and not fb.get("title"):
            fb["title"] = title
            fb["updated_at"] = datetime.now(UTC).isoformat()

    def _record_fallback_turn(
        sid: str,
        user_msg: str,
        out: Any,
        mode: str,
    ) -> None:
        fb = runtime._fallback_sessions.get(sid)
        if fb is None:
            return
        now_iso = datetime.now(UTC).isoformat()
        timings = getattr(out, "timings", None) or {}
        comp_tok = int(timings.get("predicted_n") or max(1, len(out.response_text) // 4))
        prompt_tok = int(timings.get("prompt_n") or max(1, len(user_msg) // 4))
        tok_s = round(float(timings.get("predicted_per_second") or 18.5), 2)
        runtime._fallback_messages[sid].append(
            {"id": len(runtime._fallback_messages[sid]) + 1, "role": "user", "content": user_msg, "metadata": {}, "created_at": now_iso}
        )
        runtime._fallback_messages[sid].append(
            {
                "id": len(runtime._fallback_messages[sid]) + 1,
                "role": "assistant",
                "content": out.response_text,
                "metadata": {
                    "gear": out.gear,
                    "mode": mode,
                    "ttft_ms": out.ttft_ms,
                    "tok_s": tok_s,
                    "latency_ms": round(float(out.ttft_ms or 120.0) + 150.0, 1),
                    "completion_tokens": comp_tok,
                    "prompt_tokens": prompt_tok,
                    "timings": timings,
                    "thought_steps": getattr(out, "thought_steps", []),
                    "sources": getattr(out, "sources", []),
                },
                "created_at": now_iso,
            }
        )
        fb["message_count"] = len(runtime._fallback_messages[sid])
        fb["preview"] = out.response_text[:120]
        fb["updated_at"] = now_iso

    @app.get("/v1/sessions")
    async def list_sessions_endpoint(
        request: Request,
        limit: int = 40,
        q: str = "",
        include_archived: bool = False,
    ) -> dict[str, Any]:
        principal = getattr(request.state, "principal", None)
        return {
            "sessions": await _list_sessions_safe(
                limit=limit,
                q=q,
                include_archived=include_archived,
                principal=principal,
            )
        }

    @app.post("/v1/sessions")
    async def create_session_endpoint(request: Request, req: SessionCreateRequest) -> dict[str, Any]:
        principal = getattr(request.state, "principal", None)
        uid = principal.get("user_id") if principal else None
        if hasattr(runtime.hippocampus, "create_session"):
            try:
                sess = await runtime.hippocampus.create_session(
                    channel=req.channel,
                    title=req.title,
                    agent_id=req.agent_id,
                    project_slug=req.project_slug,
                    user_id=uid,
                )
                return {"session": sess}
            except Exception:
                pass
        sess = await _ensure_fallback_session(
            None,
            channel=req.channel,
            title=req.title,
            agent_id=req.agent_id,
            project_slug=req.project_slug,
            user_id=uid,
        )
        return {"session": sess}

    @app.get("/v1/sessions/{session_id}/messages")
    async def get_session_messages_endpoint(request: Request, session_id: str, limit: int = 120) -> dict[str, Any]:
        try:
            uuid.UUID(session_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Gecersiz session_id UUID.") from exc
        principal = getattr(request.state, "principal", None)
        await _assert_session_access(session_id, principal)
        msgs = await _get_session_messages_safe(session_id, limit=limit)
        return {"session_id": session_id, "messages": msgs}

    @app.patch("/v1/sessions/{session_id}")
    async def patch_session_endpoint(request: Request, session_id: str, req: SessionPatchRequest) -> dict[str, Any]:
        principal = getattr(request.state, "principal", None)
        await _assert_session_access(session_id, principal)
        updated: dict[str, Any] | None = None
        if hasattr(runtime.hippocampus, "update_session"):
            try:
                updated = await runtime.hippocampus.update_session(
                    session_id,
                    title=req.title,
                    pinned=req.pinned,
                    archived=req.archived,
                    project_slug=req.project_slug,
                )
            except Exception:
                updated = None
        if updated is None and session_id in runtime._fallback_sessions:
            rec = runtime._fallback_sessions[session_id]
            if req.title is not None:
                rec["title"] = req.title[:160]
            if req.pinned is not None:
                rec["pinned"] = bool(req.pinned)
            if req.archived is not None:
                rec["archived"] = bool(req.archived)
            if req.project_slug is not None:
                rec["project_slug"] = req.project_slug or None
            rec["updated_at"] = datetime.now(UTC).isoformat()
            updated = rec
        if updated is None:
            raise HTTPException(status_code=404, detail="Oturum bulunamadi.")
        await runtime.bus.publish(
            SynapseEnvelope(
                session_id=session_id,
                event_type=SynapseEventType.SESSION_UPDATED,
                payload={"session_id": session_id, **updated},
            )
        )
        return {"session": updated}

    @app.delete("/v1/sessions/{session_id}")
    async def delete_session_endpoint(request: Request, session_id: str) -> dict[str, Any]:
        principal = getattr(request.state, "principal", None)
        await _assert_session_access(session_id, principal)
        deleted = False
        if hasattr(runtime.hippocampus, "delete_session"):
            try:
                deleted = await runtime.hippocampus.delete_session(session_id)
            except Exception:
                deleted = False
        if session_id in runtime._fallback_sessions:
            runtime._fallback_sessions.pop(session_id, None)
            runtime._fallback_messages.pop(session_id, None)
            deleted = True
        runtime.loop._session_kv_history.pop(session_id, None)
        return {"session_id": session_id, "deleted": deleted}

    @app.post("/v1/chat")
    async def chat_endpoint(request: Request, req: ChatRequest) -> dict[str, Any]:
        principal = getattr(request.state, "principal", None)
        uid = principal.get("user_id") if principal else None
        urole = principal.get("role", "admin") if principal else "admin"
        uname = (
            (principal.get("display_name") or principal.get("username"))
            if principal
            else None
        ) or ("Cagri" if urole == "admin" else "Kullanici")
        if uname in {"System Admin", "Local Operator"}:
            uname = "Cagri"
        if req.session_id:
            await _assert_session_access(req.session_id, principal)
        try:
            sid = await runtime.hippocampus.ensure_session(req.session_id, channel=req.channel, user_id=uid)
        except TypeError:
            sid = await runtime.hippocampus.ensure_session(req.session_id, channel=req.channel)
        await _ensure_fallback_session(sid, channel=req.channel, project_slug=req.project_slug, user_id=uid)
        try:
            out = await runtime.loop.run_turn(
                user_message=req.message,
                emit=runtime.bus.publish,
                session_id=sid,
                channel=req.channel,
                allow_antigravity=(False if urole != "admin" else req.allow_antigravity),
                mode=req.mode,
                workspace_context=(None if urole != "admin" else req.workspace_context),
                user_role=urole,
                user_id=uid,
                user_display_name=uname,
            )
        except TypeError:
            out = await runtime.loop.run_turn(
                user_message=req.message,
                emit=runtime.bus.publish,
                session_id=sid,
                channel=req.channel,
                allow_antigravity=(False if urole != "admin" else req.allow_antigravity),
            )
        _record_fallback_turn(sid, req.message, out, req.mode)
        await _autotitle_and_sync(sid, req.message)
        return {
            "session_id": out.session_id,
            "turn_id": out.turn_id,
            "gear": out.gear,
            "mode": req.mode,
            "response": out.response_text,
            "ttft_ms": out.ttft_ms,
            "timings": out.timings,
            "tool_history": out.tool_history,
            "thought_steps": getattr(out, "thought_steps", []),
            "sources": getattr(out, "sources", []),
        }

    @app.post("/v1/approvals/{approval_id}")
    async def resolve_approval_endpoint(approval_id: str, body: ApprovalResolutionPayload) -> dict[str, Any]:
        if body.approval_id != approval_id:
            body = ApprovalResolutionPayload(
                approval_id=approval_id,
                approved=body.approved,
                challenge_code=body.challenge_code,
                reason=body.reason,
                source_channel=body.source_channel,
                speaker_verified=body.speaker_verified,
                speaker_score=body.speaker_score,
            )
        found = runtime.loop.resolve_approval(body) or await runtime.company.resolve_approval(body)
        if not found:
            raise HTTPException(status_code=404, detail="Aktif onay istegi bulunamadi.")
        return {"status": "submitted", "approval_id": approval_id}

    @app.post("/v1/company/projects")
    async def register_company_project(req: CompanyProjectRequest) -> dict[str, Any]:
        return await runtime.company.register_project(
            slug=req.slug,
            repo_path=req.repo_path,
            default_branch=req.default_branch,
            test_cmd=req.test_cmd,
            lint_cmd=req.lint_cmd,
        )

    @app.get("/v1/company/projects")
    async def list_company_projects() -> dict[str, Any]:
        return {"projects": await runtime.company.list_projects()}

    @app.get("/v1/company/projects/{slug}/repo-map")
    async def get_company_project_repo_map(
        slug: str,
        max_tokens: int = 2000,
        query: str | None = None,
    ) -> dict[str, Any]:
        proj = await runtime.company.get_project(slug)
        if proj is None:
            raise HTTPException(status_code=404, detail=f"Kayitli proje bulunamadi: '{slug}'")
        focus = (query or "").strip() or None
        clamped = max(400, min(6000, max_tokens))
        rm = await asyncio.to_thread(build_repo_map, Path(proj["repo_path"]), max_tokens=clamped, focus_query=focus)
        return {
            "slug": slug,
            "repo_root": rm.repo_root,
            "total_files": rm.total_files,
            "included_files": rm.included_files,
            "estimated_tokens": rm.estimated_tokens,
            "repo_map": rm.rendered_map,
        }

    @app.post("/v1/memory/graph")
    async def memory_graph_endpoint(req: MemoryGraphRequest) -> dict[str, Any]:
        if req.action == "remember" and (not req.subject.strip() or not req.fact_text.strip()):
            raise HTTPException(status_code=400, detail="remember icin subject ve fact_text alanlari zorunludur.")
        if req.action == "recall" and not req.query.strip():
            raise HTTPException(status_code=400, detail="recall icin query alani zorunludur.")
        return await execute_memory_graph(
            runtime.hippocampus,
            action=req.action,
            category=req.category,
            subject=req.subject,
            fact_text=req.fact_text,
            confidence=req.confidence,
            query=req.query,
            include_history=req.include_history,
        )

    @app.post("/v1/company/missions")
    async def create_company_mission(req: CompanyMissionRequest) -> dict[str, Any]:
        try:
            return await runtime.company.start_mission(
                project_slug=req.project_slug,
                title=req.title,
                brief=req.brief,
                background=True,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/v1/company/missions")
    async def list_company_missions(limit: int = 20) -> dict[str, Any]:
        return {"missions": await runtime.company.list_missions(limit=max(1, min(100, limit)))}

    @app.get("/v1/company/missions/{mission_id}")
    async def get_company_mission(mission_id: str) -> dict[str, Any]:
        mission = await runtime.company.get_mission(mission_id)
        if mission is None:
            raise HTTPException(status_code=404, detail="Sirket gorevi bulunamadi.")
        return mission

    @app.post("/v1/company/missions/{mission_id}/approve")
    async def approve_company_mission(mission_id: str, body: dict[str, Any]) -> dict[str, Any]:
        approved = bool(body.get("approved", True))
        reason = body.get("reason")
        ok = await runtime.company.approve_mission(
            mission_id=mission_id,
            approved=approved,
            reason=str(reason) if reason is not None else None,
            source_channel=str(body.get("source_channel", "rest")),
        )
        if not ok:
            raise HTTPException(status_code=404, detail="Onay bekleyen sirket gorevi bulunamadi.")
        return {"status": "submitted", "mission_id": mission_id, "approved": approved}

    @app.post("/v1/company/missions/{mission_id}/cancel")
    async def cancel_company_mission(mission_id: str) -> dict[str, Any]:
        await runtime.company.cancel_mission(mission_id)
        return {"status": "cancelled", "mission_id": mission_id}

    @app.get("/v1/company/autonomy")
    async def get_company_autonomy() -> dict[str, Any]:
        return await runtime.nightly.get_autonomy_snapshot()

    @app.get("/v1/company/lessons")
    async def list_company_lessons(project_slug: str | None = None, limit: int = 30) -> dict[str, Any]:
        try:
            lessons = await runtime.hippocampus.list_engineering_lessons(project_slug=project_slug, limit=limit)
        except Exception:
            lessons = []
        return {"lessons": lessons}

    @app.post("/v1/company/nightly/run")
    async def run_nightly_rnd(req: NightlyRunRequest) -> dict[str, Any]:
        try:
            return await runtime.nightly.run_cycle(
                project_slug=req.project_slug,
                trigger_source="manual",
                force=req.force,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/v1/company/nightly/runs")
    async def list_nightly_rnd_runs(limit: int = 20) -> dict[str, Any]:
        return {"runs": await runtime.nightly.list_runs(limit=max(1, min(100, limit)))}

    @app.post("/v1/company/nightly/{run_id}/review")
    async def review_nightly_rnd_candidate(run_id: str, req: NightlyReviewRequest) -> dict[str, Any]:
        try:
            return await runtime.nightly.review_candidate(
                run_id=run_id,
                approved=req.approved,
                reason=req.reason,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    # --- Phase 7 (v6.0.0): Virtual Software Company Roster, 1-on-1 Consult, Solo Task & Directives ---

    @app.get("/v1/company/agents")
    async def list_company_agents_endpoint() -> dict[str, Any]:
        return {"agents": await runtime.company.list_agents()}

    @app.get("/v1/company/agents/events")
    async def list_company_agent_events_endpoint(limit: int = 50) -> dict[str, Any]:
        return {"events": await runtime.company.list_agent_events(limit=limit)}

    @app.get("/v1/company/agents/{agent_id}")
    async def get_company_agent_endpoint(agent_id: str) -> dict[str, Any]:
        ag = await runtime.company.get_agent(agent_id)
        if ag is None:
            raise HTTPException(status_code=404, detail=f"Ajan bulunamadi: '{agent_id}'")
        events = await runtime.company.list_agent_events(agent_id=agent_id, limit=25)
        directives = await runtime.company.list_directives(scope="agent", target_id=ag["agent_id"])
        return {"agent": ag, "events": events, "directives": directives}

    @app.patch("/v1/company/agents/{agent_id}")
    async def patch_company_agent_endpoint(agent_id: str, req: AgentPatchRequest) -> dict[str, Any]:
        updated = await runtime.company.update_agent_profile(
            agent_id,
            custom_directive=req.custom_directive,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Ajan bulunamadi: '{agent_id}'")
        return {"agent": updated}

    @app.get("/v1/company/agents/{agent_id}/activity")
    async def list_single_agent_activity_endpoint(agent_id: str, limit: int = 40) -> dict[str, Any]:
        ag = await runtime.company.get_agent(agent_id)
        if ag is None:
            raise HTTPException(status_code=404, detail=f"Ajan bulunamadi: '{agent_id}'")
        return {
            "agent_id": ag["agent_id"],
            "events": await runtime.company.list_agent_events(agent_id=ag["agent_id"], limit=limit),
        }

    @app.post("/v1/company/agents/{agent_id}/consult")
    async def consult_company_agent_endpoint(agent_id: str, req: AgentConsultRequest) -> dict[str, Any]:
        try:
            return await runtime.company.consult_agent(
                agent_id=agent_id,
                message=req.message,
                project_slug=req.project_slug,
                history=req.history,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/v1/company/agents/{agent_id}/solo-task")
    async def assign_company_agent_solo_task_endpoint(agent_id: str, req: AgentSoloTaskRequest) -> dict[str, Any]:
        try:
            return await runtime.company.start_solo_task(
                agent_id=agent_id,
                project_slug=req.project_slug,
                title=req.title,
                brief=req.brief,
                target_files=req.target_files,
                background=req.background,
            )
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/v1/company/directives")
    async def list_company_directives_endpoint(
        scope: str | None = None,
        target_id: str | None = None,
        active_only: bool = False,
    ) -> dict[str, Any]:
        return {
            "directives": await runtime.company.list_directives(
                scope=scope,
                target_id=target_id,
                active_only=active_only,
            )
        }

    @app.put("/v1/company/directives")
    async def upsert_company_directive_endpoint(req: DirectiveUpsertRequest) -> dict[str, Any]:
        try:
            d = await runtime.company.upsert_directive(
                directive_id=req.id,
                scope=req.scope,
                target_id=req.target_id,
                title=req.title,
                content=req.content,
                active=req.active,
            )
            return {"directive": d}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/v1/company/directives/{directive_id}")
    async def delete_company_directive_endpoint(directive_id: str) -> dict[str, Any]:
        deleted = await runtime.company.delete_directive(directive_id)
        return {"directive_id": directive_id, "deleted": deleted}

    @app.get("/v1/voice/status")
    async def voice_status() -> dict[str, Any]:
        if runtime.voice is None:
            return {"enabled": False, "paused": True}
        from brain.voice.local_daemon import probe_local_capture_device_sync

        mic_probe = await asyncio.to_thread(probe_local_capture_device_sync)
        return {**runtime.voice.status(), "local_mic_probe": mic_probe}

    @app.post("/v1/voice/enroll")
    async def voice_enroll(req: VoiceEnrollRequest) -> dict[str, Any]:
        if runtime.voice is None:
            raise HTTPException(status_code=503, detail="Ses motoru su anda gecici olarak durduruldu.")
        raw_items = [base64.b64decode(b) for b in req.samples_b64]
        try:
            return await runtime.voice.biometrics.enroll(req.speaker_id, raw_items, replace=req.replace)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/v1/voice/enroll/{speaker_id}")
    async def voice_enroll_delete(speaker_id: str) -> dict[str, Any]:
        if runtime.voice is None:
            raise HTTPException(status_code=503, detail="Ses motoru su anda gecici olarak durduruldu.")
        deleted = runtime.voice.biometrics.delete_profile(speaker_id)
        return {"speaker_id": speaker_id, "deleted": deleted}

    @app.post("/v1/voice/tts")
    async def voice_tts(req: VoiceTTSRequest) -> Response:
        if runtime.voice is None:
            raise HTTPException(status_code=503, detail="Ses motoru su anda gecici olarak durduruldu.")
        res = await runtime.voice.tts.synthesize(req.text, mode=req.mode)
        if res is None:
            raise HTTPException(status_code=400, detail="Bos TTS metni.")
        return Response(
            content=res.wav_bytes,
            media_type="audio/wav",
            headers={
                "X-Jarvis-TTS-Engine": res.engine_used,
                "X-Jarvis-TTS-Latency-Ms": str(res.latency_ms),
            },
        )

    @app.websocket("/ws/synapse")
    async def ws_synapse(
        ws: WebSocket,
        session_id: str | None = None,
        mode: str = "session",
        token: str | None = None,
    ) -> None:
        client_host = ws.client.host if ws.client else None
        client_port = ws.client.port if ws.client else None
        is_proxied, _ = _extract_proxy_context(ws.headers, client_host)
        if not _is_trusted_origin_or_proxy(client_host, client_port, is_proxied, cfg.allowed_lan_cidrs):
            await ws.close(code=4403)
            return
        if is_proxied:
            if not cfg.public_tunnel_enabled:
                await ws.close(code=4403)
                return
            if cfg.allowed_public_hosts:
                req_host = _extract_request_hostname(ws.headers)
                allowed_hosts = {h.strip().lower() for h in cfg.allowed_public_hosts if h.strip()}
                if req_host not in allowed_hosts:
                    await ws.close(code=4403)
                    return

        supplied = (_extract_supplied_token(ws.headers, ws.query_params) or token or "").strip()
        ws_principal: dict[str, Any] | None = None
        if supplied.startswith("jvs1."):
            user = await runtime.auth.resolve_token(supplied)
            if user is None:
                await ws.close(code=4401)
                return
            ws_principal = {
                "user_id": user["id"],
                "role": user["role"],
                "display_name": user.get("display_name") or user["username"],
            }
        elif supplied and hmac.compare_digest(supplied, runtime.hud_token):
            ws_principal = {"user_id": None, "role": "admin", "display_name": "Cagri"}
        elif supplied:
            await ws.close(code=4403)
            return
        elif _is_loopback_host(client_host) and not is_proxied:
            ws_principal = {"user_id": None, "role": "admin", "display_name": "Cagri"}
        else:
            await ws.close(code=4403)
            return

        hud_mirror = mode.strip().lower() == "hud"
        if hud_mirror and ws_principal["role"] != "admin":
            await ws.close(code=4403)
            return

        await ws.accept()
        ws_uid = ws_principal["user_id"]
        ws_role = ws_principal["role"]
        ws_display_name = ws_principal["display_name"]

        if session_id and ws_role != "admin":
            existing_s = await _get_session_record_safe(session_id)
            if existing_s is not None and existing_s.get("user_id") != ws_uid:
                await ws.close(code=4403)
                return

        try:
            sid = await runtime.hippocampus.ensure_session(
                session_id,
                channel="hud" if hud_mirror else "ws",
                user_id=ws_uid,
            )
        except TypeError:
            sid = await runtime.hippocampus.ensure_session(session_id, channel="hud" if hud_mirror else "ws")
        await _ensure_fallback_session(sid, channel="hud" if hud_mirror else "ws", user_id=ws_uid)
        runtime.bus.connect(ws, sid, hud_mirror=hud_mirror, user_id=ws_uid, role=ws_role)
        active_tasks: set[asyncio.Task[Any]] = set()

        try:
            tele = await get_cached_telemetry(cfg.telemetry_interval_s)
            if ws_role == "admin" or hud_mirror:
                await ws.send_json(
                    SynapseEnvelope(
                        session_id=sid,
                        event_type=SynapseEventType.TELEMETRY_TICK,
                        payload=tele,
                    ).model_dump(mode="json")
                )
            if hud_mirror:
                await ws.send_json(
                    SynapseEnvelope(
                        session_id="global",
                        event_type=SynapseEventType.SYSTEM_LIFECYCLE,
                        payload={
                            "phase": "boot",
                            "model": cfg.llm_model_name,
                            "fast_model": cfg.fast_llm_model_name if cfg.enable_fast_llm else None,
                            "ai_mode": cfg.ai_mode,
                            "hybrid_engine": "Antigravity CLI" if cfg.ai_mode == "hybrid" else "100% Local MoE+Fast",
                            "uptime_seconds": tele.get("uptime_seconds"),
                            "message": "BILIG Cekirdegi Cevrimici",
                        },
                    ).model_dump(mode="json")
                )
            while True:
                msg = await ws.receive_json()
                mtype = msg.get("type")
                payload = msg.get("payload") or {}

                if mtype == "approval.resolve":
                    if ws_role != "admin":
                        continue
                    res = ApprovalResolutionPayload(**payload)
                    if not runtime.loop.resolve_approval(res):
                        await runtime.company.resolve_approval(res)
                elif mtype == "session.bind":
                    target_sid = str(payload.get("session_id") or "").strip()
                    if target_sid:
                        if ws_role != "admin":
                            existing_s = await _get_session_record_safe(target_sid)
                            if existing_s is not None and existing_s.get("user_id") != ws_uid:
                                continue
                        try:
                            sid = await runtime.hippocampus.ensure_session(target_sid, channel="ws", user_id=ws_uid)
                        except TypeError:
                            sid = await runtime.hippocampus.ensure_session(target_sid, channel="ws")
                        await _ensure_fallback_session(sid, channel="ws", user_id=ws_uid)
                        runtime.bus.bind_session(ws, sid)
                elif mtype == "user.input":
                    prompt_text = str(payload.get("message", "")).strip()
                    if not prompt_text:
                        continue
                    allow_ag = bool(payload.get("allow_antigravity", True)) if ws_role == "admin" else False
                    channel = str(payload.get("channel", "cli"))
                    req_sid = str(payload.get("session_id") or sid).strip() or sid
                    if req_sid != sid:
                        if ws_role != "admin":
                            existing_s = await _get_session_record_safe(req_sid)
                            if existing_s is not None and existing_s.get("user_id") != ws_uid:
                                continue
                        try:
                            req_sid = await runtime.hippocampus.ensure_session(req_sid, channel=channel, user_id=ws_uid)
                        except TypeError:
                            req_sid = await runtime.hippocampus.ensure_session(req_sid, channel=channel)
                        await _ensure_fallback_session(req_sid, channel=channel, user_id=ws_uid)
                        runtime.bus.bind_session(ws, req_sid)
                    chat_mode = str(payload.get("mode") or "auto")
                    ws_ctx = (
                        payload.get("workspace_context")
                        if (ws_role == "admin" and isinstance(payload.get("workspace_context"), dict))
                        else None
                    )

                    async def _run(
                        msg_txt: str = prompt_text,
                        ch: str = channel,
                        allow: bool = allow_ag,
                        turn_sid: str = req_sid,
                        mode_arg: str = chat_mode,
                        ws_ctx_arg: dict[str, Any] | None = ws_ctx,
                    ) -> None:
                        try:
                            try:
                                out = await runtime.loop.run_turn(
                                    user_message=msg_txt,
                                    emit=runtime.bus.publish,
                                    session_id=turn_sid,
                                    channel=ch,
                                    allow_antigravity=allow,
                                    mode=mode_arg,
                                    workspace_context=ws_ctx_arg,
                                    user_role=ws_role,
                                    user_id=ws_uid,
                                    user_display_name=ws_display_name,
                                )
                            except TypeError:
                                out = await runtime.loop.run_turn(
                                    user_message=msg_txt,
                                    emit=runtime.bus.publish,
                                    session_id=turn_sid,
                                    channel=ch,
                                    allow_antigravity=allow,
                                )
                            _record_fallback_turn(turn_sid, msg_txt, out, mode_arg)
                            await _autotitle_and_sync(turn_sid, msg_txt)
                        except Exception as exc:
                            await runtime.bus.publish(
                                SynapseEnvelope(
                                    session_id=turn_sid,
                                    event_type=SynapseEventType.ERROR,
                                    payload={"error": str(exc)},
                                )
                            )

                    task = asyncio.create_task(_run())
                    active_tasks.add(task)
                    task.add_done_callback(active_tasks.discard)
        except WebSocketDisconnect:
            pass
        finally:
            runtime.bus.disconnect(ws)
            for t in list(active_tasks):
                t.cancel()

    @app.websocket("/ws/voice")
    async def ws_voice(ws: WebSocket, session_id: str | None = None) -> None:
        await ws.accept()
        if runtime.voice is None:
            await ws.send_json({"type": "voice.disabled", "reason": "Ses motoru gecici olarak duraklatildi (JARVIS_ENABLE_VOICE=false)."})
            await ws.close(code=1000)
            return
        from brain.voice.session_controller import VoiceSession

        sid = await runtime.hippocampus.ensure_session(session_id, channel="voice")
        vsession = VoiceSession(
            ws=ws,
            session_id=sid,
            runtime=runtime.voice,
            loop=runtime.loop,
            hippocampus=runtime.hippocampus,
            bus_publish=runtime.bus.publish,
        )
        try:
            await vsession.send_event(
                {
                    "type": "voice.ready",
                    "session_id": sid,
                    "voice": runtime.voice.status(),
                }
            )
            while True:
                packet = await ws.receive()
                if packet.get("type") == "websocket.disconnect":
                    break
                if packet.get("bytes"):
                    await vsession.feed_pcm_chunk(packet["bytes"])
                    continue
                if packet.get("text"):
                    msg = json.loads(packet["text"])
                    mtype = msg.get("type")
                    if mtype == "audio.pcm":
                        await vsession.feed_pcm_chunk(base64.b64decode(msg["pcm_b64"]))
                    elif mtype == "voice.utterance_b64":
                        raw = base64.b64decode(msg["wav_b64"])
                        await vsession.process_utterance(raw, force_text=msg.get("force_text"))
                    elif mtype == "voice.control":
                        act = msg.get("action")
                        if act == "set_ptt":
                            vsession.tracker.ptt_mode = bool(msg.get("enabled", True))
                            vsession.tracker.reset_to_idle()
                            await vsession.send_event({"type": "voice.state", "ptt": vsession.tracker.ptt_mode})
                        elif act == "start_listening":
                            vsession.tracker.start_listening(approval=bool(msg.get("approval", False)))
                            await vsession.send_event({"type": "voice.state", "listening": True})
                        elif act == "barge_in":
                            await vsession.trigger_barge_in()
        except WebSocketDisconnect:
            pass
        finally:
            await vsession.close()

    app.include_router(build_auth_router())
    app.include_router(build_openai_router())
    app.include_router(build_workspace_router())

    hud_dir = Path(__file__).resolve().parent.parent / "hud"
    hud_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/hud", StaticFiles(directory=str(hud_dir), html=True), name="hud")

    studio_dir = Path(__file__).resolve().parent.parent / "studio"
    studio_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/studio", StaticFiles(directory=str(studio_dir), html=True), name="studio")

    showcase_dir = Path(__file__).resolve().parent.parent / "showcase"
    showcase_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/showcase", StaticFiles(directory=str(showcase_dir), html=False), name="showcase")

    @app.get("/", include_in_schema=False)
    async def showcase_root() -> Response:
        index_file = showcase_dir / "index.html"
        if index_file.exists():
            return FileResponse(index_file, media_type="text/html")
        return JSONResponse({"brand": "BILIG", "version": __version__, "status": "ok"})

    return app


app = create_app()
