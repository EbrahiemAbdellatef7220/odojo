#!/usr/bin/env bash
# Odojo launcher for Linux. Installs uv on first run, then opens the window.
set -e
self="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
cd "$(dirname "$self")"
export PATH="$HOME/.local/bin:$PATH"
# Started from the applications menu there is no terminal: keep the output in a log.
if [ ! -t 1 ] && [ -z "$ODOJO_LOGGED" ]; then
  mkdir -p "$HOME/.odoo-devkit"
  ODOJO_LOGGED=1 exec bash "$self" "$@" > "$HOME/.odoo-devkit/launch.log" 2>&1
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "First run: installing uv (it manages Python for Odojo)..."
  command -v curl >/dev/null 2>&1 || { echo "curl is missing. Run: sudo apt install curl"; exit 1; }
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
exec uv run --no-project --python 3.12 devkit/app.py "$@"
