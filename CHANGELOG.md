# Changelog

All notable changes to **J.A.R.V.I.S.** are documented in this file.

The format follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Planned
- USB camera presence perception (`MediaPipe` + `InsightFace` Privacy Shield), Samsung Galaxy Note 3 IR room automation, and Home Assistant MQTT bridge.

---

## [8.3.0] - 2026-12-18

Current Gemini Model Chain, Hidden Cloud Branding & Cloud Prompt Fix

### Changed
- **Gemini Model Chain ([`brain/config.py`](brain/config.py), [`brain/core/gemini_api_client.py`](brain/core/gemini_api_client.py)):** User-priority engine now targets `gemini-4-hydrogen` (best free-tier model; `thinkingLevel=low`) with fast fallbacks `gemini-3.5-flash-lite` -> `gemini-3.8-flash`, a 12 s first-token deadline per attempt so an overloaded model never stalls a reply, a 10-minute per-model cooldown after timeouts/`429`/`503` so later turns go straight to a healthy model, and `thought` parts filtered from the stream.
- **Retired Model Migration ([`brain/api/server.py`](brain/api/server.py)):** Persisted UI overrides pinning retired ids (`gemini-2.0-flash`, `gemini-2.5-flash`, ...) are ignored so the new default applies automatically.

### Fixed
- **Slow Replies:** The retired `gemini-2.0-flash` fallback returned `404`, silently dropping user turns onto the local 30B model (~10 tok/s). The new chain keeps answers on the cloud stream.
- **Raw Tool-Call JSON:** Cloud turns now use a dedicated system prompt (`build_cloud_system_prompt`) with no local tool instructions and strip stale tool-call JSON from history.
- **Provider Neutral Chat UI:** User chat no longer shows Gemini thought steps, gear events, or a `Gemini Flash` badge; cloud fallback is logged server-side only.

---

## [8.2.0] - 2026-12-16

Isolated Gemini AI Studio User Priority, Per-User Hippocampus Recall & Knowledge Distillation

### Added
- **Isolated Gemini AI Studio SSE Client ([`brain/core/gemini_api_client.py`](brain/core/gemini_api_client.py)):** Connects directly over HTTPS (`generativelanguage.googleapis.com`) using an admin-configured API key without touching personal Antigravity/Gemini CLI OAuth quotas, supporting SSE token streaming, Google Search grounding citations, model fallback (`gemini-2.5-flash` -> `gemini-2.0-flash`), and key verification.
- **User-Priority Routing & Seamless Local Fallback ([`brain/core/executive_loop.py`](brain/core/executive_loop.py)):** Standard `user` chat turns prioritize Gemini AI Studio when configured (`prioritize_gemini_for_users=True`) and transparently fall back to local `Qwen3-30B / 1.7B` on `429`/network errors; `admin` turns stay local by default with explicit `mode="gemini"` opt-in.
- **Per-User Isolated Vector Memory & Knowledge Distillation ([`brain/memory/hippocampus.py`](brain/memory/hippocampus.py), [`brain/core/executive_loop.py`](brain/core/executive_loop.py)):** Scopes `recall_context` episodic vectors by `session.user_id` (`include_global_facts=False` for standard users so admin facts remain private), embeds user conversations in PostgreSQL + `pgvector`, and distills safe general/technical Gemini answers into shared `knowledge_cache` while skipping personal identity turns.
- **Admin API & Mobile Operator Controls ([`brain/api/auth_routes.py`](brain/api/auth_routes.py), [`brain/studio/`](brain/studio/), [`mobile/`](mobile/)):** Added `GET/PUT /v1/admin/gemini` (`0600` persistence + masked key), `POST /v1/admin/gemini/test`, `/studio → Settings` controls, and Flutter `Komuta` Gemini card + `Gemini Flash` response badge.

---

## [8.1.0] - 2026-12-16

WebSocket Chat Stream Fix, Minimal Editorial App Redesign & Custom BILIG Branding

### Fixed & Improved
- **WebSocket Chat Execution (`mobile/lib/services/synapse_socket.dart`, `mobile/lib/state/app_controller.dart`):** Fixed `sendChat` to emit the canonical `{"type": "user.input", "payload": {...}}` envelope and `{"type": "session.bind", "payload": {"session_id": ...}}` on session switch/reconnect, aligned Deep Research mode to `"deep_research"`, deduplicated streaming deltas (`brain.token_delta` + `tool.started` + `brain.thought_step`), and handled `sys.error` cleanly.
- **Theme Context & Single-Header Shell (`mobile/lib/main.dart`, `mobile/lib/theme/bilig_themes.dart`):** Moved `_HomeWorkspaceShell` inside `MaterialApp` so Material 3 `AppBar` / surfaces never inherit Flutter's default pink fallback palette, replaced the double header/drawer bars with one clean collapsible sidebar shell, and added `Enter`-to-send / `Shift+Enter`-newline desktop keyboard handling.
- **Custom Geometric Logo & Modern Editorial UI (`mobile/lib/widgets/bilig_logo.dart`, `mobile/lib/screens/*`, `brain/showcase/favicon.png`):** Generated bespoke hexagonal neural `BILIG` launcher icons across macOS, iOS, Android, and Showcase favicon, added vector `BiligLogo`, starter prompt cards, copyable open assistant replies, and visual theme swatches.

---

## [8.0.2] - 2026-12-16

Pure ASCII Brand & Specialist Callsigns Consistency (`BILIG`, `ETKIN`, `KESKIN`)

