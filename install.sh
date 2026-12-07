#!/usr/bin/env bash
# Install ohmymoon from this checkout, then run its setup walkthrough.
#
#   bash install.sh
#
# Works on Linux and macOS. Puts a private virtualenv in
# ~/.local/share/ohmymoon/venv and links the command into ~/.local/bin.
# Safe to re-run (that's also how you upgrade from a checkout).
# Prefer pipx or uv? `pipx install .` / `uv tool install .`, then `ohmymoon setup`.

set -euo pipefail

cd "$(dirname "$0")"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}/ohmymoon"
VENV="$DATA/venv"
BIN_DIR="$HOME/.local/bin"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
  echo "ohmymoon needs Python 3.9 or newer, and '$PY' wasn't found." >&2
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then
  echo "ohmymoon needs Python 3.9 or newer; $("$PY" --version 2>&1) is too old." >&2
  exit 1
fi

echo "Installing ohmymoon into $VENV ..."
"$PY" -m venv "$VENV"
"$VENV/bin/python" -m pip install --quiet --disable-pip-version-check --upgrade .

mkdir -p "$BIN_DIR"
ln -sf "$VENV/bin/ohmymoon" "$BIN_DIR/ohmymoon"
echo "Linked $BIN_DIR/ohmymoon"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo
     echo "Note: $BIN_DIR isn't on your PATH. Add this to your shell's rc file:"
     echo "  export PATH=\"\$HOME/.local/bin:\$PATH\""
     export PATH="$BIN_DIR:$PATH" ;;
esac

echo
if [ -t 0 ] && [ -t 1 ]; then
  "$BIN_DIR/ohmymoon" setup
else
  "$BIN_DIR/ohmymoon" setup --defaults
fi
