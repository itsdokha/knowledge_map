#!/usr/bin/env bash
# Запуск MVP локально: API на :8000, веб-приложение на http://localhost:3000
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

if [ ! -d "$ROOT/backend/.venv" ]; then
  python3 -m venv "$ROOT/backend/.venv"
  "$ROOT/backend/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"
fi
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  (cd "$ROOT/frontend" && npm install --no-audit --no-fund)
fi
if [ ! -d "$ROOT/frontend/.next" ]; then
  (cd "$ROOT/frontend" && npx next build)
fi

(cd "$ROOT/backend" && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000) &
API_PID=$!
trap 'kill $API_PID 2>/dev/null' EXIT

echo "Knowledge Map: http://localhost:3000"
cd "$ROOT/frontend" && npx next start -p 3000