### Fixed
- **Pure ASCII Branding ([`brain/showcase/`](brain/showcase/), [`mobile/`](mobile/)):** Unified all Turkish-character brand and specialist display strings across the public Showcase Portal, Flutter BYOS client, Demo Mode, and test assertions to pure ASCII `BILIG`, `ETKIN`, and `KESKIN`.

---

## [8.0.1] - 2026-12-16

Cloudflare Tunnel Installer Validation Flag Fix & User-Level Watchdog Fallback

### Fixed
- **Proxy-Aware Origin Guard (`brain/api/server.py`, `brain/tests/test_v8_showcase_tunnel_and_mobile.py`):** Added `_is_trusted_origin_or_proxy` so Uvicorn's default `ProxyHeadersMiddleware` (`scope["client"] = (xff_ip, 0)` from local `127.0.0.1` `cloudflared`) routes Cloudflare traffic cleanly through the zero-trust proxy rules while blocking forged proxy headers from non-zero-port external TCP peers.
- **Cloudflare Tunnel Config Validation (`infra/brain_stack/setup_cloudflare_tunnel.sh`):** Fixed `cloudflared tunnel --config "${CF_DIR}/config.yml" ingress validate </dev/null` argument order so `cloudflared 2026.12.0` does not block waiting for JSON on stdin.
- **Non-Root Tunnel Launch & Crash/Reboot Persistence (`infra/brain_stack/setup_cloudflare_tunnel.sh`):** Added automatic background `cloudflared` daemon startup and an idempotent user `crontab` (`@reboot` + 1-minute watchdog) fallback when non-interactive `sudo` is unavailable.

---

## [8.0.0] - 2026-12-15

Public Open-Source Showcase Portal, Zero-Trust Cloudflare Tunnel & Cross-Platform Flutter BYOS App

### Added
- **Open-Source Showcase Portal ([`brain/showcase/`](brain/showcase/)):** Added a bilingual (`TR`/`EN`) interactive landing portal at `GET /` with HTML5 Canvas neural core animation, live `/v1/discovery` instance probe, 7 Turkic specialist cards, self-host quickstart terminal, and BYOS mobile pairing modal.
- **3-Ring Zero-Trust Tunnel Security ([`brain/config.py`](brain/config.py), [`brain/api/server.py`](brain/api/server.py), [`brain/security/user_auth.py`](brain/security/user_auth.py), [`brain/api/auth_routes.py`](brain/api/auth_routes.py)):** Added proxy-header stripping (`CF-Connecting-IP`, `CF-Ray`, `X-Forwarded-For`, `X-Real-IP`, `Forwarded`) across HTTP and `/ws/synapse` so proxied requests never inherit loopback `admin` privilege; redirected proxied `/studio` (`307 -> /`) and locked proxied `/hud` (`403`); added persistent cryptographic **Server Invite Key** (`/opt/jarvis/.invite_key`, `blg-...`) enforcement & rotation (`GET /v1/admin/invite`, `POST /v1/admin/invite/rotate`), sliding-window `AuthRateLimiter` (`429`), optional `allowed_public_hosts` allowlist, public `GET /v1/discovery`, and Apple App Store Guideline 5.1.1(v) self-service account deletion (`DELETE /v1/auth/me`).
- **Turnkey Cloudflare Tunnel Installer ([`infra/brain_stack/setup_cloudflare_tunnel.sh`](infra/brain_stack/setup_cloudflare_tunnel.sh), [`infra/brain_stack/systemd/bilig-tunnel.service`](infra/brain_stack/systemd/bilig-tunnel.service)):** Added parameterized domain setup script and systemd daemon unit without hardcoded domains or credentials.
- **Flutter iOS / macOS / Android BYOS App ([`mobile/`](mobile/)):** Built universal Bring-Your-Own-Server client (`run.cagri.bilig`, display name `BILIG`) supporting multi-server onboarding, `bilig://connect` deep links, Invite Key pairing, Apple Keychain / Android private Keystore `MethodChannel`, real-time streaming chat + Thinking Trace + Markdown code copy, admin-only **Komuta (Operator)** tab, and Offline **Demo Mode**.
- **Tests & Documentation ([`brain/tests/test_v8_showcase_tunnel_and_mobile.py`](brain/tests/test_v8_showcase_tunnel_and_mobile.py), [`docs/CLOUDFLARE_AND_MOBILE_APP.md`](docs/CLOUDFLARE_AND_MOBILE_APP.md)):** Full automated test coverage and deployment walkthrough.

---

## [7.0.0] - 2026-12-14

BILIG Ecosystem Rebrand & Pure Turkic ASCII 7-Agent Roster

### Changed
- **Primary Brand Identity (`BILIG`):** Rebranded the platform from `J.A.R.V.I.S.` to **`BILIG`** (Old Turkic *Kutadgu Bilig*: wisdom, deep knowledge & cognition) across the Python package metadata (`bilig-brain`), AI system persona (`_STATIC_SYSTEM_PROMPT`), FastAPI app title, OpenAI gateway (`bilig-agent` with `jarvis-agent` alias), MCP server (`bilig-mcp`, `bilig_health`, `bilig_ask`, `bilig://*` with `jarvis_*`/`jarvis://*` compatibility aliases), CLI (`bilig-cli`, `bilig-voice`), `/studio` UI, `/hud` web face, Android 61 FPS OpenGL ES 2.0 HUD, GitHub repository (`cagritas/bilig`), and HuggingFace portfolio cards.
- **7 Pure Turkic ASCII Specialists ([`brain/company/agents.py`](brain/company/agents.py), [`brain/memory/hippocampus.py`](brain/memory/hippocampus.py)):** Migrated DevCompany callsigns to **`KURGU`** *(was `ATLAS`)*, **`ETKIN`** *(was `NOVA`)*, **`OCAK`** *(was `ORION`)*, **`KESKIN`** *(was `PULSE`)*, **`KALKAN`** *(was `SENTINEL`)*, **`ULAK`** *(was `VANGUARD`)*, and **`ALTAN`** *(was `NOCTURNE`)* with transparent PostgreSQL row/event/directive migration (`LEGACY_AGENT_ALIASES` + `resolve_agent_id`).

