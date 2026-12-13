# J.A.R.V.I.S. — User & Daily Operations Guide

Welcome to the day-to-day operator's manual for **J.A.R.V.I.S.** (`v6.2.0`). Once your server stack is installed (see [`DIY_BUILD_GUIDE.md`](DIY_BUILD_GUIDE.md)), this guide shows how to sign in or register on `/studio`, use the full Admin AI OS (Chat, IDE Workspace, 60 FPS Virtual Company HQ, Memory, `👥 Users` Analytics, and Settings) vs the clean Gemini-style Chat Portal for `user` accounts, reach JARVIS from anywhere over **ZeroTier**, sync MacBook projects via `mac_jarvis_sync.sh`, run 5-agent or solo missions, connect your IDE over MCP (`16` tools), use JARVIS as a drop-in OpenAI API, and monitor the 61 FPS OpenGL HUD. Every panel inside `/studio` also includes interactive `?` help icons explaining what each control does in Turkish or English.

---

## 1. Six Ways to Talk to & Operate JARVIS

| Channel | Best For | Entrypoint / URL | Auth Required on LAN |
|---|---|---|---|
| **1. `/studio` Web Mission Control** | Visual multi-agent coding, diff review, 1-click CEO merge, User Analytics, Gemini-style guest chat | `http://<JARVIS_HOST>:8000/studio/` (LAN or ZeroTier) | Username/Password login (`jvs1.` token) or `X-Jarvis-Token` |
| **2. Interactive CLI (`jarvis-cli`)** | Fast terminal Q&A, local research, file/git edits, live thought streaming | `jarvis-cli` or `./infra/brain_stack/mac_jarvis_cli.sh` | Loopback / SSH |
| **3. IDE MCP Bridge (`jarvis-mcp`)** | Delegating coding missions & RepoMaps straight from Antigravity, Cursor, Claude Code, VS Code | `./infra/brain_stack/mac_jarvis_mcp.sh` (or `jarvis-mcp`) | SSH / `JARVIS_TOKEN` |
| **4. OpenAI-Compatible API (`/v1`)** | Python `openai` SDK, editor extensions, local scripts (`30B`, `1.7B`, `jarvis-agent`, `bge-m3`) | `http://<JARVIS_HOST>:8000/v1` | `Authorization: Bearer <token>` |
| **5. Voice & Biometrics (Optional)** | Hands-free wake-word / push-to-talk Turkish voice control & speaker-verified PINless gates | `jarvis-voice` or `./infra/brain_stack/mac_jarvis_voice.sh` | SSH tunnel / voiceprint cosine gate |
| **6. Native OpenGL Android HUD** | Always-on cognitive state feedback & touch Gatekeeper approvals on a wall tablet | Pre-paired USB APK ([`android_hud/`](../android_hud/)) | Auto-injected `.hud_token` |

---

## 2. Channel 1: `/studio` Web Mission Control

### Launching `/studio` & ZeroTier Anywhere Access
From the local LAN **or anywhere remotely over ZeroTier**:

```bash
# Option A: Open directly in any browser (LAN or ZeroTier IP)
# http://<JARVIS_ZEROTIER_IP>:8000/studio/

# Option B: Save ZeroTier IP once for all Mac helper scripts (mac_jarvis_studio/mcp/cli/sync)
mkdir -p ~/.config/jarvis
echo "<JARVIS_ZEROTIER_IP>" > ~/.config/jarvis/zt_host
chmod 600 ~/.config/jarvis/zt_host
./infra/brain_stack/mac_jarvis_studio.sh
```

### Multi-User Login, Registration & Roles (`admin` vs `user`)
1. **Sign In / Self-Register:** Opening `/studio` displays the bilingual **Login / Register** portal (`TR` / `EN`). The first registered account is promoted to **`admin`**; anyone else registering on your LAN or ZeroTier network receives **`role="user"`** (unless an admin turns off `Self-Kayıt Açık` / `allow_user_registration`).
2. **Standard `user` Experience (Gemini-Style Chat Portal):**
   - `user` accounts see **only** a minimal Gemini-app Chat interface with their own isolated PostgreSQL sessions and a **Settings (`Ayarlar`)** modal for personal Language, Theme, Density, `?` tooltips toggle, and Password change.
   - Standard users have zero access to host files, IDE Workspace, DevCompany, Memory Graph, telemetry, or admin controls (`HTTP 403`), and `ExecutiveLoop` strips privileged tools for non-admin turns.
3. **Admin (`role="admin"`) Walkthrough — 6 Unified OS Views in `/studio` (PWA — "Add to Dock" supported)**

1. **Sohbet (Gemini-Style Multi-Session Chat & Deep Research)**
   - Click **+ Yeni Sohbet**, switch modes (`Auto Router`, `Hızlı 1.7B`, `Derin Araştırma`), search/pin/rename threads, and inspect collapsible reasoning steps & web source citations persisted in PostgreSQL (`Qwen3-1.7B` auto-titles new threads asynchronously).

