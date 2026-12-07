"""`ohmymoon setup`: a short yes/no walkthrough that writes the config and
hooks the moon into your prompts.

Every question shows its default in capitals (or brackets) and Enter keeps it,
so mashing Enter gives a sensible setup. Re-running starts from your current
answers. `--defaults` takes every default without asking, for scripts and
dotfiles.
"""
from __future__ import annotations

import shutil
import sys
import time

from . import config, ephemeris, integrations, state
from .astro import compute
from .config import PATHS
from .render import DIM_COLOR, paint, readout, segment, state_for, use_color

SWATCHES = [(153, "moonlight"), (229, "cream"), (189, "lavender"), (223, "peach"),
            (255, "white")]


class Abort(Exception):
    pass


class Asker:
    def __init__(self, interactive: bool, color: bool):
        self.interactive = interactive
        self.color = color

    def dim(self, s: str) -> str:
        return paint(s, DIM_COLOR, self.color)

    def _input(self, prompt: str) -> str:
        try:
            return input(prompt).strip()
        except EOFError:
            raise Abort() from None

    def yn(self, question: str, default: bool) -> bool:
        if not self.interactive:
            return default
        hint = "[Y/n]" if default else "[y/N]"
        while True:
            a = self._input(f"  {question} {self.dim(hint)} ").lower()
            if not a:
                return default
            if a in ("y", "yes"):
                return True
            if a in ("n", "no"):
                return False
            print(self.dim("    please answer y or n"))

    def choice(self, question: str, options: list[tuple[str, str]], default: str) -> str:
        """options: [(value, label)]; answered by the label's first letter."""
        if not self.interactive:
            return default
        keys = {label[0].lower(): value for value, label in options}
        shown = "/".join(label[0].upper() if value == default else label[0].lower()
                         for value, label in options)
        labels = ", ".join(f"({label[0]}){label[1:]}" for _, label in options)
        while True:
            a = self._input(f"  {question} {self.dim(labels)} {self.dim('[' + shown + ']')} ")
            if not a:
                return default
            if a[0].lower() in keys:
                return keys[a[0].lower()]
            print(self.dim(f"    please answer one of: {shown.lower()}"))

    def number(self, question: str, default: int, lo: int, hi: int) -> int:
        if not self.interactive:
            return default
        while True:
            a = self._input(f"  {question} {self.dim(f'[{default}]')} ")
            if not a:
                return default
            if a.isdigit() and lo <= int(a) <= hi:
                return int(a)
            print(self.dim(f"    please enter a number from {lo} to {hi}"))


def _heading(ask: Asker, text: str) -> None:
    if ask.interactive:
        print()
        print(paint(text, None, ask.color, bold=True))


