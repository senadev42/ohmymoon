"""Each shell's segment must match the Python reference, character for character."""
import shutil
import subprocess
import time

import pytest

from ohmymoon import state
from ohmymoon.astro import compute
from ohmymoon.config import PATHS, defaults
from ohmymoon.render import segment, state_for


@pytest.fixture
def written(fake_home):
    state.sync_shell_files(force=True)
    m = compute(time.time() - 3600, "approx")
    st = state_for(m, defaults())
    st["computed"] = int(time.time())  # fresh, so no background refresh is kicked
    state.write(st)
    return {k: str(v) for k, v in st.items()}


def run(cmd, home):
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=20,
                         env={"HOME": str(home), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def expected(st):
    return segment(st, time.time())


def test_segment_sh(written, fake_home):
    assert run(["sh", str(PATHS.shell_dir / "segment.sh")], fake_home) == expected(written)


@pytest.mark.skipif(not shutil.which("bash"), reason="no bash")
def test_bash(written, fake_home):
    script = f'source "{PATHS.shell_dir}/ohmymoon.bash"; _ohmymoon_precmd; printf %s "$_ohmymoon_seg"'
    raw = run(["bash", "--norc", "-c", script], fake_home)
    text = raw.split("m\x02", 1)[1].split("\x01", 1)[0]
    assert text == expected(written)


@pytest.mark.skipif(not shutil.which("zsh"), reason="no zsh")
def test_zsh_plain(written, fake_home):
    script = (f'source "{PATHS.shell_dir}/ohmymoon.zsh"; _ohmymoon_precmd; '
              'print -r -- "$_ohmymoon_seg"; print -r -- "$RPROMPT"')
    seg, rprompt = run(["zsh", "-f", "-c", script], fake_home).split("\n")
    assert seg == "%F{153}" + expected(written).replace("%", "%%") + "%f"
    assert "${_ohmymoon_seg}" in rprompt


@pytest.mark.skipif(not shutil.which("zsh"), reason="no zsh")
def test_zsh_p10k(written, fake_home):
    script = ('typeset -ga POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS=(status time); '
              'function p10k() { print -r -- "$@" }; '
              f'source "{PATHS.shell_dir}/ohmymoon.zsh"; prompt_ohmymoon; '
              'print -r -- "${POWERLEVEL9K_RIGHT_PROMPT_ELEMENTS[*]}"')
    seg, elements = run(["zsh", "-f", "-c", script], fake_home).split("\n")
    assert seg == "segment -f 153 -t " + expected(written).replace("%", "%%")
    assert elements == "status time ohmymoon"


def test_stale_state_kicks_a_refresh_not_an_error(written, fake_home):
    st = dict(written, computed="0")
    state.write(st)
    assert run(["sh", str(PATHS.shell_dir / "segment.sh")], fake_home)


def test_no_state_yet_prints_nothing(fake_home):
    state.sync_shell_files(force=True)
    assert run(["sh", str(PATHS.shell_dir / "segment.sh")], fake_home) == ""


def test_countdown_formats():
    st = {"p_head": "🌕 100%", "p_age": "0", "p_sign": "", "cd_epoch": "1000", "cd_label": "🌕"}
    assert segment(st, 1000) == "🌕 100% 🌕 now"
    assert segment(st, 1000 - 5 * 3600 - 20 * 60) == "🌕 100% 🌕 in 5h20m"
    assert segment(st, 1000 - 16 * 86400 - 10 * 3600) == "🌕 100% 🌕 in 16d10h"
