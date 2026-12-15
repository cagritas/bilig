#!/usr/bin/env bash
# Turnkey parameterized Cloudflare Tunnel setup for BILIG Sovereign AI.
# Usage:
#   ./setup_cloudflare_tunnel.sh <your-subdomain.example.com> [tunnel-name]
# Examples:
#   ./setup_cloudflare_tunnel.sh bilig.example.com bilig-node

set -euo pipefail

DOMAIN="${1:-${BILIG_DOMAIN:-}}"
TUNNEL_NAME="${2:-${BILIG_TUNNEL_NAME:-bilig-node}}"
LOCAL_PORT="${BILIG_PORT:-8000}"
CLOUDFLARED_BIN="/opt/jarvis/bin/cloudflared"
CF_DIR="/opt/jarvis/cloudflared"
CF_STATE_DIR="${HOME}/.cloudflared"

if [[ -z "${DOMAIN}" ]]; then
  echo "Usage: $0 <public-hostname> [tunnel-name]"
  echo "Example: $0 bilig.example.com bilig-node"
  exit 1
fi

ARCH="$(uname -m)"
case "${ARCH}" in
  x86_64) CF_ARCH="amd64" ;;
  aarch64|arm64) CF_ARCH="arm64" ;;
  *) echo "Unsupported CPU architecture: ${ARCH}"; exit 1 ;;
esac

mkdir -p /opt/jarvis/bin "${CF_DIR}" "${CF_STATE_DIR}"

if [[ ! -x "${CLOUDFLARED_BIN}" ]]; then
  echo "[1/5] Downloading cloudflared-linux-${CF_ARCH} to ${CLOUDFLARED_BIN}..."
  curl -fsSL "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${CF_ARCH}" -o "${CLOUDFLARED_BIN}.tmp"
  mv "${CLOUDFLARED_BIN}.tmp" "${CLOUDFLARED_BIN}"
  chmod 0755 "${CLOUDFLARED_BIN}"
else
  echo "[1/5] cloudflared already installed: $("${CLOUDFLARED_BIN}" --version)"
fi

if [[ ! -f "${CF_STATE_DIR}/cert.pem" ]]; then
  echo "[2/5] Cloudflare OAuth login required (cert.pem not found)."
  echo "      Opening browser/URL login flow — authorize your domain (${DOMAIN}):"
  "${CLOUDFLARED_BIN}" tunnel login
else
  echo "[2/5] Found existing Cloudflare origin certificate (${CF_STATE_DIR}/cert.pem)."
fi

echo "[3/5] Ensuring tunnel '${TUNNEL_NAME}' exists and routing DNS '${DOMAIN}'..."
if ! "${CLOUDFLARED_BIN}" tunnel list | grep -qw "${TUNNEL_NAME}"; then
  "${CLOUDFLARED_BIN}" tunnel create "${TUNNEL_NAME}"
fi

TUNNEL_UUID="$("${CLOUDFLARED_BIN}" tunnel list --output json | python3 -c "import json,sys; data=json.load(sys.stdin); print(next((t['id'] for t in data if t.get('name')=='${TUNNEL_NAME}'), ''))")"
if [[ -z "${TUNNEL_UUID}" ]]; then
  echo "Failed to resolve Tunnel UUID for ${TUNNEL_NAME}"
  exit 1
fi

"${CLOUDFLARED_BIN}" tunnel route dns "${TUNNEL_NAME}" "${DOMAIN}" || true

CRED_FILE="${CF_STATE_DIR}/${TUNNEL_UUID}.json"
if [[ ! -f "${CRED_FILE}" ]]; then
  echo "Warning: Credentials JSON not found at ${CRED_FILE}."
fi

echo "[4/5] Writing ${CF_DIR}/config.yml..."
cat > "${CF_DIR}/config.yml" <<EOF
tunnel: ${TUNNEL_UUID}
credentials-file: ${CRED_FILE}

ingress:
  - hostname: ${DOMAIN}
    service: http://127.0.0.1:${LOCAL_PORT}
    originRequest:
      noTLSVerify: true
      connectTimeout: 10s
  - service: http_status:404
