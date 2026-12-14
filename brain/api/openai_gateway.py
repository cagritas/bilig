"""OpenAI-compatible REST/SSE gateway exposing local Vulkan models, RAG agent, and bge-m3 embeddings."""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any
from uuid import uuid4

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field


class OpenAIChatRequest(BaseModel):
    """Standard OpenAI /v1/chat/completions request schema."""

    model_config = ConfigDict(extra="allow")

    model: str | None = None
    messages: list[dict[str, Any]] = Field(default_factory=list)
    stream: bool = False


class OpenAIEmbeddingRequest(BaseModel):
    """Standard OpenAI /v1/embeddings request schema."""

    model_config = ConfigDict(extra="allow")

    model: str | None = None
    input: str | list[str] | list[int] | list[list[int]]


def _extract_latest_user_message(messages: list[dict[str, Any]]) -> str:
    """Extract the most recent user message text from OpenAI messages payload."""
    for msg in reversed(messages):
        if str(msg.get("role", "")).lower() != "user":
            continue
        raw = msg.get("content", "")
        if isinstance(raw, str) and raw.strip():
            return raw.strip()
        if isinstance(raw, list):
            parts = [
                str(item.get("text", ""))
                for item in raw
                if isinstance(item, dict) and item.get("type") == "text"
            ]
            joined = "\n".join(p for p in parts if p).strip()
            if joined:
                return joined
    raise HTTPException(status_code=400, detail="En az bir 'user' mesaji gereklidir.")


def _sse_chunk(chunk_id: str, created: int, model: str, delta: dict[str, Any], finish_reason: str | None = None) -> bytes:
    payload = {
        "id": chunk_id,
        "object": "chat.completion.chunk",
        "created": created,
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason,
            }
        ],
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode()


def build_openai_router() -> APIRouter:
    """Build OpenAI-compatible router bound to FastAPI app.state.runtime."""
    router = APIRouter()

    @router.get("/v1/models")
    async def list_openai_models(request: Request) -> dict[str, Any]:
        cfg = request.app.state.runtime.settings
        now = int(time.time())
        model_ids = [cfg.llm_model_name]
        if cfg.enable_fast_llm:
            model_ids.append(cfg.fast_llm_model_name)
        model_ids.extend(["bilig-agent", "jarvis-agent", cfg.embed_model_name])
        return {
            "object": "list",
            "data": [
                {
                    "id": mid,
                    "object": "model",
                    "created": now,
                    "owned_by": "bilig-local",
                }
                for mid in model_ids
            ],
        }

    @router.post("/v1/chat/completions")
    async def openai_chat_completions(request: Request, body: OpenAIChatRequest) -> Any:
        runtime = request.app.state.runtime
        cfg = runtime.settings
        requested = (body.model or cfg.llm_model_name).strip()

        if requested in {"bilig-agent", "jarvis-agent"}:
            user_msg = _extract_latest_user_message(body.messages)
            sid = await runtime.hippocampus.ensure_session(None, channel="openai")
            created = int(time.time())
            cid = f"chatcmpl-{uuid4().hex[:24]}"

            if not body.stream:
                out = await runtime.loop.run_turn(
                    user_message=user_msg,
                    emit=runtime.bus.publish,
                    session_id=sid,
                    channel="openai",
                    allow_antigravity=False,
                )
                return {
                    "id": cid,
                    "object": "chat.completion",
                    "created": created,
                    "model": requested,
                    "choices": [
                        {
                            "index": 0,
                            "message": {"role": "assistant", "content": out.response_text},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                }

            async def _agent_stream() -> AsyncIterator[bytes]:
                yield _sse_chunk(cid, created, requested, {"role": "assistant", "content": ""})
                out = await runtime.loop.run_turn(
                    user_message=user_msg,
                    emit=runtime.bus.publish,
                    session_id=sid,
                    channel="openai",
                    allow_antigravity=False,
                )
                yield _sse_chunk(cid, created, requested, {"content": out.response_text})
                yield _sse_chunk(cid, created, requested, {}, finish_reason="stop")
                yield b"data: [DONE]\n\n"

            return StreamingResponse(
                _agent_stream(),
                media_type="text/event-stream",
                headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
            )

        if cfg.enable_fast_llm and requested in {cfg.fast_llm_model_name, "bilig-fast", "jarvis-fast", "fast"}:
            upstream_base = cfg.fast_llm_base_url
            resolved_model = cfg.fast_llm_model_name
        else:
            upstream_base = cfg.llm_base_url
            resolved_model = cfg.llm_model_name

        upstream_url = f"{upstream_base.rstrip('/')}/chat/completions"
        upstream_payload = body.model_dump(exclude_none=True)
        upstream_payload["model"] = resolved_model

        if not body.stream:
            try:
                resp = await runtime.gateway_http.post(upstream_url, json=upstream_payload)
            except httpx.HTTPError as exc:
                raise HTTPException(status_code=502, detail=f"LLM gateway baglanti hatasi: {exc}") from exc
            return Response(
                content=resp.content,
                status_code=resp.status_code,
                media_type=resp.headers.get("content-type", "application/json"),
            )

        async def _proxy_stream() -> AsyncIterator[bytes]:
            try:
                async with runtime.gateway_http.stream("POST", upstream_url, json=upstream_payload) as upstream_resp:
                    if upstream_resp.status_code >= 400:
                        raw_err = await upstream_resp.aread()
                        err_msg = raw_err.decode("utf-8", errors="replace")[:300]
                        yield f"data: {json.dumps({'error': {'message': err_msg, 'status': upstream_resp.status_code}})}\n\n".encode()
                        yield b"data: [DONE]\n\n"
                        return
                    async for chunk in upstream_resp.aiter_bytes():
                        if chunk:
                            yield chunk
            except httpx.HTTPError as exc:
                yield f"data: {json.dumps({'error': {'message': str(exc)}})}\n\n".encode()
                yield b"data: [DONE]\n\n"

        return StreamingResponse(
            _proxy_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.post("/v1/embeddings")
    async def openai_embeddings(request: Request, body: OpenAIEmbeddingRequest) -> Response:
        runtime = request.app.state.runtime
        cfg = runtime.settings
        upstream_url = f"{cfg.embed_base_url.rstrip('/')}/embeddings"
        upstream_payload = body.model_dump(exclude_none=True)
        upstream_payload["model"] = cfg.embed_model_name
        try:
            resp = await runtime.gateway_http.post(upstream_url, json=upstream_payload)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Embedding gateway baglanti hatasi: {exc}") from exc
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            media_type=resp.headers.get("content-type", "application/json"),
        )

    return router
