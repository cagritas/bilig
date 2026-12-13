# JARVIS Studio Unified AI OS, Multi-User RBAC, IDE MCP Bridge & OpenAI Gateway (`v6.2.0`)

`v6.2.0` secures `/studio` with **Multi-User Authentication & RBAC**, gives standard users a clean **Gemini-style Chat Portal**, adds an Admin **`👥 Users` Performance & Transcript Inspector**, and supports zero-config remote access over **ZeroTier** (`~/.config/jarvis/zt_host`):

1. **`/studio` Unified AI OS PWA (Admin + Guest User Portals)** — Full 6-view browser OS (**Sohbet** multi-session Gemini-style threads + `1.7B` auto-titling, **IDE Stüdyo** file tree + tabbed code/diff + `bwrap` terminal, **Şirket HQ** 60 FPS Cyber-Tech/Pixel Virtual Office Game with 1-on-1 `Consult` / `Solo Task` / Directives drawer, **Hafıza** `pgvector` + `NOCTURNE` Nightly R&D, **Kullanıcılar** per-user `TTFT` / `tok/s` analytics & conversation audit, and **Ayarlar / Settings**). Standard `role="user"` accounts see only the Gemini-style Chat view + personal appearance/password modal.
2. **MacBook / Workstation `stdio` MCP Server (`jarvis-mcp`)** — Exposes **16** tools & **5** resources covering Brain Q&A, multi-agent DevCompany, 7-agent roster consult/solo-task, CEO directives, RepoMaps, Memory, and Nightly R&D inside AI coding IDEs.
3. **OpenAI-Compatible Local Gateway (`/v1/models`, `/v1/chat/completions`, `/v1/embeddings`)** — Standard REST & SSE endpoints serving local `Qwen3-Coder-30B-A3B`, `Qwen3-1.7B`, `jarvis-agent`, and `bge-m3`.
4. **MacBook Bidirectional Project Sync (`mac_jarvis_sync.sh`)** — Pushes local Mac folders via `rsync` + SSH to `/opt/jarvis/workspaces/projects/<slug>` and registers them directly into `/studio` IDE & DevCompany.

> Looking for end-to-end daily prompts, CLI examples, OpenAI Python SDK snippets, voice activation, and HUD color legends? See **[`USER_GUIDE.md`](USER_GUIDE.md)**.

---

## 1. Opening `/studio` Web Mission Control

From your MacBook or Linux workstation on the same LAN:

```bash
./infra/brain_stack/mac_jarvis_studio.sh
```

The helper automatically reads `/opt/jarvis/.hud_token` over SSH and opens `http://<JARVIS_LAN_HOST>:8000/studio/?token=<TOKEN>` (storing the token in `localStorage` and removing it from the address bar).

### Security & Multi-User RBAC Model
- `/studio` HTML/CSS/JS shell and `/v1/auth/{status,login,register}` load within `allowed_lan_cidrs` (`127.0.0.0/8`, `192.168.1.0/24`, `172.27.0.0/16` ZeroTier) so users on your LAN or ZeroTier mesh can sign in or register.
- Signed `jvs1.` HMAC-SHA256 tokens enforce strict role separation: `role="user"` tokens can only access their own sessions (`/v1/chat`, `/v1/sessions*`, `/v1/auth/me*`), with `ExecutiveLoop` restricted to `search_web_local`. System `X-Jarvis-Token` and `role="admin"` tokens retain full operator access; external non-LAN/non-ZeroTier IPs receive `403`.
- To point Mac helper scripts (`mac_jarvis_{studio,mcp,cli,sync}.sh`) at your ZeroTier IP everywhere, write `<JARVIS_ZEROTIER_IP>` to `~/.config/jarvis/zt_host` (`chmod 600`).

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

### Exposed MCP Tools (16) & Resources (5)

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
| `company_list_agents` | List the 7 virtual office specialists, live status, zone, and custom directives |
| `company_consult_agent` | 1-on-1 read-only consultation with a chosen specialist (`atlas`, `nova`, `sentinel`, etc.) |
| `company_assign_solo_task` | Assign an isolated `git worktree` task to one specialist ending at the CEO Merge Gate |
| `company_manage_directives` | List, upsert, or delete persistent CEO directives (`global`, `project`, `agent`) |
| `memory_graph` | Semantic `recall` or bi-temporal `remember` on `pgvector` HNSW |
| `company_autonomy_analytics` | Inspect `local_autonomy_pct`, `engineering_lessons`, cache, and frictions |
| `company_run_nightly_rnd` | Run an AST gap / lint / test Nightly R&D scan across registered projects |
| `company_review_nightly` | List Nightly R&D candidates or approve (`--no-ff`) / dismiss a `run_id` |
| `jarvis://health` · `jarvis://company/projects` · `jarvis://company/missions` · `jarvis://company/autonomy` · `jarvis://company/agents` | Read-only MCP JSON resources |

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