def run(interactive: bool = True) -> int:
    on = use_color()
    if interactive and not sys.stdin.isatty():
        print("ohmymoon setup needs a terminal to ask questions. "
              "Use `ohmymoon setup --defaults` to accept every default.", file=sys.stderr)
        return 2
    ask = Asker(interactive, on)
    first_time = not PATHS.config.exists()
    cfg = config.load()
    # A quick moon for previews: never downloads, so this is instant.
    moon = compute(engine=cfg["engine"], download=False)

    def preview() -> None:
        if interactive:
            seg = segment(state_for(moon, cfg), time.time())
            print(f"    {ask.dim('prompt:')} {paint(seg, cfg['color'], on)}")

    try:
        if interactive:
            print(paint("🌙 ohmymoon setup", cfg["color"], on, bold=True))
            print(ask.dim("Enter keeps the default (in capitals). Ctrl-C quits without "
                          "changing anything."))
            if not first_time:
                print(ask.dim(f"Starting from your current settings in {integrations.tilde(PATHS.config)}."))

        legacy = integrations.find_legacy()
        remove_legacy = False
        if legacy:
            _heading(ask, "The old `moon` install")
            if interactive:
                print(ask.dim("    found: " + ", ".join(legacy)))
            remove_legacy = ask.yn("Remove it? (its 17 MB ephemeris is kept and reused)", True)

        _heading(ask, "How it looks")
        preview()
        cfg["hemisphere"] = ask.choice("Which hemisphere are you in?",
                                       [("north", "north"), ("south", "south")],
                                       cfg["hemisphere"])
        cfg["style"] = "emoji" if ask.yn("Use emoji? (no = plain ASCII, for fonts without emoji)",
                                         cfg["style"] == "emoji") else "ascii"
        preview()
        cfg["show_illum"] = ask.yn("Show how much of the moon is lit?", cfg["show_illum"])
        cfg["show_age"] = ask.yn("Show days since the new moon?", cfg["show_age"])
        cfg["show_sign"] = ask.yn("Show the moon's zodiac sign?", cfg["show_sign"])
        cfg["countdown"] = ask.choice(
            "Count down to:", [("full", "full moon"), ("phase", "phase change"), ("off", "off")],
            cfg["countdown"])
        preview()
        if interactive:
            print("    " + "  ".join(f"{paint(f'{n} {name}', n, on)}" for n, name in SWATCHES))
        cfg["color"] = ask.number("Colour (any 256-colour number, 0-255)", cfg["color"], 0, 255)
        preview()

        _heading(ask, "The `ohmymoon` command")
        cfg["art"] = ask.yn("Draw the moon next to the readout?", cfg["art"])
        cfg["upcoming"] = ask.yn("List the upcoming phases?", cfg["upcoming"])

        _heading(ask, "Precision")
        have = PATHS.ephemeris.exists()
        if interactive:
            print(ask.dim("    Precise mode uses NASA JPL's ephemeris (17 MB, downloaded once, "
                          "then offline).\n    Without it a built-in approximation is used: "
                          "phase times within a few minutes."))
        q = "Use precise mode?" + (" (already downloaded)" if have else "")
        cfg["engine"] = "auto" if ask.yn(q, cfg["engine"] == "auto") else "approx"

        _heading(ask, "Your prompt")
        targets = integrations.targets()
        chosen = {}
        offered = [t for t in targets if t.detected or t.installed]
        for t in offered:
            q = f"Add the moon to {integrations.describe(t)}? {ask.dim('→ ' + integrations.tilde(t.path))}"
            chosen[t.key] = ask.yn(q, integrations.default_answer(t, targets))
        if not offered and interactive:
            print(ask.dim("    No supported shells found. You can still run `ohmymoon`."))
        if any(chosen.values()):
            cfg["refresh_minutes"] = ask.number(
                "Refresh the prompt every how many minutes?", cfg["refresh_minutes"], 1, 1440)
    except (Abort, KeyboardInterrupt):
        print("\nNothing changed.")
        return 130

    # ---- apply
    print()
    if remove_legacy:
        integrations.remove_legacy()
        print("✓ removed the old `moon` install")
    print(f"✓ saved settings to {integrations.tilde(config.save(cfg))}")
    state.sync_shell_files(force=True)

    by_key = {t.key: t for t in targets}
    added = []
    for key, yes in chosen.items():
        t = by_key[key]
        if yes:
            changed = integrations.install(t, cfg)
            print(f"✓ {'added to' if changed else 'already in'} {integrations.tilde(t.path)}")
            if changed:
                added.append(t)
        elif t.installed:
            integrations.remove(t)
            print(f"✓ removed from {integrations.tilde(t.path)}")

    if cfg["engine"] == "auto" and not PATHS.ephemeris.exists():
        try:
            ephemeris.fetch(progress=sys.stderr.isatty())
            print("✓ downloaded the ephemeris")
        except ephemeris.Unavailable as e:
            print(f"! {e}")
            print("  No problem: ohmymoon uses the built-in approximation until a download "
                  "works.\n  It retries on its own every few hours, or run `ohmymoon fetch`.")

    moon = state.refresh(cfg, force=True)
    print()
    print(readout(moon, cfg, on))

    if added:
        print()
        hints = {"zsh": "exec zsh", "bash": "exec bash", "fish": "exec fish",
                 "starship": "open a new shell", "tmux": "tmux source-file "
                 + integrations.tilde(by_key["tmux"].path)}
        print("To see it in your prompt now: " + "; ".join(
            f"{hints[t.key]}" for t in added if t.key in hints))
        if any(t.key == "starship" for t in added):
            print(ask.dim("(starship: shown wherever your format has $custom or $all; "
                          "the default format does)"))
    if not shutil.which("ohmymoon"):
        print()
        print("! `ohmymoon` isn't on your PATH, so the prompt can't refresh in the background.")
    return 0
