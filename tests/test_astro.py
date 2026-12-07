from datetime import datetime, timezone

import pytest

from ohmymoon import approx
from ohmymoon.astro import FULL, NEW, compute, phase_emoji, phase_index


def ts(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()


# Published times (USNO), UTC.
KNOWN = [
    ("2024-01-11T11:57", NEW), ("2024-01-25T17:54", FULL),
    ("2025-03-14T06:55", FULL), ("2026-12-24T01:28", FULL),
]


@pytest.mark.parametrize("when,kind", KNOWN)
def test_approx_phase_times_match_published(when, kind):
    t = ts(when)
    found = [e for e, k in approx.events(t, days=3) if k == kind]
    assert found and abs(found[0] - t) < 10 * 60, "within 10 minutes"


def test_approx_agrees_with_precise_engine(ephemeris):
    # Every 5 days 2000-2049 would be slow with skyfield; sample every 61 days instead.
    for i in range(0, 50 * 365, 61):
        t = ts("2000-01-01T00:00") + i * 86400 + i * 3600 % 86400
        p = compute(t, "auto", download=False)
        a = compute(t, "approx")
        assert p.engine == "precise"
        assert abs((a.lon - p.lon + 180) % 360 - 180) < 0.1
        assert abs((a.angle - p.angle + 180) % 360 - 180) < 0.1
        assert abs(a.illum - p.illum) < 0.5
        assert abs(a.dist_km - p.dist_km) < 300
        assert abs(a.next(FULL)[0] - p.next(FULL)[0]) < 5 * 60
        assert abs(a.last(NEW) - p.last(NEW)) < 5 * 60


def test_events_cover_both_directions():
    m = compute(ts("2026-12-07T12:00"), "approx")
    assert m.last(NEW) < m.when < m.next(FULL)[0]
    assert len(m.upcoming(4)) == 4
    kinds = [k for _, k in sorted(m.events)]
    assert all((b - a) % 4 == 1 for a, b in zip(kinds, kinds[1:])), "phases in order"


def test_phase_names_only_exact_within_a_day():
    assert phase_index(0) == 0
    assert phase_index(11) == 0
    assert phase_index(13) == 1  # crescent, not "new" two days early
    assert phase_index(90) == 2
    assert phase_index(179) == 4
    assert phase_index(347) == 7
    assert phase_index(349) == 0


def test_southern_hemisphere_mirrors_emoji():
    assert phase_emoji(1, south=False) == "🌒"
    assert phase_emoji(1, south=True) == "🌘"
    assert phase_emoji(4, south=True) == "🌕"
    assert phase_emoji(0, south=True) == "🌑"


def test_out_of_range_date_falls_back_with_note(ephemeris):
    m = compute(ts("2080-06-01T00:00"), "auto", download=False)
    assert m.engine == "approx"
    assert "1900-2050" in m.note
