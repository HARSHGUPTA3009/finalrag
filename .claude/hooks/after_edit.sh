#!/usr/bin/env bash
ROOT="${CLAUDE_PROJECT_DIR:-$(cd "$(dirname "$0")/../.." && pwd)}"
cd "$ROOT" || exit 0
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || exit 0

FILE="$(python3 -c 'import json,sys
try: print(json.load(sys.stdin).get("tool_input", {}).get("file_path", ""))
except Exception: print("")')"
REL="${FILE#"$ROOT"/}"

case "$REL" in
  backend/*.py|eval/*.py|prompts/*|eval/golden_eval.jsonl)
    OUT="$(cd backend && "$PY" -m pytest -q -x -p no:cacheprovider 2>&1)"
    if [ $? -ne 0 ]; then
      echo "Unit tests failed after editing $REL. Fix this before continuing:" >&2
      echo "$OUT" | tail -n 40 >&2
      exit 2
    fi
    ;;
  frontend/src/*|frontend/index.html|frontend/package.json)
    touch "$ROOT/.claude/.web_dirty"
    ;;
esac
exit 0
