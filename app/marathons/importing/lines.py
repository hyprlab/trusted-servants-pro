# SPDX-License-Identifier: AGPL-3.0-or-later
"""A pasted list, in whatever shape it came: the time first, last or on a line
of its own, days as headings or beside the time, details on more lines."""

import re
from dataclasses import dataclass, field
from datetime import date

from . import clock, words, zones
from .days import Days, only_a_day
from .placing import Placer

_BULLET = re.compile(r"^[^\w(]+")
_NUMBER = re.compile(r"^\d{1,3}[.)]\s+")
_BEFORE = re.compile(
    r"[\s,:;@(|–—-]*(?:\b(?:at|from|start(?:s|ing)?|time|when|between)\b\s*:?)?[\s(|]*$", re.I
)
_AFTER = re.compile(r"^[ \-–—:|,;•*.)\]]+")
_STARTS_BARE = re.compile(r"\d{1,2}\s")
# What a message says around its list, and not about the meeting before it.
_CHAT = re.compile(
    r"(?:see you|hope to see|thanks?\b|thank you|please\b|all times"
    r"|join us|we look forward|questions\b|love (?:and|&))",
    re.I,
)
AHEAD = 12  # lines looked at for the next time after a bare number
WIDEST = 600  # characters of a line that are read
_HALVES = re.compile(r"\d\s*[ap]\.?m?\b", re.I)


@dataclass
class Line:
    raw: str
    day: date | None = None
    time: clock.Found | None = None
    words: str = ""
    more: list = field(default_factory=list)

    @property
    def is_text(self):
        return bool(self.raw) and not self.time and not self.day

    @property
    def is_bare(self):
        return bool(self.time) and not self.words


class _Lines:
    def __init__(self, clue, text, loose):
        self.last, self.new_day, self.following = None, False, []
        self.zone, self.loose, self.days = clue.zone, loose, Days(clue.start.date(), text)

    def _next(self, following):
        """The next time in the lines that follow, or None when a day or the
        end comes first."""
        for line in following:
            text = _BULLET.sub("", line)
            found = clock.find(text)
            if found or clock.opening_hour(text) is not None:
                return found.minute if found else clock.opening_hour(text)
            if text and self.days.lead(text)[0]:
                return None
        return None

    def _fits(self, text, following):
        """Whether a bare number after a gap, such as the first hour of the
        morning, is one: it opens a name and comes before the next time."""
        hour = clock.opening_hour(text)
        if hour is None or self.last is None:
            return False
        until = self._next(following)
        return (
            0
            < (hour - self.last) % clock.HALF
            < (clock.HALF if until is None else (until - self.last) % clock.HALF or clock.HALF)
        )

    def _timed(self, raw, text, day=None):
        """The line with its time taken out, or None when it has none."""
        bare = self.loose or self._runs_on(text) or self._fits(text, self.following)
        found = clock.find(text, loose=bare, zone=self.zone)
        if not found:
            return None
        self.last = found.minute
        before, after = _BEFORE.sub("", text[: found.begin]), _AFTER.sub("", text[found.end :])
        minutes, rest = clock.take_length(" - ".join(filter(str.strip, [before, after])))
        found.length = found.length or minutes
        if not day:
            day, rest = self.days.inside(rest)
        return Line(raw, day, found, rest.strip())

    def _runs_on(self, text):
        """Whether a bare number is the next hour of the list, or the first
        one of a day."""
        if not _STARTS_BARE.match(text):
            return False
        return (
            self.new_day or self.last is not None and 0 < (int(text[:2]) * 60 - self.last) % clock.HALF <= 180
        )

    def _dated(self, raw, text):
        """A heading, or a line that starts with its day."""
        day, sure, rest = self.days.lead(text)
        if not day:
            return None
        if only_a_day(rest):
            return Line(raw, day)
        opening = _AFTER.sub("", rest).lstrip("@ ")
        line = self._timed(raw, re.sub(r"^(?:at|from)\s+", "", opening, flags=re.I), day)
        # "Sunday Morning Meditation 6 AM" is a name, not a day.
        return line if line and (sure or line.time.begin == 0) else None

    def read(self, raw, following):
        raw, self.following = raw.strip(), following
        text = _BULLET.sub("", re.sub(r"\*\*|__|`", "", raw))
        if not text:
            return Line("")
        line = self._dated(raw, text)
        if not line and _NUMBER.match(text):
            line = self._timed(raw, _NUMBER.sub("", text))
        line = line or self._timed(raw, text) or Line(raw, words=text)
        if line.day:
            self.days.name(line.day)
        self.new_day = bool(line.day) and not line.time
        return line


def _title_first(lines):
    """Whether the lines around a time on its own come before it, as in
    "Gratitude / 6 PM", and not after it."""
    votes = 0
    for i, line in enumerate(lines):
        if line.is_bare:
            before = i > 0 and lines[i - 1].is_text
            after = i + 1 < len(lines) and lines[i + 1].is_text
            votes += before - after
    return votes > 0


def _gather(lines, placer):
    """Give every line without a time to the meeting it belongs to; one that
    belongs to none is left over. Yields the headings and the meetings."""
    title_first, out, now, gap = _title_first(lines), [], None, False
    for i, line in enumerate(lines):
        following = lines[i + 1] if i + 1 < len(lines) else None
        if line.time or line.day:
            now = line if line.time else None
            out.append(line)
        elif line.is_text and title_first and following and following.is_bare:
            following.words = line.words
        elif (
            line.is_text and now and not _CHAT.match(line.words) and (not gap or not (now.words or now.more))
        ):
            now.more.append(line.words)
        else:
            placer.leave(line.raw)
        gap = not line.raw or (gap and line.is_text)
    return out


def _timed(lines):
    return sum(1 for line in lines if line.time)


def _by_24(text, lines):
    """Whether the list runs on a 24-hour clock."""
    times = [line.time.minute for line in lines if line.time]
    return bool(times) and max(times) >= 780 and not _HALVES.search(text)


def _unrolled(line, zone):
    """A whole schedule on one line, as some pages paste, cut at its times."""
    cuts, pos = [], 0
    while len(line) > 60 and (found := clock.find(line[pos : pos + WIDEST], zone=zone)):
        cuts.append(pos + found.begin)
        pos += found.end
    if len(cuts) < 3 or cuts[0] > 40:
        return [line[:WIDEST]]
    edges = [0, *cuts[1:], len(line)]
    return [line[a:b][:WIDEST] for a, b in zip(edges, edges[1:], strict=False)]


def read(text, clue):
    """``{rows, left}`` of a list."""
    whole = text.replace("\r\n", "\n").replace("\r", "\n").replace("\xa0", " ").split("\n")
    raw = [piece for line in whole for piece in _unrolled(line, clue.zone)]
    strict, loose = _Lines(clue, text, False), _Lines(clue, text, True)
    after = [raw[i + 1 : i + 1 + AHEAD] for i in range(len(raw))]
    lines, bare = [list(map(reader.read, raw, after)) for reader in (strict, loose)]
    if _timed(bare) > 2 * _timed(lines):
        lines = bare
    placer = Placer(clue, _by_24(text, lines), zones.of_text(text))
    for line in _gather(lines, placer):
        if line.day and (not line.time or line.day != placer.day):
            placer.on(line.day)
        if line.time:
            row = words.read(line.words)
            for more in line.more:
                words.add_line(row, more)
            starts = placer.place(line.time.minute, line.time.said, bool(line.day))
            placer.add(starts, line.time.length, row, line.time.zone)
    return placer.result()
