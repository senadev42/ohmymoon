"""Hooking the segment into prompts: zsh (incl. powerlevel10k), bash, fish,
starship and tmux. Also cleans up the old `moon` install from before the rename.

Every edit to a file goes between marker lines:

    # >>> ohmymoon >>>
    ...
    # <<< ohmymoon <<<

That makes adding idempotent, and lets setup and uninstall replace or remove
exactly what we added. Before changing a file we copy it to
<file>.ohmymoon-backup, and we write in place, so symlinked dotfiles stay
symlinks.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import PATHS

BEGIN = "# >>> ohmymoon >>>"
END = "# <<< ohmymoon <<<"
_REPLACE = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)
_BLOCK = re.compile(r"\n?" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"\n?", re.S)


def _home() -> Path:
    return Path.home()


def _sh_path(p: Path) -> str:
    """A double-quoted path for shell-ish files, using $HOME when we can."""
    try:
        return f'"$HOME/{p.relative_to(_home()).as_posix()}"'
    except ValueError:
        return f'"{p}"'


def tilde(p: Path) -> str:
    try:
        return "~/" + p.relative_to(_home()).as_posix()
    except ValueError:
        return str(p)


def _xdg_config() -> Path:
    v = os.environ.get("XDG_CONFIG_HOME")
    return Path(v) if v else _home() / ".config"


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


@dataclass
class Target:
    key: str
    label: str
    path: Path
    detected: bool
    note: str = ""

    def body(self, cfg: dict) -> str:
        shell = PATHS.shell_dir
        if self.key in ("zsh", "bash"):
            f = _sh_path(shell / f"ohmymoon.{self.key}")
            return f"[ -r {f} ] && source {f}"
        if self.key == "fish":
            f = _sh_path(shell / "ohmymoon.fish")
            return f"test -r {f}; and source {f}"
        seg = _sh_path(shell / "segment.sh")
        if self.key == "starship":
            return "\n".join([
                "[custom.ohmymoon]",
                f"command = '''sh {seg}'''",
                "when = true",
                'shell = ["sh"]',
                f'style = "fg:{cfg["color"]}"',
                'format = "[$output]($style) "',
                'description = "moon phase from ohmymoon"',
            ])
        if self.key == "tmux":
            return f"set -ag status-right ' #[fg=colour{cfg['color']}]#(sh {seg})#[default]'"
        raise ValueError(self.key)

    def block(self, cfg: dict) -> str:
        return f"{BEGIN}\n{self.body(cfg)}\n{END}\n"

    @property
    def installed(self) -> bool:
        return BEGIN in _read(self.path)


def _uses_p10k() -> bool:
    zshrc = targets_by_key()["zsh"].path
    return (_home() / ".p10k.zsh").exists() or "powerlevel10k" in _read(zshrc)


def _starship_init_in(target: Target) -> bool:
    return "starship init" in _read(target.path)


def targets() -> list[Target]:
    home = _home()
    shell = os.environ.get("SHELL", "")
    zdot = Path(os.environ.get("ZDOTDIR") or home)
    bashrc = home / (".bash_profile" if sys.platform == "darwin" else ".bashrc")
    fish_dir = _xdg_config() / "fish"
    starship = Path(os.environ.get("STARSHIP_CONFIG") or _xdg_config() / "starship.toml")
    tmux = home / ".tmux.conf"
    if not tmux.exists() and (_xdg_config() / "tmux" / "tmux.conf").exists():
        tmux = _xdg_config() / "tmux" / "tmux.conf"
    return [
        Target("zsh", "zsh", zdot / ".zshrc",
               shell.endswith("zsh") or (zdot / ".zshrc").exists()),
        Target("bash", "bash", bashrc, shell.endswith("bash") or bashrc.exists()),
        Target("fish", "fish", fish_dir / "conf.d" / "ohmymoon.fish",
               shell.endswith("fish") or bool(shutil.which("fish")) or fish_dir.exists()),
        Target("starship", "starship", starship,
               bool(shutil.which("starship")) or starship.exists()),
        Target("tmux", "tmux status bar", tmux, bool(shutil.which("tmux")) or tmux.exists()),
    ]


def targets_by_key() -> dict:
    return {t.key: t for t in targets()}


def describe(t: Target) -> str:
    if t.key == "zsh" and _uses_p10k():
        return "zsh (powerlevel10k detected)"
    return t.label


def default_answer(t: Target, all_targets: list[Target]) -> bool:
    """What setup suggests: keep what's installed, else the shell you're using."""
    if t.installed:
        return True
    if t.key == "starship":
        shells = [x for x in all_targets if x.key in ("zsh", "bash", "fish")]
        return any(_starship_init_in(x) for x in shells)
    if t.key in ("zsh", "bash", "fish"):
        current = os.environ.get("SHELL", "").endswith(t.key)
        return current and not _starship_init_in(t)
    return False  # tmux: opt in


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".ohmymoon-backup"))
    with open(path, "w", encoding="utf-8") as f:  # follows symlinks, keeps them
        f.write(text)


def install(t: Target, cfg: dict) -> bool:
    """Add or update our block. Returns True if the file changed."""
    old = _read(t.path)
    block = t.block(cfg)
    if BEGIN in old:
        new = _REPLACE.sub(lambda _: block, old, count=1)
    else:
        sep = "" if not old or old.endswith("\n\n") else ("\n" if old.endswith("\n") else "\n\n")
        new = old + sep + block
    if new == old:
        return False
    _write(t.path, new)
    return True


def remove(t: Target) -> bool:
    old = _read(t.path)
    if BEGIN not in old:
        return False
    new = _BLOCK.sub("\n", old).rstrip("\n")
    new = new + "\n" if new else ""
    if not new.strip() and t.key == "fish":  # conf.d file that only held our block
        t.path.unlink()
        return True
    _write(t.path, new)
    return True


def resync(cfg: dict) -> list[str]:
    """Rewrite installed blocks after a config change (starship/tmux bake in the colour)."""
    return [t.label for t in targets() if t.installed and install(t, cfg)]


# ------------------------------------------------------------ the old `moon`

LEGACY_LINE = "source ~/.config/moon/moon.zsh"


def _legacy_paths() -> dict:
    home = _home()
    return {
        "bin": home / ".local/bin/moon",
        "data": home / ".local/share/moon",
        "config": home / ".config/moon",
        "cache": home / ".cache/moon",
        "zshrc": Path(os.environ.get("ZDOTDIR") or home) / ".zshrc",
    }


def _is_legacy_bin(p: Path) -> bool:
    # ~/.local/bin/moon may well be a different tool (moonrepo's CLI is `moon`),
    # so only touch it if it's unmistakably ours.
    head = _read(p)[:600] if p.is_file() else ""
    return "moon: a tiny moon almanac" in head or "/share/moon/venv/" in head


def find_legacy() -> list[str]:
    p = _legacy_paths()
    found = []
    if _is_legacy_bin(p["bin"]):
        found.append(tilde(p["bin"]))
    if (p["config"] / "moon.zsh").exists():
        found.append(tilde(p["config"]))
    if (p["data"] / "venv").exists() or (p["data"] / "de421.bsp").exists():
        found.append(tilde(p["data"]))
    if (p["cache"] / "state").exists():
        found.append(tilde(p["cache"]))
    if LEGACY_LINE in _read(p["zshrc"]).splitlines():
        found.append(f"the `{LEGACY_LINE}` line in {tilde(p['zshrc'])}")
    return found


def remove_legacy() -> None:
    p = _legacy_paths()
    old_eph = p["data"] / "de421.bsp"
    if old_eph.exists() and not PATHS.ephemeris.exists():  # saves a 17 MB download
        PATHS.data_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old_eph), str(PATHS.ephemeris))
    text = _read(p["zshrc"])
    lines = text.splitlines(keepends=True)
    kept = [ln for ln in lines if ln.strip() != LEGACY_LINE]
    if len(kept) != len(lines):
        _write(p["zshrc"], "".join(kept))
    if _is_legacy_bin(p["bin"]):
        p["bin"].unlink()
    if (p["config"] / "moon.zsh").exists():
        (p["config"] / "moon.zsh").unlink()
        _rmdir_if_empty(p["config"])
    if (p["data"] / "venv").exists():
        shutil.rmtree(p["data"] / "venv")
    _rmdir_if_empty(p["data"])
    if (p["cache"] / "state").exists():
        (p["cache"] / "state").unlink()
        _rmdir_if_empty(p["cache"])


def _rmdir_if_empty(d: Path) -> None:
    try:
        d.rmdir()
    except OSError:
        pass
