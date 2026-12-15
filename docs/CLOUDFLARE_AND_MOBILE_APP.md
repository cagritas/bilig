# BILIG Cloudflare Tunnel, Public Showcase & Mobile BYOS App Guide

BILIG separates public project presentation from zero-trust AI access so self-hosters can safely expose a subdomain (for example `https://bilig.example.com`) without exposing local hardware terminals or unauthenticated LLM endpoints.

## 1. Public Showcase + Zero-Trust Tunnel Architecture

```
Internet Client ──HTTPS──▶ Cloudflare Edge ──Cloudflared (127.0.0.1)──▶ FastAPI (:8000)
                                                                          │
   ├─ GET / & /showcase/* ────────────────────▶ Bilingual Open-Source Showcase Portal (Public)
   ├─ GET /v1/discovery ──────────────────────▶ BYOS Capabilities Descriptor (Public)
   ├─ GET /studio or /hud (proxied) ──────────▶ 307 Redirect to / (Studio) or 403 (HUD)
   ├─ POST /v1/auth/register (proxied) ───────▶ Requires Server Invite Key (blg-...) + Rate Limit
   └─ /v1/* & /ws/synapse ────────────────────▶ Proxy headers strip loopback trust; jvs1 token required
```

### Key Security Rules
1. **No Implicit Loopback Admin over Proxy:** When any proxy header (`CF-Connecting-IP`, `CF-Ray`, `X-Forwarded-For`, `X-Real-IP`, `Forwarded`) is present, loopback (`127.0.0.1`) requests never fall back to local admin privilege.
2. **Cryptographic Server Invite Key (`/opt/jarvis/.invite_key`):** Auto-generated (`blg-...`, mode `0600`) on boot. Proxied registration fails with `403` without it, and admins can rotate it live from `/studio → Settings → Mobile Pairing` or inside the mobile **Operator** tab.
3. **Host Allowlist (Optional):** Configure `JARVIS_ALLOWED_PUBLIC_HOSTS=["bilig.example.com"]` to reject spoofed `Host` headers.

## 2. Turnkey Cloudflare Tunnel Setup

Run the parameterized installer on your Linux host with your own domain:

```bash
./infra/brain_stack/setup_cloudflare_tunnel.sh bilig.example.com bilig-node
```

The script:
1. Installs `cloudflared` under `/opt/jarvis/bin/cloudflared`.
2. Completes `cloudflared tunnel login` (Cloudflare browser OAuth, skipped if `~/.cloudflared/cert.pem` exists).
3. Creates the named tunnel and routes DNS (`bilig.example.com`).
4. Writes `/opt/jarvis/cloudflared/config.yml`, updates `JARVIS_PUBLIC_BASE_URL` / `JARVIS_ALLOWED_PUBLIC_HOSTS` in `/opt/jarvis/.env`, and installs [`infra/brain_stack/systemd/bilig-tunnel.service`](../infra/brain_stack/systemd/bilig-tunnel.service).

## 3. Flutter Mobile & macOS BYOS App (`mobile/`)

The cross-platform Flutter app (`run.cagri.bilig`, display name **`BILIG`**) targets **iOS**, **macOS**, and **Android** with a pure **Bring-Your-Own-Server (BYOS)** flow:

- **Zero hardcoded domains:** Any self-hoster enters their server URL and optional Server Invite Key (`blg-...`), or opens a `bilig://connect?url=...&invite=...` deep link.
- **Native Keystore:** Tokens and server profiles persist via `MethodChannel("run.cagri.bilig/keystore")` backed by Apple Keychain (`Security` framework) on iOS/macOS and private app storage on Android.
- **Role-Aware Workspace:**
  - `user` accounts get a clean Gemini-style streaming chat workspace (`Auto` / `Fast 1.7B` / `Deep Research`), 5 themes, TR/EN language switching, and App Store Guideline 5.1.1(v) **Delete My Account** (`DELETE /v1/auth/me`).
  - `admin` accounts unlock the **Komuta (Operator)** tab with live APU telemetry, 1-on-1 chat with all 7 specialists (`KURGU`, `ETKIN`, `OCAK`, `KESKIN`, `KALKAN`, `ULAK`, `ALTAN`), remote CEO Merge approvals, User Analytics, and Invite Key rotation.
- **Offline Demo Mode:** Includes an on-device simulated showcase mode accessible without a server for App Store review and instant UX testing.

### Local Build & Test Commands

```bash
cd mobile
flutter test
flutter build macos --release
flutter build ios --no-codesign
```

To distribute on iOS / macOS App Store Connect, open `mobile/ios/Runner.xcworkspace` or `mobile/macos/Runner.xcworkspace` in Xcode, select your Apple Developer Signing Team, and run **Product → Archive**.
