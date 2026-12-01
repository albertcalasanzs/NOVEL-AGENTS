#!/usr/bin/env bash
# Control the SearXNG container.  usage: searxng.sh up|down|restart|logs|probe
set -euo pipefail
cd "$(dirname "$0")/../search"
case "${1:-up}" in
  up)      docker compose up -d ;;
  down)    docker compose down ;;
  restart) docker compose restart ;;
  logs)    docker compose logs -f --tail=100 ;;
  probe)   exec ../.venv/bin/python ../bin/probe-engines.py ;;
  *)       echo "usage: $0 up|down|restart|logs|probe" >&2; exit 2 ;;
esac
