#!/bin/bash
# Portable installer for the Speaky desktop app on macOS.
# Creates a local .venv inside the repo, installs dependencies, and prepares Speaky.app.
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$APP_DIR/.." && pwd)"
VENV_DIR="$ROOT_DIR/.venv"

find_python() {
    local candidates=()
    [ -n "${SPEAKY_PYTHON:-}" ] && candidates+=("$SPEAKY_PYTHON")
    candidates+=(
        /opt/homebrew/bin/python3
        /usr/local/bin/python3
        python3.13 python3.12 python3.11 python3.10 python3
    )
    for cand in "${candidates[@]}"; do
        local bin
        bin="$(command -v "$cand" 2>/dev/null || true)"
        if [ -n "$bin" ] && [ -x "$bin" ] && "$bin" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
            echo "$bin"
            return 0
        fi
    done
    return 1
}

PYTHON="$(find_python || true)"
if [ -z "$PYTHON" ]; then
    echo "Error: Python 3.10+ not found (macOS's built-in /usr/bin/python3 is often 3.9)." >&2
    echo "Install Python 3.10+ (e.g. 'brew install python') or set SPEAKY_PYTHON and re-run." >&2
    exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment at $VENV_DIR using $PYTHON..."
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
