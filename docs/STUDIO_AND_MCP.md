# JARVIS Studio, IDE MCP Bridge & OpenAI Gateway (`v5.1.0`)

`v5.1.0` adds three daily-use interfaces on top of the local Dual-LLM Brain and 5-agent DevCompany orchestrator:

1. **`/studio` Web Mission Control** — Browser dashboard with 3 tabs: **Software Company** (missions, AST RepoMaps, diffs, 1-click CEO merge), **Brain Console & Memory** (`pgvector` recall/remember), and **Self-Learning & Nightly R&D** (`local_autonomy_pct` KPIs, `engineering_lessons`, `friction_logs`, and `jarvis/nightly-*` candidate diff review).
2. **MacBook / Workstation `stdio` MCP Server (`jarvis-mcp`)** — Exposes 12 JARVIS Brain, DevCompany, AST RepoMap, Memory, and Nightly R&D tools directly inside AI coding IDEs (Antigravity, Cursor, Claude Code, VS Code).
3. **OpenAI-Compatible Local Gateway (`/v1/models`, `/v1/chat/completions`, `/v1/embeddings`)** — Standard REST & SSE endpoints serving local `Qwen3-Coder-30B-A3B`, `Qwen3-1.7B`, `jarvis-agent` (RAG + tools), and `bge-m3` embeddings behind JARVIS's LAN Zero-Trust guard.

> Looking for end-to-end daily prompts, CLI examples, OpenAI Python SDK snippets, voice activation, and HUD color legends? See **[`USER_GUIDE.md`](USER_GUIDE.md)**.

---

## 1. Opening `/studio` Web Mission Control

From your MacBook or Linux workstation on the same LAN:

```bash
./infra/brain_stack/mac_jarvis_studio.sh
```

The helper automatically reads `/opt/jarvis/.hud_token` over SSH and opens `http://<JARVIS_LAN_HOST>:8000/studio/?token=<TOKEN>` (storing the token in `localStorage` and removing it from the address bar).

### Security Model
- `/studio` HTML/CSS/JS shell loads within `allowed_lan_cidrs` (`127.0.0.0/8`, `192.168.1.0/24`, `172.27.0.0/16`) so the browser can render the auth prompt.
- All REST calls (`/health`, `/v1/*`) and `/ws/synapse` WebSocket streams strictly enforce constant-time verification of `X-Jarvis-Token`, `Authorization: Bearer <token>`, or `?token=`. External non-LAN IPs receive `403`.

---

## 2. Connecting Your IDE via MCP (`jarvis-mcp`)

[`infra/brain_stack/mac_jarvis_mcp.sh`](../infra/brain_stack/mac_jarvis_mcp.sh) tunnels `stdio` JSON-RPC 2.0 over SSH directly to `/opt/jarvis/venv/bin/jarvis-mcp` running on `127.0.0.1:8000` (zero token configuration required on the laptop).

### Example MCP Client Configuration (Antigravity / Cursor / Claude Code / VS Code)

```json
{
  "mcpServers": {
    "jarvis": {
      "command": "/path/to/Jarvis/infra/brain_stack/mac_jarvis_mcp.sh",
      "args": []
    }
  }
}
```

### Exposed MCP Tools (12) & Resources (4)

| Tool / Resource | Purpose |
|---|---|
| `jarvis_health` | Live CPU/iGPU/NVMe telemetry, GTT/RAM headroom, and loaded models |
| `jarvis_ask` | Run a full JARVIS Brain turn (RAG + local hardware/web/code tools) |
| `company_list_projects` | List Git repositories registered with DevCompany |
| `company_register_project` | Register a Git repository and its test/lint commands |
| `company_repo_map` | Build an AST symbol/dependency RepoMap within a token budget |
| `company_start_mission` | Launch an async 5-agent mission (`Architect -> 2x Coders -> QA -> Reviewer`) |
| `company_get_mission` | Poll mission status, TaskDAG, Reviewer verdict, and unified diff |
| `company_approve_mission` | Approve (`--no-ff` merge) or reject a mission at the CEO Merge Gate |
| `memory_graph` | Semantic `recall` or bi-temporal `remember` on `pgvector` HNSW |
| `company_autonomy_analytics` | Inspect `local_autonomy_pct`, `engineering_lessons`, cache, and frictions |
| `company_run_nightly_rnd` | Run an AST gap / lint / test Nightly R&D scan across registered projects |
| `company_review_nightly` | List Nightly R&D candidates or approve (`--no-ff`) / dismiss a `run_id` |
| `jarvis://health` · `jarvis://company/projects` · `jarvis://company/missions` · `jarvis://company/autonomy` | Read-only MCP JSON resources |

---

## 3. Using the OpenAI-Compatible Local Model Gateway

Any OpenAI SDK or editor extension can point its `base_url` to `http://<JARVIS_LAN_HOST>:8000/v1` with `api_key` set to your `/opt/jarvis/.hud_token` (`Authorization: Bearer <token>`):

```bash
# List available local models (qwen3-coder-30b-a3b, qwen3-1.7b-fast, jarvis-agent, bge-m3)
curl -fsS http://127.0.0.1:8000/v1/models

# Run a fast sidecar completion (Qwen3-1.7B, ~174 ms TTFT)
curl -fsS http://127.0.0.1:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen3-1.7b-fast","messages":[{"role":"user","content":"Summarize this stack trace cleanly."}]}'

# Route through full JARVIS RAG + tool-calling agent loop
curl -fsS http://127.0.0.1:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"jarvis-agent","messages":[{"role":"user","content":"Check current CPU temperature and free GTT memory."}]}'
```
