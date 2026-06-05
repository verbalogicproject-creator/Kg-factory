#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"

export DATABASE_PATH="${DATABASE_PATH:-$BACKEND_DIR/master-kg.db}"
export HOST="${HOST:-127.0.0.1}"
export PORT="${PORT:-8000}"
export RELOAD="${RELOAD:-true}"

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
    -h|--help)
      cat <<EOF
Usage: ./start-backend.sh [--embedding-provider ID] [--gguf-bge|--gguf-qwen]

Options:
  --embedding-provider ID  Select RAG embedder, e.g. onnx_minilm, gguf_bge, gguf_qwen.
  --gguf-bge               Use BGE GGUF at http://127.0.0.1:18181/embedding.
  --gguf-qwen              Use Qwen GGUF at http://127.0.0.1:18182/embedding.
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

cd "$BACKEND_DIR"
exec python3 main.py
