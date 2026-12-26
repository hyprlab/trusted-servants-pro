# SPDX-License-Identifier: AGPL-3.0-or-later
"""The calendar's three views, laid out on the server.

Month: each week is a row of days with the marathons as ribbons over the days
they cover. Week: one line per marathon along seven days. Day: the hours from
top to bottom, and one column per marathon with every meeting in it."""

from datetime import date, datetime, timedelta

from . import times

VIEWS = ("month", "week", "day")
MONTH_LANES = 4


def week_start(day):
    """The Sunday on or before a day."""
    return day - timedelta(days=(day.weekday() + 1) % 7)


def local_days(marathon, visitor):
    """The first and last calendar day it touches, on the clock it is shown on."""
    tz_name = times.display_zone(marathon, visitor)
    first = times.to_local(marathon.starts_at, tz_name).date()
    last = times.to_local(marathon.ends_at - timedelta(minutes=1), tz_name).date()
    return first, max(first, last)


def span(view, day):
    """The first day shown and the day after the last one."""
    if view == "day":
        return day, day + timedelta(days=1)
    if view == "week":
        first = week_start(day)
        return first, first + timedelta(days=7)
    first = week_start(day.replace(day=1))
    after = (day.replace(day=1) + timedelta(days=32)).replace(day=1)
    return first, week_start(after - timedelta(days=1)) + timedelta(days=7)


def window(view, day):
    """The naive UTC window to look in, wide enough for every time zone."""
    first, after = span(view, day)
    base = datetime.min.time()
    return (
        datetime.combine(first, base) - timedelta(hours=14),
        datetime.combine(after, base) + timedelta(hours=14),
    )


def step(view, day, by):
    if view == "month":
        month = day.year * 12 + day.month - 1 + by
        return date(month // 12, month % 12 + 1, 1)
    return day + timedelta(days=by * (7 if view == "week" else 1))


def title(view, day):
    if view == "month":
        return day.strftime("%B %Y")
    if view == "day":
        return day.strftime("%A, %B %-d, %Y")
    first, after = span(view, day)
    last = after - timedelta(days=1)
    if first.month == last.month:
        return f"{first.strftime('%B %-d')} to {last.strftime('%-d, %Y')}"
    return f"{first.strftime('%b %-d')} to {last.strftime('%b %-d, %Y')}"


def _lay_ribbons(spans, first):
    """Put each marathon of a week in the first lane free on its days."""
    lanes, ribbons = [], []
    last = first + timedelta(days=6)
    for m, start, end in spans:
        a, b = max(start, first), min(end, last)
        if a > b:
            continue
        lane = next((i for i, busy in enumerate(lanes) if busy < a), None)
        if lane is None:
            lane = len(lanes)
            lanes.append(b)
        lanes[lane] = b
        ribbons.append(
            {
                "marathon": m,
                "lane": lane,
                "column": (a - first).days + 1,
                "days": (b - a).days + 1,
                "starts": start >= first,
                "ends": end <= last,
            }
        )
    return ribbons


def month(marathons, day, visitor, today):
    """The weeks of a month: their days and the ribbons over them."""
    first, after = span("month", day)
    spans = [(m, *local_days(m, visitor)) for m in marathons]
    spans.sort(key=lambda s: (s[1], -(s[2] - s[1]).days, s[0].title.lower()))
    weeks = []
    while first < after:
        ribbons = _lay_ribbons(spans, first)
        cells = []
        for i in range(7):
            on = first + timedelta(days=i)
            here = [r for r in ribbons if r["column"] <= i + 1 < r["column"] + r["days"]]
            cells.append(
                {
                    "date": on,
                    "in_month": on.month == day.month,
                    "is_today": on == today,
                    "count": len(here),
                    "more": len([r for r in here if r["lane"] >= MONTH_LANES]),
                    "colors": [r["marathon"].color for r in here[:4]],
                }
            )
        shown = [r for r in ribbons if r["lane"] < MONTH_LANES]
        weeks.append({"days": cells, "ribbons": shown, "lanes": max([r["lane"] + 1 for r in shown] or [0])})
        first += timedelta(days=7)
    return weeks


def agenda(marathons, view, day, visitor, today):
    """The days that have marathons, each with its list: the phone's month
    and week."""
    first, after = span(view, day)
    if view == "month":
        first = day.replace(day=1)
        after = step("month", day, 1)
    spans = [(m, *local_days(m, visitor)) for m in marathons]
    out = []
    while first < after:
        here = [m for m, a, b in spans if a <= first <= b]
        if here:
            out.append({"date": first, "label": times.day_name(first, today), "marathons": here})
        first += timedelta(days=1)
    return out


def _bar(start, end, first, minutes):
    """Where a run of time sits along a line, in percent, or None."""
    a = (start.replace(tzinfo=None) - first).total_seconds() / 60
    b = (end.replace(tzinfo=None) - first).total_seconds() / 60
    left, right = max(0.0, a), min(float(minutes), b)
    if right <= left:
        return None
    return {
        "left": round(left / minutes * 100, 3),
        "width": round((right - left) / minutes * 100, 3),
        "starts": a >= 0,
        "ends": b <= minutes,
    }


def lines(marathons, meetings, view, day, visitor):
    """The week's or the day's lines: ``[{marathon, tz, bar, rows}, ...]``.
    ``meetings`` is queries.meetings_between()'s answer."""
    first, after = span(view, day)
    origin = datetime.combine(first, datetime.min.time())
    minutes = (after - first).days * 24 * 60
    now = times.utcnow()
    out = []
    for m in marathons:
        tz_name = times.display_zone(m, visitor)
        bar = _bar(times.to_local(m.starts_at, tz_name), times.to_local(m.ends_at, tz_name), origin, minutes)
        if not bar:
            continue
        rows = []
        for r in meetings.get(m.id, []):
            start, end = times.to_local(r.starts_at, tz_name), times.to_local(r.ends_at, tz_name)
            place = _bar(start, end, origin, minutes)
            if place:
                state = "past" if r.ends_at <= now else "now" if r.starts_at <= now else "next"
                rows.append({"meeting": r, "time": times.clock(start), "state": state, **place})
        out.append({"marathon": m, "tz": tz_name, "bar": bar, "rows": rows, "lanes": _stack(rows)})
    if view == "day":  # what has ended stands after what is still to come
        out.sort(key=lambda line: line["marathon"].ends_at <= now)
    return out


def _stack(rows):
    """Give meetings held at the same time (several rooms) a lane each, and
    return how many lanes the line needs."""
    free = []
    for row in rows:
        lane = next((i for i, until in enumerate(free) if until <= row["left"] + 0.01), len(free))
        if lane == len(free):
            free.append(0)
        free[lane] = row["left"] + row["width"]
        row["lane"] = lane
    return max(1, len(free))


def now_mark(view, day, visitor):
    """How far along the line the present is, in percent, or None."""
    first, after = span(view, day)
    now = times.to_local(times.utcnow(), visitor).replace(tzinfo=None)
    minutes = (after - first).days * 24 * 60
    at = (now - datetime.combine(first, datetime.min.time())).total_seconds() / 60
    return round(at / minutes * 100, 3) if 0 <= at < minutes else None
