import shutil
from pathlib import Path

import pytest

REAL_HOME = Path.home()


@pytest.fixture(autouse=True)
def fake_home(tmp_path, monkeypatch):
    """Every test gets an empty home directory, so nothing touches real dotfiles."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    for var in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "ZDOTDIR",
                "STARSHIP_CONFIG", "STARSHIP_SHELL", "NO_COLOR"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("SHELL", "/bin/zsh")
    return home


def _find_ephemeris():
    for p in (REAL_HOME / ".local/share/ohmymoon/de421.bsp",
              REAL_HOME / ".local/share/moon/de421.bsp"):
        if p.exists():
            return p
    return None


@pytest.fixture
def ephemeris(fake_home):
    """The real DE421 file copied into the fake home, or skip if there isn't one."""
    src = _find_ephemeris()
    if src is None:
        pytest.skip("no DE421 ephemeris on this machine")
    dest = fake_home / ".local/share/ohmymoon/de421.bsp"
    dest.parent.mkdir(parents=True)
    try:
        dest.symlink_to(src)
    except OSError:
        shutil.copy(src, dest)
    return dest