2. **IDE Stüdyo (Antigravity-Style Browser Workspace & Mac Sync)**
   - Import a local folder / clone a Git URL with **+ Proje** (or sync directly from macOS via `./infra/brain_stack/mac_jarvis_sync.sh push ~/path/to/repo slug`), browse the file tree, highlight lines in the editor to attach focused context, run `ruff` / `pytest` inside ephemeral `bwrap --unshare-net` worktrees, ask instant questions, or dispatch isolated coding tasks to a specialist and merge from **Git Diff & Onay**.

3. **Şirket HQ (60 FPS Virtual Office Game & CEO Command)**
   - Switch live between **Cyber-Tech HQ** and **Pixel Startup** floorplans. Click any of the 7 specialists (`ATLAS`, `NOVA`, `ORION`, `PULSE`, `SENTINEL`, `VANGUARD`, `NOCTURNE`) at their desks to open the slide-over inspector drawer: view live/past activity logs, hold a 1-on-1 `Consult`, assign an isolated worktree `Solo Task`, or edit their `Custom Directive`. Manage persistent **Global / Project / Agent Directives** and launch full 5-agent DAG missions.

4. **Hafıza (Temporal Memory, Autonomy KPIs & `NOCTURNE` Nightly R&D)**
   - Monitor **Local Autonomy %**, `engineering_lessons`, query/add facts in the `pgvector` Temporal Knowledge Graph, and trigger or review `NOCTURNE` `jarvis/nightly-*` candidates.

5. **Kullanıcılar (`👥 Users` Admin Performance & Transcript Inspector)**
   - Inspect per-user KPIs (`session_count`, `user_messages`, `avg_ttft_ms`, `avg_tok_s`, `total_tokens`, `fast_turns` vs `deep_turns`), audit full per-session transcripts, create/suspend/reset/promote accounts, and toggle public self-registration.

---

## 3. Channel 2: Interactive Terminal Chat (`jarvis-cli`)

### Starting a Session
```bash
# Directly on the JARVIS Linux host:
jarvis-cli

# From a remote MacBook / workstation over SSH:
./infra/brain_stack/mac_jarvis_cli.sh
```

Type your prompt at `Sen> ` and exit with `/exit`, `/quit`, or `cik`. For one-shot scripting or CI hooks:

```bash
jarvis-cli --prompt "Check current CPU temperature and free GTT memory."
jarvis-cli --prompt "Inspect git status in /opt/jarvis and summarize." --auto-mode reject_all
```

*(Tip: Add convenient aliases in `~/.zshrc` or `~/.bashrc`:)*
```bash
export JARVIS_REPO="$HOME/Desktop/Projects/Jarvis"
alias jarvis="$JARVIS_REPO/infra/brain_stack/mac_jarvis_cli.sh"
alias jarvis-studio="$JARVIS_REPO/infra/brain_stack/mac_jarvis_studio.sh"
alias jarvis-voice="$JARVIS_REPO/infra/brain_stack/mac_jarvis_voice.sh"
```

### Example Prompts by Cognitive Gear
- **Gear 1 — Fast Reflex (`Qwen3-1.7B`, `~174 ms` TTFT):**
  - `"Hello, summarize the difference between TCP and UDP in 3 bullet points."`
  - `"Check system uptime and RAM usage."` *(Tier 0 read-only hardware check)*
- **Gear 2 — Multi-Step Planning, CodeIntel, Local Search & Memory (`Qwen3-Coder-30B-A3B`):**
  - `"Generate an AST RepoMap of /opt/jarvis/workspaces/projects/my_app focused on authentication."`
  - `"Remember that my default Python linter is ruff and test runner is pytest."`
  - `"Search locally for Linux bubblewrap --unshare-net documentation and summarize key flags."`
  - `"Create tests/test_health.py for my API and prepare the diff for approval."` *(Pauses at Tier 1 diff approval)*
- **Gear 3 — Opt-In Cloud Escalation (`ai_mode="local_only"` guard):**
  - Cloud tools remain disabled unless you explicitly name them (`"Research Python 3.14 free-threaded benchmarks with Gemini"`), and verified cloud research is distilled back into `knowledge_cache`.

---

## 4. Channel 3: Inside Your AI Coding IDE via MCP (`jarvis-mcp`)

Point your AI IDE (Antigravity, Cursor, Claude Code, VS Code) to `mac_jarvis_mcp.sh` (or `jarvis-mcp` on the same machine):

```json
{
  "mcpServers": {
    "jarvis": {
      "command": "/path/to/jarvis/infra/brain_stack/mac_jarvis_mcp.sh",
      "args": []
    }
  }
}
```

