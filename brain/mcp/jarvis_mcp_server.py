"""Standards-compliant JSON-RPC 2.0 stdio MCP server exposing BILIG Brain, DevCompany, AST RepoMap, and Memory."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from brain import __version__

SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "bilig_health",
        "description": "Check live BILIG system health, active local LLM models, hardware temperatures, and GTT/RAM usage.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "bilig_ask",
        "description": "Ask BILIG Brain a question or run a tool-assisted reasoning turn (RAG memory + local hardware/web/code tools).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "message": {"type": "string", "description": "Prompt or question for BILIG Brain."},
                "allow_antigravity": {
                    "type": "boolean",
                    "description": "Allow cloud escalation if ai_mode permits (defaults to false for local-first).",
                },
            },
            "required": ["message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_list_projects",
        "description": "List all Git repositories registered with the BILIG local AI Software Company.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "company_register_project",
        "description": "Register a local Git repository with BILIG DevCompany so autonomous coding missions can run against it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Short project identifier (alphanumeric, hyphens, underscores)."},
                "repo_path": {"type": "string", "description": "Optional filesystem path to the git repository."},
                "default_branch": {"type": "string", "description": "Primary branch name (default: main)."},
                "test_cmd": {"type": "array", "items": {"type": "string"}, "description": "Verification test argv."},
                "lint_cmd": {"type": "array", "items": {"type": "string"}, "description": "Linter argv."},
            },
            "required": ["slug"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_repo_map",
        "description": "Generate an AST-based architectural RepoMap of a registered DevCompany project within a strict token budget.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Registered DevCompany project slug."},
                "max_tokens": {"type": "integer", "description": "Token budget for the map (400-6000, default 2000)."},
                "query": {"type": "string", "description": "Optional focus keyword to prioritize matching files."},
            },
            "required": ["slug"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_start_mission",
        "description": "Launch an asynchronous 5-agent software engineering mission (Architect -> 2x Coders -> QA -> Reviewer -> CEO Gate).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_slug": {"type": "string", "description": "Target registered project slug."},
                "title": {"type": "string", "description": "Short engineering mission title."},
                "brief": {"type": "string", "description": "Detailed requirements, edge cases, and expected tests."},
            },
            "required": ["project_slug", "title", "brief"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_get_mission",
        "description": "Fetch full details (TaskDAG, reviewer score, unified diff) for a mission_id, or list recent missions if omitted.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mission_id": {"type": "string", "description": "Specific mission UUID; omit to list recent missions."},
                "limit": {"type": "integer", "description": "Max missions when listing (default 10)."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "company_approve_mission",
        "description": "Approve (--no-ff merge into target branch) or reject a mission waiting at the CEO Merge Gate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "mission_id": {"type": "string", "description": "Mission UUID awaiting CEO decision."},
                "approved": {"type": "boolean", "description": "True to merge, False to reject and clean up worktree."},
                "reason": {"type": "string", "description": "Optional approval or rejection comment."},
            },
            "required": ["mission_id", "approved"],
            "additionalProperties": False,
        },
    },
    {
        "name": "memory_graph",
        "description": "Query or update JARVIS pgvector Temporal Knowledge Graph (recall semantic facts or store superseding facts).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["recall", "remember"]},
                "query": {"type": "string", "description": "Semantic search query when action='recall'."},
                "category": {
                    "type": "string",
                    "enum": ["preference", "project", "hardware", "person", "rule"],
                },
                "subject": {"type": "string", "description": "Fact subject key when action='remember'."},
                "fact_text": {"type": "string", "description": "Canonical statement when action='remember'."},
                "include_history": {"type": "boolean", "description": "Include superseded historical facts."},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_autonomy_analytics",
        "description": "Retrieve local autonomy percentage, engineering lessons count/hits, knowledge cache stats, and open frictions.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "company_run_nightly_rnd",
        "description": "Run an autonomous Nightly R&D scan across registered projects (test gaps, lint/test fixes) into isolated jarvis/nightly-* branches.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_slug": {"type": "string", "description": "Optional single project slug to scan."},
                "force": {"type": "boolean", "description": "Bypass thermal/busy idle guard (default true)."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "company_review_nightly",
        "description": "List recent Nightly R&D candidate runs, or approve (--no-ff merge) / dismiss a specific run_id.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "run_id": {"type": "string", "description": "Nightly R&D run UUID; omit to list candidates."},
                "approved": {"type": "boolean", "description": "True to merge jarvis/nightly-* into base branch, False to discard."},
                "reason": {"type": "string", "description": "Optional approval or dismissal note."},
                "limit": {"type": "integer", "description": "Max runs when listing (default 15)."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "company_list_agents",
        "description": "List all 7 DevCompany virtual office specialists, their current live state, role, zone, and active custom directives.",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
    },
    {
        "name": "company_consult_agent",
        "description": "Hold a 1-on-1 read-only consultation with a specific DevCompany specialist (kurgu, etkin, ocak, keskin, kalkan, ulak, altan).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "Specialist agent_id (e.g. 'kurgu', 'etkin', 'kalkan')."},
                "message": {"type": "string", "description": "Technical question or design review prompt for this specialist."},
                "project_slug": {"type": "string", "description": "Optional registered project slug for RepoMap context."},
            },
            "required": ["agent_id", "message"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_assign_solo_task",
        "description": "Assign an isolated git worktree coding/verification task to ONE specialist, ending at the CEO Merge Gate.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string", "description": "Specialist agent_id (e.g. 'etkin', 'ocak', 'keskin')."},
                "project_slug": {"type": "string", "description": "Target registered project slug."},
                "title": {"type": "string", "description": "Short task title."},
                "brief": {"type": "string", "description": "Detailed task requirements and target files."},
                "target_files": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["agent_id", "project_slug", "title", "brief"],
            "additionalProperties": False,
        },
    },
    {
        "name": "company_manage_directives",
        "description": "List, create/update, or delete persistent CEO company directives across global, project, or agent scopes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "upsert", "delete"]},
                "directive_id": {"type": "string", "description": "Directive UUID for update or delete."},
                "scope": {"type": "string", "enum": ["global", "project", "agent"]},
                "target_id": {"type": "string", "description": "Project slug or agent_id when scope != global."},
                "title": {"type": "string"},
                "content": {"type": "string"},
                "active": {"type": "boolean"},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    },
]

MCP_RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "bilig://health",
        "name": "BILIG System Health & Telemetry",
        "description": "Live hardware temperatures, Vulkan GTT/RAM state, models, and service dependencies.",
        "mimeType": "application/json",
    },
    {
        "uri": "bilig://company/projects",
        "name": "DevCompany Registered Projects",
        "description": "List of local repositories registered for autonomous multi-agent coding missions.",
        "mimeType": "application/json",
    },
    {
        "uri": "bilig://company/missions",
        "name": "Recent DevCompany Missions",
        "description": "Status summary of recent autonomous software company missions.",
        "mimeType": "application/json",
    },
    {
        "uri": "bilig://company/autonomy",
        "name": "Local Autonomy & Self-Learning Analytics",
        "description": "Live local autonomy percentage, engineering lessons, knowledge cache, and nightly R&D stats.",
        "mimeType": "application/json",
    },
    {
        "uri": "bilig://company/agents",
        "name": "DevCompany 7-Agent Roster & Live States",
        "description": "Live status, zones, custom directives, and stats of the 7 virtual office specialists.",
        "mimeType": "application/json",
    },
]


def _resolve_token(explicit_token: str | None = None) -> str:
    if explicit_token and explicit_token.strip():
        return explicit_token.strip()
    env_tok = os.environ.get("JARVIS_TOKEN", "").strip()
    if env_tok:
        return env_tok
    token_path = Path(os.environ.get("JARVIS_HUD_TOKEN_PATH", "/opt/jarvis/.hud_token"))
    try:
        if token_path.exists() and token_path.is_file():
            raw = token_path.read_text(encoding="utf-8").strip()
            if raw:
                return raw
    except OSError:
        pass
    return ""


class JarvisMcpServer:
    """Async JSON-RPC 2.0 MCP dispatcher backed by JARVIS FastAPI HTTP endpoints."""

    def __init__(
        self,
        api_url: str = "http://127.0.0.1:8000",
        token: str | None = None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_url = api_url.rstrip("/")
        self._token = _resolve_token(token)
        self._owns_client = client is None
        headers: dict[str, str] = {}
        if self._token:
            headers["X-Jarvis-Token"] = self._token
        self._client = client or httpx.AsyncClient(
            base_url=self._api_url,
            headers=headers,
            timeout=httpx.Timeout(180.0, connect=5.0),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _req(self, method: str, path: str, *, json_body: dict[str, Any] | None = None, params: dict[str, Any] | None = None) -> Any:
        headers = {"X-Jarvis-Token": self._token} if self._token else None
        resp = await self._client.request(method, path, json=json_body, params=params, headers=headers)
        resp.raise_for_status()
        return resp.json()

    async def _dispatch_tool(self, name: str, args: dict[str, Any]) -> Any:
        if name in {"bilig_health", "jarvis_health"}:
            return await self._req("GET", "/health")

        if name in {"bilig_ask", "jarvis_ask"}:
            message = str(args.get("message", "")).strip()
            if not message:
                raise ValueError("'message' parameter is required.")
            return await self._req(
                "POST",
                "/v1/chat",
                json_body={
                    "message": message,
                    "channel": "mcp",
                    "allow_antigravity": bool(args.get("allow_antigravity", False)),
                },
            )

        if name == "company_list_projects":
            return await self._req("GET", "/v1/company/projects")

        if name == "company_register_project":
            slug = str(args.get("slug", "")).strip()
            if not slug:
                raise ValueError("'slug' parameter is required.")
            payload: dict[str, Any] = {
                "slug": slug,
                "default_branch": str(args.get("default_branch", "main")),
            }
            if args.get("repo_path") is not None:
                payload["repo_path"] = str(args["repo_path"])
            if args.get("test_cmd") is not None:
                payload["test_cmd"] = list(args["test_cmd"])
            if args.get("lint_cmd") is not None:
                payload["lint_cmd"] = list(args["lint_cmd"])
            return await self._req("POST", "/v1/company/projects", json_body=payload)

        if name == "company_repo_map":
            slug = str(args.get("slug", "")).strip()
            if not slug:
                raise ValueError("'slug' parameter is required.")
            params: dict[str, Any] = {"max_tokens": int(args.get("max_tokens", 2000))}
            if args.get("query"):
                params["query"] = str(args["query"])
            return await self._req("GET", f"/v1/company/projects/{slug}/repo-map", params=params)

        if name == "company_start_mission":
            project_slug = str(args.get("project_slug", "")).strip()
            title = str(args.get("title", "")).strip()
            brief = str(args.get("brief", "")).strip()
            if not project_slug or not title or not brief:
                raise ValueError("'project_slug', 'title', and 'brief' are required.")
            return await self._req(
                "POST",
                "/v1/company/missions",
                json_body={"project_slug": project_slug, "title": title, "brief": brief},
            )

        if name == "company_get_mission":
            mission_id = str(args.get("mission_id", "")).strip()
            if mission_id:
                return await self._req("GET", f"/v1/company/missions/{mission_id}")
            limit = max(1, min(100, int(args.get("limit", 10))))
            return await self._req("GET", "/v1/company/missions", params={"limit": limit})

        if name == "company_approve_mission":
            mission_id = str(args.get("mission_id", "")).strip()
            if not mission_id or "approved" not in args:
                raise ValueError("'mission_id' and 'approved' are required.")
            return await self._req(
                "POST",
                f"/v1/company/missions/{mission_id}/approve",
                json_body={
                    "approved": bool(args["approved"]),
                    "reason": args.get("reason"),
                    "source_channel": "mcp",
                },
            )

        if name == "memory_graph":
            payload_mem = {
                "action": str(args.get("action", "recall")),
                "category": str(args.get("category", "preference")),
                "subject": str(args.get("subject", "")),
                "fact_text": str(args.get("fact_text", "")),
                "query": str(args.get("query", "")),
                "include_history": bool(args.get("include_history", False)),
            }
            return await self._req("POST", "/v1/memory/graph", json_body=payload_mem)

        if name == "company_autonomy_analytics":
            return await self._req("GET", "/v1/company/autonomy")

        if name == "company_run_nightly_rnd":
            return await self._req(
                "POST",
                "/v1/company/nightly/run",
                json_body={
                    "project_slug": str(args["project_slug"]).strip() if args.get("project_slug") else None,
                    "force": bool(args.get("force", True)),
                },
            )

        if name == "company_review_nightly":
            run_id = str(args.get("run_id", "")).strip()
            if run_id and "approved" in args:
                return await self._req(
                    "POST",
                    f"/v1/company/nightly/{run_id}/review",
                    json_body={"approved": bool(args["approved"]), "reason": args.get("reason")},
                )
            limit = max(1, min(100, int(args.get("limit", 15))))
            return await self._req("GET", "/v1/company/nightly/runs", params={"limit": limit})

        if name == "company_list_agents":
            return await self._req("GET", "/v1/company/agents")

        if name == "company_consult_agent":
            agent_id = str(args.get("agent_id", "")).strip()
            message = str(args.get("message", "")).strip()
            if not agent_id or not message:
                raise ValueError("'agent_id' and 'message' are required.")
            return await self._req(
                "POST",
                f"/v1/company/agents/{agent_id}/consult",
                json_body={
                    "message": message,
                    "project_slug": str(args["project_slug"]).strip() if args.get("project_slug") else None,
                },
            )

        if name == "company_assign_solo_task":
            agent_id = str(args.get("agent_id", "")).strip()
            project_slug = str(args.get("project_slug", "")).strip()
            title = str(args.get("title", "")).strip()
            brief = str(args.get("brief", "")).strip()
            if not agent_id or not project_slug or not title or not brief:
                raise ValueError("'agent_id', 'project_slug', 'title', and 'brief' are required.")
            return await self._req(
                "POST",
                f"/v1/company/agents/{agent_id}/solo-task",
                json_body={
                    "project_slug": project_slug,
                    "title": title,
                    "brief": brief,
                    "target_files": list(args.get("target_files") or []),
                    "background": True,
                },
            )

        if name == "company_manage_directives":
            act = str(args.get("action", "list")).strip().lower()
            if act == "list":
                return await self._req("GET", "/v1/company/directives")
            if act == "upsert":
                return await self._req(
                    "PUT",
                    "/v1/company/directives",
                    json_body={
                        "id": args.get("directive_id"),
                        "scope": str(args.get("scope", "global")),
                        "target_id": str(args.get("target_id", "")),
                        "title": str(args.get("title", "Directive")),
                        "content": str(args.get("content", "")),
                        "active": bool(args.get("active", True)),
                    },
                )
            if act == "delete":
                did = str(args.get("directive_id", "")).strip()
                if not did:
                    raise ValueError("'directive_id' is required for delete.")
                return await self._req("DELETE", f"/v1/company/directives/{did}")
            raise ValueError(f"Unsupported directives action: {act}")

        raise KeyError(f"Unknown MCP tool: {name}")

    async def _read_resource(self, uri: str) -> dict[str, Any]:
        norm_uri = uri.replace("jarvis://", "bilig://", 1) if uri.startswith("jarvis://") else uri
        if norm_uri == "bilig://health":
            data = await self._req("GET", "/health")
        elif norm_uri == "bilig://company/projects":
            data = await self._req("GET", "/v1/company/projects")
        elif norm_uri == "bilig://company/missions":
            data = await self._req("GET", "/v1/company/missions", params={"limit": 20})
        elif norm_uri == "bilig://company/autonomy":
            data = await self._req("GET", "/v1/company/autonomy")
        elif norm_uri == "bilig://company/agents":
            data = await self._req("GET", "/v1/company/agents")
        else:
            raise KeyError(f"Unknown resource URI: {uri}")
        return {
            "contents": [
                {
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps(data, ensure_ascii=False, indent=2),
                }
            ]
        }

    async def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Process a single JSON-RPC 2.0 request or notification."""
        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

        # Notifications have no id (or null id for notifications/initialized) and must not emit replies
        if "id" not in msg or req_id is None:
            return None

        try:
            if method == "initialize":
                client_proto = str(params.get("protocolVersion", DEFAULT_PROTOCOL_VERSION))
                proto = client_proto if client_proto in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "protocolVersion": proto,
                        "capabilities": {
                            "tools": {"listChanged": False},
                            "resources": {"listChanged": False},
                        },
                        "serverInfo": {
                            "name": "bilig-mcp",
                            "version": __version__,
                        },
                    },
                }

            if method == "ping":
                return {"jsonrpc": "2.0", "id": req_id, "result": {}}

            if method == "tools/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

            if method == "tools/call":
                tool_name = str(params.get("name", ""))
                tool_args = params.get("arguments") or {}
                try:
                    data = await self._dispatch_tool(tool_name, tool_args)
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False, indent=2)}],
                            "isError": False,
                        },
                    }
                except Exception as exc:
                    return {
                        "jsonrpc": "2.0",
                        "id": req_id,
                        "result": {
                            "content": [{"type": "text", "text": f"Error calling {tool_name}: {exc}"}],
                            "isError": True,
                        },
                    }

            if method == "resources/list":
                return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": MCP_RESOURCES}}

            if method == "resources/read":
                uri = str(params.get("uri", ""))
                res = await self._read_resource(uri)
                return {"jsonrpc": "2.0", "id": req_id, "result": res}

            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        except KeyError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": str(exc)},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": str(exc)},
            }