---

## [6.2.1] - 2026-12-14

Web-Grounded Anti-Hallucination Routing, Turkish SearXNG Language Detection & Multi-User Persona Fixes

### Fixed
- **Web-Grounded Real-World Routing ([`brain/core/cortex_router.py`](brain/core/cortex_router.py), [`brain/core/persona.py`](brain/core/persona.py)):** Added `_WORLD_KNOWLEDGE_WEB_PATTERNS` and `needs_web_grounding` so geography, travel, place/venue, and recommendation prompts always enter Gear 2 with mandatory `search_web_local` grounding (preventing Coder-model location hallucinations), while also keeping `search_web_local` exposed in non-trivial Gear 1 turns.
- **Multi-User Addressing & Chat Avatars ([`brain/core/persona.py`](brain/core/persona.py), [`brain/core/executive_loop.py`](brain/core/executive_loop.py), [`brain/api/server.py`](brain/api/server.py), [`brain/studio/app.js`](brain/studio/app.js), [`brain/studio/js/chat_view.js`](brain/studio/js/chat_view.js)):** Removed the hardcoded `"Cagri"` greeting/turn-header from static prompts and passed the authenticated user's `display_name` (`Aktif Kullanici`) plus dynamic user initials (`CEO` for admin, user initials for `role="user"`).
- **Turkish SearXNG Grounding ([`brain/tools/web_research.py`](brain/tools/web_research.py)):** Added `_looks_turkish_query()` to automatically set `language="tr-TR"` on Turkish SearXNG queries with automatic un-filtered fallback if empty.

---

## [6.2.0] - 2026-12-14

Multi-User Auth & RBAC Isolation, Gemini-Style User Chat Portal, Admin Performance Analytics & ZeroTier Anywhere Access

### Added
- **Multi-User Authentication & RBAC Engine** ([`brain/security/user_auth.py`](brain/security/user_auth.py), [`brain/api/auth_routes.py`](brain/api/auth_routes.py), [`brain/memory/schema.sql`](brain/memory/schema.sql)):
  - Added `app_users` PostgreSQL table + JSON fallback store (`PBKDF2-SHA256` `310k` iterations, `HMAC-SHA256` `jvs1` bearer tokens with `token_version` revocation), `sessions.user_id` foreign-key ownership, and `/v1/auth/{status,register,login,me,me/preferences,me/password,logout}` routes.
  - First registered account automatically receives `role="admin"`; subsequent signups create isolated `role="user"` accounts (toggled live via `allow_user_registration` in `GET/PATCH /v1/settings`).
- **Gemini-Style Standard User Portal vs. Full Admin AI OS** ([`brain/studio/`](brain/studio/), [`brain/core/executive_loop.py`](brain/core/executive_loop.py)):
  - Standard `role="user"` logins enter a focused Gemini-style Chat UI with private persistent multi-session history, language/theme/density/password preferences, and stripped host/repo/hardware tools inside `ExecutiveLoop` (`search_web_local` only).
  - Strictly enforces HTTP `403` isolation across `/health`, `/v1/settings`, `/v1/company/*`, `/v1/workspace/*`, `/v1/memory/*`, and `/v1/admin/*` for non-admin tokens, plus cross-user session isolation (`403`) on `/v1/sessions/*`.
- **Admin User Management, Performance Telemetry & Transcript Inspector** ([`brain/studio/js/users_admin_view.js`](brain/studio/js/users_admin_view.js), [`brain/memory/hippocampus.py`](brain/memory/hippocampus.py)):
  - Added the **`👥 Users`** Admin OS tab and `/v1/admin/users*` endpoints with per-user metrics (`session_count`, `user_messages`, `avg_ttft_ms`, `avg_tok_s`, `avg_latency_ms`, `total_tokens`, `fast_turns`/`deep_turns`), role/suspend/password/delete actions with last-admin protection, and full conversation transcript auditing.
- **ZeroTier Anywhere Access** ([`infra/brain_stack/mac_jarvis_studio.sh`](infra/brain_stack/mac_jarvis_studio.sh), [`mac_jarvis_mcp.sh`](infra/brain_stack/mac_jarvis_mcp.sh), [`mac_jarvis_cli.sh`](infra/brain_stack/mac_jarvis_cli.sh), [`mac_jarvis_sync.sh`](infra/brain_stack/mac_jarvis_sync.sh)):
  - Updated all client scripts to resolve ZeroTier host overrides from `${XDG_CONFIG_HOME:-$HOME/.config}/jarvis/zt_host` or `JARVIS_HOST`, allowing seamless browser, SSH, CLI, MCP, and project sync connections from outside the local LAN.

---

## [6.1.0] - 2026-12-13

Command Center Visual Overhaul, Universal `?` Contextual Tooltips & Bilingual Settings OS

