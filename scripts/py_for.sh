#!/bin/sh
# Usage: scripts/py_for.sh 3.13 ARGS...  runs ARGS with that Python: python3.13 on PATH, else the one `uv python find 3.13` names.
# With neither it prints SKIPPED and exits 0, as the old scripts/check.sh did. The .orchestra stage and its narrowed command both call it.
v=$1; shift
py=$(command -v "python$v" || true)
if [ -z "$py" ] && command -v uv >/dev/null 2>&1; then py=$(uv python find "$v" 2>/dev/null || true); fi
if [ -z "$py" ]; then echo "SKIPPED: python$v is not on PATH and uv cannot find it"; exit 0; fi
exec "$py" "$@"