Example natural-language requests inside your IDE:
- `"Check JARVIS system health and free Vulkan GTT memory via jarvis_health."`
- `"Register /opt/jarvis/workspaces/projects/billing_api in JARVIS DevCompany and show its AST RepoMap."`
- `"Launch a JARVIS DevCompany mission on billing_api to add idempotency keys and unit tests."`
- `"Poll company_get_mission, show me the unified diff, and approve the merge if Reviewer score >= 90."`
- `"Save to JARVIS memory that this repo targets Python 3.12 with Ruff and asyncpg."`
- `"Check JARVIS local_autonomy_pct and list any ready Nightly R&D candidates."`

See [`STUDIO_AND_MCP.md`](STUDIO_AND_MCP.md) for all 12 MCP tools and 4 JSON resources.

---

## 5. Channel 4: OpenAI-Compatible Local Model Gateway (`/v1`)

Any tool supporting the OpenAI REST/SSE API can connect directly to `http://<JARVIS_HOST>:8000/v1`:

- `qwen3-coder-30b-a3b` — Best coding quality (`35/35`), tool calling, and long-context tracing (`10.4–11.3 tok/s`)
- `qwen3-1.7b-fast` — Ultra-fast reflex & log summarization (`~174 ms` TTFT, `18+ tok/s`)
- `jarvis-agent` — Full cognitive router with `pgvector` RAG + Tier 0 local tools
- `bge-m3` — `1024`-dimensional multilingual embeddings (`POST /v1/embeddings`)

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://<JARVIS_HOST>:8000/v1",
    api_key="<64-char token from /opt/jarvis/.hud_token>",
)

resp = client.chat.completions.create(
    model="qwen3-coder-30b-a3b",
    messages=[{"role": "user", "content": "Write a thread-safe token bucket in Python."}],
    stream=True,
)
for chunk in resp:
    print(chunk.choices[0].delta.content or "", end="", flush=True)
```

---

## 6. Channel 5: Offline Voice & Biometric Speaker Auth (Optional)

By default (`JARVIS_ENABLE_VOICE=false` in `/opt/jarvis/.env`), voice models stay unloaded to preserve `~4.5 GiB` RAM/CPU headroom for parallel 30B coding slots.

1. On first setup, install voice weights: `sudo ./infra/brain_stack/install_voice_models.sh`
2. Set `JARVIS_ENABLE_VOICE=true` in `/opt/jarvis/.env` and restart `jarvis-brain.service`:
   ```bash
   sudo systemctl restart jarvis-brain.service
   ```
3. Enroll your acoustic voiceprint (`ECAPA-TDNN`) and launch push-to-talk / hands-free mode from your laptop mic:
   ```bash
   ./infra/brain_stack/mac_jarvis_voice.sh --enroll
   ./infra/brain_stack/mac_jarvis_voice.sh
   ```

---

## 7. Channel 6: Reading the 61 FPS Android HUD & Gatekeeper Tiers

When paired over USB (`jarvis-hud-usb.service`), the Android kiosk face mirrors live brain & DevCompany state transitions:

| HUD Color & Behavior | Active State |
|---|---|
| **Crimson Pulse** | Idle / Standby / Ready on local models |
| **Gold / Amber Rings** | Gear 2 reasoning, DevCompany coding waves, or QA verification |
| **Ice Cyan** | Deep research (`SearXNG` / optional cloud escalation) or Nightly scan |
| **Crimson-White Burst** | Real-time assistant token/speech streaming |
| **Red Alert Touch Card** | **Tier 1** unified `diff` approval or **Tier 2** 4-digit `HMAC-SHA256` PIN lock awaiting human decision |

**Zero-Trust Gatekeeper Rules:**
- **Tier 0 (Auto):** Read-only inspections, AST `RepoMap`, local search, and `bwrap --ro-bind / /` checks run autonomously.
- **Tier 1 (Diff Approval):** File writes, edits, and `company_ceo_merge` pause until you approve in `/studio`, `jarvis-cli`, `jarvis-mcp`, or on the Android HUD.
- **Tier 2 (Cryptographic PIN):** Deletions or privileged actions require entering the rotating 4-digit `HMAC-SHA256` challenge code.

---

## 8. Daily Operator Cheatsheet

```bash
# 1. Check live server health, temperatures & loaded models
curl -fsS -H "X-Jarvis-Token: $(cat /opt/jarvis/.hud_token)" http://<JARVIS_HOST>:8000/health | python3 -m json.tool

# 2. Check live Local Autonomy % and Nightly R&D readiness
curl -fsS -H "X-Jarvis-Token: $(cat /opt/jarvis/.hud_token)" http://<JARVIS_HOST>:8000/v1/company/autonomy | python3 -m json.tool

# 3. Open authenticated /studio web dashboard from laptop
./infra/brain_stack/mac_jarvis_studio.sh

# 4. Run interactive terminal REPL from laptop
./infra/brain_stack/mac_jarvis_cli.sh
```
