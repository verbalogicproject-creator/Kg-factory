#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LLAMA_SERVER="${LLAMA_SERVER:-/data/data/com.termux/files/home/llama.cpp/build/bin/llama-server}"
HOST="${HOST:-127.0.0.1}"
THREADS="${THREADS:-4}"
CTX_SIZE="${CTX_SIZE:-2048}"
CACHE_RAM_MIB="${CACHE_RAM_MIB:-256}"
GPU_LAYERS="${GPU_LAYERS:-auto}"
MODEL_ID=""

usage() {
  cat <<EOF
Usage: ./start-gguf-embeddings.sh --bge|--qwen [--port PORT]

Starts a resident llama-server embedding service for KG Factory.

Options:
  --bge        BGE large GGUF, mean pooling, default port 18181.
  --qwen       Qwen3 embedding GGUF, last pooling, default port 18182.
  --port PORT  Override service port.

Backend examples:
  ./start-backend.sh --gguf-bge
  ./start-backend.sh --gguf-qwen
EOF
}

PORT=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --bge)
      MODEL_ID="bge"
      shift
      ;;
    --qwen)
      MODEL_ID="qwen"
      shift
      ;;
    --port)
      PORT="${2:?Missing value for --port}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

case "$MODEL_ID" in
  bge)
    MODEL_PATH="$ROOT_DIR/models/gguf/bge-large/bge-large-en-v1.5.Q4_K_M.gguf"
    PORT="${PORT:-18181}"
    POOLING="mean"
    ENV_NAME="KG_GGUF_BGE_EMBED_URL"
    PROVIDER="gguf_bge"
    ;;
  qwen)
    MODEL_PATH="$ROOT_DIR/models/gguf/qwen/Qwen3-Embedding-0.6B-Q4_K_M.gguf"
    PORT="${PORT:-18182}"
    POOLING="last"
    ENV_NAME="KG_GGUF_QWEN_EMBED_URL"
    PROVIDER="gguf_qwen"
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac

if [[ ! -x "$LLAMA_SERVER" ]]; then
  echo "llama-server not found or not executable: $LLAMA_SERVER" >&2
  exit 1
fi

if [[ ! -f "$MODEL_PATH" ]]; then
  echo "Model not found: $MODEL_PATH" >&2
  exit 1
fi

echo "Starting KG Factory GGUF embedding service"
echo "  Provider: $PROVIDER"
echo "  Model: $MODEL_PATH"
echo "  URL: http://$HOST:$PORT/embedding"
echo "  Backend env: $ENV_NAME=http://127.0.0.1:$PORT/embedding KG_EMBEDDING_PROVIDER=$PROVIDER"

exec "$LLAMA_SERVER" \
  --model "$MODEL_PATH" \
  --embedding \
  --pooling "$POOLING" \
  --host "$HOST" \
  --port "$PORT" \
  -ngl "$GPU_LAYERS" \
  -t "$THREADS" \
  --ctx-size "$CTX_SIZE" \
  -b "$CTX_SIZE" \
  -ub "$CTX_SIZE" \
  --cache-ram "$CACHE_RAM_MIB"
