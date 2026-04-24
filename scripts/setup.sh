#!/usr/bin/env bash
# One-time setup: creates backend venv, installs Python deps, installs frontend deps,
# and seeds the backend/.env from .env.example if missing.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "error: python3 not found; install Python 3.11+ and retry" >&2
  exit 1
fi

echo "==> backend: venv + deps"
if [ ! -d backend/venv ]; then
  "$PY" -m venv backend/venv
fi
# shellcheck disable=SC1091
. backend/venv/bin/activate
pip install --upgrade pip wheel >/dev/null
pip install -r backend/requirements.txt

echo "==> backend: .env"
if [ ! -f backend/.env ]; then
  cp backend/.env.example backend/.env
  echo "    created backend/.env from .env.example — edit as needed"
fi

echo "==> backend: data dirs"
mkdir -p backend/data/pdfs backend/data/chroma_db

echo "==> frontend: npm install"
if ! command -v npm >/dev/null 2>&1; then
  echo "error: npm not found; install Node 20+ and retry" >&2
  exit 1
fi
(cd frontend && npm install --no-audit --no-fund)

echo "==> setup complete"
echo "    next: bash scripts/start.sh"
