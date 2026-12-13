"""Authentication, user preferences & admin user analytics REST router (/v1/auth/*, /v1/admin/*)."""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


class AuthRegisterRequest(BaseModel):
    """POST /v1/auth/register payload."""

    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=4, max_length=128)
    display_name: str = ""


class AuthLoginRequest(BaseModel):
    """POST /v1/auth/login payload."""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserPrefsPatchRequest(BaseModel):
    """PATCH /v1/auth/me/preferences payload."""

    lang: Literal["tr", "en"] | None = None
    theme: str | None = Field(default=None, max_length=40)
    scale: Literal["compact", "normal", "large"] | None = None


class PasswordChangeRequest(BaseModel):
    """POST /v1/auth/me/password payload."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=4, max_length=128)


class AdminCreateUserRequest(BaseModel):
    """POST /v1/admin/users payload."""

    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=4, max_length=128)
    display_name: str = ""
    role: Literal["admin", "user"] = "user"


class AdminUpdateUserRequest(BaseModel):
    """PATCH /v1/admin/users/{user_id} payload."""

    display_name: str | None = Field(default=None, max_length=80)
    role: Literal["admin", "user"] | None = None
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=4, max_length=128)


def _require_admin(request: Request) -> dict[str, Any]:
    principal = getattr(request.state, "principal", None)
    if not principal or principal.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Bu islem yalnizca yonetici (admin) yetkisi gerektirir.")
    return principal


def _require_authenticated_user(request: Request) -> dict[str, Any]:
    principal = getattr(request.state, "principal", None)
    if not principal:
        raise HTTPException(status_code=401, detail="Oturum bulunamadi.")
    return principal


def build_auth_router() -> APIRouter:
    """Build FastAPI router for user auth, preferences, and admin user analytics."""
    router = APIRouter(tags=["Auth & Users"])

    @router.get("/v1/auth/status")
    async def auth_status(request: Request) -> dict[str, Any]:
        runtime = request.app.state.runtime
        return {
            "has_admin": await runtime.auth.has_any_admin(),
            "allow_registration": bool(runtime.settings.allow_user_registration),
            "version": runtime.public_settings_dict()["version"],
        }

    @router.post("/v1/auth/register")
    async def auth_register(request: Request, req: AuthRegisterRequest) -> dict[str, Any]:
        runtime = request.app.state.runtime
        try:
            return await runtime.auth.register_user(
                username=req.username,
                password=req.password,
                display_name=req.display_name,
                allow_registration=bool(runtime.settings.allow_user_registration),
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            msg = str(exc)
            code = 409 if "zaten kayitli" in msg else 400
            raise HTTPException(status_code=code, detail=msg) from exc

    @router.post("/v1/auth/login")
    async def auth_login(request: Request, req: AuthLoginRequest) -> dict[str, Any]:
        runtime = request.app.state.runtime
        res = await runtime.auth.authenticate(req.username, req.password)
        if res is None:
            raise HTTPException(status_code=401, detail="Kullanici adi veya sifre hatali (ya da hesap askida).")
        return res

    @router.get("/v1/auth/me")
    async def auth_me(request: Request) -> dict[str, Any]:
        principal = _require_authenticated_user(request)
        if principal.get("user"):
            return {"user": principal["user"]}
        return {
            "user": {
                "id": principal.get("user_id"),
                "username": principal.get("username", "system"),
                "display_name": principal.get("display_name", "System Admin"),
                "role": principal.get("role", "admin"),
                "is_active": True,
                "preferences": {"lang": "tr", "theme": "stark-crimson", "scale": "normal"},
            }
        }

    @router.patch("/v1/auth/me/preferences")
    async def auth_patch_preferences(request: Request, req: UserPrefsPatchRequest) -> dict[str, Any]:
        principal = _require_authenticated_user(request)
        uid = principal.get("user_id")
        patch = req.model_dump(exclude_none=True)
        if not uid:
            return {"preferences": patch}
        runtime = request.app.state.runtime
        try:
            user = await runtime.auth.update_preferences(uid, patch)
            return {"user": user, "preferences": user.get("preferences", {})}
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/v1/auth/me/password")
    async def auth_change_password(request: Request, req: PasswordChangeRequest) -> dict[str, Any]:
        principal = _require_authenticated_user(request)
        uid = principal.get("user_id")
        if not uid:
            raise HTTPException(status_code=400, detail="Sistem anahtari icin sifre degistirilemez.")
        runtime = request.app.state.runtime
        try:
            return await runtime.auth.change_own_password(uid, req.current_password, req.new_password)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/v1/auth/logout")
    async def auth_logout(request: Request) -> dict[str, Any]:
        principal = _require_authenticated_user(request)
        uid = principal.get("user_id")
        if uid:
            await request.app.state.runtime.auth.logout_user(uid)
        return {"status": "logged_out"}

    # --- Admin-Only User Management & Performance Analytics ---

    @router.get("/v1/admin/users")
    async def admin_list_users(request: Request) -> dict[str, Any]:
        _require_admin(request)
        return await request.app.state.runtime.auth.list_users_analytics()

    @router.post("/v1/admin/users")
    async def admin_create_user(request: Request, req: AdminCreateUserRequest) -> dict[str, Any]:
        _require_admin(request)
        try:
            u = await request.app.state.runtime.auth.create_user_as_admin(
                username=req.username,
                password=req.password,
                display_name=req.display_name,
                role=req.role,
            )
            return {"user": u}
        except ValueError as exc:
            msg = str(exc)
            raise HTTPException(status_code=409 if "zaten kayitli" in msg else 400, detail=msg) from exc

    @router.get("/v1/admin/users/{user_id}")
    async def admin_get_user_detail(request: Request, user_id: str) -> dict[str, Any]:
        _require_admin(request)
        detail = await request.app.state.runtime.auth.get_user_detail(user_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")
        return detail

    @router.get("/v1/admin/users/{user_id}/sessions/{session_id}/messages")
    async def admin_get_user_session_messages(
        request: Request,
        user_id: str,
        session_id: str,
        limit: int = 200,
    ) -> dict[str, Any]:
        _require_admin(request)
        try:
            uuid.UUID(session_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Gecersiz session_id UUID.") from exc

        runtime = request.app.state.runtime
        sess: dict[str, Any] | None = None
        if hasattr(runtime.hippocampus, "get_session"):
            try:
                sess = await runtime.hippocampus.get_session(session_id)
            except Exception:
                sess = None
        if sess is None:
            sess = runtime._fallback_sessions.get(session_id)
        if sess is None or sess.get("user_id") != user_id:
            raise HTTPException(status_code=404, detail="Kullaniciya ait boyle bir sohbet oturumu bulunamadi.")

        msgs: list[dict[str, Any]]
        if hasattr(runtime.hippocampus, "get_session_messages") and getattr(runtime.hippocampus, "_pool", None) is not None:
            msgs = await runtime.hippocampus.get_session_messages(session_id, limit=limit)
        else:
            msgs = list(runtime._fallback_messages.get(session_id, []))[-limit:]
        return {"session": sess, "messages": msgs}

    @router.patch("/v1/admin/users/{user_id}")
    async def admin_patch_user(request: Request, user_id: str, req: AdminUpdateUserRequest) -> dict[str, Any]:
        _require_admin(request)
        try:
            u = await request.app.state.runtime.auth.admin_update_user(
                target_user_id=user_id,
                display_name=req.display_name,
                role=req.role,
                is_active=req.is_active,
                new_password=req.new_password,
            )
            return {"user": u}
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/v1/admin/users/{user_id}")
    async def admin_delete_user(request: Request, user_id: str) -> dict[str, Any]:
        principal = _require_admin(request)
        try:
            deleted = await request.app.state.runtime.auth.admin_delete_user(
                acting_user_id=principal.get("user_id"),
                target_user_id=user_id,
            )
            if not deleted:
                raise HTTPException(status_code=404, detail="Kullanici bulunamadi.")
            return {"user_id": user_id, "deleted": True}
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router
