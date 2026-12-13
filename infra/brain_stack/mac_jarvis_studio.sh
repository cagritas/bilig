#!/usr/bin/env bash
set -euo pipefail

JARVIS_USER="${JARVIS_USER:-cagri}"
LAN_HOST="${JARVIS_LAN_HOST:-192.168.1.12}"
MDNS_HOST="${JARVIS_MDNS_HOST:-jarvis.local}"
ZT_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/jarvis/zt_host"
ZT_HOST="${JARVIS_ZT_HOST:-$(cat "$ZT_CONF" 2>/dev/null | tr -d '[:space:]' || true)}"

if ssh -o ConnectTimeout=2 -o BatchMode=yes "${JARVIS_USER}@${LAN_HOST}" true 2>/dev/null; then
  TARGET="$LAN_HOST"
elif ssh -o ConnectTimeout=2 -o BatchMode=yes "${JARVIS_USER}@${MDNS_HOST}" true 2>/dev/null; then
  TARGET="$MDNS_HOST"
elif [[ -n "$ZT_HOST" ]] && ssh -o ConnectTimeout=4 -o BatchMode=yes "${JARVIS_USER}@${ZT_HOST}" true 2>/dev/null; then
  TARGET="$ZT_HOST"
else
  echo "Error: Could not reach JARVIS over LAN (${LAN_HOST}), mDNS (${MDNS_HOST}), or ZeroTier (${ZT_HOST:-unset})." >&2
  exit 1
fi

STUDIO_URL="http://${TARGET}:8000/studio/"
if [[ "${1:-}" == "--hud-token" ]]; then
  TOKEN="$(ssh -o BatchMode=yes "${JARVIS_USER}@${TARGET}" "cat /opt/jarvis/.hud_token" | tr -d '[:space:]')"
  STUDIO_URL="http://${TARGET}:8000/studio/?token=${TOKEN}"
fi
echo "Opening JARVIS Studio: ${STUDIO_URL}"

if command -v open >/dev/null 2>&1; then
  open "$STUDIO_URL"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$STUDIO_URL"
else
  echo "Studio URL: $STUDIO_URL"
fi
