"""Where the moon is, using whichever engine is available.

The precise engine is skyfield with JPL's DE421. The approx engine is the
built-in Meeus theory in approx.py. compute() always returns a result: if the
precise engine can't run, it falls back and sets Moon.note to say why.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

# (emoji, name, ascii label) for the eight phases, waxing from new.
PHASES = [
    ("🌑", "New Moon", "new"), ("🌒", "Waxing Crescent", "wax-cres"),
    ("🌓", "First Quarter", "1st-qtr"), ("🌔", "Waxing Gibbous", "wax-gibb"),
    ("🌕", "Full Moon", "full"), ("🌖", "Waning Gibbous", "wan-gibb"),
    ("🌗", "Last Quarter", "last-qtr"), ("🌘", "Waning Crescent", "wan-cres"),
]
SIGNS = [
    ("♈", "Aries", "Ari"), ("♉", "Taurus", "Tau"), ("♊", "Gemini", "Gem"),
    ("♋", "Cancer", "Cnc"), ("♌", "Leo", "Leo"), ("♍", "Virgo", "Vir"),
    ("♎", "Libra", "Lib"), ("♏", "Scorpio", "Sco"), ("♐", "Sagittarius", "Sgr"),
    ("♑", "Capricorn", "Cap"), ("♒", "Aquarius", "Aqr"), ("♓", "Pisces", "Psc"),
]
NEW, FIRST_QUARTER, FULL, LAST_QUARTER = range(4)


def kind_phase(kind: int) -> int:
    """Index into PHASES for a principal-phase event kind (0 new ... 3 last quarter)."""
    return kind * 2


def phase_index(angle: float) -> int:
    """Name principal phases only within ±12° (about a day) of exact.

    Otherwise use the in-between name. Plain 45° bins would call it
    "New Moon" about two days early.
    """
    nearest = round(angle / 90) % 4
    off = (angle - nearest * 90 + 180) % 360 - 180
    return nearest * 2 if abs(off) <= 12 else (int(angle // 90) * 2 + 1) % 8


def phase_emoji(index: int, south: bool) -> str:
    """Seen from the southern hemisphere the moon is upside down, so lit sides swap."""
    return PHASES[(8 - index) % 8 if south else index][0]


@dataclass
class Moon:
    when: float  # unix time this describes
    angle: float  # moon-sun elongation: 0 new, 90 first quarter, 180 full
    illum: float  # percent lit
    lon: float  # tropical ecliptic longitude of date, degrees
    dist_km: float
    events: list = field(default_factory=list)  # [(unix time, kind)], ±31 days
    engine: str = "precise"
    note: str | None = None  # why we fell back to the approximation, if we did

    @property
    def phase(self) -> int:
        return phase_index(self.angle)

    @property
    def sign(self) -> int:
        return int(self.lon // 30) % 12

    @property
    def sign_deg(self) -> float:
        return self.lon % 30

    def last(self, kind: int) -> float:
        return max(t for t, k in self.events if k == kind and t <= self.when)

    def next(self, kind: int | None = None) -> tuple[float, int]:
        return min((t, k) for t, k in self.events
                   if t > self.when and (kind is None or k == kind))

    @property
    def age_days(self) -> float:
        return (self.when - self.last(NEW)) / 86400

    def upcoming(self, n: int = 4) -> list[tuple[float, int]]:
        return sorted((t, k) for t, k in self.events if t > self.when)[:n]


def _approx(t: float, note: str | None = None) -> Moon:
    from . import approx
    p = approx.position(t)
    return Moon(t, p["angle"], p["illum"], p["lon"], p["dist_km"],
                approx.events(t), "approx", note)


def _precise(t: float, eph) -> Moon:
    from skyfield import almanac
    from skyfield.api import load
    from skyfield.framelib import ecliptic_frame

    ts = load.timescale()  # built-in tables, no download
    tt = ts.from_datetime(datetime.fromtimestamp(t, timezone.utc))
    earth, moon, sun = eph["earth"], eph["moon"], eph["sun"]
    pos = earth.at(tt).observe(moon).apparent()
    _, lon, dist = pos.frame_latlon(ecliptic_frame)  # ecliptic of date = tropical
    angle = almanac.moon_phase(eph, tt).degrees % 360
    times, kinds = almanac.find_discrete(
        ts.tt_jd(tt.tt - 31), ts.tt_jd(tt.tt + 31), almanac.moon_phases(eph))
    events = [(d.timestamp(), int(k)) for d, k in zip(times.utc_datetime(), kinds)]
    return Moon(t, angle, float(pos.fraction_illuminated(sun)) * 100,
                lon.degrees % 360, float(dist.km), events, "precise")


def compute(when: float | None = None, engine: str = "auto", *,
            download: bool = True, progress: bool = False) -> Moon:
    """Describe the moon at `when` (unix time, default now).

    engine "approx" never touches the network. "auto" tries the precise
    engine (downloading the ephemeris if `download`), and falls back to the
    approximation with a note on any failure.
    """
    t = time.time() if when is None else when
    if engine == "approx":
        return _approx(t)

    from . import ephemeris
    try:
        eph = ephemeris.load(download=download, progress=progress)
    except ephemeris.Unavailable as e:
        return _approx(t, str(e))
    try:
        return _precise(t, eph)
    except Exception as e:
        if type(e).__name__ == "EphemerisRangeError":
            return _approx(t, "that date is outside the ephemeris's range (1900-2050)")
        return _approx(t, f"the precise engine failed ({type(e).__name__}: {e})")
