"""Multi-user authentication, PBKDF2 password hashing, HMAC tokens & per-user analytics."""

from __future__ import annotations

import dataclasses
import hashlib
import hmac
import os
import re
import time
import uuid
from collections import defaultdict, deque
from datetime import UTC, datetime
from typing import Any

USERNAME_RE = re.compile(r"^[a-zA-Z0-9_.-]{3,32}$")
_PBKDF2_ITERATIONS = 310_000
_TOKEN_PREFIX = "jvs1"


class AuthRateLimiter:
    """In-memory sliding-window rate limiter protecting auth endpoints against brute-force."""

    def __init__(self, max_attempts: int = 12, window_s: float = 60.0) -> None:
        self.max_attempts = max(3, int(max_attempts))
        self.window_s = max(5.0, float(window_s))
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check_and_consume(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self.window_s
        bucket = self._buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_attempts:
            retry_after = max(1, int(self.window_s - (now - bucket[0])) + 1)
            return False, retry_after
        bucket.append(now)
        return True, 0

    def reset(self, key: str) -> None:
        self._buckets.pop(key, None)


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with random 16-byte salt."""
    if len(password) < 4:
        raise ValueError("Sifre en az 4 karakter olmalidir.")
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password in constant time."""
    try:
        scheme, iter_s, salt_hex, hash_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iters = int(iter_s)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except Exception:
        return False
    computed = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iters)
    return hmac.compare_digest(computed, expected)


def issue_user_token(
    hmac_secret: bytes,
    user_id: str,
    token_version: int,
    ttl_s: int = 86400 * 14,
) -> str:
    """Issue a signed jvs1.<user_id>.<token_version>.<exp_ts>.<sig_hex> bearer token."""
    exp = int(time.time()) + max(60, int(ttl_s))
    body = f"{_TOKEN_PREFIX}.{user_id}.{int(token_version)}.{exp}"
    sig = hmac.new(hmac_secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def parse_and_verify_user_token(hmac_secret: bytes, token: str) -> tuple[str, int] | None:
    """Validate signature and expiry of a jvs1 user token, returning (user_id, token_version)."""
    parts = token.strip().split(".")
    if len(parts) != 5 or parts[0] != _TOKEN_PREFIX:
        return None
    _, uid, ver_s, exp_s, sig_hex = parts
    try:
        uuid.UUID(uid)
        ver = int(ver_s)
        exp = int(exp_s)
    except Exception:
        return None
    if exp < int(time.time()):
        return None
    body = f"{_TOKEN_PREFIX}.{uid}.{ver}.{exp}"
    expected_sig = hmac.new(hmac_secret, body.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig_hex, expected_sig):
        return None
    return uid, ver


def sanitize_public_user(user: dict[str, Any]) -> dict[str, Any]:
    """Return a safe public user dictionary without password_hash."""
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user.get("display_name") or user["username"],
        "role": user["role"],
        "is_active": bool(user.get("is_active", True)),
        "preferences": dict(user.get("preferences") or {"lang": "tr", "theme": "stark-crimson", "scale": "normal"}),
        "created_at": user.get("created_at"),
        "last_login_at": user.get("last_login_at"),
    }


