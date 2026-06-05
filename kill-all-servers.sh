#!/usr/bin/env bash
# kill-all-servers.sh — kill every dev / background HTTP server that
# KG Factory may have spawned. Use when the workspace has accumulated
# zombies and you want a clean slate.
#
# Targets:
#   - KG Factory backend     (default port 8000)
#   - Vite frontend dev      (default port 3000)
#   - GGUF embedding runtime (default ports 18181, 18182)
#   - Any obvious orphans matching uvicorn / llama-server / vite
#
# Detection: union of port-holders (via fuser) and command-line
# pattern matches (via pgrep -f). Deduplicated. Self/parent shell
# excluded so the script cannot kill its own session.

set -euo pipefail

DRY_RUN=false

while [[ $# -gt 0 ]]; do
  case "$1" in
    -n|--dry-run) DRY_RUN=true; shift;;
    -h|--help)
      cat <<EOF
Usage: $(basename "$0") [-n|--dry-run]

Kills all KG Factory dev/background servers: backend, frontend dev,
and GGUF embedding runtimes. Idempotent.

Options:
  -n, --dry-run   Print what would be killed; send no signals.
  -h, --help      Show this help.
EOF
      exit 0
      ;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done

# Known listening ports
PORTS=(3000 8000 18181 18182)

# Command-line patterns to catch zombies whose port has been recycled
PATTERNS=(
  "python3? main.py"
  "uvicorn"
  "llama-server"
  "node node_modules/vite/bin/vite"
  "vite"
)

SELF_PID=$$
PARENT_PID=$(ps -o ppid= -p "$SELF_PID" 2>/dev/null | tr -d ' ' || true)

ALL_PIDS=()

# Port-based detection
for PORT in "${PORTS[@]}"; do
  PORT_PIDS=$(fuser -n tcp "$PORT" 2>/dev/null \
              | tr -s '[:space:]' '\n' | grep -E '^[0-9]+$' || true)
  for PID in $PORT_PIDS; do
    ALL_PIDS+=("$PID")
    echo "Port $PORT held by PID $PID"
  done
done

# Pattern-based detection
for PAT in "${PATTERNS[@]}"; do
  PAT_PIDS=$(pgrep -f "$PAT" 2>/dev/null || true)
  for PID in $PAT_PIDS; do
    ALL_PIDS+=("$PID")
  done
done

# Deduplicate + exclude self / parent
mapfile -t UNIQ_PIDS < <(printf '%s\n' "${ALL_PIDS[@]}" | sort -u)
KEEP_PIDS=()
for PID in "${UNIQ_PIDS[@]}"; do
  [[ -z "$PID" || "$PID" == "$SELF_PID" || "$PID" == "$PARENT_PID" ]] && continue
  KEEP_PIDS+=("$PID")
done

if [[ ${#KEEP_PIDS[@]} -eq 0 ]]; then
  echo "No matching servers found. Clean state."
  exit 0
fi

echo
echo "Found ${#KEEP_PIDS[@]} candidate(s):"
for PID in "${KEEP_PIDS[@]}"; do
  ps -p "$PID" -o pid=,cmd= 2>/dev/null || echo "  $PID (gone)"
done

if $DRY_RUN; then
  echo "[dry-run] would kill: ${KEEP_PIDS[*]}"
  exit 0
fi

echo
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
