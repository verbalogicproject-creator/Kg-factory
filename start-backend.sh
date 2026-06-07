#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"

# Default DB target: integrated-kg.db (graph + SAG superset) since cycle 14.
# The legacy master-kg.db is a SAG-only bootstrap file with no `nodes` table
# — pointing at it gives an empty graph canvas. backend/.env.local can still
# override via load_dotenv(override=True).
export DATABASE_PATH="${DATABASE_PATH:-$BACKEND_DIR/integrated-kg.db}"
export HOST="${HOST:-127.0.0.1}"
export PORT="${PORT:-8000}"
# RELOAD default flipped to false in the Termux-stability triage (June 2026).
# uvicorn's reload forks a watcher + worker pair and re-imports the full app on
# every file change. On a phone running proot PG + ONNX, each fork duplicates
# ~150MB of state → OOM. Use `--reload` opt-in for active TypeScript/Python edit
# sessions; otherwise stay single-process.
export RELOAD="${RELOAD:-false}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --embedding-provider)
      export KG_EMBEDDING_PROVIDER="${2:?Missing value for --embedding-provider}"
      shift 2
      ;;
    --gguf-bge)
      export KG_EMBEDDING_PROVIDER="gguf_bge"
      export KG_GGUF_BGE_EMBED_URL="${KG_GGUF_BGE_EMBED_URL:-http://127.0.0.1:18181/embedding}"
      shift
      ;;
    --gguf-qwen)
      export KG_EMBEDDING_PROVIDER="gguf_qwen"
      export KG_GGUF_QWEN_EMBED_URL="${KG_GGUF_QWEN_EMBED_URL:-http://127.0.0.1:18182/embedding}"
      shift
      ;;
    --reload)
      export RELOAD="true"
      shift
      ;;
    -h|--help)
      cat <<EOF
Usage: ./start-backend.sh [--embedding-provider ID] [--gguf-bge|--gguf-qwen] [--reload]

Options:
  --embedding-provider ID  Select RAG embedder, e.g. onnx_minilm, gguf_bge, gguf_qwen.
  --gguf-bge               Use BGE GGUF at http://127.0.0.1:18181/embedding.
  --gguf-qwen              Use Qwen GGUF at http://127.0.0.1:18182/embedding.
  --reload                 Enable uvicorn auto-reload (dev edit loop only;
                           heavy on Termux because it duplicates worker state).
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Run ./start-backend.sh --help for usage." >&2
      exit 1
      ;;
  esac
done

echo "Starting KG Factory backend"
echo "  Backend: $BACKEND_DIR"
echo "  Database: $DATABASE_PATH"
echo "  URL: http://$HOST:$PORT"
echo "  Embeddings: ${KG_EMBEDDING_PROVIDER:-onnx_minilm}"

# ─── Pre-flight: catch the empty-canvas trap before uvicorn starts ──
# Only matters when the resolved backend will be SQLite. We can't probe
# KG_PERSISTENCE_BACKEND for the resolved value without invoking Python,
# so we run the check whenever the SQLite path is reachable at all.
if [[ "${KG_PERSISTENCE_BACKEND:-}" != "postgres" ]]; then
  if [[ ! -f "$DATABASE_PATH" ]]; then
    cat >&2 <<EOF
ERROR: DATABASE_PATH=$DATABASE_PATH does not exist.

This usually means the data file didn't follow a merge from a sister
worktree (.db files are gitignored). See docs/plans/post-sag-merge.md
for the cp + .env.local fix.

Override the default with: DATABASE_PATH=<your-file> ./start-backend.sh
Or set KG_PERSISTENCE_BACKEND=postgres if you don't need SQLite.
EOF
    exit 1
  fi
  if command -v sqlite3 >/dev/null 2>&1; then
    if ! sqlite3 "$DATABASE_PATH" "SELECT 1 FROM nodes LIMIT 1;" >/dev/null 2>&1; then
      cat >&2 <<EOF
ERROR: $DATABASE_PATH has no readable 'nodes' table.

The default DATABASE_PATH is integrated-kg.db (graph + SAG superset).
master-kg.db is a SAG-only bootstrap file and will paint an empty canvas.

Fix one of these:
  * Copy your data DB: cp ~/kg-factory-sag/backend/integrated-kg.db \\
      $BACKEND_DIR/integrated-kg.db
  * Or run on Postgres: KG_PERSISTENCE_BACKEND=postgres ./start-backend.sh
  * Full checklist: docs/plans/post-sag-merge.md
EOF
      exit 1
    fi
  fi
fi

cd "$BACKEND_DIR"
exec python3 main.py
