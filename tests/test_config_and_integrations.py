import os
import subprocess
import sys

import pytest

from ohmymoon import config, integrations
from ohmymoon.config import PATHS


def test_config_round_trip_and_bad_values(capsys):
    cfg = config.defaults()
    cfg.update(hemisphere="south", show_sign=False, color=229)
    config.save(cfg)
    assert config.load() == cfg
    PATHS.config.write_text("color = 999\nnonsense = 1\nshow_age = maybe\nstyle=ascii\n")
    loaded = config.load()
    err = capsys.readouterr().err
    assert loaded["color"] == 153 and loaded["show_age"] is True
    assert loaded["style"] == "ascii"
    assert "between 0 and 255" in err and "unknown setting" in err and "yes or no" in err


def test_install_is_idempotent_and_removable(fake_home):
    zshrc = fake_home / ".zshrc"
    zshrc.write_text("export FOO=1\n")
    t = integrations.targets_by_key()["zsh"]
    cfg = config.defaults()
    assert integrations.install(t, cfg)
    assert not integrations.install(t, cfg)
    text = zshrc.read_text()
    assert text.count(integrations.BEGIN) == 1
    assert '"$HOME/.local/share/ohmymoon/shell/ohmymoon.zsh"' in text
    assert (fake_home / ".zshrc.ohmymoon-backup").read_text() == "export FOO=1\n"
    integrations.remove(t)
    assert zshrc.read_text() == "export FOO=1\n"


def test_symlinked_rc_stays_a_symlink(fake_home):
    real = fake_home / "dotfiles" / "zshrc"
    real.parent.mkdir()
    real.write_text("# mine\n")
    (fake_home / ".zshrc").symlink_to(real)
    integrations.install(integrations.targets_by_key()["zsh"], config.defaults())
    assert (fake_home / ".zshrc").is_symlink()
    assert integrations.BEGIN in real.read_text()


def test_starship_block_follows_colour(fake_home):
    t = integrations.targets_by_key()["starship"]
    cfg = config.defaults()
    integrations.install(t, cfg)
    assert 'style = "fg:153"' in t.path.read_text()
    cfg["color"] = 229
    assert integrations.resync(cfg) == ["starship"]
    text = t.path.read_text()
    assert 'fg:229' in text and 'fg:153' not in text and text.count("[custom.ohmymoon]") == 1


def test_legacy_install_is_cleaned_but_ephemeris_kept(fake_home):
    old = fake_home / ".local/share/moon"
    (old / "venv").mkdir(parents=True)
    (old / "de421.bsp").write_bytes(b"eph")
    (fake_home / ".config/moon").mkdir(parents=True)
    (fake_home / ".config/moon/moon.zsh").write_text("#")
    (fake_home / ".local/bin").mkdir(parents=True)
    (fake_home / ".local/bin/moon").write_text('#!/x\n"""moon: a tiny moon almanac for the terminal.')
    (fake_home / ".zshrc").write_text("a\nsource ~/.config/moon/moon.zsh\nb\n")
    assert integrations.find_legacy()
    integrations.remove_legacy()
    assert not integrations.find_legacy()
    assert (fake_home / ".zshrc").read_text() == "a\nb\n"
    assert PATHS.ephemeris.read_bytes() == b"eph"
    assert not old.exists()


def test_someone_elses_moon_binary_is_left_alone(fake_home):
    (fake_home / ".local/bin").mkdir(parents=True)
    other = fake_home / ".local/bin/moon"
    other.write_text("#!/bin/sh\n# moonrepo\n")
    integrations.remove_legacy()
    assert other.exists()


def test_setup_defaults_end_to_end(fake_home):
    (fake_home / ".zshrc").write_text("")
    env = {**os.environ, "HOME": str(fake_home), "SHELL": "/bin/zsh"}
    r = subprocess.run([sys.executable, "-m", "ohmymoon", "config", "set", "engine=approx"],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([sys.executable, "-m", "ohmymoon", "setup", "--defaults"],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert integrations.BEGIN in (fake_home / ".zshrc").read_text()
    assert PATHS.state.exists() and (PATHS.shell_dir / "segment.sh").exists()
    assert "approx" in PATHS.config.read_text()
