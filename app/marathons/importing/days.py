# SPDX-License-Identifier: AGPL-3.0-or-later
"""The day a line names: "Thursday, December 24", "24 Dec", "12/24/26",
"Friday", "Day 2", "Christmas Eve", as a heading or in front of a time."""

import re
from datetime import date, timedelta

_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_WEEK = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
_MONTH = (
    r"(?P<month>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?"
)
_NTH = r"(?P<day>\d{1,2})(?:st|nd|rd|th)?\b"
_YEAR = r"(?:,?\s+(?P<year>20\d\d)\b(?!:))?"
_WEEKDAY = r"(?P<weekday>mon|tue|wed|thu|fri|sat|sun)(?:s|nes|rs?|ur)?(?:day)?\b\.?"
_DATES = [
    re.compile(_MONTH + r"\s*" + _NTH + _YEAR, re.I),
    re.compile(_NTH + r"\s*(?:of\s+)?" + _MONTH + _YEAR, re.I),
    re.compile(r"(?P<year>20\d\d)[-/.](?P<month>\d{1,2})[-/.](?P<day>\d{1,2})(?!\d)(?:T(?=\d))?", re.I),
]
_SLASHED = re.compile(
    r"(?P<a>\d{1,2})(?P<sep>[/.-])(?P<b>\d{1,2})(?:(?P=sep)(?P<year>\d{4}|\d{2}))?(?![\d/])"
)
_HOLIDAY = re.compile(r"(?:(christmas|x-?mas)|new\s+year['’]?s?['’]?)\s+(eve|day)\b", re.I)
_COUNT = re.compile(r"day\s*#?(\d{1,2}|one|two|three|four|five)\b", re.I)
_COUNTS = ["one", "two", "three", "four", "five"]
_DAY_OF_MONTH = re.compile(r"(\d{1,2})(?:st|nd|rd|th)\b", re.I)
_BETWEEN = re.compile(r"[\s,;:|()\[\]*#•.\-–—]*(?:the\s+(?=\d))?", re.I)
_EMPTY = re.compile(r"(?:20\d\d|schedule|meetings?|program(?:me)?|continued|cont.?d|line.?up|\W)*", re.I)
FAR = 60  # days: a date with no year this far from the marathon is no date


def _month(text):
    return int(text) if text.isdigit() else _MONTHS.index(text[:3].lower()) + 1


def _date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        return None


class Days:
    """Reads dates for one list. ``first`` is the marathon's first day, near
    which a date without a year is; ``text`` shows whether 3/4 is in March."""

    def __init__(self, first, text=""):
        self.first, self.now, self.named, self.day_first = first, first, False, False
        self.day_first = self._distance(text, True) < self._distance(text, False)

    def _distance(self, text, day_first):
        self.day_first, total = day_first, 0
        for m in _SLASHED.finditer(text[:200_000]):
            if m["year"] or m["sep"] == "/":
                found = self._slashed(m)
                total += min(400, abs((found - self.first).days)) if found else 1000
        return total

    def _nearest(self, month, day):
        options = [_date(self.first.year + n, month, day) for n in (-1, 0, 1)]
        return min(filter(None, options), key=lambda d: abs((d - self.first).days), default=None)

    def _slashed(self, m):
        month, day = (int(m["b"]), int(m["a"])) if self.day_first else (int(m["a"]), int(m["b"]))
        if m["year"]:
            return _date(int(m["year"]) + (2000 if len(m["year"]) == 2 else 0), month, day)
        near = self._nearest(month, day) if m["sep"] == "/" else None
        return near if near and abs((near - self.first).days) <= FAR else None

    def _full(self, text, pos=0):
        """A whole date at ``pos`` as ``(day, where it ends)``."""
        for pattern in _DATES:
            if m := pattern.match(text, pos):
                month, day = _month(m["month"]), int(m["day"])
                found = _date(int(m["year"]), month, day) if m["year"] else self._nearest(month, day)
                if found:
                    return found, m.end()
        m = _SLASHED.match(text, pos)
        found = self._slashed(m) if m else None
        return (found, m.end()) if found else (None, pos)

    def _weekday(self, name):
        """The next one from the last day named; of the first, the nearest."""
        ahead = (_WEEK.index(name[:3].lower()) - self.now.weekday()) % 7
        return self.now + timedelta(days=ahead - 7 if ahead > 3 and not self.named else ahead)

    def _word(self, text, pos):
        """A weekday, a holiday or "Day 2" at ``pos``."""
        if m := re.compile(_WEEKDAY, re.I).match(text, pos):
            return self._weekday(m["weekday"]), m.end()
        if m := _HOLIDAY.match(text, pos):
            eve = m[2].lower() == "eve"
            return self._nearest(*((12, 24 if eve else 25) if m[1] else (12, 31) if eve else (1, 1))), m.end()
        if m := _COUNT.match(text, pos):
            n = int(m[1]) if m[1].isdigit() else _COUNTS.index(m[1].lower()) + 1
            return (self.first + timedelta(days=n - 1), m.end()) if 1 <= n <= 45 else (None, pos)
        return None, pos

    def _ordinal(self, text, pos):
        """ "the 25th", which only counts after a weekday."""
        m = _DAY_OF_MONTH.match(text, pos)
        near = [self.first + timedelta(days=n) for n in range(-15, 16)] if m else []
        found = min(
            (d for d in near if d.day == int(m[1])), key=lambda d: abs((d - self.first).days), default=None
        )
        return (found, m.end()) if found else (None, pos)

    def lead(self, text):
        """``(day or None, whether it was a whole date, the rest)`` of a line
        that starts with a day."""
        sure = maybe = None
        end = pos = 0
        while pos < len(text):
            pos = _BETWEEN.match(text, pos).end()
            found, after = self._full(text, pos)
            if maybe and not found:
                found, after = self._ordinal(text, pos)
            sure = sure or found
            if not found:
                found, after = self._word(text, pos)
                maybe = maybe or found
            if not found:
                break
            end = pos = after
        return sure or maybe, bool(sure), text[end:]

    def inside(self, text):
        """``(day or None, the text without it)`` for a date further on."""
        for m in re.finditer(r"(?<![\w/.:-])(?=\d|[a-z]{3})", text, re.I):
            found, end = self._full(text, m.start())
            if found and abs((found - self.first).days) <= FAR:
                before = re.sub(_WEEKDAY + r"[\s,]*$", "", text[: m.start()], flags=re.I)
                return found, f"{before.rstrip(' ,(–—-')} {text[end:].lstrip(' ,)')}".strip()
        return None, text

    def name(self, day):
        """Take a day as the one the list is at."""
        self.now, self.named = day, True

    def cell(self, text):
        """A day in a cell of its own, and what else the cell says."""
        day, _sure, rest = self.lead(text.strip())
        return (day, rest) if day else self.inside(text)


def only_a_day(rest):
    """Whether nothing but the day was on the line."""
    return bool(_EMPTY.fullmatch(rest))
