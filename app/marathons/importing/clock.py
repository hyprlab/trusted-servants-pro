# SPDX-License-Identifier: AGPL-3.0-or-later
"""Times and lengths as people write them: "6 PM", "6:00-6:50pm ET",
"18h30", "1800 hrs", "noon", "7pm ET / 4pm PT", "(50 min)"."""

import re
from dataclasses import dataclass, replace

from . import zones

DAY, HALF = 1440, 720


def _clock():
    return (
        r"(?:(?:12(?:[:.]00)?\s*)?(?P<word>noon|midday|midnight)\b"
        r"|(?P<mil>(?:[01]\d|2[0-3])[0-5]\d)\s*(?:h|hrs?|hours)\b"
        r"|(?P<hour>\d{1,2})(?:[:.h](?P<minute>[0-5]\d)(?::[0-5]\d)?)?(?!\d|[/.:]\d)"
        r"(?:\s*(?P<half>[ap])\.?\s?m\b\.?|(?P<short>[ap])\b|(?P<sharp>\s*o.?clock\b))?)"
    )


# A zone's short name counts only in capitals; "Central" only as a zone.
_ZONE = (
    r"(?:\s*\(?(?P<zone>(?-i:[ECMP][SD]?T|A[SD]T|AK[SD]T|H[SD]?T|GMT|UTC)\b"
    r"|(?:eastern|central|mountain|pacific|atlantic)"
    r"(?=\s+(?:standard\s+|daylight\s+)?time\b|\s*(?:[-–—:|,/)]|$)))"
    r"(?:\s+(?:standard\s+|daylight\s+)?time\b)?\)?)?"
)
_AT = re.compile(_clock() + _ZONE, re.I)
_ANYWHERE = re.compile(r"(?<![\w/$#:.])" + _clock() + _ZONE, re.I)
_UNTIL = re.compile(r"\s*(?:-|–|—|~|to\b|until\b|till?\b|thru\b|through\b)\s*" + _clock() + _ZONE, re.I)
_ALSO = re.compile(r"\s*[/|,;(=&]?\s*")
_LENGTH = re.compile(
    r"\s*[,(\-–—]*\s*(?:for\s+)?(\d+(?:\.\d+)?)[\s-]*(min(?:ute)?s?|hrs?|hours?)\b\.?(?!\s+in\b)\)?", re.I
)
_LENGTH_ASIDE = re.compile(
    r"\(\s*(\d+(?:\.\d+)?)\s*(min(?:ute)?s?|hrs?|hours?)\.?\s*\)|[\s,–—-]+(\d+)\s*(min(?:ute)?s?)\.?$", re.I
)
# "8 PM - 12 Steps" has no end, and "Step 4 - 7 PM" starts at 7.
_COUNTED = re.compile(r"\s*(?:steps?|traditions?|concepts?|promises|min|hours?|hrs?|days?)\b", re.I)
# "2 Speakers" or "12 Main Street" is no hour, however far down a list it is.
_AMOUNT = re.compile(
    r"(?:speakers|people|rooms|tracks|topics|guests|volunteers|meetings|groups|parts|years|chips)\b"
    r"|.*\b(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln|highway|suite|floor)\b",
    re.I,
)
# A bare number that opens a line and could be its hour, as in "6 Opening".
_BARE = re.compile(r"\d{1,2}(?:\s*[-–—:]\s+|\s+)(?=[^\W\d])")
_OPENS = re.compile(r"(?:^|[,:;(|\t@–—-]|\b(?:from|at|between))\s*$", re.I)


@dataclass
class Time:
    minute: int  # after midnight
    said: bool  # whether it says which half of the day it is in
    strong: bool = True  # whether it can be nothing but a time


@dataclass
class Found:
    """A time in a line. ``begin`` and ``end`` are where it was."""

    minute: int
    said: bool
    length: int
    begin: int
    end: int
    zone: str = ""


def _read(m):
    if m["word"]:
        return Time(0 if m["word"].lower() == "midnight" else HALF, True)
    if m["mil"]:
        return Time(int(m["mil"][:2]) * 60 + int(m["mil"][2:]), True)
    hour, half = int(m["hour"]), (m["half"] or m["short"] or "").lower()
    if hour > 24 or (half and not 1 <= hour <= 12):
        return None
    strong = bool(half or m["minute"] or m["sharp"])
    if half:
        hour = hour % 12 + (12 if half == "p" else 0)
    return Time((hour % 24) * 60 + int(m["minute"] or 0), bool(half) or hour > 12 or hour == 0, strong)


