"""Everything the user sees: the readout, the drawing, JSON, and the prompt segment."""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone

from .astro import FULL, PHASES, SIGNS, Moon, kind_phase, phase_emoji

DIM_COLOR = 240  # unlit side of the moon, secondary text


# ---------------------------------------------------------------- helpers

def use_color(flag: bool | None = None) -> bool:
    """--color/--no-color wins, then NO_COLOR (https://no-color.org), then isatty."""
    if flag is not None:
        return flag
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty() and os.environ.get("TERM") != "dumb"


def paint(text: str, color: int | None, on: bool, bold: bool = False) -> str:
    if not on or (color is None and not bold):
        return text
    codes = (["1"] if bold else []) + ([f"38;5;{color}"] if color is not None else [])
    return f"\x1b[{';'.join(codes)}m{text}\x1b[0m"


def span(seconds: float, compact: bool = False) -> str:
    """16d 10h, or 5h 20m on the last day. compact drops the space (prompt style)."""
    d, rem = divmod(int(seconds), 86400)
    h, rem = divmod(rem, 3600)
    sep = "" if compact else " "
    return f"{d}d{sep}{h}h" if d else f"{h}h{sep}{rem // 60}m"


def dms(deg: float, ascii_only: bool = False) -> str:
    """12.5 -> 12°30′, carrying a rounded-up 60′ into the degrees."""
    d = int(deg)
    m = int(round((deg - d) * 60))
    if m == 60:
        d, m = d + 1, 0
    return f"{d}°{m:02d}{chr(39) if ascii_only else '′'}"


def local(t: float) -> datetime:
    return datetime.fromtimestamp(t, timezone.utc).astimezone()


def _phase_label(index: int, cfg: dict) -> str:
    if cfg["style"] == "ascii":
        return PHASES[index][2]
    return phase_emoji(index, cfg["hemisphere"] == "south")


# ---------------------------------------------------------------- drawing

_RAMP_UNICODE = "░▒▓█"
_RAMP_ASCII = ".:oO@"


def art(angle: float, rows: int, south: bool = False, ascii_only: bool = False,
        color: int | None = None, on: bool = False) -> list[str]:
    """Draw the moon at elongation `angle` as `rows` lines, each 2*rows wide.

    Each character cell is supersampled 4x4: a sample is lit if its point on
    the sphere faces the sun. The fraction lit picks the shading character,
    so the terminator and the limb come out soft rather than jagged.
    """
    cols = rows * 2  # terminal cells are about twice as tall as they are wide
    e = math.radians(angle)
    side = -1 if south else 1  # waxing moon is lit on the right up north, left down south
    sx, sz = side * math.sin(e), -math.cos(e)  # sun direction; viewer looks along -z
    ramp = _RAMP_ASCII if ascii_only else _RAMP_UNICODE
    dark_char = "." if ascii_only else "·"
    n = 6
    lines = []
    for r in range(rows):
        line = []
        for c in range(cols):
            lit = disk = 0
            for j in range(n):
                v = 1 - 2 * (r + (j + 0.5) / n) / rows
                for i in range(n):
                    u = -1 + 2 * (c + (i + 0.5) / n) / cols
                    rr = u * u + v * v
                    if rr > 1:
                        continue
                    disk += 1
                    if u * sx + math.sqrt(1 - rr) * sz > 0:
                        lit += 1
            frac, cover = lit / (n * n), disk / (n * n)
            if frac >= 0.12:
                idx = min(len(ramp) - 1, int(frac * len(ramp)))
                line.append(paint(ramp[idx], color, on))
            elif cover >= 0.5:
                line.append(paint(dark_char, DIM_COLOR, on))
            else:
                line.append(" ")
        lines.append("".join(line))
    return lines


# ---------------------------------------------------------------- readout

