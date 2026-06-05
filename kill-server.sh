#!/usr/bin/env bash
# kill-server.sh — surgically kill the KG Factory backend.
#
# Matches python3 main.py processes whose working directory is this
# worktree's backend/ dir. Falls back to whoever holds port 8000
# (the default in start-backend.sh) if no CWD match found.
#
# Sends SIGTERM, waits 2s, then SIGKILL stragglers. Excludes the
# shell that ran this script so we never kill our own parent.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
PORT="${PORT:-8000}"
DRY_RUN=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--dry-run) DRY_RUN=true; shift;;
    -h|--help)
      cat <<EOF
Usage: $(basename "$0") [-n|--dry-run]

Kills the KG Factory backend (python3 main.py rooted in this worktree
or whoever holds tcp port \$PORT, default 8000).

Options:
  -n, --dry-run   Print what would be killed; send no signals.
  -h, --help      Show this help.

Environment:
  PORT            Backend port to inspect (default: 8000).
EOF
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done

SELF_PID=$$
PARENT_PID=$(ps -o ppid= -p "$SELF_PID" 2>/dev/null | tr -d ' ' || true)

# Step 1: pattern match on python(3)? main.py
mapfile -t CANDIDATES < <(pgrep -f "python3? main.py" 2>/dev/null || true)

# Step 2: filter to those whose CWD is under this worktree's backend dir
KEEP_PIDS=()
for PID in "${CANDIDATES[@]}"; do
  [[ "$PID" == "$SELF_PID" || "$PID" == "$PARENT_PID" ]] && continue
  CWD=$(readlink "/proc/$PID/cwd" 2>/dev/null || true)
  if [[ -z "$CWD" || "$CWD" == "$BACKEND_DIR"* ]]; then
    KEEP_PIDS+=("$PID")
  fi
done

# Step 3: if nothing matched, fall back to whoever holds the port
if [[ ${#KEEP_PIDS[@]} -eq 0 ]]; then
  PORT_PIDS=$(fuser -n tcp "$PORT" 2>/dev/null | tr -s '[:space:]' '\n' \
              | grep -E '^[0-9]+$' || true)
  for PID in $PORT_PIDS; do
    [[ "$PID" == "$SELF_PID" || "$PID" == "$PARENT_PID" ]] && continue
    KEEP_PIDS+=("$PID")
  done
fi

if [[ ${#KEEP_PIDS[@]} -eq 0 ]]; then
  echo "No KG Factory backend process found (checked main.py pattern + tcp port $PORT)."
  exit 0
fi

echo "Matched backend PIDs:"
for PID in "${KEEP_PIDS[@]}"; do
  ps -p "$PID" -o pid=,cmd= 2>/dev/null || echo "  $PID (gone)"
done

if $DRY_RUN; then
  echo "[dry-run] would kill: ${KEEP_PIDS[*]}"
  exit 0
fi

echo "Sending SIGTERM..."
kill -TERM "${KEEP_PIDS[@]}" 2>/dev/null || true
sleep 2

LEFT=()
for PID in "${KEEP_PIDS[@]}"; do
  if kill -0 "$PID" 2>/dev/null; then
    LEFT+=("$PID")
  fi
done

if [[ ${#LEFT[@]} -gt 0 ]]; then
  echo "Stragglers — SIGKILL: ${LEFT[*]}"
  kill -KILL "${LEFT[@]}" 2>/dev/null || true
fi

echo "Done."