def _until(line, m, start):
    """The end that follows a start, as ``(time, match)``, or two Nones."""
    u = _UNTIL.match(line, m.end())
    end = _read(u) if u else None
    if end and not end.strong and not end.said:
        gap = (end.minute - start.minute) % HALF
        if _COUNTED.match(line, u.end()) or not 30 <= gap <= 180:
            return None, None
    return (end, u) if end else (None, None)


def _length(start, end):
    """Settle which half of the day both are in; gives the minutes between."""
    if end.said and not start.said:
        if not 0 < (end.minute - start.minute) % DAY <= HALF:
            start.minute = (start.minute + HALF) % DAY
        start.said = True
    between = (end.minute - start.minute) % DAY
    return between - HALF if between > HALF and not end.said else between


def _is_bare(line):
    m = _BARE.match(line)
    return line.strip().isdigit() or bool(m and not _COUNTED.match(line, m.end()))


def opening_hour(line):
    """The hour, as minutes, of a line such as "6 Sunrise Meditation" whose
    bare number opens a name; None when it counts something."""
    m = _BARE.match(line)
    if not m or not line[m.end()].isupper() or _AMOUNT.match(line, m.end()) or not _is_bare(line):
        return None
    hour = int(line[:2])
    return hour * 60 if 1 <= hour <= 24 else None


def _settle(line, m, loose):
    """What a match says as a whole, or None when it is no time after all."""
    start = _read(m)
    if start is None:
        return None
    end, u = _until(line, m, start)
    opens = m.start() == 0 or bool(_OPENS.search(line[: m.start()]))
    bare = loose and m.start() == 0 and _is_bare(line)
    if not start.strong and not (opens and (end or bare)):
        return None
    length = _length(start, end) if end else 0
    zone = (u and u["zone"]) or m["zone"] or ""
    return Found(start.minute, start.said, length, m.start(), (u or m).end(), zone)


def _own_zone(line, found, zone):
    """Of "7pm ET / 4pm PT" the one on the marathon's own clock."""
    best, end = found, found.end
    while found.zone:
        m = _AT.match(line, _ALSO.match(line, end).end())
        other = _settle(line, m, False) if m else None
        if other is None or not other.zone:
            break
        end = other.end
        if zone == zones.key(other.zone) != zones.key(best.zone):
            best = other
    return replace(best, begin=found.begin, end=end)


def _amount(number, unit):
    minutes = round(float(number) * (60 if unit.lower().startswith("h") else 1))
    return minutes if 5 <= minutes <= 240 else 0


def find(line, *, loose=False, zone=""):
    """The first time in a line, or None. ``loose`` takes a bare number at
    its start too, for a list that has nothing clearer."""
    found = next(filter(None, (_settle(line, m, loose) for m in _ANYWHERE.finditer(line))), None)
    if found is None:
        return None
    found = _own_zone(line, found, zone)
    m = _LENGTH.match(line, found.end)
    if m and not found.length and _amount(*m.groups()):
        found.length, found.end = _amount(*m.groups()), m.end()
    return found


def take_length(text):
    """``(minutes or 0, the text without it)`` of "Gratitude (50 min)"."""
    m = _LENGTH_ASIDE.search(text)
    minutes = _amount(m[1] or m[3], m[2] or m[4]) if m else 0
    return minutes, (text[: m.start()] + text[m.end() :]).strip() if minutes else text


# ———— The cells of a spreadsheet ————


def cell(text, zone=""):
    """A time in a cell of its own, where a bare "6", "1830" or the fraction
    of a day a spreadsheet keeps is one too."""
    text = text.strip()
    if re.fullmatch(r"0?\.\d+", text):
        return Found(round(float(text) * DAY) % DAY, True, 0, 0, len(text))
    if re.fullmatch(r"\d{3,4}", text) and int(text[-2:]) < 60 and int(text[:-2]) < 24:
        text = f"{text[:-2]}:{text[-2:]}"
    return find(text, loose=True, zone=zone)


def cell_minutes(text):
    """ "60", "50 min", "1 hr 30 min", "1.5 hours" or "1:30" as minutes."""
    text = text.strip().lower()
    if m := re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", text):
        return int(m[1]) * 60 + int(m[2])
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)\s*h[a-z]*\.?)?\s*(?:(\d+)(?:\.0+)?\s*(?:m[a-z]*\.?)?)?", text)
    minutes = round(float(m[1] or 0) * 60) + int(m[2] or 0) if m else 0
    return minutes if minutes <= DAY else 0
