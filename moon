#!/usr/bin/env python3
"""moon: a tiny moon almanac for the terminal.

  moon          full readout
  moon --cache  quietly write the state file that the p10k segment reads

Tropical zodiac; mansions are the 28 Arabic manazil as equal 12°51′
divisions starting at 0° Aries.
"""
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", HOME / ".local/share")) / "moon"
CACHE_FILE = Path(os.environ.get("XDG_CACHE_HOME", HOME / ".cache")) / "moon" / "state"

PHASES = [
    ("🌑", "New Moon"), ("🌒", "Waxing Crescent"), ("🌓", "First Quarter"),
    ("🌔", "Waxing Gibbous"), ("🌕", "Full Moon"), ("🌖", "Waning Gibbous"),
    ("🌗", "Last Quarter"), ("🌘", "Waning Crescent"),
]
SIGNS = [
    ("♈", "Aries"), ("♉", "Taurus"), ("♊", "Gemini"), ("♋", "Cancer"),
    ("♌", "Leo"), ("♍", "Virgo"), ("♎", "Libra"), ("♏", "Scorpio"),
    ("♐", "Sagittarius"), ("♑", "Capricorn"), ("♒", "Aquarius"), ("♓", "Pisces"),
]
MANSIONS = [
    "Al Sharatain", "Al Butain", "Al Thurayya", "Al Dabaran", "Al Haq'a",
    "Al Han'a", "Al Dhira", "Al Nathra", "Al Tarf", "Al Jabha",
    "Al Zubra", "Al Sarfa", "Al Awwa", "Al Simak", "Al Ghafr",
    "Al Zubana", "Al Iklil", "Al Qalb", "Al Shawla", "Al Na'aim",
    "Al Balda", "Sa'd al Dhabih", "Sa'd Bula", "Sa'd al Su'ud",
    "Sa'd al Akhbiya", "Al Fargh al Muqaddam", "Al Fargh al Mu'akhkhar",
    "Batn al Hut",
]
MANSION_SPAN = 360 / 28


def compute():
    from skyfield import almanac
    from skyfield.api import Loader
    from skyfield.framelib import ecliptic_frame

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    load = Loader(str(DATA_DIR), verbose=False)
    ts = load.timescale()  # uses skyfield's built-in tables, no download
    eph = load("de421.bsp")  # ~17 MB, downloaded once, valid 1900-2050
    earth, moon, sun = eph["earth"], eph["moon"], eph["sun"]

    t = ts.now()
    pos = earth.at(t).observe(moon).apparent()
    _, lon, dist = pos.frame_latlon(ecliptic_frame)  # ecliptic of date = tropical
    lon = lon.degrees % 360
    angle = almanac.moon_phase(eph, t).degrees  # 0 new, 90 FQ, 180 full, 270 LQ

    times, kinds = almanac.find_discrete(
        ts.tt_jd(t.tt - 31), ts.tt_jd(t.tt + 31), almanac.moon_phases(eph)
    )
    events = list(zip(times.tt, kinds))
    last_new = max(tt for tt, k in events if k == 0 and tt <= t.tt)
    next_full = min(tt for tt, k in events if k == 2 and tt > t.tt)

    def epoch(tt):
        return int(ts.tt_jd(tt).utc_datetime().timestamp())

    sign = int(lon // 30)
    mansion = int(lon // MANSION_SPAN)
    # Principal phases only within ±12° (~1 day) of exact; otherwise the
    # in-between name. A 45° bin would call it "New Moon" ~2 days early.
    nearest = round(angle / 90) % 4
    off = (angle - nearest * 90 + 180) % 360 - 180
    phase = nearest * 2 if abs(off) <= 12 else (int(angle // 90) * 2 + 1) % 8
    return {
        "computed": int(t.utc_datetime().timestamp()),
        "emoji": PHASES[phase][0],
        "phase": PHASES[phase][1],
        "illum": round(pos.fraction_illuminated(sun) * 100),
        "lon": round(lon, 3),
        "sign_glyph": SIGNS[sign][0],
        "sign": SIGNS[sign][1],
        "sign_deg": round(lon % 30, 2),
        "mansion_num": mansion + 1,
        "mansion": MANSIONS[mansion],
        "dist_km": round(dist.km),
        "new_epoch": epoch(last_new),
        "full_epoch": epoch(next_full),
    }


def write_cache(state):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=CACHE_FILE.parent)
    with os.fdopen(fd, "w") as f:
        f.writelines(f"{k}={v}\n" for k, v in state.items())
    os.replace(tmp, CACHE_FILE)  # atomic: the prompt never reads half a file


def span(seconds):
    d, rem = divmod(int(seconds), 86400)
    h, rem = divmod(rem, 3600)
    return f"{d}d {h}h" if d else f"{h}h {rem // 60}m"


def readout(s):
    now = datetime.now(timezone.utc).timestamp()
    age = (now - s["new_epoch"]) / 86400
    full_local = datetime.fromtimestamp(s["full_epoch"]).astimezone()
    deg = int(s["sign_deg"])
    mins = int(round((s["sign_deg"] - deg) * 60))
    if mins == 60:
        deg, mins = deg + 1, 0
    print(f"{s['emoji']}  {s['phase']}  ·  {s['illum']}% lit  ·  {age:.1f} days old")
    print(f"{s['sign_glyph']}  {s['sign']} {deg}°{mins:02d}′  ·  "
          f"mansion {s['mansion_num']}, {s['mansion']}")
    print(f"🌕  full moon in {span(s['full_epoch'] - now)}  "
          f"({full_local:%a %d %b, %H:%M})")


def main():
    state = compute()
    write_cache(state)  # every run refreshes the prompt too
    if "--cache" not in sys.argv[1:]:
        readout(state)


if __name__ == "__main__":
    main()
