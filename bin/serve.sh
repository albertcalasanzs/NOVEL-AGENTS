#!/usr/bin/env bash
# Start the quality-agents tool server.
set -euo pipefail
cd "$(dirname "$0")/.."
exec "$PWD/.venv/bin/python" -m uvicorn qagents.server.app:app \
  --host "${QA_HOST:-127.0.0.1}" --port "${QA_PORT:-8090}" \
  --timeout-keep-alive 120 --timeout-graceful-shutdown 10 --log-level info
