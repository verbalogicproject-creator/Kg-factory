#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$ROOT_DIR/frontend/knowledge-graph-factory"

HOST="${HOST:-0.0.0.0}"
PORT="${PORT:-3000}"
SCREENSHOT_MODE=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --screenshot|--screenshots)
      SCREENSHOT_MODE=1
      shift
      ;;
    --host)
      HOST="${2:?Missing value for --host}"
      shift 2
      ;;
    --port)
      PORT="${2:?Missing value for --port}"
      shift 2
      ;;
    -h|--help)
      cat <<EOF
Usage: ./start-frontend.sh [--screenshot] [--host HOST] [--port PORT]

Options:
  --screenshot    Disable UI animations/transitions and print screenshot URLs.
  --host HOST     Vite host, default: ${HOST}
  --port PORT     Vite port, default: ${PORT}
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Run ./start-frontend.sh --help for usage." >&2
      exit 1
      ;;
  esac
done

if [[ "$SCREENSHOT_MODE" -eq 1 ]]; then
  export VITE_SCREENSHOT_MODE=1
fi

echo "Starting KG Factory frontend"
echo "  Frontend: $FRONTEND_DIR"
echo "  URL: http://$HOST:$PORT"
if [[ "$SCREENSHOT_MODE" -eq 1 ]]; then
  echo "  Screenshot URL: http://127.0.0.1:$PORT/?screenshot=1"
  if command -v ip >/dev/null 2>&1; then
    if DEVICE_ADDRS="$(ip -o -4 addr show scope global 2>/dev/null)"; then
      printf '%s\n' "$DEVICE_ADDRS" | awk -v port="$PORT" '{split($4, a, "/"); print "  Device URL: http://" a[1] ":" port "/?screenshot=1"}'
    fi
  fi
fi

cd "$FRONTEND_DIR"
exec npm run dev -- --host "$HOST" --port "$PORT"
