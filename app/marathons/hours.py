# SPDX-License-Identifier: AGPL-3.0-or-later
"""The hours of the day meetings are on in, for the hour filter and the
clocks some heroes draw. An hour is one of the clock a marathon is shown on
(times.display_zone), so a result always reads the hour asked for."""

from datetime import timedelta
from itertools import groupby

from . import queries, times

HOUR = timedelta(hours=1)


def of(start, end, tz_name):
    """The hours of the day a time between two naive UTC ones touches."""
    local = times.to_local(start, tz_name)
    at = start - timedelta(minutes=local.minute, seconds=local.second)
    out = set()
    while at < end and len(out) < 24:
        out.add(times.to_local(at, tz_name).hour)
        at += HOUR
    return out


def keep(meetings, marathons, hour, visitor, start=None, end=None):
    """Only the meetings on in an hour, of ``queries.meetings_between()``'s
    answer; what lies outside ``start`` and ``end`` doesn't count."""
    clocks = {m.id: times.display_zone(m, visitor) for m in marathons}

    def is_on(row):
        first, last = max(row.starts_at, start or row.starts_at), min(row.ends_at, end or row.ends_at)
        return int(hour) in of(first, last, clocks[row.marathon_id])

    return {mid: [r for r in rows if is_on(r)] for mid, rows in meetings.items()}


def _row(marathon, meeting, visitor, now):
    tz_name = times.display_zone(marathon, visitor)
    start = times.to_local(meeting.starts_at, tz_name)
    return {
        "marathon": marathon,
        "meeting": meeting,
        "start": start,
        "until": times.clock(times.to_local(meeting.ends_at, tz_name)),
        "day": times.day_name(start, times.to_local(now, tz_name).date()),
        "zone": times.zone_label(tz_name, meeting.starts_at) if tz_name != visitor else "",
        "over": meeting.ends_at <= now,
        "live": meeting.starts_at <= now < meeting.ends_at,
    }


def meetings(f, visitor):
    """The meetings on in the hour of the filters: soonest first, past ones
    newest first."""
    now = times.utcnow()
    start, end = queries.window(f, visitor)
    marathons = queries.dated(queries.scoped(queries.public(), f), f, visitor).all()
    marathons = [m for m in marathons if m.status == "published"]
    found = queries.meetings_between(marathons, start or queries.EARLIEST, end or queries.LATEST)
    found = keep(found, marathons, f.hour, visitor, start, end)
    rows = [_row(m, r, visitor, now) for m in marathons for r in found[m.id]]
    rows.sort(key=lambda r: (r["meeting"].starts_at, r["marathon"].title.lower()))
    return rows[::-1] if f.is_past else rows


def by_day(rows):
    """``[(day, its rows), ...]`` in the order they come."""
    return [(day, list(of_day)) for day, of_day in groupby(rows, key=lambda r: r["day"])]
