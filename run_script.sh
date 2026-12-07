#!/usr/bin/env bash
# Install `moon` (a terminal moon almanac) and its powerlevel10k prompt segment.
#
# Run it as a script:   bash run_script.sh
# Don't paste it line-by-line into zsh: zsh treats `!` inside double quotes
# as history expansion, and that's what broke the shebang the first time.
#
# Safe to re-run: every step either overwrites or checks before adding.

set -euo pipefail   # stop on the first error, unset variable, or failed pipe

VENV="$HOME/.local/share/moon/venv"   # private Python env for skyfield
BIN="$HOME/.local/bin/moon"           # where the `moon` command lives
CONF="$HOME/.config/moon"             # where the prompt segment lives
SOURCE_LINE='source ~/.config/moon/moon.zsh'   # line we add to ~/.zshrc (literal ~)

# 1. Make a dedicated virtualenv and install skyfield (astronomy library) into it.
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet skyfield

# 2. Install the script as an executable command.
mkdir -p "$(dirname "$BIN")"
install -m 755 moon "$BIN"

# 3. Point the script's shebang (line 1) at the venv's Python, so it
#    finds skyfield without needing the venv to be activated.
sed -i "1s|.*|#!$VENV/bin/python|" "$BIN"

# 4. Install the p10k prompt segment.
mkdir -p "$CONF"
cp moon.zsh "$CONF/"

# 5. Load the segment from ~/.zshrc, but only add the line once.
#    (It must come after ~/.p10k.zsh is sourced.)
if ! grep -qxF "$SOURCE_LINE" "$HOME/.zshrc" 2>/dev/null; then
  echo "$SOURCE_LINE" >> "$HOME/.zshrc"
fi

# 6. First run downloads the ~17 MB ephemeris (covers 1900–2050) and writes the
#    prompt cache; after that everything works offline.
"$BIN"

echo
echo "Done. Open a new shell (or run: exec zsh) to see the prompt segment."