### Added
- **Universal `?` Contextual Help Portal (`brain/studio/js/i18n_and_help.js`)**: Embedded `45+` bilingual (`TR` / `EN`) floating HUD help tooltips across every telemetry badge, chat mode, IDE pane, DevCompany panel, drawer tab, and settings control with viewport edge-clamping and toggle visibility.
- **Dedicated Settings & Control Center (`brain/studio/js/settings_view.js`, `GET/PATCH /v1/settings`)**: Added a 5th `/studio` OS tab controlling live language (`TR` / `EN`), 5 visual Command Center themes (`Stark Crimson`, `Arc Reactor`, `Matrix Emerald`, `Solaris Amber`, `Daylight Polar`), UI density presets, HUD neon glow & WebAudio SFX toggles, Virtual Office preferences, physical Wall Tablet HUD effect triggers, and persisted live backend AI/DevCompany runtime parameters (`ai_mode`, `max_react_steps`, `company_max_parallel_coders`, `company_max_qa_rounds`, `company_min_review_score`, `enable_nightly_rnd`, `nightly_max_cpu_temp_c`).
- **Visual Polish & Upgraded 60 FPS Office (`brain/studio/style.css`, `brain/studio/js/office_game.js`, `brain/studio/js/markdown.js`)**: Added circuit light pulses, arc-reactor CEO ring, live FPS/active overlay, optional idle lounge roaming, colorized unified diff rendering, collapsible chat/IDE sidebars, and refined glassmorphic CSS styling.

---

## [6.0.0] - 2026-12-13

JARVIS Unified AI OS, Agentic Browser IDE Workspace & 60 FPS Virtual AI Software Company HQ

### Added
- **Gemini-Style Persistent Multi-Session Chat & Deep Research** ([`brain/memory/schema.sql`](brain/memory/schema.sql), [`brain/memory/hippocampus.py`](brain/memory/hippocampus.py), [`brain/core/cortex_router.py`](brain/core/cortex_router.py), [`brain/core/executive_loop.py`](brain/core/executive_loop.py)):
  - Added `GET/POST /v1/sessions`, `GET /v1/sessions/{id}/messages`, `PATCH/DELETE /v1/sessions/{id}`, persisted `metadata` (`gear`, `ttft_ms`, `thought_steps`, `sources`), chat mode switching (`auto`, `fast`, `deep_research`), and async `Qwen3-1.7B` auto-titling (`session.updated`).
- **Antigravity-Style Agentic IDE Workspace & MacBook Sync** ([`brain/api/workspace_routes.py`](brain/api/workspace_routes.py), [`infra/brain_stack/mac_jarvis_sync.sh`](infra/brain_stack/mac_jarvis_sync.sh)):
  - Added `/v1/workspace/projects/import` (local directory or validated `git clone`), `/tree`, `/file` (strict path-traversal & `.git` containment), `/git-status`, `/run-check` (ephemeral `git worktree` + `bwrap --unshare-net` lint/pytest execution), `/agent-task`, and bidirectional Mac `rsync` helper `mac_jarvis_sync.sh`.
- **7-Specialist Virtual AI Software Company, Directives & 1-on-1 Control** ([`brain/company/agents.py`](brain/company/agents.py), [`brain/company/orchestrator.py`](brain/company/orchestrator.py), [`brain/company/prompts.py`](brain/company/prompts.py)):
  - Seeded canonical specialists `ATLAS`, `NOVA`, `ORION`, `PULSE`, `SENTINEL`, `VANGUARD`, and `NOCTURNE` in PostgreSQL (`company_agents`, `company_agent_events`) alongside hierarchical CEO `company_directives` (`global`, `project`, `agent`), 1-on-1 `POST /v1/company/agents/{id}/consult`, single-agent `POST /v1/company/agents/{id}/solo-task` (ending at CEO Merge Gate), live `company.agent_activity` SynapseBus events, and `16`-tool / `5`-resource MCP support ([`jarvis_mcp_server.py`](brain/mcp/jarvis_mcp_server.py)).
- **Modular Zero-Build `/studio` PWA & 60 FPS Virtual Office Game** ([`brain/studio/`](brain/studio/)):
  - Upgraded `/studio` to a full-screen Unified AI OS PWA (`manifest.json`, `js/chat_view.js`, `js/workspace_view.js`, `js/office_game.js`, `js/company_hq.js`, `js/markdown.js`) featuring a 60 FPS HTML5 Canvas office simulation (`Cyber-Tech HQ` and `Pixel Startup Office` toggle), clickable specialists, slide-over 1-on-1 Agent Inspector Drawer, and `Cmd+K` command palette.

---

## [5.2.1] - 2026-12-13

User & Daily Operations Guide (`docs/USER_GUIDE.md`)

### Added
- **End-to-End Daily User Guide** ([`docs/USER_GUIDE.md`](docs/USER_GUIDE.md)): Added a structured operator manual covering all 6 interaction channels (`/studio` Web Mission Control tabs 1–3, `jarvis-cli` REPL & Gear 1–3 prompts, IDE `stdio` MCP bridge, OpenAI-compatible `/v1` Python SDK usage, optional voice biometrics, and 61 FPS OpenGL HUD visual cues), cross-linked from [`README.md`](README.md), [`docs/DIY_BUILD_GUIDE.md`](docs/DIY_BUILD_GUIDE.md), and [`docs/STUDIO_AND_MCP.md`](docs/STUDIO_AND_MCP.md).

---

## [5.2.0] - 2026-12-13

Self-Learning Engineering Memory, Local Autonomy Analytics & Autonomous Nightly R&D

