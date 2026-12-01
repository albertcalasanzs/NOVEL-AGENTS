#!/bin/bash
# Start the local tool server and open the configured Open WebUI.
QA="$(cd "$(dirname "$0")" && pwd)"
if "$QA/bin/stack.sh" up; then
  open "${QA_OWUI_URL:-http://127.0.0.1:8080}"
else
  printf '\nPress Return to close.\n'
  read -r _
  exit 1
fi
