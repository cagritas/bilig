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
  echo "Error: Could not reach JARVIS over LAN (${LAN_HOST}), mDNS (${MDNS_HOST}), or ZeroTier." >&2
  exit 1
fi

exec ssh -T -o BatchMode=yes "${JARVIS_USER}@${TARGET}" "/opt/jarvis/venv/bin/jarvis-mcp" "$@"