### Added
- **Autonomous Nightly R&D Engine** ([`brain/company/nightly_rnd.py`](brain/company/nightly_rnd.py), [`brain/company/worktree_sandbox.py`](brain/company/worktree_sandbox.py)):
  - Enforces thermal & busy idle guards (`CPU < 58°C` and zero active DevCompany missions when scheduled; supports on-demand runs with `force=True`).
  - Uses AST gap scanning (`scan_repository_gaps`) to find untested public Python modules alongside baseline lint/test failures and open `friction_logs`, prototyping verified unit tests or minimal fixes inside isolated `jarvis/nightly-*` branches (`bwrap --unshare-net`).
  - Automatically cleans temporary worktree mounts while retaining passing `jarvis/nightly-*` branches in PostgreSQL (`nightly_rnd_runs`) for one-click `--no-ff` CEO merge or dismissal (`POST /v1/company/nightly/{run_id}/review`), and deletes failing prototypes cleanly.
- **Compounding Self-Learning Memory & Local Autonomy Telemetry** ([`brain/memory/schema.sql`](brain/memory/schema.sql), [`brain/memory/hippocampus.py`](brain/memory/hippocampus.py), [`brain/company/orchestrator.py`](brain/company/orchestrator.py), [`brain/tools/antigravity_bridge.py`](brain/tools/antigravity_bridge.py)):
  - Added `GET /v1/company/autonomy`, `GET /v1/company/lessons`, `GET/POST /v1/company/nightly/*`, resolved Principal Reviewer blocker learning into `engineering_lessons`, and cloud-to-local answer distillation from `escalate_to_antigravity` into `knowledge_cache`.
- **`/studio` Tab 3 & Expanded `jarvis-mcp` (`12` Tools, `4` Resources)** ([`brain/studio/`](brain/studio/), [`brain/mcp/jarvis_mcp_server.py`](brain/mcp/jarvis_mcp_server.py)): Added the `Self-Learning & Nightly R&D` tab (Local Autonomy % KPIs, candidate diff reviewer, `engineering_lessons`, `friction_logs`) plus `company_autonomy_analytics`, `company_run_nightly_rnd`, `company_review_nightly`, and `jarvis://company/autonomy`.
- **Automated Phase 6 Test Suite** ([`brain/tests/test_nightly_rnd_and_autonomy.py`](brain/tests/test_nightly_rnd_and_autonomy.py)): Verified AST gap detection, thermal/busy guards, real worktree + `bwrap` Nightly R&D test-gap candidate generation + stateless `--no-ff` merge, failing prototype branch cleanup, and autonomy/MCP integration.

---

## [5.1.0] - 2026-12-13

`/studio` Web Mission Control, MacBook IDE MCP Server & OpenAI Local Model Gateway

### Added
- **`/studio` Web Mission Control UI** ([`brain/studio/`](brain/studio/), [`infra/brain_stack/mac_jarvis_studio.sh`](infra/brain_stack/mac_jarvis_studio.sh)): Zero-build dark/crimson browser mission control interface for registering DevCompany repositories, inspecting AST `RepoMap` snapshots, launching 5-agent engineering missions, monitoring live `SynapseBus` department updates, auditing Principal Reviewer scorecards & unified diffs, executing one-click CEO Merge Gate approvals, and querying/storing `pgvector` temporal memory.
- **OpenAI-Compatible Local Model Gateway** ([`brain/api/openai_gateway.py`](brain/api/openai_gateway.py), [`brain/api/server.py`](brain/api/server.py)): Exposed `/v1/models`, `/v1/chat/completions` (REST + SSE streaming for `qwen3-coder-30b-a3b`, `qwen3-1.7b-fast`, and `jarvis-agent` full RAG/tool loop), and `/v1/embeddings` (`bge-m3`) behind LAN Zero-Trust CIDR + Bearer/token verification, alongside `GET /v1/company/projects/{slug}/repo-map` and `POST /v1/memory/graph`.
- **Standards-Compliant `stdio` MCP Server (`jarvis-mcp`)** ([`brain/mcp/jarvis_mcp_server.py`](brain/mcp/jarvis_mcp_server.py), [`infra/brain_stack/mac_jarvis_mcp.sh`](infra/brain_stack/mac_jarvis_mcp.sh)): JSON-RPC 2.0 MCP server (newline-JSON & `Content-Length` framing) exposing 9 tools (`jarvis_health`, `jarvis_ask`, `company_*`, `memory_graph`) and 3 read-only JSON resources for direct IDE integration over SSH `stdio`.
- **Tests & Documentation** ([`brain/tests/test_studio_mcp_and_openai.py`](brain/tests/test_studio_mcp_and_openai.py), [`docs/STUDIO_AND_MCP.md`](docs/STUDIO_AND_MCP.md)): Added comprehensive protocol, OpenAI streaming/proxy, LAN Zero-Trust Bearer auth, RepoMap/Memory REST, and `/studio` UI test coverage.

---

## [5.0.1] - 2026-12-10

Portfolio Overhaul, English Reorganization, Turnkey DIY Guide & Automated CI

