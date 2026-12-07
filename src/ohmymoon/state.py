"""The state file the prompt reads, and the background refresh that writes it.

Format: one `key='value'` per line. That's valid POSIX sh (segment.sh just
sources it), and zsh, bash and fish strip the quotes as they read it. Values
never contain single quotes.
"""
from __future__ import annotations

import os
import shutil
import tempfile
import time
from contextlib import contextmanager
from importlib import resources

from . import __version__, config
from .astro import compute
from .config import PATHS
from .render import state_for

SHELL_FILES = ("ohmymoon.zsh", "ohmymoon.bash", "ohmymoon.fish", "segment.sh")
DEBOUNCE = 60  # seconds between automatic refresh attempts


def write(state: dict) -> None:
    path = PATHS.state
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for k, v in state.items():
        v = str(v)
        if "'" in v or "\n" in v:
            raise ValueError(f"state value for {k} can't be quoted safely: {v!r}")
        lines.append(f"{k}='{v}'\n")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".state.")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.writelines(lines)
    os.replace(tmp, path)  # atomic: the prompt never reads half a file


def read() -> dict | None:
    try:
        text = PATHS.state.read_text(encoding="utf-8")
    except OSError:
        return None
    out = {}
    for line in text.splitlines():
        k, _, v = line.partition("=")
        out[k] = v.strip("'")
    return out


@contextmanager
def _lock():
    """Yield True if we got the refresh lock, False if another refresh holds it."""
    PATHS.cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:  # not on unix: no lock, but no harm either
        yield True
        return
    with open(PATHS.cache_dir / "refresh.lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def refresh(cfg: dict | None = None, force: bool = False, progress: bool = False):
    """Recompute and rewrite the state file. Returns the Moon, or None if skipped.

    Prompts kick this in the background whenever the state looks stale, so
    unless forced it's cheap to call too often: it bails out if the state is
    fresh, another refresh is running, or one was attempted under a minute ago.
    """
    cfg = cfg or config.load(warn=False)
    attempt = PATHS.cache_dir / "last-attempt"
    with _lock() as got:
        if not got:
            return None
        if not force:
            old = read() or {}
            now = time.time()
            if now - int(old.get("computed", 0) or 0) < cfg["refresh_minutes"] * 60:
                return None
            try:
                if now - attempt.stat().st_mtime < DEBOUNCE:
                    return None
            except OSError:
                pass
        attempt.touch()
        sync_shell_files()
        moon = compute(engine=cfg["engine"], progress=progress)
        write(state_for(moon, cfg))
        return moon


def sync_shell_files(force: bool = False) -> None:
    """Copy the shell scripts out of the package to a stable path rc files can source.

    Re-copied whenever the installed version changes, so upgrading the
    package updates the prompt at its next refresh, without re-running setup.
    """
    dest = PATHS.shell_dir
    stamp = dest / "VERSION"
    try:
        if not force and stamp.read_text().strip() == __version__:
            return
    except OSError:
        pass
    dest.mkdir(parents=True, exist_ok=True)
    pkg = resources.files("ohmymoon") / "shell"
    for name in SHELL_FILES:
        with resources.as_file(pkg / name) as src:
            shutil.copyfile(src, dest / name)
    os.chmod(dest / "segment.sh", 0o755)
    stamp.write_text(__version__ + "\n")
