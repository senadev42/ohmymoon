"""The 17 MB download can fail in many ways; every one must end in the approximation."""
import io
import urllib.error

import pytest

from ohmymoon import ephemeris
from ohmymoon.astro import compute
from ohmymoon.config import PATHS


class FakeResponse(io.BytesIO):
    def __init__(self, data, length=None):
        super().__init__(data)
        self.headers = {"Content-Length": str(length if length is not None else len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def offline(*a, **k):
    raise urllib.error.URLError(OSError(-2, "Name or service not known"))


def test_offline_falls_back_and_records_failure(monkeypatch):
    monkeypatch.setattr(ephemeris.urllib.request, "urlopen", offline)
    m = compute(engine="auto")
    assert m.engine == "approx"
    assert "couldn't download" in m.note
    assert ephemeris.last_failure() is not None
    assert not PATHS.ephemeris.exists()
    assert not list(PATHS.data_dir.glob("*.part")), "no temp file left behind"


def test_failure_backs_off_instead_of_retrying_every_prompt(monkeypatch):
    calls = []

    def counting(*a, **k):
        calls.append(1)
        offline()

    monkeypatch.setattr(ephemeris.urllib.request, "urlopen", counting)
    compute(engine="auto")
    m = compute(engine="auto")
    assert len(calls) == 1
    assert "retries on its own" in m.note


def test_backoff_expires(monkeypatch):
    monkeypatch.setattr(ephemeris.urllib.request, "urlopen", offline)
    compute(engine="auto")
    when, reason = ephemeris.last_failure()
    (PATHS.data_dir / "fetch-failed").write_text(f"{when - ephemeris.BACKOFF - 1}\t{reason}")
    calls = []
    monkeypatch.setattr(ephemeris.urllib.request, "urlopen",
                        lambda *a, **k: calls.append(1) or offline())
    compute(engine="auto")
    assert calls


def test_truncated_download_is_rejected(monkeypatch):
    monkeypatch.setattr(ephemeris.urllib.request, "urlopen",
                        lambda *a, **k: FakeResponse(b"x" * 1000, length=ephemeris.SIZE))
    with pytest.raises(ephemeris.Unavailable, match="incomplete"):
        ephemeris.fetch()
    assert not PATHS.ephemeris.exists()


def test_corrupt_file_is_deleted_and_falls_back():
    PATHS.data_dir.mkdir(parents=True)
    PATHS.ephemeris.write_bytes(b"not an ephemeris" * 100)
    m = compute(engine="auto", download=False)
    assert m.engine == "approx"
    assert "unreadable" in m.note
    assert not PATHS.ephemeris.exists()


def test_http_error_is_readable(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.HTTPError(ephemeris.URL, 503, "busy", {}, None)

    monkeypatch.setattr(ephemeris.urllib.request, "urlopen", boom)
    with pytest.raises(ephemeris.Unavailable, match="HTTP 503"):
        ephemeris.fetch()


def test_approx_engine_never_touches_network(monkeypatch):
    monkeypatch.setattr(ephemeris.urllib.request, "urlopen",
                        lambda *a, **k: pytest.fail("network used"))
    m = compute(engine="approx")
    assert m.engine == "approx" and m.note is None


def test_successful_fetch_clears_failure(monkeypatch, ephemeris):
    data = ephemeris.read_bytes()
    ephemeris.unlink()
    from ohmymoon import ephemeris as eph
    monkeypatch.setattr(eph.urllib.request, "urlopen", offline)
    compute(engine="auto")
    assert eph.last_failure()
    monkeypatch.setattr(eph.urllib.request, "urlopen", lambda *a, **k: FakeResponse(data))
    eph.fetch()  # explicit fetch ignores the backoff
    assert eph.last_failure() is None
    assert compute(engine="auto").engine == "precise"