### Added
- **Step-by-Step DIY Build & AI Architecture Guides** ([`docs/DIY_BUILD_GUIDE.md`](docs/DIY_BUILD_GUIDE.md), [`docs/AI_SOFTWARE_COMPANY.md`](docs/AI_SOFTWARE_COMPANY.md), [`hardware/README.md`](hardware/README.md)): Added turnkey hardware-tier installation tracks (`16 GB` / `32 GB` / `64 GB+`), Linux AppArmor/Vulkan setup steps, live DevCompany API demo snippets, and deep-dive engineering documentation.
- **Automated GGUF Downloader, `Makefile` & GitHub Actions CI** ([`infra/brain_stack/download_gguf_models.sh`](infra/brain_stack/download_gguf_models.sh), [`Makefile`](Makefile), [`.github/workflows/ci.yml`](.github/workflows/ci.yml)): Added one-command GGUF model downloaders (`32gb`/`16gb` tiers), developer automation targets (`setup`, `lint`, `test`, `build-hud`), and CI enforcing Ruff lint + full pytest + Markdown link & leak integrity ([`brain/tests/test_repo_portfolio_integrity.py`](brain/tests/test_repo_portfolio_integrity.py)).
- **Security & Contribution Policies** ([`SECURITY.md`](SECURITY.md), [`CONTRIBUTING.md`](CONTRIBUTING.md)).

### Changed
- **Consolidated Hardware Assets into Clean English [`hardware/`](hardware/) Structure**: Unified `cad/`, `stl/`, `step/`, and `laser_cut/` with standardized English part names (`frame_left`, `frame_right`, `base_left_honeycomb`, `base_right_honeycomb`, `power_side_slider`, `power_button_plunger`, `acrylic_window_3mm`), removed triplicate STLs/STEPs and bulky generated HTML viewers, and refreshed all showcase renders in [`docs/images/`](docs/images/) with English technical overlays.
- **Zero-Warning Lint Hygiene & Clean Optional Dependencies** ([`brain/pyproject.toml`](brain/pyproject.toml)): Split optional `dev`, `voice`, and `cad` extras, added lazy PyTorch guards for lightweight CI test execution, resolved all `58+` Ruff warnings (`ruff check brain/` -> `0` errors), and parameterized workstation/host scripts ([`infra/brain_stack/`](infra/brain_stack/), [`SynapseWsClient.java`](android_hud/src/com/jarvis/hud/SynapseWsClient.java)).

---

## [5.0.0] - 2026-12-10

Autonomous 5-Agent Local AI Software Company & OpenGL HUD v3

### Added
- **PostgreSQL DevCompany State Machine & Self-Learning Lessons** ([`brain/memory/schema.sql`](brain/memory/schema.sql), [`brain/memory/hippocampus.py`](brain/memory/hippocampus.py)): Added `company_projects`, `company_missions`, `company_tasks`, and `pgvector` HNSW-indexed `engineering_lessons` tables so every QA auto-fix teaches future Architect and Coder runs.
- **5-Agent Local Orchestrator (`Architect → 2x Parallel Coders → 1.7B Analyst + QA Auto-Fix → Principal Reviewer → CEO Gate`)** ([`brain/company/orchestrator.py`](brain/company/orchestrator.py), [`brain/company/specs.py`](brain/company/specs.py), [`brain/company/prompts.py`](brain/company/prompts.py)):
  - Shares an immutable leading `RepoMap` + constitution prefix across roles (`cache_prompt: true`) to prevent KV-cache thrashing on dual-slot `Qwen3-Coder-30B-A3B`.
  - Schedules validated topological DAG waves concurrently across `--parallel 2` slots, compresses test/lint failures via `Qwen3-1.7B` (`port 8084`), loops QA auto-fix up to 4 rounds inside `--unshare-net` `bubblewrap`, runs Principal Reviewer audits (with 1 automatic revision cycle if blocking issues are found), and converges on a single Tier-1 `company_ceo_merge` approval gate.
- **DevCompany REST APIs, CLI & Live OpenGL HUD v3 (`versionCode=3`)** ([`brain/api/server.py`](brain/api/server.py), [`brain/api/protocol.py`](brain/api/protocol.py), [`brain/cli/jarvis_cli.py`](brain/cli/jarvis_cli.py), [`android_hud/src/com/jarvis/hud/MainActivity.java`](android_hud/src/com/jarvis/hud/MainActivity.java)): Added `/v1/company/projects`, `/v1/company/missions`, `/approve`, `/cancel`, `company.stage` SynapseBus broadcasts, and updated the `40 KB` OpenGL ES 2.0 Android HUD (`5.0-opengl`) to display live DevCompany department transitions at 60+ FPS.
- **Orchestrator Integration Suite & Live Offline E2E Verification** ([`brain/tests/test_company_orchestrator.py`](brain/tests/test_company_orchestrator.py)): Verified DAG cycle detection, parallel 2-slot coding, 1.7B failure compression + QA auto-fix, reviewer revision loop, CEO `--no-ff` merge, and a 100% offline (`ai_mode="local_only"`) multi-file engineering mission on `jarvis`.

---

## [4.6.0] - 2026-12-10

CodeIntel AST Engine & Isolated Worktree + Bubblewrap Verification Sandbox

