#!/usr/bin/env bash
# Runs every check for this repository locally by delegating to the one local CI command, `ci.py run --full`; the stages
# live in .orchestra/ci.json. CI runs only on manual dispatch, so this is the gate before a push.
# Usage: scripts/check.sh [--quick]
#   --quick  accepted for compatibility; every check is fast now, so it skips nothing.
# Exit 0 only when every stage that ran passed. A stage that cannot run here is listed as SKIPPED, never as passed.
set -u
cd "$(dirname "$0")/.."

if ! command -v python3.11 >/dev/null 2>&1; then
  echo "python3.11 is not on PATH: install Python 3.11, the oldest version Orchestra supports." >&2
  exit 2
fi

args=()
for a in "$@"; do [ "$a" = "--quick" ] || args+=("$a"); done
exec python3.11 plugins/orchestra/scripts/ci.py run --full ${args[@]+"${args[@]}"}