EOF

"${CLOUDFLARED_BIN}" tunnel --config "${CF_DIR}/config.yml" ingress validate </dev/null

echo "[5/5] Updating /opt/jarvis/.env and installing systemd service..."
ENV_FILE="/opt/jarvis/.env"
touch "${ENV_FILE}"
python3 - <<PYEOF
from pathlib import Path
env_path = Path("${ENV_FILE}")
lines = env_path.read_text(encoding="utf-8").splitlines()
updates = {
    "JARVIS_PUBLIC_BASE_URL": "https://${DOMAIN}",
    "JARVIS_ALLOWED_PUBLIC_HOSTS": '["${DOMAIN}"]',
}
seen = set()
out = []
for line in lines:
    key = line.split("=", 1)[0].strip() if "=" in line else ""
    if key in updates:
        out.append(f"{key}={updates[key]}")
        seen.add(key)
    else:
        out.append(line)
for k, v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")
env_path.write_text("\n".join(out) + "\n", encoding="utf-8")
PYEOF

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
UNIT_SRC="${SCRIPT_DIR}/systemd/bilig-tunnel.service"
USER_NAME="$(id -un)"
STARTED_METHOD="none"
if command -v systemctl >/dev/null 2>&1 && [[ -f "${UNIT_SRC}" ]] && { sudo -n true 2>/dev/null || [[ "${EUID}" -eq 0 ]]; }; then
  sudo cp "${UNIT_SRC}" /etc/systemd/system/bilig-tunnel.service
  sudo systemctl daemon-reload
  sudo systemctl enable --now bilig-tunnel.service
  STARTED_METHOD="systemd"
  echo "Service bilig-tunnel.service enabled and started."
else
  # Non-root fallback: start background tunnel daemon + idempotent user crontab watchdog
  if ! pgrep -u "${USER_NAME}" -x cloudflared >/dev/null 2>&1; then
    nohup "${CLOUDFLARED_BIN}" tunnel --config "${CF_DIR}/config.yml" run >> "${CF_DIR}/tunnel.log" 2>&1 </dev/null &
    STARTED_METHOD="background"
    echo "Started cloudflared tunnel in background (log: ${CF_DIR}/tunnel.log)."
  else
    STARTED_METHOD="background-existing"
    echo "cloudflared daemon already running."
  fi
  if command -v crontab >/dev/null 2>&1; then
    WATCHDOG_CMD="pgrep -u ${USER_NAME} -x cloudflared >/dev/null || nohup ${CLOUDFLARED_BIN} tunnel --config ${CF_DIR}/config.yml run >> ${CF_DIR}/tunnel.log 2>&1 </dev/null &"
    (
      (crontab -l 2>/dev/null || true) | { grep -v "bilig-tunnel-watchdog" || true; }
      echo "@reboot ${CLOUDFLARED_BIN} tunnel --config ${CF_DIR}/config.yml run >> ${CF_DIR}/tunnel.log 2>&1 # bilig-tunnel-watchdog"
      echo "* * * * * ${WATCHDOG_CMD} # bilig-tunnel-watchdog"
    ) | crontab -
    echo "Installed user crontab watchdog for crash/reboot persistence."
  fi
  if [[ -f "${UNIT_SRC}" ]]; then
    echo "Optional systemd install (requires sudo):"
    echo "  sudo cp ${UNIT_SRC} /etc/systemd/system/bilig-tunnel.service && sudo systemctl daemon-reload && sudo systemctl enable --now bilig-tunnel.service"
  fi
fi

echo ""
echo "========================================================="
echo " BILIG Cloudflare Tunnel configured for https://${DOMAIN}"
echo " Showcase Portal : https://${DOMAIN}/"
echo " Studio / LAN UI : Locked on tunnel (local LAN only)"
if [[ -f /opt/jarvis/.invite_key ]]; then
  echo " Invite Key      : $(cat /opt/jarvis/.invite_key)"
fi
echo "========================================================="
