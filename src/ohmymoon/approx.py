"""Built-in moon and sun positions, no downloads needed.

A truncated version of the theory in Jean Meeus, *Astronomical Algorithms*
(2nd ed.), chapters 25 and 47. Against the JPL ephemeris it's good to about
0.05° in longitude, a fraction of a percent in illumination, and a few minutes
in phase times, which is plenty for a prompt. It's used when the precise
ephemeris can't be downloaded, or when the user picks `engine = approx`.
"""
from __future__ import annotations

import math

_R = math.pi / 180
_DELTA_T = 69.2  # TT - UTC in seconds (close enough for 2000-2050)
_J2000_UNIX = 946728000.0  # 2000-01-01 12:00 UTC
_AU_KM = 149597870.7
_SYNODIC_RATE = 360 / 29.530589  # mean degrees of elongation per day

# Meeus table 47.A: multiples of D, M, M', F, then longitude (1e-6 deg) and
# distance (1e-3 km) coefficients. Terms below ~0.002 deg are dropped.
_LR = [
    (0, 0, 1, 0, 6288774, -20905355), (2, 0, -1, 0, 1274027, -3699111),
    (2, 0, 0, 0, 658314, -2955968), (0, 0, 2, 0, 213618, -569925),
    (0, 1, 0, 0, -185116, 48888), (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158), (2, -1, -1, 0, 57066, -152138),
    (2, 0, 1, 0, 53322, -170733), (2, -1, 0, 0, 45758, -204586),
    (0, 1, -1, 0, -40923, -129620), (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755), (2, 0, 0, -2, 15327, 10321),
    (0, 0, 1, 2, -12528, 0), (0, 0, 1, -2, 10980, 79661),
    (4, 0, -1, 0, 10675, -34782), (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636), (2, 1, -1, 0, -7888, 24208),
    (2, 1, 0, 0, -6766, 30824), (1, 0, -1, 0, -5163, -8379),
    (1, 1, 0, 0, 4987, -16675), (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445), (4, 0, 0, 0, 3861, -11650),
    (2, 0, -3, 0, 3665, 14403), (0, 1, -2, 0, -2689, -7003),
    (2, 0, -1, 2, -2602, 0), (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322), (2, -2, 0, 0, 2236, -9884),
]
# Meeus table 47.B: latitude (1e-6 deg).
_B = [
    (0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693),
    (2, 0, 0, -1, 173237), (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271),
    (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198), (2, 0, 1, -1, 9266),
    (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359),
]


def _centuries(epoch: float) -> float:
    return (epoch + _DELTA_T - _J2000_UNIX) / 86400 / 36525


def _sin(deg: float) -> float:
    return math.sin(deg * _R)


def _cos(deg: float) -> float:
    return math.cos(deg * _R)


def _sun(T: float) -> tuple[float, float]:
    """Apparent ecliptic longitude (deg) and distance (km) of the sun."""
    L0 = 280.46646 + 36000.76983 * T
    M = 357.52911 + 35999.05029 * T
    e = 0.016708634 - 0.000042037 * T
    C = ((1.914602 - 0.004817 * T) * _sin(M) + (0.019993 - 0.000101 * T) * _sin(2 * M)
         + 0.000289 * _sin(3 * M))
    v = M + C
    R = 1.000001018 * (1 - e * e) / (1 + e * _cos(v)) * _AU_KM
    omega = 125.04 - 1934.136 * T
    return (L0 + C - 0.00569 - 0.00478 * _sin(omega)) % 360, R


def _moon(T: float) -> tuple[float, float, float]:
    """Apparent ecliptic longitude, latitude (deg) and distance (km) of the moon."""
    Lp = 218.3164477 + 481267.88123421 * T
    D = 297.8501921 + 445267.1114034 * T
    M = 357.5291092 + 35999.0502909 * T
    Mp = 134.9633964 + 477198.8675055 * T
    F = 93.2720950 + 483202.0175233 * T
    A1 = 119.75 + 131.849 * T
    A2 = 53.09 + 479264.290 * T
    A3 = 313.45 + 481266.484 * T
    E = 1 - 0.002516 * T - 0.0000074 * T * T

    sl = sr = sb = 0.0
    for d, m, mp, f, cl, cr in _LR:
        arg = d * D + m * M + mp * Mp + f * F
        ecc = E ** abs(m)
        sl += cl * ecc * _sin(arg)
        sr += cr * ecc * _cos(arg)
    for d, m, mp, f, cb in _B:
        sb += cb * E ** abs(m) * _sin(d * D + m * M + mp * Mp + f * F)

    sl += 3958 * _sin(A1) + 1962 * _sin(Lp - F) + 318 * _sin(A2)
    sb += (-2235 * _sin(Lp) + 382 * _sin(A3) + 175 * _sin(A1 - F) + 175 * _sin(A1 + F)
           + 127 * _sin(Lp - Mp) - 115 * _sin(Lp + Mp))

    omega = 125.04452 - 1934.136261 * T
    L_sun = 280.4665 + 36000.7698 * T
    nutation = (-17.20 * _sin(omega) - 1.32 * _sin(2 * L_sun) - 0.23 * _sin(2 * Lp)
                + 0.21 * _sin(2 * omega)) / 3600
    return (Lp + sl / 1e6 + nutation) % 360, sb / 1e6, 385000.56 + sr / 1000


def elongation(epoch: float) -> float:
    """Moon minus sun ecliptic longitude: 0 new, 90 first quarter, 180 full."""
    T = _centuries(epoch)
    return (_moon(T)[0] - _sun(T)[0]) % 360


def position(epoch: float) -> dict:
    T = _centuries(epoch)
    lam, beta, delta = _moon(T)
    lam0, R = _sun(T)
    # Geocentric elongation, then the sun-moon-earth phase angle (Meeus 48.2-48.3).
    cos_psi = _cos(beta) * _cos(lam - lam0)
    psi = math.acos(max(-1.0, min(1.0, cos_psi)))
    i = math.atan2(R * math.sin(psi), delta - R * math.cos(psi))
    return {
        "angle": (lam - lam0) % 360,
        "illum": (1 + math.cos(i)) / 2 * 100,
        "lon": lam,
        "dist_km": delta,
    }


def _solve(guess: float, target: float) -> float:
    """Newton-ish refinement of the time when the elongation equals `target`."""
    for _ in range(10):
        miss = (target - elongation(guess) + 180) % 360 - 180
        guess += miss / _SYNODIC_RATE * 86400
        if abs(miss) < 1e-6:
            break
    return guess


def next_event(after: float) -> tuple[float, int]:
    """The first new/quarter/full moon strictly after `after`, as (epoch, kind)."""
    e = elongation(after)
    k = int(e // 90) + 1
    while True:
        target = (k * 90) % 360
        guess = after + ((target - e) % 360 or 360) / _SYNODIC_RATE * 86400
        t = _solve(guess, target)
        if t > after + 1:
            return t, k % 4
        k += 1


def events(center: float, days: float = 31) -> list[tuple[float, int]]:
    """All principal phases within ±days of `center`, oldest first."""
    out = []
    t = center - days * 86400
    while True:
        t, kind = next_event(t)
        if t > center + days * 86400:
            return out
        out.append((t, kind))