### Added
- **Budgeted AST Code Intelligence Engine** ([`brain/company/code_intel.py`](brain/company/code_intel.py), [`brain/tools/code_intel_ops.py`](brain/tools/code_intel_ops.py)): Implemented token-budgeted `build_repo_map` (Python `ast` + structural JS/TS/Java/SQL symbol extraction ordered by import centrality), surgical `read_symbol`, and `ripgrep`-backed `search_code` as a Tier-0 read-only tool (`code_intel`) registered in `CortexRouter` and `PolicyEngine`.
- **Isolated Git Worktree & Unprivileged `bwrap --unshare-net` Test Sandbox** ([`brain/company/worktree_sandbox.py`](brain/company/worktree_sandbox.py), [`brain/security/bwrap_sandbox.py`](brain/security/bwrap_sandbox.py)): Added `WorktreeManager` with per-mission branch isolation (`jarvis/<id>-<slug>`), fuzzy-indentation `apply_file_ops` with immediate Python `ast.parse` syntax validation, network-disabled `bwrap` lint/test runner, unified diff collection, and clean `--no-ff` base branch merge.
- **Automated Static Analysis & Search Toolchain Setup** ([`infra/brain_stack/install_dev_toolchain.sh`](infra/brain_stack/install_dev_toolchain.sh)): Unprivileged installer for `ripgrep 14.1.1`, `ruff`, `mypy`, and `pytest-cov` on the workstation.
- **Automated Unit & Sandbox Enforcement Tests** ([`brain/tests/test_code_intel_and_worktree.py`](brain/tests/test_code_intel_and_worktree.py)): Verified AST `RepoMap`, symbol path-traversal guards, fuzzy block patching, `bwrap --unshare-net` host write/network isolation on Linux, and git worktree `--no-ff` merges.

---

## [4.5.0] - 2026-12-10

Dual-LLM Local Engineering Fleet & 13-Run Empirical Tournament

