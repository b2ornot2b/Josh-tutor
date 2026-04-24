#!/usr/bin/env bash
# Dev runner: starts backend (uvicorn) and frontend (vite) in parallel.
# Stops both on Ctrl-C.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ ! -d backend/venv ]; then
  echo "error: backend/venv not found; run scripts/setup.sh first" >&2
  exit 1
fi
# shellcheck disable=SC1091
. backend/venv/bin/activate

BACKEND_PORT="${PORT:-8001}"
FRONTEND_PORT=5173

cleanup() {
  echo
  echo "==> stopping"
  [ -n "${BACK_PID:-}" ] && kill "$BACK_PID" 2>/dev/null || true
  [ -n "${FRONT_PID:-}" ] && kill "$FRONT_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

echo "==> backend: uvicorn :$BACKEND_PORT"
uvicorn backend.app.main:app --reload --port "$BACKEND_PORT" --host 0.0.0.0 &
BACK_PID=$!

echo "==> frontend: vite :$FRONTEND_PORT"
(cd frontend && npm run dev -- --port "$FRONTEND_PORT") &
FRONT_PID=$!

wait "$BACK_PID" "$FRONT_PID"
