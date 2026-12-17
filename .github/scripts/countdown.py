#!/usr/bin/env python3
"""Render countdown.svg: next season change (equinox / solstice), christmas, new year.

usage: countdown.py <out.svg>
The workflow re-runs this every 30 minutes and commits the result to the
`output` branch, so the numbers stay fresh on the profile README.
"""
import math
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("UTC")  # timezone used for christmas / new year midnights + "updated" stamp

# ---------------------------------------------------------------- solar longitude
def sun_longitude(jd: float) -> float:
    """Apparent geocentric longitude of the sun in degrees (Meeus, low precision)."""
    t = (jd - 2451545.0) / 36525.0
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = math.radians(357.52911 + 35999.05029 * t - 0.0001537 * t * t)
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
         + (0.019993 - 0.000101 * t) * math.sin(2 * m)
         + 0.000289 * math.sin(3 * m))
    omega = math.radians(125.04 - 1934.136 * t)
    return (l0 + c - 0.00569 - 0.00478 * math.sin(omega)) % 360.0


def to_jd(dt: datetime) -> float:
    return dt.timestamp() / 86400.0 + 2440587.5


def from_jd(jd: float) -> datetime:
    return datetime.fromtimestamp((jd - 2440587.5) * 86400.0, tz=timezone.utc)


SEASONS = [
    (0.0, "spring equinox", (3, 20.6)),
    (90.0, "summer solstice", (6, 21.4)),
    (180.0, "autumn equinox", (9, 23.0)),
    (270.0, "winter solstice", (12, 21.4)),
]


def season_events(year: int):
    """Return [(utc_datetime, name)] for the four season changes of `year`."""
    events = []
    for target, name, (month, day_float) in SEASONS:
        day = int(day_float)
        guess = datetime(year, month, day, tzinfo=timezone.utc) + timedelta(days=day_float - day)
        jd = to_jd(guess)
        for _ in range(10):
            diff = ((target - sun_longitude(jd) + 180.0) % 360.0) - 180.0
            jd += diff / 0.98564736  # mean motion, deg/day
            if abs(diff) < 1e-6:
                break
        events.append((from_jd(jd), name))
    return events


# ---------------------------------------------------------------- targets
def next_season(now: datetime):
    for year in (now.year, now.year + 1):
        for when, name in sorted(season_events(year)):
            if when > now:
                return when, name
    raise RuntimeError("no season found")


def next_fixed(now: datetime, month: int, day: int):
    for year in (now.year, now.year + 1):
        when = datetime(year, month, day, tzinfo=TZ)
        if when > now:
            return when, when.astimezone(timezone.utc)
    raise RuntimeError("no date found")


def fmt(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    days, rem = divmod(minutes, 1440)
    hours, mins = divmod(rem, 60)
    if days:
        return f"{days}d {hours:02d}h {mins:02d}m"
    if hours:
        return f"{hours}h {mins:02d}m"
    return f"{mins}m"


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- svg
AMBER, GREEN, GREY, DIM = "#E8A045", "#39D353", "#8b949e", "#6e7681"


def render(now_utc: datetime) -> str:
    now = now_utc.astimezone(TZ)
    season_when, season_name = next_season(now_utc)
    rows = [
        (season_name, fmt(season_when - now_utc)),
        ("christmas", fmt(next_fixed(now_utc, 12, 25)[0] - now_utc)),
        ("new year", fmt(next_fixed(now_utc, 1, 1)[0] - now_utc)),
    ]
    stamp = now.strftime("%d %b %Y, %H:%M ") + (now.tzname() or "UTC")

    width, height = 540, 132
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="countdown: {esc("; ".join(f"{k} in {v}" for k, v in rows))}">',
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" fill="#000000" stroke="#30363d"/>',
        '<g font-family="\'DejaVu Sans Mono\', \'Liberation Mono\', Menlo, Consolas, monospace" text-anchor="middle">',
    ]
    y = 38
    for label, value in rows:
        parts.append(
            f'<text x="{width / 2}" y="{y}" font-size="15" fill="{GREY}">'
            f'<tspan fill="{AMBER}">{esc(label)}</tspan> in '
            f'<tspan fill="{GREEN}">{esc(value)}</tspan></text>'
        )
        y += 28
    parts.append(
        f'<text x="{width / 2}" y="{height - 16}" font-size="10.5" fill="{DIM}">'
        f"updated {esc(stamp)} · refreshes every 30 min</text>"
    )
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "countdown.svg"
    if len(sys.argv) > 2 and sys.argv[2] == "--debug":
        for year in (2026, 2027):
            for when, name in season_events(year):
                print(year, name, when.strftime("%Y-%m-%d %H:%M UTC"))
        return
    now = datetime.now(timezone.utc)
    if len(sys.argv) > 2:  # fixed timestamp for testing: ISO 8601
        now = datetime.fromisoformat(sys.argv[2]).astimezone(timezone.utc)
    svg = render(now)
    parent = os.path.dirname(out)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(svg)
    print(f"wrote {out} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
