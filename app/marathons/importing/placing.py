# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which day a time falls on, and which half of it when it doesn't say."""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from functools import cached_property

from .. import times
from ..schedule_edit import MAX_ROWS, TEXT
from . import online, zones
from .clock import DAY, HALF

LEFT_SHOWN = 60
# What a list says of an hour nobody has taken yet.
_WHO = r"(?:chair(?:person)?|speaker|leader|host|volunteer|someone)s?"
_FREE = re.compile(
    r"\W*(?:(?:still )?(?:open|available|free|empty|unfilled)(?: slot| spot)?"
    rf"|tb[ad]|(?:{_WHO} )?(?:needed|wanted)"
    rf"|(?:still )?(?:needs?|seeking|looking for) (?:an? )?{_WHO})?\W*",
    re.I,
)
BACK = 360  # a step back of more than six hours is the next day


class ReadError(ValueError):
    """What can't be read, in words for the group."""


@dataclass
class Clue:
    """What is known of the marathon: its start on its own clock, its time
    zone, and whether people can join it online."""

    start: datetime
    tz: str
    online: bool = True

    @cached_property
    def zone(self):
        """The short name of that zone, as in zones.py."""
        return zones.like(self.tz, self.start)

    @property
    def minute(self):
        return self.start.hour * 60 + self.start.minute


class Placer:
    """Follows a list in its order."""

    def __init__(self, clue, by_24=False, zone=""):
        """``zone`` is the one of every time that names none."""
        self.clue, self.by_24, self.zone = clue, by_24, zone
        self.carried = ""
        self.day, self.last, self.overnight = clue.start.date(), None, False
        self.rows, self.left, self.said = [], [], []

    def on(self, day):
        """A heading: the rows from here on are on this day."""
        self.overnight = self.last is not None and (self.last >= 1320 or self.last < BACK)
        self.day, self.last = day, None

    def _half(self, minute):
        """A time that doesn't say its half runs on from the one before; the
        first is in the half of the day the marathon starts in."""
        early = minute % HALF
        if self.last is not None:
            return next((m for m in (early, early + HALF) if m >= self.last), early)
        if self.overnight:
            return early
        off = [min((m - self.clue.minute) % DAY, (self.clue.minute - m) % DAY) for m in (early, early + HALF)]
        return early if off[0] <= off[1] else early + HALF

    def place(self, minute, said, dated=False):
        """The start of a row. A ``dated`` one has its own day in the list."""
        if not said and not self.by_24:
            minute = self._half(minute)
        back = self.last is not None and self.last - minute > BACK
        starts = datetime.combine(self.day, time()) + timedelta(minutes=minute)
        # "Dec 24, 12:30 AM" after 11 PM means the night that follows, when
        # the marathon hadn't started by the one before.
        if back and (not dated or starts < self.clue.start):
            self.day += timedelta(days=1)
            starts += timedelta(days=1)
        self.last = minute
        return starts

    def _on_our_clock(self, starts, named):
        zone = zones.key(named) if named else self.zone
        if not zone or zone == self.clue.zone or zone not in zones.ZONES:
            return starts
        self.carried = zone
        return zones.carry(starts, zone, self.clue.tz)

    def add(self, starts, length, fields, zone=""):
        if len(self.rows) >= MAX_ROWS:
            raise ReadError(f"That is more than {MAX_ROWS} meetings. Bring in a part of it at a time.")
        row = {k: " ".join(str(v).split())[: TEXT[k]] for k, v in fields.items() if k in TEXT and v}
        self.rows.append({**row, "at": self._on_our_clock(starts, zone), "minutes": length})

    def leave(self, line):
        """A line of no meeting. One with a meeting link or ID is about the
        whole marathon."""
        if said := self.clue.online and online.read(line):
            self.said.append((line, said))
        if line.strip() and (not said or online.says_more(line)):
            self._leave(line)

    def _leave(self, line):
        self.left.append(" ".join(line.split())[:140])

    def result(self):
        """``{rows, left, free, carried, online}`` as the browser gets it.
        ``free`` counts the hours nobody has taken: they are open slots."""
        joining, others = online.together(self.said)
        for line in others:
            if not online.says_more(line):
                self._leave(line)
        starts = sorted({row["at"] for row in self.rows})
        after = dict(zip(starts, starts[1:], strict=False))
        taken = [row for row in self.rows if not _is_free(row)] or self.rows
        rows = []
        for row in taken:
            at = row.pop("at")
            ends = after.get(at)
            upto = int((ends - at).total_seconds() // 60) if ends else 0
            rows.append(
                {
                    **row,
                    "date": at.date().isoformat(),
                    "start": at.strftime("%H:%M"),
                    "open": not row["minutes"],
                    "upto": upto,
                }
            )
        return {
            "rows": rows,
            "left": self.left[:LEFT_SHOWN],
            "left_count": len(self.left),
            "free": len(self.rows) - len(taken),
            "carried": times.zone_name(zones.ZONES.get(self.carried, "")),
            "online": joining,
        }


def _is_free(row):
    said = " ".join(row.get(k, "") for k in ("title", "speaker", "host", "notes"))
    return bool(_FREE.fullmatch(said))
