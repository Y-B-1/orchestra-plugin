#!/bin/sh
# Usage: scripts/py_for.sh 3.13 ARGS...  runs ARGS with that Python: python3.13 on PATH, else the one `uv python find 3.13` names.
# With neither it exits 1; the .orchestra stage requires `scripts/py_for.sh 3.13 -c pass`, so ci.py then records the stage as skipped.
v=$1; shift
py=$(command -v "python$v" || true)
if [ -z "$py" ] && command -v uv >/dev/null 2>&1; then py=$(uv python find "$v" 2>/dev/null || true); fi
if [ -z "$py" ]; then echo "python$v not found: it is not on PATH and uv cannot find it" >&2; exit 1; fi
exec "$py" "$@"
