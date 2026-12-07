"""Paths and the user's settings.

Settings live in ~/.config/ohmymoon/config as plain `key = value` lines, so
they're easy to read, diff and keep in a dotfiles repo. Shells never read this
file: every setting the prompt needs is baked into the state file by
`ohmymoon refresh`, which keeps the prompt free of Python.
"""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _xdg(var: str, default: str) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else Path.home() / default


class _Paths:
    """Resolved on every access so tests (and odd setups) can move $HOME."""

    @property
    def config_dir(self) -> Path:
        return _xdg("XDG_CONFIG_HOME", ".config") / "ohmymoon"

    @property
    def data_dir(self) -> Path:
        return _xdg("XDG_DATA_HOME", ".local/share") / "ohmymoon"

    @property
    def cache_dir(self) -> Path:
        return _xdg("XDG_CACHE_HOME", ".cache") / "ohmymoon"

    @property
    def config(self) -> Path:
        return self.config_dir / "config"

    @property
    def state(self) -> Path:
        return self.cache_dir / "state"

    @property
    def shell_dir(self) -> Path:
        return self.data_dir / "shell"

    @property
    def ephemeris(self) -> Path:
        return self.data_dir / "de421.bsp"


PATHS = _Paths()


@dataclass(frozen=True)
class Option:
    key: str
    default: Any
    kind: str  # "bool", "choice" or "int"
    help: str
    choices: tuple = ()
    lo: int = 0
    hi: int = 0


OPTIONS = [
    Option("engine", "auto", "choice",
           "auto: precise NASA JPL ephemeris (17 MB, downloaded once), falling "
           "back to the built-in approximation if it's unavailable. "
           "approx: never download; built-in approximation only.",
           ("auto", "approx")),
    Option("hemisphere", "north", "choice",
           "Which side of the moon looks lit flips between hemispheres.",
           ("north", "south")),
    Option("style", "emoji", "choice",
           "emoji, or ascii for terminals/fonts without emoji.",
           ("emoji", "ascii")),
    Option("color", 153, "int", "256-colour index for the prompt and the drawing.",
           lo=0, hi=255),
    Option("show_illum", True, "bool", "Show how much of the moon is lit."),
    Option("show_age", True, "bool", "Show days since the new moon."),
    Option("show_sign", True, "bool", "Show the moon's zodiac sign (tropical)."),
    Option("countdown", "full", "choice",
           "Count down to the next full moon, the next phase "
           "(new/quarter/full), or nothing.",
           ("full", "phase", "off")),
    Option("art", True, "bool", "Draw the moon next to the `ohmymoon` readout."),
    Option("art_size", 9, "int", "Height of the drawing, in rows.", lo=5, hi=25),
    Option("upcoming", True, "bool", "List the next four phases in the readout."),
    Option("refresh_minutes", 30, "int",
           "How often the prompt's background refresh recomputes.", lo=1, hi=1440),
]
BY_KEY = {o.key: o for o in OPTIONS}

_TRUE = {"yes", "y", "true", "on", "1"}
_FALSE = {"no", "n", "false", "off", "0"}


def parse_value(opt: Option, raw: str) -> Any:
    """Turn text into a value for `opt`, or raise ValueError saying why not."""
    raw = raw.strip()
    if opt.kind == "bool":
        if raw.lower() in _TRUE:
            return True
        if raw.lower() in _FALSE:
            return False
        raise ValueError(f"{opt.key} must be yes or no, not {raw!r}")
    if opt.kind == "choice":
        if raw.lower() in opt.choices:
            return raw.lower()
        raise ValueError(f"{opt.key} must be one of {', '.join(opt.choices)}, not {raw!r}")
    try:
        n = int(raw)
    except ValueError:
        raise ValueError(f"{opt.key} must be a whole number, not {raw!r}") from None
    if not opt.lo <= n <= opt.hi:
        raise ValueError(f"{opt.key} must be between {opt.lo} and {opt.hi}, not {n}")
    return n


def format_value(value: Any) -> str:
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def defaults() -> dict:
    return {o.key: o.default for o in OPTIONS}


def load(path: Path | None = None, warn: bool = True) -> dict:
    """Read the config, falling back to defaults for anything missing or bad."""
    path = path or PATHS.config
    cfg = defaults()
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return cfg
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, raw = line.partition("=")
        key = key.strip()
        problem = None
        if not sep:
            problem = "expected key = value"
        elif key not in BY_KEY:
            problem = f"unknown setting {key!r}"
        else:
            try:
                cfg[key] = parse_value(BY_KEY[key], raw)
            except ValueError as e:
                problem = f"{e}; using {format_value(BY_KEY[key].default)}"
        if problem and warn:
            print(f"ohmymoon: {path}:{n}: {problem}", file=sys.stderr)
    return cfg


def save(cfg: dict, path: Path | None = None) -> Path:
    """Write every setting, each with its explanation, so the file documents itself."""
    path = path or PATHS.config
    lines = [
        "# ohmymoon settings. Edit freely, or run `ohmymoon setup` to be asked.",
        "# `ohmymoon config set key=value` validates as it writes.",
        "",
    ]
    for o in OPTIONS:
        lines.append(f"# {o.help}")
        lines.append(f"{o.key} = {format_value(cfg.get(o.key, o.default))}")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines), encoding="utf-8")
    os.replace(tmp, path)
    return path
