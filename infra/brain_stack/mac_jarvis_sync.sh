#!/usr/bin/env bash
set -euo pipefail

JARVIS_USER="${JARVIS_USER:-cagri}"
LAN_HOST="${JARVIS_LAN_HOST:-192.168.1.12}"
MDNS_HOST="${JARVIS_MDNS_HOST:-jarvis.local}"
ZT_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/jarvis/zt_host"
ZT_HOST="${JARVIS_ZT_HOST:-$(cat "$ZT_CONF" 2>/dev/null | tr -d '[:space:]' || true)}"

usage() {
  cat <<'USAGE'
Usage:
  mac_jarvis_sync.sh push <local_project_dir> [slug]   Sync a Mac project to JARVIS & register in Studio/DevCompany
  mac_jarvis_sync.sh pull <slug> <local_project_dir>   Pull verified files from JARVIS workspace back to Mac
USAGE
}

resolve_target() {
  if ssh -o ConnectTimeout=2 -o BatchMode=yes "${JARVIS_USER}@${LAN_HOST}" true 2>/dev/null; then
    echo "$LAN_HOST"
  elif ssh -o ConnectTimeout=2 -o BatchMode=yes "${JARVIS_USER}@${MDNS_HOST}" true 2>/dev/null; then
    echo "$MDNS_HOST"
  elif [[ -n "$ZT_HOST" ]] && ssh -o ConnectTimeout=4 -o BatchMode=yes "${JARVIS_USER}@${ZT_HOST}" true 2>/dev/null; then
    echo "$ZT_HOST"
  else
    echo "Error: Could not reach JARVIS host via LAN (${LAN_HOST}) or mDNS (${MDNS_HOST})." >&2
    exit 1
  fi
}

CMD="${1:-}"
case "$CMD" in
  push)
    LOCAL_DIR="${2:-}"
    if [[ -z "$LOCAL_DIR" ]] || [[ ! -d "$LOCAL_DIR" ]]; then
      usage
      exit 1
    fi
    ABS_LOCAL="$(cd "$LOCAL_DIR" && pwd)"
    DEFAULT_SLUG="$(basename "$ABS_LOCAL" | tr '[:upper:]' '[:lower:]' | tr -cs 'a-z0-9_-' '-' | sed 's/^-//;s/-$//')"
    SLUG="${3:-$DEFAULT_SLUG}"
    TARGET="$(resolve_target)"
    REMOTE_DIR="/opt/jarvis/workspaces/projects/${SLUG}"
    TOKEN="$(ssh -o BatchMode=yes "${JARVIS_USER}@${TARGET}" "cat /opt/jarvis/.hud_token" | tr -d '[:space:]')"

    ssh -o BatchMode=yes "${JARVIS_USER}@${TARGET}" "mkdir -p '${REMOTE_DIR}'"
    rsync -avz --delete \
      --exclude '.venv' \
      --exclude 'venv' \
      --exclude 'node_modules' \
      --exclude '__pycache__' \
      --exclude '.pytest_cache' \
      --exclude '.git/worktrees' \
      "${ABS_LOCAL}/" "${JARVIS_USER}@${TARGET}:${REMOTE_DIR}/"

    curl -fsS -X POST "http://${TARGET}:8000/v1/company/projects" \
      -H "Content-Type: application/json" \
      -H "X-Jarvis-Token: ${TOKEN}" \
      -d "{\"slug\":\"${SLUG}\",\"repo_path\":\"${REMOTE_DIR}\"}"
    echo ""
    echo "Synced & registered '${SLUG}' -> http://${TARGET}:8000/studio/"
    ;;
  pull)
    SLUG="${2:-}"
    LOCAL_DIR="${3:-}"
    if [[ -z "$SLUG" ]] || [[ -z "$LOCAL_DIR" ]]; then
      usage
      exit 1
    fi
    mkdir -p "$LOCAL_DIR"
    TARGET="$(resolve_target)"
    REMOTE_DIR="/opt/jarvis/workspaces/projects/${SLUG}"
    rsync -avz \
      --exclude '.venv' \
      --exclude 'venv' \
      --exclude 'node_modules' \
      --exclude '__pycache__' \
      --exclude '.git' \
      "${JARVIS_USER}@${TARGET}:${REMOTE_DIR}/" "${LOCAL_DIR%/}/"
    echo "Pulled '${SLUG}' back into ${LOCAL_DIR}"
    ;;
  *)
    usage
    exit 1
    ;;
esac
