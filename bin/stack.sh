#!/usr/bin/env bash
# Manage the tool server for this checkout.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
QA="$(dirname "$HERE")"
PID_FILE="$QA/var/server.pid"
LOG="$QA/var/server.log"

running() {
  [ -s "$PID_FILE" ] || return 1
  read -r pid < "$PID_FILE" || return 1
  [[ "$pid" =~ ^[1-9][0-9]*$ ]] || return 1
  local command
  command="$(ps -ww -p "$pid" -o command=)" || return 1
  [[ "$command" == "$QA/.venv/bin/python -m uvicorn qagents.server.app:app "* ]]
}

up() {
  if running; then
    printf 'Novel Agents tools already running (PID %s).\n' "$pid"
    return
  fi
  if [ ! -x "$QA/.venv/bin/python" ]; then
    printf 'Missing .venv. Follow the setup steps in README.md.\n' >&2
    return 1
  fi
  mkdir -p "$QA/var"
  nohup "$HERE/serve.sh" </dev/null >"$LOG" 2>&1 &
  local child="$!"
  printf '%s\n' "$child" > "$PID_FILE"
  local url="http://${QA_HOST:-127.0.0.1}:${QA_PORT:-8090}"
  local attempt
  for ((attempt=0; attempt<30; attempt++)); do
    kill -0 "$child" 2>/dev/null || break
    if curl -fsS --max-time 1 "$url/openapi.json" 2>/dev/null | grep -F '"title":"Novel Agents"' >/dev/null; then
      printf 'Novel Agents tools ready at %s.\n' "$url"
      return
    fi
    sleep 1
  done
  printf 'Tool server did not become ready. See %s.\n' "$LOG" >&2
  return 1
}

down() {
  if running; then
    kill "$pid" || return 1
    local attempt
    for ((attempt=0; attempt<20; attempt++)); do
      if ! running; then
        rm -f "$PID_FILE"
        printf 'Novel Agents tools stopped.\n'
        return
      fi
      sleep 1
    done
    printf 'Tool server is still shutting down. See %s.\n' "$LOG" >&2
    return 1
  fi
  rm -f "$PID_FILE"
  printf 'No tool server started by this checkout is running.\n'
}

case "${1:-status}" in
  up) up ;;
  down) down ;;
  restart) down; up ;;
  status)
    if running; then
      printf 'Novel Agents tools running (PID %s).\n' "$pid"
    else
      printf 'No tool server started by this checkout is running.\n'
    fi
    ;;
  *) printf 'Usage: %s up|down|restart|status\n' "$0" >&2; exit 2 ;;
esac
