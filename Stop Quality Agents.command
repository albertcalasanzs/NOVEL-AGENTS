#!/bin/bash
# Stop the tool server started by this checkout.
QA="$(cd "$(dirname "$0")" && pwd)"
exec "$QA/bin/stack.sh" down