def readout(m: Moon, cfg: dict, on: bool, art_override: bool | None = None) -> str:
    ascii_only = cfg["style"] == "ascii"
    south = cfg["hemisphere"] == "south"
    color = cfg["color"]
    dim = lambda s: paint(s, DIM_COLOR, on)  # noqa: E731

    def icon(s: str) -> str:
        return "" if ascii_only else f"{s}  "

    phase_name = PHASES[m.phase][1]
    bits = [paint(phase_name, color, on, bold=True)]
    if cfg["show_illum"]:
        bits.append(f"{m.illum:.0f}% lit")
    if cfg["show_age"]:
        bits.append(f"{m.age_days:.1f} days old")
    text = [icon(phase_emoji(m.phase, south)) + dim("  ·  ").join(bits)]

    if cfg["show_sign"]:
        glyph, name, _ = SIGNS[m.sign]
        text.append(f"{icon(glyph)}Moon in {name} {dms(m.sign_deg, ascii_only)}")

    if cfg["countdown"] != "off":
        t, kind = m.next(FULL if cfg["countdown"] == "full" else None)
        name = PHASES[kind_phase(kind)][1].lower()
        when = local(t)
        text.append(f"{icon(phase_emoji(kind_phase(kind), south))}next {name} in "
                    f"{span(t - m.when)}  " + dim(f"({when:%a %d %b at %H:%M})"))

    if cfg["upcoming"]:
        text.append("")
        text.append(dim("upcoming"))
        for t, kind in m.upcoming(4):
            idx = kind_phase(kind)
            text.append(f"{icon(phase_emoji(idx, south))}{PHASES[idx][1]:<14}  "
                        + dim(f"{local(t):%a %d %b  %H:%M}"))

    if m.note:
        text.append("")
        hint = "" if cfg["engine"] == "approx" else ". `ohmymoon fetch` tries again now."
        text.append(dim(f"{'!' if ascii_only else '⚠'} using the built-in approximation: "
                        f"{m.note}{hint}"))

    show_art = cfg["art"] if art_override is None else art_override
    if not show_art:
        return "\n".join(text)

    rows = cfg["art_size"]
    drawing = art(m.angle, rows, south, ascii_only, color, on)
    top = max(0, (rows - len(text)) // 2)
    height = max(rows, top + len(text))
    out = []
    for i in range(height):
        left = drawing[i] if i < rows else " " * (rows * 2)
        right = text[i - top] if 0 <= i - top < len(text) else ""
        out.append(f"{left}   {right}".rstrip())
    return "\n".join(out)


def to_json(m: Moon, cfg: dict) -> str:
    def iso(t: float) -> str:
        return local(t).isoformat(timespec="seconds")

    def event(t: float, kind: int) -> dict:
        return {"phase": PHASES[kind_phase(kind)][1], "time": iso(t)}

    nf = m.next(FULL)[0]
    glyph, name, _ = SIGNS[m.sign]
    return json.dumps({
        "time": iso(m.when),
        "engine": m.engine,
        "note": m.note,
        "phase": {"name": PHASES[m.phase][1],
                  "emoji": phase_emoji(m.phase, cfg["hemisphere"] == "south"),
                  "angle": round(m.angle, 3)},
        "illumination": round(m.illum, 2),
        "age_days": round(m.age_days, 3),
        "zodiac": {"sign": name, "glyph": glyph, "degrees": round(m.sign_deg, 3)},
        "ecliptic_longitude": round(m.lon, 4),
        "distance_km": round(m.dist_km),
        "last_new_moon": iso(m.last(0)),
        "next_full_moon": {"time": iso(nf), "in_seconds": int(nf - m.when)},
        "upcoming": [event(t, k) for t, k in m.upcoming(4)],
    }, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- prompt segment

def state_for(m: Moon, cfg: dict) -> dict:
    """What the prompt needs, precomputed. Shells only fill in the live countdown.

    The segment is: head [age] [sign] [countdown]. Head and sign are fixed
    until the next refresh; age and countdown are worked out by the shell
    from timestamps on every prompt, so they're never stale.
    """
    ascii_only = cfg["style"] == "ascii"
    head = _phase_label(m.phase, cfg)
    if cfg["show_illum"]:
        head += f" {m.illum:.0f}%"
    sign = ""
    if cfg["show_sign"]:
        sign = SIGNS[m.sign][2 if ascii_only else 0]
    cd_epoch, cd_label = 0, ""
    if cfg["countdown"] != "off":
        t, kind = m.next(FULL if cfg["countdown"] == "full" else None)
        cd_epoch, cd_label = int(t), _phase_label(kind_phase(kind), cfg)

    nt, nk = m.next()
    return {
        "computed": int(m.when),
        "engine": m.engine,
        "phase": PHASES[m.phase][1],
        "illum": f"{m.illum:.0f}",
        "sign": SIGNS[m.sign][1],
        "sign_deg": f"{m.sign_deg:.2f}",
        "dist_km": f"{m.dist_km:.0f}",
        "new_epoch": int(m.last(0)),
        "full_epoch": int(m.next(FULL)[0]),
        "next_epoch": int(nt),
        "next_phase": PHASES[kind_phase(nk)][1],
        "p_head": head,
        "p_age": 1 if cfg["show_age"] else 0,
        "p_sign": sign,
        "cd_epoch": cd_epoch,
        "cd_label": cd_label,
        "color": cfg["color"],
        "max_age": cfg["refresh_minutes"] * 60,
    }


def segment(state: dict, now: float) -> str:
    """Reference implementation of what the shell scripts print. Keep in sync."""
    if not state.get("p_head"):
        return ""
    parts = [state["p_head"]]
    if int(state.get("p_age", 0)):
        # round half up, like the shells do with integer maths
        tenths = (int(now - int(state["new_epoch"])) * 10 + 43200) // 86400
        parts.append(f"{tenths // 10}.{tenths % 10}d")
    if state.get("p_sign"):
        parts.append(state["p_sign"])
    cd = int(state.get("cd_epoch", 0))
    if cd:
        dt = cd - int(now)
        label = state["cd_label"]
        parts.append(f"{label} now" if dt <= 0 else f"{label} in {span(dt, compact=True)}")
    return " ".join(parts)
