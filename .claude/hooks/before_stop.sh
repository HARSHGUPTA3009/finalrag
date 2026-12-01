#!/usr/bin/env bash
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$ROOT" || exit 0
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || exit 0

ACTIVE="$(python3 -c 'import json,sys
try: print(str(json.load(sys.stdin).get("stop_hook_active", False)).lower())
except Exception: print("false")')"
LOOPING=0; [ "$ACTIVE" = "true" ] && LOOPING=1

OUT="$(cd backend && "$PY" -m pytest -q -p no:cacheprovider 2>&1)"
if [ $? -ne 0 ]; then
  echo "Unit tests are failing. Fix them before finishing:" >&2
  echo "$OUT" | tail -n 40 >&2
  [ $LOOPING -eq 1 ] && exit 0
  exit 2
fi

if [ -f "$ROOT/.claude/.web_dirty" ] && [ -d frontend/node_modules ]; then
  WEB="$(cd frontend && npm run build --silent 2>&1)"
  if [ $? -ne 0 ]; then
    echo "The frontend no longer builds. Fix it before finishing:" >&2
    echo "$WEB" | tail -n 30 >&2
    [ $LOOPING -eq 1 ] && exit 0
    exit 2
  fi
  rm -f "$ROOT/.claude/.web_dirty"
fi
exit 0
