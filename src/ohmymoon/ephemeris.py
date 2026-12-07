"""The precise engine's data file, and everything that can go wrong getting it.

DE421 is NASA JPL's planetary ephemeris: 17 MB and valid from 1900 to 2050.
Failure modes this module handles:

- no network, DNS failure, timeout, or a server error
- an interrupted download: we write to a temp file and only rename it into
  place once it's complete and the right size
- a corrupt file on disk: deleted, so the next run downloads it again
- macOS Pythons with no CA certificates installed: we say how to fix it
- a background prompt refresh retrying a doomed download every 30 minutes:
  after a failure, automatic retries wait for BACKOFF; `ohmymoon fetch`
  always tries right away

Whenever the file isn't available, `Unavailable` is raised with a readable
reason and callers fall back to the built-in approximation.
"""
from __future__ import annotations

import os
import socket
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.request

from . import __version__
from .config import PATHS

URL = "https://ssd.jpl.nasa.gov/ftp/eph/planets/bsp/de421.bsp"
SIZE = 16788480
BACKOFF = 6 * 3600
TIMEOUT = 30


class Unavailable(Exception):
    """The precise ephemeris can't be used right now; the message says why."""


def _failure_file():
    return PATHS.data_dir / "fetch-failed"


def last_failure() -> tuple[float, str] | None:
    try:
        when, reason = _failure_file().read_text(encoding="utf-8").split("\t", 1)
        return float(when), reason.strip()
    except (OSError, ValueError):
        return None


def _record_failure(reason: str) -> None:
    try:
        PATHS.data_dir.mkdir(parents=True, exist_ok=True)
        _failure_file().write_text(f"{time.time():.0f}\t{reason}\n", encoding="utf-8")
    except OSError:
        pass


def _clear_failure() -> None:
    try:
        _failure_file().unlink()
    except OSError:
        pass


def _ago(seconds: float) -> str:
    if seconds < 3600:
        return f"{max(1, int(seconds // 60))}m"
    return f"{int(seconds // 3600)}h"


def _reason(err: BaseException) -> str:
    """A one-line, human explanation of a download error."""
    inner = getattr(err, "reason", err)
    if isinstance(err, urllib.error.HTTPError):
        return f"the server answered HTTP {err.code}"
    if isinstance(inner, ssl.SSLCertVerificationError):
        hint = ""
        if sys.platform == "darwin":
            hint = (" (on macOS, run 'Install Certificates.command' from your "
                    "Python folder in /Applications)")
        return "couldn't verify the server's certificate" + hint
    if isinstance(inner, (socket.timeout, TimeoutError)):
        return f"the download timed out after {TIMEOUT}s"
    if isinstance(inner, socket.gaierror):
        return "couldn't reach ssd.jpl.nasa.gov; are you offline?"
    if isinstance(inner, ConnectionError):
        return "the connection failed; are you offline?"
    if isinstance(inner, OSError) and inner.strerror:
        return inner.strerror.lower()
    return str(inner) or inner.__class__.__name__


def _progress(done: int, total: int) -> None:
    width = 30
    filled = int(width * done / total) if total else 0
    sys.stderr.write(f"\r  downloading ephemeris [{'#' * filled}{'.' * (width - filled)}] "
                     f"{done / 1e6:5.1f}/{total / 1e6:.1f} MB")
    sys.stderr.flush()


def fetch(progress: bool = False) -> None:
    """Download the ephemeris now. Raises Unavailable (and records it) on failure."""
    path = PATHS.ephemeris
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".de421.", suffix=".part")
    try:
        req = urllib.request.Request(URL, headers={"User-Agent": f"ohmymoon/{__version__}"})
        with os.fdopen(fd, "wb") as out, urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            total = int(resp.headers.get("Content-Length") or SIZE)
            done = 0
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress:
                    _progress(done, total)
        if progress:
            sys.stderr.write("\n")
        if done != SIZE:
            raise Unavailable(f"the download was incomplete ({done:,} of {SIZE:,} bytes)")
        os.replace(tmp, path)
        _clear_failure()
    except Unavailable as e:
        _record_failure(str(e))
        raise
    except (OSError, urllib.error.URLError, ValueError) as e:
        if progress:
            sys.stderr.write("\n")
        reason = _reason(e)
        _record_failure(reason)
        raise Unavailable(f"couldn't download the ephemeris: {reason}") from None
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def load(download: bool = True, progress: bool = False):
    """Return the opened ephemeris, downloading it first if allowed.

    Raises Unavailable if skyfield is missing, the file can't be fetched (or
    a recent attempt failed), or the file on disk turns out to be corrupt.
    """
    try:
        from skyfield.api import load_file
    except ImportError:
        raise Unavailable("skyfield isn't installed (pip install skyfield)") from None

    path = PATHS.ephemeris
    if not path.exists():
        if not download:
            raise Unavailable("the ephemeris hasn't been downloaded yet")
        failed = last_failure()
        since = time.time() - failed[0] if failed else BACKOFF
        if since < BACKOFF:
            raise Unavailable(f"the last ephemeris download failed {_ago(since)} ago: {failed[1]}; "
                              f"it retries on its own in {_ago(BACKOFF - since)}")
        if progress:
            sys.stderr.write("First run: fetching NASA JPL's DE421 ephemeris (17 MB, once).\n")
        fetch(progress=progress)

    try:
        return load_file(str(path))
    except Exception as e:  # truncated or garbage file: start over next time
        try:
            path.unlink()
        except OSError:
            pass
        raise Unavailable(f"the ephemeris file was unreadable ({e.__class__.__name__}); "
                          "deleted it so it downloads fresh next time") from None


def status() -> str:
    if PATHS.ephemeris.exists():
        return f"downloaded ({PATHS.ephemeris})"
    failed = last_failure()
    if failed:
        return f"missing; last download failed {_ago(time.time() - failed[0])} ago: {failed[1]}"
    return "not downloaded"
