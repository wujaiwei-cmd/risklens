#!/usr/bin/env bash
# One-command start for macOS / Linux. The frontend is already built; Node.js
# is only needed if you want to change the React source.
set -euo pipefail

cd "$(dirname "$0")"
PYTHON_BIN="${PYTHON_BIN:-python3}"
PORT="${PORT:-8000}"

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "RiskLens needs Python 3.11 or newer. Install it first, e.g.:"
  echo "  brew install python@3.12"
  exit 1
fi

if [ -d ".venv" ] && [ ! -x ".venv/bin/python" ]; then
  echo "Existing .venv was built for another OS; recreating it…"
  rm -rf .venv
fi

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment…"
  "$PYTHON_BIN" -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate
echo "Installing/checking Python dependencies…"
python -m pip install --quiet --upgrade pip
python -m pip install --quiet -r requirements.txt

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Add ANTHROPIC_API_KEY to enable Claude; local rules work without it."
fi

if [ ! -f frontend/dist/index.html ]; then
  echo "Frontend build missing. Build it once with:"
  echo "  cd frontend && npm install && npm run build"
  exit 1
fi

echo ""
echo "RiskLens → http://127.0.0.1:${PORT}"
echo "API docs → http://127.0.0.1:${PORT}/docs"
echo ""
exec python -m uvicorn backend.main:app --host 127.0.0.1 --port "$PORT"