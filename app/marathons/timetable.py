# SPDX-License-Identifier: AGPL-3.0-or-later
"""When a marathon is really on. Some run around the clock, others hold a
meeting a day for two weeks, so its first start and last end say little: this
reads the hours from its meetings. One without a schedule is on all along."""

from collections import Counter
from datetime import datetime, timedelta
from functools import cached_property

from ..models import db
from ..models.marathons import Marathon, MarathonMeeting
from . import times

BREAK = timedelta(minutes=15)  # a marathon goes on through one this short
NIGHT = timedelta(hours=6)  # after a longer one it is on another day
DAY = 24 * 60  # minutes


def _joined(spans, gap):
    """Spans in order, with those no further apart than ``gap`` as one."""
    out = []
    for start, end in spans:
        if out and start - out[-1][1] <= gap:
            out[-1] = (out[-1][0], max(out[-1][1], end))
        else:
            out.append((start, end))
    return out


def _in_a_row(days):
    return all(b - a == timedelta(days=1) for a, b in zip(days, days[1:], strict=False))


class Timetable:
    """``meetings`` are ``(start, end, id)`` in order, in naive UTC."""

    nonstop = False  # on all day, every day

    def __init__(self, marathon, meetings):
        self.first, self.last = marathon.starts_at, marathon.ends_at
        self.meetings = meetings

    @cached_property
    def runs(self):
        """The stretches it is on without a real break."""
        if not self.meetings:
            return [(self.first, self.last)]
        runs = _joined([m[:2] for m in self.meetings], BREAK)
        if runs[0][0] - self.first <= BREAK:
            runs[0] = (self.first, runs[0][1])
        if self.last - runs[-1][1] <= BREAK:
            runs[-1] = (runs[-1][0], self.last)
        return runs

    @cached_property
    def sittings(self):
        """The same with only the long breaks: a day's meetings as one."""
        return _joined(self.runs, NIGHT)

    def is_on(self, now):
        return any(start <= now < end for start, end in self.runs)

    def left(self, now):
        """How much of it is still to come, breaks aside."""
        return sum((end - max(start, now) for start, end in self.runs if end > now), timedelta())

    @property
    def length(self):
        return self.left(self.first)

    def following(self, now):
        """When it is on again, or None."""
        return next((start for start, _ in self.runs if start > now), None)

    def current(self, now):
        """The id of the meeting that is on, or None."""
        return next((mid for start, end, mid in self.meetings if start <= now < end), None)

    def turn(self, now):
        """When what a page says about it is next out of date, or None."""
        moments = [t for span in (*self.runs, *self.meetings) for t in span[:2] if t > now]
        return min(moments, default=None)

    # ———— In words ————

    def _clocks(self, tz_name):
        """``[(first day, last day, its hours), ...]`` for each sitting. A day
        long or more, it says which day it ends."""
        out = []
        for start, end in self.sittings:
            a, b = times.to_local(start, tz_name), times.to_local(end, tz_name)
            last = (b - timedelta(minutes=1)).date()
            later = (last - a.date()).days if end - start >= timedelta(days=1) else 0
            ends = {0: "", 1: " the next day"}.get(later, f", {later} days later")
            out.append((a.date(), last, f"{times.short_clock(a)} to {times.short_clock(b)}{ends}"))
        return out

    def hours(self, tz_name):
        """ "9 AM to 5 PM", "3 PM to 4 PM daily" or "Times vary by day"."""
        clocks = self._clocks(tz_name)
        usual, seen = Counter(hours for _, _, hours in clocks).most_common(1)[0]
        if len(clocks) == 1:
            return usual
        if seen == len(clocks):
            return f"{usual} daily" if _in_a_row([day for day, _, _ in clocks]) else f"{usual} on {seen} days"
        return f"{usual} most days" if seen * 3 >= len(clocks) * 2 else "Times vary by day"

    def hours_on(self, day, tz_name):
        """Its hours on one of its days."""
        if len(self.sittings) == 1:
            return self.hours(tz_name)
        return ", ".join(hours for first, last, hours in self._clocks(tz_name) if first <= day <= last)

    def days(self, tz_name):
        """The calendar days it is on, ``[(first, last), ...]``, days in a
        row as one."""
        spans = [(first, max(first, last)) for first, last, _ in self._clocks(tz_name)]
        return _joined(spans, timedelta(days=1))


class Daily(Timetable):
    """One held every day of the year, at the same hours on its own clock. It
    never ends, so it says the hours of a day and not what is left."""

    def __init__(self, marathon):
        super().__init__(marathon, [])
        self.zone, self.daily = marathon.timezone, timedelta(minutes=marathon.daily_minutes)
        self.nonstop = marathon.daily_minutes >= DAY

    def ahead(self, now):
        """The run that is on or next, and the two after it."""
        clock = times.to_local(self.first, self.zone).time()
        today = times.to_local(now, self.zone).date()
        starts = [datetime.combine(today + timedelta(days=n), clock) for n in range(-1, 4)]
        runs = [tuple(times.to_utc(t, self.zone) for t in (start, start + self.daily)) for start in starts]
        return [run for run in runs if run[1] > now][:3]

    @cached_property
    def runs(self):
        return self.ahead(times.utcnow())[:1]

    @property
    def length(self):
        return self.daily

    def is_on(self, now):
        return self.ahead(now)[0][0] <= now

    def left(self, now):
        start, end = self.ahead(now)[0]
        return end - max(start, now)

    def following(self, now):
        return None if self.nonstop else next(start for start, _ in self.ahead(now) if start > now)

    def turn(self, now):
        return min(t for run in self.ahead(now) for t in run if t > now)

    def hours(self, tz_name):
        if self.nonstop:
            return "24 hours"
        return " to ".join(times.short_clock(times.to_local(t, tz_name)) for t in self.runs[0])


def of(marathons):
    """``{marathon id: Timetable}`` in one query."""
    meetings = {m.id: [] for m in marathons}
    row = MarathonMeeting
    found = db.session.query(row.marathon_id, row.starts_at, row.ends_at, row.id)
    if meetings:
        for mid, *meeting in found.filter(row.marathon_id.in_(meetings)).order_by(row.starts_at, row.id):
            meetings[mid].append(tuple(meeting))
    return {m.id: Daily(m) if m.daily_minutes else Timetable(m, meetings[m.id]) for m in marathons}


def on_now(now):
    """The ids of the marathons that are on."""
    m = Marathon
    begun = db.session.query(m.id, m.starts_at, m.ends_at, m.timezone, m.daily_minutes).filter(
        Marathon.status == "published", Marathon.starts_at <= now, Marathon.ends_at > now
    )
    return [mid for mid, table in of(begun.all()).items() if table.is_on(now)]
