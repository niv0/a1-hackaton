#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$SCRIPT_DIR/backend"

# ── Load .env if present ─────────────────────────────────────────────────────
if [ -f "$SCRIPT_DIR/.env" ]; then
  # shellcheck disable=SC2046
  export $(grep -v '^#' "$SCRIPT_DIR/.env" | xargs)
fi

if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "ERROR: ANTHROPIC_API_KEY is not set."
  echo "Create a .env file from .env.example and add your key."
  exit 1
fi

# ── Install dependencies ──────────────────────────────────────────────────────
echo "Installing Python dependencies…"
pip install -q -r "$BACKEND_DIR/requirements.txt"

# ── Start server ──────────────────────────────────────────────────────────────
echo ""
echo "Starting A1 Telekom Voice Bot…"
echo "Open: http://localhost:8000"
echo ""
cd "$BACKEND_DIR"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