### Added
- **7-Dimension Reproducible LLM Benchmark Harness** ([`infra/brain_stack/bench_models.py`](infra/brain_stack/bench_models.py)): Automated evaluation suite scoring KV-cache speed (`B1`), executable `AsyncTaskDAG` generation (`B2`), security & logic bugfixing (`B3`), native tool calling (`B4`), architect JSON planning (`B5`), Turkish constrained reasoning (`B6`), and ~18K-token cross-file needle detection (`B7`).
- **Co-Resident Fast Reflex & Log-Compression Sidecar** ([`infra/brain_stack/systemd/jarvis-fast-llm.service`](infra/brain_stack/systemd/jarvis-fast-llm.service)): Always-on `Qwen3-1.7B-Q4_K_M` instance on Vulkan `port 8084` achieving `173.9 ms` cold TTFT and `17.75–18.45 tok/s`, powering `ExecutiveLoop.compress_text_fast()` and Gear-1 low-latency replies with seamless automatic fallback to the primary model ([`brain/tests/test_model_foundation.py`](brain/tests/test_model_foundation.py)).
- **Comprehensive Portfolio Documentation & Release Tooling**: Added [`README.md`](README.md), [`ROADMAP.md`](ROADMAP.md), [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/MODEL_BENCHMARK_REPORT.md`](docs/MODEL_BENCHMARK_REPORT.md), [`docs/ANDROID_OPENGL_HUD.md`](docs/ANDROID_OPENGL_HUD.md), [`docs/HARDWARE_AND_CASE.md`](docs/HARDWARE_AND_CASE.md), [`docs/VOICE_AND_BIOMETRICS.md`](docs/VOICE_AND_BIOMETRICS.md), [`.env.example`](.env.example), [`VERSION`](VERSION), and [`CHANGELOG.md`](CHANGELOG.md).

### Changed
- **Primary Engineering Brain Upgraded to `Qwen3-Coder-30B-A3B-Instruct-IQ4_XS`** ([`infra/brain_stack/systemd/jarvis-llm.service`](infra/brain_stack/systemd/jarvis-llm.service)): Crowned tournament winner (`35 / 35` score, `10.42–11.31 tok/s` generation, `100.37 tok/s` prompt eval) on `port 8081` with `--threads 6 --threads-batch 12 --ubatch-size 1024 --parallel 2 --kv-unified`.
- **Local-First Default Routing** ([`brain/config.py`](brain/config.py), [`brain/core/cortex_router.py`](brain/core/cortex_router.py)): Switched `BrainSettings.ai_mode` default to `"local_only"` so cloud bridges (`Antigravity` / `Gemini CLI`) remain strictly opt-in upon explicit user instruction.
- **APU Power, OS & PostgreSQL Tuning**: Tuned Ryzen 7 5825U `EPP=balance_performance` (`amdgpu DPM=auto`), Linux VM parameters (`vm.swappiness=15`, `vm.vfs_cache_pressure=50`), and PostgreSQL 16 `pgvector` memory buffers (`shared_buffers=512MB`, `effective_cache_size=4GB`, `work_mem=32MB`).
- **Unified Semantic Versioning**: Synchronized `4.5.0` across `VERSION`, [`brain/__init__.py`](brain/__init__.py), [`brain/pyproject.toml`](brain/pyproject.toml), [`brain/api/server.py`](brain/api/server.py), and `/health` endpoint with automated test verification.

### Security
- **Secrets Externalized**: Moved all runtime secrets and database passwords out of source defaults into host-only `/opt/jarvis/.env` (`0600`) with `.env.example` templates and strict `.gitignore` rules.

---

## [4.4.0] - 2026-12-10

Native OpenGL ES 2.0 Android Kiosk HUD (61 FPS)

### Added
- **Zero-WebView Native OpenGL ES 2.0 Android HUD** ([`android_hud/`](android_hud/), [`docs/ANDROID_OPENGL_HUD.md`](docs/ANDROID_OPENGL_HUD.md)): Pure Java + GLSL ES 1.00 kiosk APK (`40 KB`) rendering 10 concentric neural-core rings, a 3D Fibonacci sphere, orbit nodes, and a 48-bar polar spectrum in 4 batched draw calls—achieving `60.85 FPS`, `18.5 MB` PSS RAM, and `0.00%` janky frames on Mali-400 MP2.
- **Zero-Dependency RFC-6455 WebSocket Client & USB Plug-and-Play Daemon** ([`android_hud/src/com/jarvis/hud/SynapseWsClient.java`](android_hud/src/com/jarvis/hud/SynapseWsClient.java), [`infra/brain_stack/jarvis_hud_usb_watch.sh`](infra/brain_stack/jarvis_hud_usb_watch.sh)): Real-time `sys.lifecycle` boot/standby/shutdown animations over `adb reverse` + automatic APK upgrade watcher via `udev` and `systemd`.

---

## [4.0.0] - 2026-12-08

KV-Cache Prefix Engine, Streaming & Self-Learning Memory

### Added
- **Immutable KV-Cache Prompt Prefix Engine**: Achieved `91.8%+` KV-cache hit rate and `14.5x` turn-2 acceleration across multi-turn engineering sessions.
- **Real-Time `TOKEN_DELTA` Streaming & Self-Learning Playbooks** ([`brain/memory/hippocampus.py`](brain/memory/hippocampus.py)): Added semantic `knowledge_cache` and `procedural_playbooks` extraction alongside token-by-token HUD streaming.

### Security
- **Hardened Tier-0 Blocklist & LAN Zero-Trust Guard** ([`brain/security/policy_engine.py`](brain/security/policy_engine.py), [`brain/api/server.py`](brain/api/server.py)): Blocked sensitive host files (`.ssh`, `.gnupg`, `.env`, `.git-credentials`, `*token*`, `*secret*`, `/etc/shadow`) from reads and enforced LAN CIDR allowlisting + `X-Jarvis-Token` validation across HTTP and WebSocket endpoints.

---

## [2.0.0] - 2026-12-03

Offline Turkish Voice Engine & Speaker Biometrics

### Added
- **100% Offline Turkish Voice Pipeline** ([`brain/voice/`](brain/voice/), [`docs/VOICE_AND_BIOMETRICS.md`](docs/VOICE_AND_BIOMETRICS.md)): Integrated `openWakeWord`, `Silero VAD`, `faster-whisper-small`, `Piper` TTS, and full-duplex barge-in cancellation.
- **Acoustic Speaker Authentication**: Integrated `SpeechBrain ECAPA-TDNN` 192-dimensional cosine speaker verification to biometrically gate voice-triggered Tier-1/Tier-2 approvals.

---

## [1.0.0] - 2026-12-03

32 GB Vulkan Brain Core, Temporal Hippocampus & Zero-Trust Gatekeeper

### Added
- **Async Cognitive Brain & 3-Gear Deterministic Router** ([`brain/core/executive_loop.py`](brain/core/executive_loop.py), [`brain/core/cortex_router.py`](brain/core/cortex_router.py)): Python 3.12 ReAct orchestration with `<1 ms` deterministic routing and `SynapseBus` WebSocket event streaming.
- **3-Layer Temporal `pgvector` Hippocampus** ([`brain/memory/schema.sql`](brain/memory/schema.sql), [`brain/memory/embedder.py`](brain/memory/embedder.py)): Working, Episodic, and bi-temporal Knowledge Graph (`valid_from` / `valid_until` / `superseded_by`) backed by PostgreSQL 16 HNSW and local `bge-m3` embeddings.
- **Zero-Trust Gatekeeper & Kernel Sandbox** ([`brain/security/bwrap_sandbox.py`](brain/security/bwrap_sandbox.py), [`brain/security/policy_engine.py`](brain/security/policy_engine.py)): Read-only `bubblewrap` (`--ro-bind / /`) sandboxing for Tier-0 inspection, diff-gated Tier-1 writes, and 4-digit `HMAC-SHA256` challenge approvals for Tier-2 destructive actions.

---

## [0.1.0] - 2026-12-02

Hardware Conversion, Linux BIOS Flash & 3D Panoramic Wall Chassis

### Added
- **Motherboard Conversion & Vulkan Memory Unlock** ([`hardware/README.md`](hardware/README.md), [`infra/phase0_bootstrap.sh`](infra/phase0_bootstrap.sh), [`docs/HARDWARE_AND_CASE.md`](docs/HARDWARE_AND_CASE.md)): HP 89FC (`Ryzen 7 5825U`) conversion to a `32 GB DDR4-3200` headless server, UEFI capsule BIOS update (`F.19 -> F.23`) from Linux, and `amdgpu.gttsize=24576` (`24 GiB` Vulkan GTT) unlock.
- **Parametric PETG & Acrylic Wall Showcase Chassis** ([`hardware/cad/generate_showcase_case.py`](hardware/cad/generate_showcase_case.py), [`hardware/stl/`](hardware/stl/)): Full `build123d` CAD assembly, sliced `STL` / `STEP` parts, laser-cut `DXF` acrylic panel, and assembly guides.

---

[Unreleased]: https://github.com/cagritas/jarvis/compare/v5.0.1...HEAD
[5.0.1]: https://github.com/cagritas/jarvis/releases/tag/v5.0.1
[5.0.0]: https://github.com/cagritas/jarvis/releases/tag/v5.0.0
[4.6.0]: https://github.com/cagritas/jarvis/releases/tag/v4.6.0
[4.5.0]: https://github.com/cagritas/jarvis/releases/tag/v4.5.0
[4.4.0]: https://github.com/cagritas/jarvis/tree/v4.5.0/android_hud
[4.0.0]: https://github.com/cagritas/jarvis/tree/v4.5.0/brain
[2.0.0]: https://github.com/cagritas/jarvis/tree/v4.5.0/brain/voice
[1.0.0]: https://github.com/cagritas/jarvis/tree/v4.5.0/brain/security
[0.1.0]: https://github.com/cagritas/jarvis/tree/v5.0.1/hardware
