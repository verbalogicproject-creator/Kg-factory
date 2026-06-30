#!/usr/bin/env bash
# Re-run the ngf-kernel-kinds ingest. Idempotent (content_hash-keyed).
# Run after authoring new KIND specs in ~/ngf-kernel/kinds/.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 ingest.py "$@"
