# SPDX-License-Identifier: AGPL-3.0-or-later
"""A marathon's meetings as a visitor reads them: by day, then by part of
the day, with the one on now marked. 24 or more a day stay easy to scan."""

from collections import Counter
from datetime import timedelta

from . import times

# (first hour, key, label). A part holds the meetings that start in it.
PARTS = [
    (0, "overnight", "Overnight", "moon"),
    (6, "morning", "Morning", "sunrise"),
    (12, "afternoon", "Afternoon", "sun"),
    (18, "evening", "Evening", "sunset"),
]
DAY_MINUTES = 24 * 60


def _join(meeting, state):
    """The link of a meeting's own Join button. One with its own link has the
    button all along; the marathon's link, the same for every meeting, is only
    in the row of the one that is on."""
    soon = state == "next" and meeting.online_url
    return meeting.join_url if state == "now" or soon else None


def _row(meeting, tz_name, now):
    start, end = times.to_local(meeting.starts_at, tz_name), times.to_local(meeting.ends_at, tz_name)
    minute = start.hour * 60 + start.minute
    length = max(5, int((meeting.ends_at - meeting.starts_at).total_seconds() // 60))
    state = "past" if meeting.ends_at <= now else "now" if meeting.starts_at <= now else "next"
    return {
        "id": meeting.id,
        "meeting": meeting,
        "start": start,
        "end": end,
        "time": times.clock(start),
        "until": times.clock(end),
        "duration": times.duration(meeting.ends_at - meeting.starts_at),
        "state": state,
        "join": _join(meeting, state),
        "left": round(minute / DAY_MINUTES * 100, 3),
        "width": round(min(length, DAY_MINUTES - minute) / DAY_MINUTES * 100, 3),
    }


def _parts(rows):
    out = []
    for i, (first, key, label, icon) in enumerate(PARTS):
        until = PARTS[i + 1][0] if i + 1 < len(PARTS) else 24
        inside = [r for r in rows if first <= r["start"].hour < until]
        if inside:
            out.append({"key": key, "label": label, "icon": icon, "rows": inside})
    return out


def days(marathon, tz_name, now=None):
    """``[{date, key, label, rows, parts, state, first, last}, ...]``."""
    now = now or times.utcnow()
    today = times.to_local(now, tz_name).date()
    grouped = {}
    for meeting in marathon.meetings:
        row = _row(meeting, tz_name, now)
        grouped.setdefault(row["start"].date(), []).append(row)
    out = []
    for day, rows in sorted(grouped.items()):
        out.append(
            {
                "date": day,
                "key": day.isoformat(),
                "label": day.strftime("%a, %b %-d"),
                "is_today": day == today,
                "rows": rows,
                "parts": _parts(rows),
                "state": "past" if all(r["state"] == "past" for r in rows) else "next",
                "first": rows[0]["time"],
                "last": rows[-1]["until"],
            }
        )
    return out


def current_day(day_list):
    """The day to open on: the one with a meeting on now or still to come,
    else the first."""
    for day in day_list:
        if day["state"] != "past":
            return day["key"]
    return day_list[0]["key"] if day_list else ""


def facts(marathon):
    """What the meetings add up to: how many, how long, any gaps."""
    rows = marathon.meetings
    if not rows:
        return {"count": 0, "hours": 0, "nonstop": False}
    covered, latest, gap = 0.0, rows[0].starts_at, False
    for r in rows:
        if r.starts_at - latest > timedelta(minutes=30):
            gap = True
        if r.ends_at > latest:
            covered += (r.ends_at - max(latest, r.starts_at)).total_seconds()
            latest = r.ends_at
    hours = round(covered / 3600)
    return {"count": len(rows), "hours": hours, "nonstop": not gap and hours >= 12}


def _usual(values):
    """The value at least half of them share, or ""."""
    value, times_seen = Counter(values).most_common(1)[0] if values else ("", 0)
    return value if times_seen * 2 >= len(values) else ""


def usual(marathon, day_list):
    """The length and language most meetings have. The schedule says these
    once, and a meeting only says what is different about it."""
    rows = [r for day in day_list for r in day["rows"]]
    spoken = [r["meeting"].language or marathon.language or "" for r in rows]
    return {"duration": _usual([r["duration"] for r in rows]), "language": _usual(spoken)}