def read_stdio_message(stream: Any) -> tuple[dict[str, Any], str] | None:
    """Read one JSON-RPC message in either Content-Length or newline-delimited JSON framing."""
    while True:
        line = stream.readline()
        if not line:
            return None
        stripped = line.strip()
        if not stripped:
            continue

        lower = stripped.lower()
        if lower.startswith(b"content-length:"):
            length = int(stripped.split(b":", 1)[1].strip())
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stream.read(length)
            if not body:
                return None
            return json.loads(body.decode("utf-8")), "lsp"

        return json.loads(stripped.decode("utf-8")), "jsonl"


def write_stdio_message(stream: Any, payload: dict[str, Any], framing: str = "jsonl") -> None:
    """Serialize one JSON-RPC response using matching stdio framing."""
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if framing == "lsp":
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        stream.write(header + raw)
    else:
        stream.write(raw + b"\n")
    stream.flush()


async def serve_stdio(
    server: JarvisMcpServer,
    in_stream: Any | None = None,
    out_stream: Any | None = None,
    on_error: Callable[[str], None] | None = None,
) -> None:
    """Run the stdio loop until EOF without writing diagnostics to stdout."""
    reader = in_stream or sys.stdin.buffer
    writer = out_stream or sys.stdout.buffer
    log_fn = on_error or (lambda msg: print(msg, file=sys.stderr))

    while True:
        try:
            item = await asyncio.to_thread(read_stdio_message, reader)
        except Exception as exc:
            log_fn(f"[jarvis-mcp] parse error: {exc}")
            continue
        if item is None:
            break
        msg, framing = item
        reply = await server.handle_message(msg)
        if reply is not None:
            write_stdio_message(writer, reply, framing=framing)


async def _async_main(api_url: str, token: str | None) -> None:
    srv = JarvisMcpServer(api_url=api_url, token=token)
    try:
        await serve_stdio(srv)
    finally:
        await srv.close()


def main(argv: list[str] | None = None) -> None:
    """CLI entrypoint for `jarvis-mcp`."""
    parser = argparse.ArgumentParser(description="JARVIS Brain & DevCompany stdio MCP Server")
    parser.add_argument("--api-url", default=os.environ.get("JARVIS_API_URL", "http://127.0.0.1:8000"))
    parser.add_argument("--token", default=None, help="Optional X-Jarvis-Token override")
    parser.add_argument("--version", action="store_true", help="Print version and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(__version__)
        return

    asyncio.run(_async_main(api_url=args.api_url, token=args.token))


if __name__ == "__main__":
    main()