@dataclasses.dataclass
class UserAuthManager:
    """Coordinates PostgreSQL app_users + test fallback memory store + analytics."""

    hippocampus: Any
    hmac_secret: bytes
    fallback_sessions: dict[str, dict[str, Any]]
    fallback_messages: dict[str, list[dict[str, Any]]]

    def __post_init__(self) -> None:
        self._local_users: dict[str, dict[str, Any]] = {}

    def _has_db_auth(self) -> bool:
        return bool(
            self.hippocampus is not None
            and hasattr(self.hippocampus, "get_app_user_by_username")
            and getattr(self.hippocampus, "_pool", None) is not None
        )

    @staticmethod
    def validate_username(username: str) -> str:
        clean = username.strip()
        if not USERNAME_RE.match(clean):
            raise ValueError("Kullanici adi 3-32 karakter (harf, rakam, _, ., -) olmalidir.")
        return clean

    async def has_any_admin(self) -> bool:
        if self._has_db_auth():
            try:
                return (await self.hippocampus.count_admin_users()) > 0
            except Exception:
                pass
        return any(u["role"] == "admin" and u.get("is_active", True) for u in self._local_users.values())

    async def register_user(
        self,
        *,
        username: str,
        password: str,
        display_name: str = "",
        allow_registration: bool = True,
    ) -> dict[str, Any]:
        clean_user = self.validate_username(username)
        pw_hash = hash_password(password)
        has_admin = await self.has_any_admin()
        if has_admin and not allow_registration:
            raise PermissionError("Yeni kullanici kaydi yonetici tarafindan kapatilmistir.")
        role = "user" if has_admin else "admin"

        existing = await self._get_by_username(clean_user)
        if existing is not None:
            raise ValueError(f"'{clean_user}' kullanici adi zaten kayitli.")

        created = await self._create_user_record(
            username=clean_user,
            display_name=(display_name or clean_user).strip(),
            password_hash=pw_hash,
            role=role,
        )
        token = issue_user_token(self.hmac_secret, created["id"], created["token_version"])
        return {"token": token, "user": sanitize_public_user(created)}

    async def create_user_as_admin(
        self,
        *,
        username: str,
        password: str,
        display_name: str = "",
        role: str = "user",
    ) -> dict[str, Any]:
        if role not in {"admin", "user"}:
            raise ValueError("Gecersiz kullanici rolu.")
        clean_user = self.validate_username(username)
        pw_hash = hash_password(password)
        if await self._get_by_username(clean_user) is not None:
            raise ValueError(f"'{clean_user}' kullanici adi zaten kayitli.")
        created = await self._create_user_record(
            username=clean_user,
            display_name=(display_name or clean_user).strip(),
            password_hash=pw_hash,
            role=role,
        )
        return sanitize_public_user(created)

    async def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        u = await self._get_by_username(username)
        if u is None or not u.get("is_active", True):
            return None
        if not verify_password(password, u["password_hash"]):
            return None
        await self._touch_login(u["id"])
        refreshed = await self._get_by_id(u["id"]) or u
        token = issue_user_token(self.hmac_secret, refreshed["id"], int(refreshed["token_version"]))
        return {"token": token, "user": sanitize_public_user(refreshed)}

    async def resolve_token(self, token: str) -> dict[str, Any] | None:
        parsed = parse_and_verify_user_token(self.hmac_secret, token)
        if parsed is None:
            return None
        uid, ver = parsed
        u = await self._get_by_id(uid)
        if u is None or not u.get("is_active", True):
            return None
        if int(u.get("token_version", 1)) != ver:
            return None
        return sanitize_public_user(u)

    async def change_own_password(self, user_id: str, current_password: str, new_password: str) -> dict[str, Any]:
        u = await self._get_by_id(user_id)
        if u is None:
            raise LookupError("Kullanici bulunamadi.")
        if not verify_password(current_password, u["password_hash"]):
            raise ValueError("Mevcut sifre hatali.")
        pw_hash = hash_password(new_password)
        updated = await self._update_user_record(user_id, password_hash=pw_hash, bump_token_version=True)
        assert updated is not None
        token = issue_user_token(self.hmac_secret, updated["id"], int(updated["token_version"]))
        return {"token": token, "user": sanitize_public_user(updated)}

    async def update_preferences(self, user_id: str, prefs_patch: dict[str, Any]) -> dict[str, Any]:
        u = await self._get_by_id(user_id)
        if u is None:
            raise LookupError("Kullanici bulunamadi.")
        merged = {**(u.get("preferences") or {}), **{k: v for k, v in prefs_patch.items() if v is not None}}
        updated = await self._update_user_record(user_id, preferences=merged)
        assert updated is not None
        return sanitize_public_user(updated)

    async def logout_user(self, user_id: str) -> None:
        await self._update_user_record(user_id, bump_token_version=True)

    async def admin_update_user(
        self,
        *,
        target_user_id: str,
        display_name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        new_password: str | None = None,
    ) -> dict[str, Any]:
        target = await self._get_by_id(target_user_id)
        if target is None:
            raise LookupError("Kullanici bulunamadi.")
        will_demote = target["role"] == "admin" and (role == "user" or is_active is False)
        if will_demote and (await self._count_active_admins()) <= 1:
            raise ValueError("Sistemdeki tek aktif admin hesabi askiya alinamaza veya dusurulemez.")

        pw_hash = hash_password(new_password) if new_password else None
        bump = bool(pw_hash or (role is not None and role != target["role"]) or is_active is False)
        updated = await self._update_user_record(
            target_user_id,
            display_name=display_name,
            role=role,
            is_active=is_active,
            password_hash=pw_hash,
            bump_token_version=bump,
        )
        assert updated is not None
        return sanitize_public_user(updated)

    async def admin_delete_user(self, *, acting_user_id: str | None, target_user_id: str) -> bool:
        target = await self._get_by_id(target_user_id)
        if target is None:
            return False
        if acting_user_id and acting_user_id == target_user_id:
            raise ValueError("Kendi aktif admin hesabini silemezsin.")
        if target["role"] == "admin" and (await self._count_active_admins()) <= 1:
            raise ValueError("Sistemdeki tek aktif admin hesabi silinemez.")
        if self._has_db_auth():
            try:
                ok = await self.hippocampus.delete_app_user(target_user_id)
                self._local_users.pop(target_user_id, None)
                return ok
            except Exception:
                pass
        return self._local_users.pop(target_user_id, None) is not None

    async def delete_own_account(self, user_id: str) -> bool:
        """Self-service account deletion (App Store 5.1.1(v)); blocks sole active admin deletion."""
        target = await self._get_by_id(user_id)
        if target is None:
            return False
        if target["role"] == "admin" and (await self._count_active_admins()) <= 1:
            raise ValueError("Sistemdeki tek aktif admin hesabi silinemez. Once baska bir admin atayin.")
        if self._has_db_auth():
            try:
                ok = await self.hippocampus.delete_app_user(user_id)
                self._local_users.pop(user_id, None)
                return ok
            except Exception:
                pass
        return self._local_users.pop(user_id, None) is not None

    async def list_users_analytics(self) -> dict[str, Any]:
        if self._has_db_auth():
            try:
                rows = await self.hippocampus.list_app_users_with_analytics()
                return self._build_analytics_summary(rows)
            except Exception:
                pass
        rows = [self._compute_fallback_user_analytics(u) for u in self._local_users.values()]
        rows.sort(key=lambda u: (0 if u["role"] == "admin" else 1, u.get("created_at") or ""))
        return self._build_analytics_summary(rows)

    async def get_user_detail(self, user_id: str) -> dict[str, Any] | None:
        all_rows = (await self.list_users_analytics())["users"]
        user_stats = next((u for u in all_rows if u["id"] == user_id), None)
        if user_stats is None:
            return None
        if self._has_db_auth():
            try:
                sessions = await self.hippocampus.list_sessions_for_user_admin(user_id, limit=60)
                return {"user": user_stats, "sessions": sessions}
            except Exception:
                pass
        sessions = [
            s for s in self.fallback_sessions.values()
            if s.get("user_id") == user_id
        ]
        sessions.sort(key=lambda s: s.get("updated_at") or "", reverse=True)
        return {"user": user_stats, "sessions": sessions[:60]}

    # --- Dual-store helpers ---

    async def _count_active_admins(self) -> int:
        if self._has_db_auth():
            try:
                return await self.hippocampus.count_admin_users()
            except Exception:
                pass
        return sum(1 for u in self._local_users.values() if u["role"] == "admin" and u.get("is_active", True))

    async def _get_by_username(self, username: str) -> dict[str, Any] | None:
        if self._has_db_auth():
            try:
                return await self.hippocampus.get_app_user_by_username(username)
            except Exception:
                pass
        target = username.strip().lower()
        return next((u for u in self._local_users.values() if u["username"].lower() == target), None)

    async def _get_by_id(self, user_id: str) -> dict[str, Any] | None:
        if self._has_db_auth():
            try:
                return await self.hippocampus.get_app_user_by_id(user_id)
            except Exception:
                pass
        return self._local_users.get(user_id)

    async def _create_user_record(
        self,
        *,
        username: str,
        display_name: str,
        password_hash: str,
        role: str,
    ) -> dict[str, Any]:
        if self._has_db_auth():
            try:
                return await self.hippocampus.create_app_user(
                    username=username,
                    display_name=display_name,
                    password_hash=password_hash,
                    role=role,
                )
            except Exception:
                pass
        uid = str(uuid.uuid4())
        now = datetime.now(UTC).isoformat()
        rec = {
            "id": uid,
            "username": username,
            "display_name": display_name,
            "password_hash": password_hash,
            "role": role,
            "is_active": True,
            "token_version": 1,
            "preferences": {"lang": "tr", "theme": "stark-crimson", "scale": "normal"},
            "created_at": now,
            "last_login_at": now,
        }
        self._local_users[uid] = rec
        return dict(rec)

    async def _touch_login(self, user_id: str) -> None:
        if self._has_db_auth():
            try:
                await self.hippocampus.touch_app_user_login(user_id)
                return
            except Exception:
                pass
        if user_id in self._local_users:
            self._local_users[user_id]["last_login_at"] = datetime.now(UTC).isoformat()

    async def _update_user_record(
        self,
        user_id: str,
        *,
        display_name: str | None = None,
        role: str | None = None,
        is_active: bool | None = None,
        password_hash: str | None = None,
        bump_token_version: bool = False,
        preferences: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if self._has_db_auth():
            try:
                return await self.hippocampus.update_app_user(
                    user_id,
                    display_name=display_name,
                    role=role,
                    is_active=is_active,
                    password_hash=password_hash,
                    bump_token_version=bump_token_version,
                    preferences=preferences,
                )
            except Exception:
                pass
        rec = self._local_users.get(user_id)
        if rec is None:
            return None
        if display_name is not None:
            rec["display_name"] = display_name.strip()[:80]
        if role is not None:
            rec["role"] = role
        if is_active is not None:
            rec["is_active"] = bool(is_active)
        if password_hash is not None:
            rec["password_hash"] = password_hash
        if bump_token_version:
            rec["token_version"] = int(rec.get("token_version", 1)) + 1
        if preferences is not None:
            rec["preferences"] = dict(preferences)
        return dict(rec)

    def _compute_fallback_user_analytics(self, u: dict[str, Any]) -> dict[str, Any]:
        uid = u["id"]
        user_sessions = [s for s in self.fallback_sessions.values() if s.get("user_id") == uid]
        u_msgs = 0
        a_msgs = 0
        ttfts: list[float] = []
        tok_speeds: list[float] = []
        latencies: list[float] = []
        comp_tokens = 0
        prompt_tokens = 0
        fast_turns = 0
        deep_turns = 0
        last_active = u.get("last_login_at")

        for s in user_sessions:
            for m in self.fallback_messages.get(s["id"], []):
                if m.get("role") == "user":
                    u_msgs += 1
                elif m.get("role") == "assistant":
                    a_msgs += 1
                    meta = m.get("metadata") or {}
                    if isinstance(meta.get("ttft_ms"), (int, float)):
                        ttfts.append(float(meta["ttft_ms"]))
                    if isinstance(meta.get("tok_s"), (int, float)):
                        tok_speeds.append(float(meta["tok_s"]))
                    if isinstance(meta.get("latency_ms"), (int, float)):
                        latencies.append(float(meta["latency_ms"]))
                    comp_tokens += int(meta.get("completion_tokens") or 0)
                    prompt_tokens += int(meta.get("prompt_tokens") or 0)
                    if meta.get("mode") == "fast":
                        fast_turns += 1
                    elif meta.get("mode") == "deep_research":
                        deep_turns += 1
                ts = m.get("created_at")
                if ts and (not last_active or ts > last_active):
                    last_active = ts

        return {
            **sanitize_public_user(u),
            "session_count": len(user_sessions),
            "user_messages": u_msgs,
            "assistant_messages": a_msgs,
            "avg_ttft_ms": round(sum(ttfts) / len(ttfts), 1) if ttfts else 0.0,
            "avg_tok_s": round(sum(tok_speeds) / len(tok_speeds), 2) if tok_speeds else 0.0,
            "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
            "total_tokens": comp_tokens + prompt_tokens,
            "completion_tokens": comp_tokens,
            "prompt_tokens": prompt_tokens,
            "fast_turns": fast_turns,
            "deep_turns": deep_turns,
            "last_active_at": last_active,
        }

    @staticmethod
    def _build_analytics_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        ttfts = [r["avg_ttft_ms"] for r in rows if r["avg_ttft_ms"] > 0]
        speeds = [r["avg_tok_s"] for r in rows if r["avg_tok_s"] > 0]
        summary = {
            "total_users": len(rows),
            "active_users": sum(1 for r in rows if r.get("is_active", True)),
            "admin_count": sum(1 for r in rows if r.get("role") == "admin"),
            "total_sessions": sum(r["session_count"] for r in rows),
            "total_messages": sum(r["user_messages"] + r["assistant_messages"] for r in rows),
            "total_tokens": sum(r["total_tokens"] for r in rows),
            "avg_ttft_ms": round(sum(ttfts) / len(ttfts), 1) if ttfts else 0.0,
            "avg_tok_s": round(sum(speeds) / len(speeds), 2) if speeds else 0.0,
        }
        return {"summary": summary, "users": rows}
