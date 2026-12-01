#!/usr/bin/env bash
# Start Open WebUI wired to the local model, SearXNG and the quality-agents tools.
#
# Search settings and the tool-server registration live in the Open WebUI DB
# (they are PersistentConfig — env only seeds them on first boot), so they are NOT
# repeated here. What IS here is the config that only exists as env.
set -euo pipefail

OWUI_BIN="${OWUI_BIN:-open-webui}"

export DATA_DIR="${QA_OWUI_DATA:-$HOME/open-webui-data}"
export OPENAI_API_BASE_URLS="${QA_LLM_BASE_URL:-http://127.0.0.1:8000/v1}"
key_file="${QA_LLM_API_KEY_FILE:-$HOME/.mtplx/api-key}"
if [ -n "${QA_LLM_API_KEY:-}" ]; then
  OPENAI_API_KEYS="$QA_LLM_API_KEY"
elif [ -r "$key_file" ]; then
  OPENAI_API_KEYS="$(<"$key_file")"
else
  OPENAI_API_KEYS=local
fi
export OPENAI_API_KEYS
export ENABLE_OLLAMA_API=False

# Default is 300s, inherited from AIOHTTP_CLIENT_TIMEOUT. deep_research legitimately
# runs for several minutes, and a timeout mid-run wastes the whole thing.
export AIOHTTP_CLIENT_TIMEOUT_TOOL_SERVER=2400
# The tool LIST handshake is separate and short; 10s is tight for a cold server.
export AIOHTTP_CLIENT_TIMEOUT_TOOL_SERVER_DATA=30

exec "$OWUI_BIN" serve --host 127.0.0.1 --port "${OWUI_PORT:-8080}"
