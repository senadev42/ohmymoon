# mymoonmyterminal

A tiny moon almanac for the terminal: current phase, how much is lit, the
moon's zodiac sign, and a countdown to the next full moon. It also adds an
optional [powerlevel10k](https://github.com/romkatv/powerlevel10k) prompt
segment.

```
$ moon
🌘  Waning Crescent  ·  2% lit  ·  28.3 days old
♐  Moon in Sagittarius 0°05′
🌕  next full moon in 16d 10h  (on Thu 24 Dec at 04:28)
```

Prompt segment (right side):

```
🌘 2% 28.3d ♐ 🌕 in 16d10h
```

That reads: phase, % lit, days since the new moon, zodiac sign, and time
until the **next** full moon.

## Requirements

- Python 3 (with `venv`)
- zsh + powerlevel10k (only for the prompt segment)

## Setup

```sh
bash run_script.sh
```

Run it with `bash` rather than pasting the lines into zsh. zsh expands `!`
inside double quotes, which breaks the install.

The script:

1. creates a virtualenv at `~/.local/share/moon/venv` and installs
   [skyfield](https://rhodesmill.org/skyfield/)
2. installs the `moon` command to `~/.local/bin/moon`
3. copies the prompt segment to `~/.config/moon/moon.zsh` and sources it from
   `~/.zshrc`
4. runs `moon` once. The first run downloads a ~17 MB ephemeris (valid
   1900–2050); after that it works offline.

It's safe to re-run. Open a new shell (`exec zsh`) afterwards to see the
prompt segment. Make sure `~/.local/bin` is on your `PATH`.

## Usage

```sh
moon           # full readout
moon --cache   # just refresh the file the prompt reads (no output)
```

The prompt never runs Python itself. It reads `~/.cache/moon/state` and
refreshes it in the background every 30 minutes. To change the refresh
interval or the colour, edit `MOON_MAX_AGE` and `MOON_COLOR` in
`~/.config/moon/moon.zsh`.

## Uninstall

```sh
rm -rf ~/.local/bin/moon ~/.local/share/moon ~/.config/moon ~/.cache/moon
```

Then remove the `source ~/.config/moon/moon.zsh` line from `~/.zshrc`.
