"""Isolated Google AI Studio REST/SSE client for BILIG user-priority routing & distillation."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx

from brain.api.protocol import SynapseEventType

_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
_MODEL_COOLDOWN_S = 600.0
_CHUNK_BOUNDARY_RE = re.compile(r"(?<=[!?])[ \t]+|(?<=\D\.)[ \t]+|\r?\n")

_PRIVATE_USER_INFO_RE = re.compile(
    r"\b(benim\s+ad[ıi]m|ad[ıi]m\s+\w+|[sş]ifrem|parolam|telefonum|adresim|tc\s*kimlik|kredi\s*kart|maa[sş][ıi]m|ya[sş][ıi]nday[ıi]m|beni\s+hat[ıi]rla|"
    r"my\s+name\s+is|my\s+password|my\s+phone|my\s+address|i\s+am\s+\d+\s+years\s+old)\b",
    re.IGNORECASE,
)


class GeminiApiFallbackError(RuntimeError):
    """Raised when Gemini AI Studio is unavailable/quota-limited before any tokens streamed."""


@dataclass(slots=True)
class GeminiStreamResult:
    """Completed response metrics from GeminiStudioClient.stream_chat."""

    content: str
    model_used: str
    ttft_ms: float | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    sources: list[dict[str, str]] = field(default_factory=list)


def is_distillable_general_knowledge(user_message: str, response_text: str) -> bool:
    """Return True if a turn is safe, substantive general/technical knowledge worth caching."""
    q = (user_message or "").strip()
    a = (response_text or "").strip()
    if len(q) < 12 or len(a) < 120:
        return False
    if a.startswith(("⚠️", "Hata:", "Error:")):
        return False
    if _PRIVATE_USER_INFO_RE.search(q):
        return False
    return True


def _split_speech_chunks(buf: str) -> tuple[list[tuple[str, bool]], str]:
    emitted: list[tuple[str, bool]] = []
    last_end = 0
    for m in _CHUNK_BOUNDARY_RE.finditer(buf):
        segment = buf[last_end:m.start()].strip()
        is_newline = "\n" in m.group(0)
        if segment:
            emitted.append((segment, is_newline))
        last_end = m.end()
    return emitted, buf[last_end:]


def _build_gemini_payload(
    messages: list[dict[str, Any]],
    *,
    enable_google_search: bool,
    max_output_tokens: int,
    model: str = "",
    thinking_level: str = "",
) -> dict[str, Any]:
    system_parts: list[str] = []
    contents: list[dict[str, Any]] = []

    for msg in messages:
        role = str(msg.get("role") or "").strip().lower()
        text = str(msg.get("content") or "").strip()
        if not text:
            continue
        if role == "system":
            system_parts.append(text)
            continue
        g_role = "model" if role == "assistant" else "user"
        if contents and contents[-1]["role"] == g_role:
            contents[-1]["parts"][0]["text"] += f"\n\n{text}"
        else:
            contents.append({"role": g_role, "parts": [{"text": text}]})

    if not contents:
        contents = [{"role": "user", "parts": [{"text": "Merhaba"}]}]
    elif contents[-1]["role"] != "user":
        contents.append({"role": "user", "parts": [{"text": "Devam et."}]})

    gen_cfg: dict[str, Any] = {
        "temperature": 0.45,
        "maxOutputTokens": max_output_tokens,
    }
    cleaned_level = (thinking_level or "").strip().lower()
    if cleaned_level and model.strip().startswith("gemini-4"):
        gen_cfg["thinkingConfig"] = {"thinkingLevel": cleaned_level}

    payload: dict[str, Any] = {
        "contents": contents,
        "generationConfig": gen_cfg,
    }
    if system_parts:
        payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
    if enable_google_search:
        payload["tools"] = [{"google_search": {}}]
    return payload


def _extract_grounding_sources(data: dict[str, Any], seen: set[str], out: list[dict[str, str]]) -> None:
    for cand in data.get("candidates") or []:
        gm = cand.get("groundingMetadata") or {}
        for chunk in gm.get("groundingChunks") or []:
            web = chunk.get("web") or {}
            url = str(web.get("uri") or web.get("url") or "").strip()
            if not url.startswith(("http://", "https://")) or url in seen:
                continue
            seen.add(url)
            title = str(web.get("title") or url).strip()[:120]
            out.append({"title": title, "url": url})
            if len(out) >= 8:
                return


class GeminiStudioClient:
    """Isolated Google AI Studio REST/SSE client (never accesses local CLI OAuth sessions)."""

    def __init__(
        self,
        timeout_s: float = 45.0,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._owns_client = http_client is None
        self._model_cooldown_until: dict[str, float] = {}
        self._client = http_client or httpx.AsyncClient(
            base_url=_API_BASE,
            timeout=httpx.Timeout(max(10.0, timeout_s), connect=8.0),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def verify_api_key(self, *, api_key: str, model: str = "gemini-4-hydrogen") -> dict[str, Any]:
        """Verify AI Studio key & model reachability with a minimal generateContent ping."""
        cleaned = (api_key or "").strip()
        if not cleaned:
            raise ValueError("Gemini AI Studio API anahtari bos.")
        t0 = time.perf_counter()
        target_model = (model or "gemini-4-hydrogen").strip()
        try:
            resp = await self._client.post(
                f"/models/{target_model}:generateContent",
                headers={"x-goog-api-key": cleaned, "Content-Type": "application/json"},
                json={
                    "contents": [{"role": "user", "parts": [{"text": "ping"}]}],
                    "generationConfig": {"maxOutputTokens": 6},
                },
            )
        except Exception as exc:
            raise ValueError(f"Google AI Studio baglanti hatasi: {exc}") from exc

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
        if resp.status_code == 200:
            return {"ok": True, "model": target_model, "latency_ms": latency_ms}
        if resp.status_code in (400, 401, 403):
            raise ValueError(f"Gecersiz veya yetkisiz Gemini API anahtari (HTTP {resp.status_code}).")
        if resp.status_code == 429:
            raise ValueError("Gemini AI Studio ucretsiz kota/hiz siniri asildi (HTTP 429).")
        raise ValueError(f"Gemini test hatasi (HTTP {resp.status_code}): {resp.text[:200]}")

    async def stream_chat(
        self,
        *,
        api_key: str,
        model: str,
        fallback_models: Sequence[str] = (),
        messages: list[dict[str, Any]],
        emit: Callable[[SynapseEventType, dict[str, Any]], Awaitable[None]],
        enable_google_search: bool = False,
        thinking_level: str = "",
        max_output_tokens: int = 8192,
        first_token_timeout_s: float = 12.0,
    ) -> GeminiStreamResult:
        """Stream chat tokens over Gemini AI Studio SSE; raise GeminiApiFallbackError before tokens on failure."""
        cleaned_key = (api_key or "").strip()
        if not cleaned_key:
            raise GeminiApiFallbackError("missing_api_key")

        primary = (model or "gemini-4-hydrogen").strip()
        attempts: list[tuple[str, bool]] = [(primary, bool(enable_google_search))]
        if enable_google_search:
            attempts.append((primary, False))
        seen_fallbacks: set[str] = {primary}
        for fb in fallback_models:
            fb_clean = (fb or "").strip()
            if fb_clean and fb_clean not in seen_fallbacks:
                seen_fallbacks.add(fb_clean)
                attempts.append((fb_clean, False))

        last_err = "unavailable"
        now_mono = time.monotonic()
        live_attempts = [a for a in attempts if self._model_cooldown_until.get(a[0], 0.0) <= now_mono]
        attempts = live_attempts or attempts[-1:]
        for idx, (cand_model, use_search) in enumerate(attempts):
            if idx > 0 and self._model_cooldown_until.get(cand_model, 0.0) > time.monotonic():
                continue
            payload = _build_gemini_payload(
                messages,
                enable_google_search=use_search,
                max_output_tokens=max_output_tokens,
                model=cand_model,
                thinking_level=thinking_level,
            )
            t0 = time.perf_counter()
            ttft_ms: float | None = None
            full_parts: list[str] = []
            speech_buf = ""
            sources: list[dict[str, str]] = []
            seen_urls: set[str] = set()
            prompt_tokens = 0
            completion_tokens = 0
            emitted_any = False

            try:
                async with self._client.stream(
                    "POST",
                    f"/models/{cand_model}:streamGenerateContent?alt=sse",
                    headers={"x-goog-api-key": cleaned_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=httpx.Timeout(
                        connect=8.0,
                        read=max(3.0, first_token_timeout_s),
                        write=15.0,
                        pool=10.0,
                    ),
                ) as resp:
                    if resp.status_code != 200:
                        last_err = f"http_{resp.status_code}"
                        if resp.status_code in (404, 429, 500, 503):
                            self._model_cooldown_until[cand_model] = time.monotonic() + _MODEL_COOLDOWN_S
                        has_more = idx < len(attempts) - 1
                        if has_more and resp.status_code in (400, 404, 429, 500, 503):
                            continue
                        raise GeminiApiFallbackError(last_err)

                    async for line in resp.aiter_lines():
                        if not line or not line.startswith("data:"):
                            continue
                        raw_json = line[5:].strip()
                        if not raw_json or raw_json == "[DONE]":
                            continue
                        try:
                            chunk = json.loads(raw_json)
                        except json.JSONDecodeError:
                            continue

                        usage = chunk.get("usageMetadata") or {}
                        if usage.get("promptTokenCount"):
                            prompt_tokens = int(usage["promptTokenCount"])
                        if usage.get("candidatesTokenCount"):
                            completion_tokens = int(usage["candidatesTokenCount"])

                        _extract_grounding_sources(chunk, seen_urls, sources)

                        for cand in chunk.get("candidates") or []:
                            parts = ((cand.get("content") or {}).get("parts")) or []
                            for part in parts:
                                if part.get("thought"):
                                    continue
                                txt = part.get("text")
                                if not isinstance(txt, str) or not txt:
                                    continue
                                if ttft_ms is None:
                                    ttft_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                                emitted_any = True
                                full_parts.append(txt)
                                await emit(SynapseEventType.TOKEN_DELTA, {"delta": txt})
                                speech_buf += txt
                                ready, speech_buf = _split_speech_chunks(speech_buf)
                                for seg, ended_nl in ready:
                                    await emit(
                                        SynapseEventType.SPEECH_CHUNK,
                                        {"text": seg, "newline": ended_nl, "final": False},
                                    )

                    trailing = speech_buf.strip()
                    if trailing:
                        await emit(
                            SynapseEventType.SPEECH_CHUNK,
                            {"text": trailing, "newline": False, "final": True},
                        )

                    content = "".join(full_parts).strip()
                    if not content:
                        if idx < len(attempts) - 1 and not emitted_any:
                            last_err = "empty_response"
                            continue
                        raise GeminiApiFallbackError("empty_response")

                    return GeminiStreamResult(
                        content=content,
                        model_used=cand_model,
                        ttft_ms=ttft_ms,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        sources=sources,
                    )
            except GeminiApiFallbackError:
                raise
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                if not emitted_any and isinstance(exc, httpx.TimeoutException):
                    self._model_cooldown_until[cand_model] = time.monotonic() + _MODEL_COOLDOWN_S
                if emitted_any:
                    content = "".join(full_parts).strip()
                    if content:
                        return GeminiStreamResult(
                            content=content,
                            model_used=cand_model,
                            ttft_ms=ttft_ms,
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            sources=sources,
                        )
                if idx < len(attempts) - 1:
                    continue
                raise GeminiApiFallbackError(last_err) from exc

        raise GeminiApiFallbackError(last_err)
