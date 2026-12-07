# ohmymoon 🌙

A cute moon almanac for your terminal and your prompt: the current phase
(drawn, too), how much of the moon is lit, its zodiac sign, and a countdown
to the next full moon.

```
     ········        🌘  Waning Crescent  ·  2% lit  ·  28.4 days old
  ··············     ♐  Moon in Sagittarius 0°18′
░░···············    🌕  next full moon in 16d 9h  (Thu 24 Dec at 04:28)
▒·················
▒·················   upcoming
▒·················   🌑  New Moon        Wed 09 Dec  03:51
░░···············    🌓  First Quarter   Thu 17 Dec  08:42
  ··············     🌕  Full Moon       Thu 24 Dec  04:28
     ········        🌗  Last Quarter    Wed 30 Dec  21:59
```

And in your prompt:

```
🌘 2% 28.4d ♐ 🌕 in 16d9h
```

That's the phase, % lit, days since the new moon, zodiac sign, and time until
the next full moon. Every piece can be turned off.

## Install

You need Python 3.9 or newer. Works on Linux and macOS.

```sh
git clone https://github.com/senadev42/ohmymoon && cd ohmymoon
bash install.sh
```

The installer puts ohmymoon in its own virtualenv
(`~/.local/share/ohmymoon/venv`), links the command into `~/.local/bin`, and
then runs `ohmymoon setup`. You can also install it with pipx or uv:

```sh
pipx install .        # or: uv tool install .
ohmymoon setup
```

## Setup

`ohmymoon setup` asks a few yes/no questions and shows a live preview of your
prompt as you answer. Enter keeps the default, so pressing Enter all the way
through gives a sensible setup. It covers:

- **Hemisphere.** From the southern hemisphere the moon looks flipped, so the
  emoji and the drawing are mirrored.
- **Emoji or plain ASCII**, for fonts without emoji.
- **What to show:** % lit, age, zodiac sign.
- **Countdown:** to the next full moon, to the next phase change (new, first
  quarter, full or last quarter), or off.
- **Colour**, with a few swatches to choose from.
- **The `ohmymoon` readout:** the drawing and the list of upcoming phases.
- **Precise or approximate positions** (see [Precision](#precision)).
- **Which prompts to add it to:** only the ones it finds installed. It shows
  each file before changing it.

Re-run it any time; it starts from your current answers. If you use the old
`moon` script, setup offers to remove it and keeps its downloaded data.

To skip the questions (for scripts or a dotfiles repo), run
`ohmymoon setup --defaults`.

## Prompts

| Prompt | Where it shows | File setup edits |
| --- | --- | --- |
| powerlevel10k | rightmost segment on the right | `~/.zshrc` |
| zsh (no theme) | `RPROMPT` | `~/.zshrc` |
| bash | start of `PS1` | `~/.bashrc` (`~/.bash_profile` on macOS) |
| fish | right prompt; wraps your existing one | `~/.config/fish/conf.d/ohmymoon.fish` |
| starship | `custom.ohmymoon` module | `~/.config/starship.toml` |
| tmux | end of `status-right` | `~/.tmux.conf` |

Edits always go between `# >>> ohmymoon >>>` and `# <<< ohmymoon <<<`, and
the file is copied to `<file>.ohmymoon-backup` first. Symlinked dotfiles stay
symlinks.

For starship, the module appears wherever your `format` includes `$all` or
`$custom`; the default format does. When starship is running, the zsh, bash and
fish hooks hide themselves, so the moon never shows twice. For tmux, if the
moon gets cut off, raise `status-right-length`.

**The prompt never runs Python.** It reads a small state file
(`~/.cache/ohmymoon/state`) and works out the age and countdown from
timestamps on every prompt, so those are always current. When the file is
older than `refresh_minutes`, it runs `ohmymoon refresh` in the background.

## Usage

```sh
ohmymoon                        # the moon right now
ohmymoon --date 2027-03-14      # any date (local time; add T21:30 for a time)
ohmymoon --json                 # machine-readable
ohmymoon --no-art --no-color    # also respects NO_COLOR
ohmymoon prompt                 # print the prompt segment

ohmymoon setup                  # the walkthrough
ohmymoon config                 # show settings
ohmymoon config set hemisphere=south countdown=phase
ohmymoon config edit            # open the settings file in $EDITOR
ohmymoon doctor                 # what's installed, what's hooked, what's wrong
ohmymoon fetch                  # download the precise ephemeris now
ohmymoon uninstall
```

Settings live in `~/.config/ohmymoon/config`, one commented `key = value` per
line:

| Key | Default | |
| --- | --- | --- |
| `engine` | `auto` | `auto` (precise, falling back to approximate) or `approx` (never download) |
| `hemisphere` | `north` | `north` or `south` |
| `style` | `emoji` | `emoji` or `ascii` |
| `color` | `153` | 256-colour index |
| `show_illum`, `show_age`, `show_sign` | `yes` | |
| `countdown` | `full` | `full`, `phase` or `off` |
| `art` | `yes` | draw the moon in the readout |
| `art_size` | `9` | rows (5–25) |
| `upcoming` | `yes` | list the next four phases |
| `refresh_minutes` | `30` | how often the prompt recomputes |

## Precision

With `engine = auto` (the default), ohmymoon uses [skyfield](https://rhodesmill.org/skyfield/)
and NASA JPL's DE421 ephemeris. That's a 17 MB file, downloaded once, valid
1900–2050, and offline after that.

If the download fails (you're offline, the server is down, it was cut off
halfway, or macOS Python has no certificates installed), ohmymoon keeps working
on a built-in approximation, explains what went wrong, and retries on its own a
few hours later. `ohmymoon fetch` retries right away. The approximation is also
used for dates outside 1900–2050, and always with `engine = approx`. It's
tested against DE421 across 2000–2049: phase times agree within 5 minutes and
positions within 0.1°.

Signs use the tropical zodiac.

## Uninstall

```sh
ohmymoon uninstall
```

This removes the prompt hooks, settings, cache, the downloaded ephemeris, and
(if you used `install.sh`) the program. If you installed with pipx or uv, it
tells you the matching uninstall command.

## Development

```sh
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
.venv/bin/pytest
```

The tests run in a throwaway home directory. They check the approximation
against DE421 (if you have it downloaded), every download failure mode, and
that the zsh, bash and sh renderers match the Python reference exactly.

## License

MIT
