"""Command line: `ohmymoon [options]`, plus setup/config/fetch/refresh/doctor/uninstall."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import __version__, config, ephemeris, integrations, state
from .astro import compute
from .config import PATHS
from .render import readout, segment, state_for, to_json, use_color

EXAMPLES = """\
examples:
  ohmymoon                      the moon right now
  ohmymoon --date 2027-03-14    the moon on a given day (local time; add T21:30 for a time)
  ohmymoon --json | jq .phase   machine-readable
  ohmymoon setup                choose what's shown and add it to your prompt
  ohmymoon config set hemisphere=south show_sign=no
"""


def _parse_date(text: str) -> float:
    try:
        d = datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"{text!r} isn't a date like 2027-03-14 or 2027-03-14T21:30") from None
    if d.tzinfo is None:
        d = d.astimezone()  # naive means local time
    return d.timestamp()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="ohmymoon", description="A cute moon almanac for your terminal and your prompt.",
        epilog=EXAMPLES, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-V", "--version", action="version", version=f"ohmymoon {__version__}")
    p.add_argument("-d", "--date", type=_parse_date, metavar="WHEN",
                   help="show the moon at another time (ISO date, local time)")
    p.add_argument("-j", "--json", action="store_true", help="print JSON instead")
    color = p.add_mutually_exclusive_group()
    color.add_argument("--color", dest="color", action="store_true", default=None,
                       help="force colour on")
    color.add_argument("--no-color", dest="color", action="store_false",
                       help="no colour (also: NO_COLOR=1)")
    art = p.add_mutually_exclusive_group()
    art.add_argument("--art", dest="art", action="store_true", default=None,
                     help="draw the moon (overrides the config)")
    art.add_argument("--no-art", dest="art", action="store_false", help="don't draw the moon")
    p.add_argument("--approx", action="store_true",
                   help="use the built-in approximation this once")
    p.set_defaults(color=None, art=None)

    sub = p.add_subparsers(dest="cmd", metavar="command")
    s = sub.add_parser("setup", help="walk through the options and hook into your prompt")
    s.add_argument("--defaults", action="store_true",
                   help="don't ask; accept every default (for scripts and dotfiles)")

    c = sub.add_parser("config", help="show or change settings",
                       description="Show settings, or change them with `set key=value`.")
    c.add_argument("action", nargs="?", default="show",
                   choices=["show", "get", "set", "reset", "path", "edit"])
    c.add_argument("args", nargs="*", metavar="key[=value]")

    sub.add_parser("fetch", help="download the precise ephemeris now (17 MB)")
    r = sub.add_parser("refresh", help="rewrite the file the prompt reads (quiet)")
    r.add_argument("--force", action="store_true", help="even if it's fresh")
    sub.add_parser("prompt", help="print the prompt segment, as your shell would show it")
    sub.add_parser("doctor", help="check the install and explain what's going on")
    u = sub.add_parser("uninstall", help="remove prompt hooks, data, cache and settings")
    u.add_argument("-y", "--yes", action="store_true", help="don't ask for confirmation")
    u.add_argument("--keep-config", action="store_true", help="leave the settings file")
    return p


def cmd_show(args) -> int:
    cfg = config.load()
    engine = "approx" if args.approx else cfg["engine"]
    now = args.date is None
    moon = compute(args.date, engine, download=True, progress=sys.stderr.isatty())
    if now:
        try:  # every run also refreshes the prompt
            state.write(state_for(moon, cfg))
        except OSError:
            pass
    if args.json:
        print(to_json(moon, cfg))
    else:
        print(readout(moon, cfg, use_color(args.color), args.art))
    return 0


def cmd_config(args) -> int:
    cfg = config.load()
    if args.action == "path":
        print(PATHS.config)
        return 0
    if args.action == "show":
        width = max(len(o.key) for o in config.OPTIONS)
        for o in config.OPTIONS:
            print(f"{o.key:<{width}}  {config.format_value(cfg[o.key])}")
        where = PATHS.config if PATHS.config.exists() else f"{PATHS.config} (not created yet)"
        print(f"\n# {where}")
        return 0
    if args.action == "get":
        for key in args.args:
            if key not in config.BY_KEY:
                return _err(f"unknown setting {key!r}")
            print(config.format_value(cfg[key]))
        return 0
    if args.action == "reset":
        cfg = config.defaults()
    elif args.action == "set":
        if not args.args:
            return _err("usage: ohmymoon config set key=value ...")
        for pair in args.args:
            key, sep, raw = pair.partition("=")
            if not sep:
                return _err(f"expected key=value, got {pair!r}")
            if key not in config.BY_KEY:
                return _err(f"unknown setting {key!r}; see `ohmymoon config`")
            try:
                cfg[key] = config.parse_value(config.BY_KEY[key], raw)
            except ValueError as e:
                return _err(str(e))
    elif args.action == "edit":
        if not PATHS.config.exists():
            config.save(cfg)
        editor = os.environ.get("VISUAL") or os.environ.get("EDITOR") or "vi"
        subprocess.call([*editor.split(), str(PATHS.config)])
        cfg = config.load()
    if args.action != "edit":
        config.save(cfg)
    for label in integrations.resync(cfg):
        print(f"updated {label}")
    state.refresh(cfg, force=True)
    print("saved" if args.action != "edit" else "applied")
    return 0


def cmd_fetch(args) -> int:
    if PATHS.ephemeris.exists():
        try:
            ephemeris.load(download=False)
            print(f"Already downloaded: {PATHS.ephemeris}")
            return 0
        except ephemeris.Unavailable as e:
            print(e)
    try:
        ephemeris.fetch(progress=sys.stderr.isatty())
    except ephemeris.Unavailable as e:
        return _err(f"{e}\nohmymoon keeps working with its built-in approximation meanwhile.")
    print(f"Downloaded to {PATHS.ephemeris}")
    state.refresh(force=True)
    return 0


def cmd_refresh(args) -> int:
    state.refresh(force=args.force)
    return 0


def cmd_prompt(args) -> int:
    st = state.read()
    if not st:
        state.refresh(force=True)
        st = state.read() or {}
    print(segment(st, time.time()))
    return 0


def cmd_doctor(args) -> int:
    cfg = config.load()
    ok = lambda b: "✓" if b else "✗"  # noqa: E731
    exe = shutil.which("ohmymoon")
    print(f"ohmymoon {__version__}, Python {sys.version.split()[0]} at {sys.executable}")
    print(f"{ok(exe)} on PATH: {exe or 'no (prompts cannot refresh in the background)'}")
    print(f"  config:    {PATHS.config}{'' if PATHS.config.exists() else ' (defaults)'}")
    try:
        import skyfield
        sky = f"skyfield {skyfield.__version__}"
    except ImportError:
        sky = "skyfield not installed"
    print(f"  engine:    {cfg['engine']} ({sky})")
    print(f"  ephemeris: {ephemeris.status()}")
    st = state.read()
    if st:
        age = time.time() - int(st.get("computed", 0))
        stale = age > cfg["refresh_minutes"] * 60
        print(f"{ok(not stale)} state:     {PATHS.state}, {int(age // 60)}m old, "
              f"engine {st.get('engine')}")
    else:
        print(f"✗ state:     {PATHS.state} missing (run `ohmymoon refresh`)")
    installed = (PATHS.shell_dir / "VERSION")
    print(f"{ok(installed.exists())} shell files: {PATHS.shell_dir}")
    for t in integrations.targets():
        mark = "✓" if t.installed else " "
        print(f"{mark} {t.label:<16} {integrations.tilde(t.path)}"
              f"{'' if t.installed else ' (not hooked)'}")
    legacy = integrations.find_legacy()
    if legacy:
        print(f"! old `moon` install still present: {', '.join(legacy)} (`ohmymoon setup` "
              "can remove it)")
    return 0


def cmd_uninstall(args) -> int:
    hooked = [t for t in integrations.targets() if t.installed]
    dirs = [PATHS.data_dir, PATHS.cache_dir] + ([] if args.keep_config else [PATHS.config_dir])
    link = os.path.expanduser("~/.local/bin/ohmymoon")
    own_link = os.path.islink(link) and os.path.realpath(link).startswith(
        os.path.realpath(PATHS.data_dir))
    print("This removes:")
    for t in hooked:
        print(f"  the ohmymoon block in {integrations.tilde(t.path)}")
    for d in dirs:
        if d.exists():
            print(f"  {integrations.tilde(d)}")
    if own_link:
        print(f"  {integrations.tilde(Path(link))}")
    if not args.yes:
        try:
            if input("Go ahead? [y/N] ").strip().lower() not in ("y", "yes"):
                print("Nothing changed.")
                return 1
        except (EOFError, KeyboardInterrupt):
            print("\nNothing changed.")
            return 1
    for t in hooked:
        integrations.remove(t)
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)
    if own_link:
        os.unlink(link)
    print("Done. Open a new shell to drop the prompt segment.")
    prefix = sys.prefix.replace(os.sep, "/")
    if "/pipx/" in prefix:
        print("To remove the program itself: pipx uninstall ohmymoon")
    elif "/uv/tools/" in prefix:
        print("To remove the program itself: uv tool uninstall ohmymoon")
    return 0


def _err(msg: str) -> int:
    print(f"ohmymoon: {msg}", file=sys.stderr)
    return 1


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd is None:
            return cmd_show(args)
        if args.cmd == "setup":
            from . import wizard
            return wizard.run(interactive=not args.defaults)
        return {
            "config": cmd_config, "fetch": cmd_fetch, "refresh": cmd_refresh,
            "prompt": cmd_prompt, "doctor": cmd_doctor, "uninstall": cmd_uninstall,
        }[args.cmd](args)
    except KeyboardInterrupt:
        return 130
    except BrokenPipeError:  # e.g. `ohmymoon --json | head`
        return 0
