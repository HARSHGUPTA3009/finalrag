#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$(pwd)"
chmod +x run.sh .claude/hooks/*.sh 2>/dev/null || true
API_PORT=8000
WEB_PORT=5173
STATE="$ROOT/.run"
mkdir -p "$STATE"

say()  { printf "\033[1m==> %s\033[0m\n" "$*"; }
fail() { printf "\033[31mError: %s\033[0m\n" "$*" >&2; exit 1; }
hash_of() { { cat "$@" 2>/dev/null || true; } | (shasum 2>/dev/null || sha1sum) | cut -d' ' -f1; }

if [ ! -f .env ]; then
  cp .env.example .env
  fail "No .env found. I created one from .env.example: paste your keys into $ROOT/.env and run ./run.sh again."
fi
for k in GROQ_API_KEY GEMINI_API_KEY QDRANT_URL QDRANT_API_KEY DEMO_PASSCODE; do
  v="$(grep -E "^$k=" .env | head -1 | cut -d= -f2- | tr -d '"' | tr -d "'" || true)"
  [ -n "$v" ] || fail "$k is empty in .env"
done

PY=""
for c in python3.12 python3.13 python3.11 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'; then
    PY="$c"; break
  fi
done
[ -n "$PY" ] || fail "Python 3.11+ not found. On macOS: brew install python@3.12"

if [ ! -x .venv/bin/python ]; then
  say "Creating Python virtual environment (.venv) with $PY"
  "$PY" -m venv .venv
fi
REQ_HASH="$(hash_of backend/requirements.txt)"
if [ "$(cat "$STATE/req.hash" 2>/dev/null || true)" != "$REQ_HASH" ]; then
  say "Installing backend requirements"
  .venv/bin/python -m pip install --upgrade pip -q
  .venv/bin/python -m pip install -r backend/requirements.txt -q
  echo "$REQ_HASH" > "$STATE/req.hash"
fi

command -v npm >/dev/null 2>&1 || fail "Node.js not found. Install Node 20+ (https://nodejs.org or: brew install node)"
NODE_MAJOR="$(node -p 'process.versions.node.split(".")[0]')"
[ "$NODE_MAJOR" -ge 18 ] || fail "Node $NODE_MAJOR is too old; install Node 20+"
PKG_HASH="$(hash_of frontend/package.json frontend/package-lock.json)"
if [ ! -d frontend/node_modules ] || [ "$(cat "$STATE/pkg.hash" 2>/dev/null || true)" != "$PKG_HASH" ]; then
  say "Installing frontend packages"
  (cd frontend && npm install --no-audit --no-fund --loglevel=error)
  echo "$PKG_HASH" > "$STATE/pkg.hash"
fi
[ -f frontend/.env ] || echo "VITE_API_URL=http://localhost:$API_PORT" > frontend/.env

DOC_HASH="$(hash_of data/docs/*.pdf data/docs/*.metadata.json)"
if [ "${1:-}" = "--ingest" ] || [ "$(cat "$STATE/docs.hash" 2>/dev/null || true)" != "$DOC_HASH" ]; then
  say "Loading the documents into Qdrant (first run or PDFs changed)"
  (cd backend && ../.venv/bin/python -m app.ingest ../data/docs 2>&1 | grep -v "HTTP Request") \
    || fail "Ingestion failed (check the keys with: make keys)"
  echo "$DOC_HASH" > "$STATE/docs.hash"
fi

free_port() {
  local pids
  pids="$(lsof -ti tcp:"$1" 2>/dev/null || true)"
  [ -z "$pids" ] && return 0
  for p in $pids; do
    if ps -o command= -p "$p" | grep -Eq "uvicorn|vite|node"; then
      say "Stopping an earlier server on port $1"
      kill "$p" 2>/dev/null || true
    else
      fail "Port $1 is used by another program: $(ps -o command= -p "$p")"
    fi
  done
  sleep 1
}
free_port $API_PORT
free_port $WEB_PORT

PIDS=()
cleanup() {
  echo
  say "Stopping servers"
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

say "Starting backend on http://localhost:$API_PORT (log: .run/api.log)"
(cd backend && exec ../.venv/bin/uvicorn app.main:app --port $API_PORT) > "$STATE/api.log" 2>&1 &
PIDS+=($!)
for i in $(seq 1 60); do
  curl -sf "http://localhost:$API_PORT/health" >/dev/null 2>&1 && break
  if ! kill -0 "${PIDS[0]}" 2>/dev/null; then tail -30 "$STATE/api.log"; fail "Backend did not start (see above)"; fi
  sleep 1
done
curl -sf "http://localhost:$API_PORT/health" >/dev/null || { tail -30 "$STATE/api.log"; fail "Backend not answering"; }

say "Starting frontend on http://localhost:$WEB_PORT (log: .run/web.log)"
(cd frontend && exec npm run dev -- --port $WEB_PORT --strictPort) > "$STATE/web.log" 2>&1 &
PIDS+=($!)
for i in $(seq 1 60); do
  curl -sf "http://localhost:$WEB_PORT" >/dev/null 2>&1 && break
  sleep 1
done

URL="http://localhost:$WEB_PORT"
printf "\n\033[1;32mReady: %s\033[0m  (passcode = DEMO_PASSCODE in .env)\n" "$URL"
printf "API docs: http://localhost:%s/docs   ·   logs: .run/api.log, .run/web.log   ·   Ctrl+C to stop\n" "$API_PORT"
printf "Run the 50 test cases in another terminal with: make cases\n\n"
if command -v open >/dev/null 2>&1; then open "$URL"; elif command -v xdg-open >/dev/null 2>&1; then xdg-open "$URL" >/dev/null 2>&1 || true; fi

tail -n 0 -f "$STATE/api.log" &
PIDS+=($!)
wait "${PIDS[0]}"
