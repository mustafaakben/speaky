#!/bin/bash
# Portable installer for the Speaky desktop app on macOS.
# Creates a local .venv inside the repo, installs dependencies, and prepares Speaky.app.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$APP_DIR/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv"

PYTHON="${SPEAKY_PYTHON:-$(command -v python3 || true)}"
if [ -z "$PYTHON" ]; then
    echo "Error: python3 not found. Install Python 3.10+ first." >&2
    exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment at $VENV_DIR..."
    "$PYTHON" -m venv "$VENV_DIR"
fi

echo "Installing Speaky app dependencies..."
"$VENV_DIR/bin/python" -m pip install --upgrade pip >/dev/null
"$VENV_DIR/bin/python" -m pip install -r "$APP_DIR/requirements.txt"

chmod +x "$APP_DIR/Speaky.app/Contents/MacOS/speaky"

if [ ! -f "$ROOT_DIR/.env" ] && [ -f "$ROOT_DIR/.env.example" ]; then
    cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
    echo ""
    echo "Created $ROOT_DIR/.env from .env.example."
    echo "Add your GEMINI_API_KEY there before launching Speaky."
fi

echo ""
echo "Speaky is ready!"
echo "  Launch now:    open \"$APP_DIR/Speaky.app\""
echo "  Or run in CLI: \"$VENV_DIR/bin/python\" \"$APP_DIR/orb.py\""
echo "  Dock tip:      Drag app/Speaky.app into your Dock for one-click launch."
