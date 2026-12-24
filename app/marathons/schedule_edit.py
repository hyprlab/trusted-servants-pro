# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writing a schedule: filling the hours with slots, reading a pasted list,
and saving the rows of the schedule editor.

A row travels as plain text, on the marathon's own clock:
``{id, date: "2026-12-24", start: "18:00", minutes: 60, title, kind, speaker,
host, language, room, notes, zoom_url, zoom_id, zoom_passcode}``."""

import csv
import io
import re
from datetime import datetime, time, timedelta

from ..models import MarathonMeeting, db
from . import times

MAX_ROWS = 600
MAX_MINUTES = 24 * 60
TEXT = {
    "title": 200,
    "kind": 40,
    "speaker": 200,
    "host": 200,
    "language": 60,
    "room": 120,
    "notes": 500,
    "zoom_url": 1000,
    "zoom_id": 60,
    "zoom_passcode": 120,
}


def as_row(meeting, tz_name):
    start = times.to_local(meeting.starts_at, tz_name)
    row = {k: getattr(meeting, k) or "" for k in TEXT}
    row.update(
        id=meeting.id,
        date=start.date().isoformat(),
        start=start.strftime("%H:%M"),
        minutes=int((meeting.ends_at - meeting.starts_at).total_seconds() // 60),
    )
    return row


# ———— Filling ————


def fill(first, last, minutes, gap, title):
    """Back-to-back rows from ``first`` up to ``last`` (naive clock times).
    ``{n}`` in the title becomes the row's number."""
    minutes = max(5, min(MAX_MINUTES, minutes))
    gap = max(0, min(MAX_MINUTES, gap))
    out = []
    while first + timedelta(minutes=minutes) <= last and len(out) < MAX_ROWS:
        out.append(
            {
                "date": first.date().isoformat(),
                "start": first.strftime("%H:%M"),
                "minutes": minutes,
                "title": title.replace("{n}", str(len(out) + 1))[: TEXT["title"]],
            }
        )
        first += timedelta(minutes=minutes + gap)
    return out


# ———— Reading a pasted list ————

_TIME = r"(\d{1,2})(?::(\d{2}))?\s*([ap])?\.?\s*(?:m\b\.?)?"
_TIME_RE = re.compile(rf"^\s*(?:(noon|midnight)\b|{_TIME})", re.I)
_UNTIL_RE = re.compile(rf"^\s*(?:-|–|—|to\b|until\b)\s*(?:(noon|midnight)\b|{_TIME}(?=\W|$))", re.I)
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
_DATE_RE = re.compile(
    r"^\W*(?:(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\W+)?"
    r"(?:(" + "|".join(_MONTHS) + r")[a-z]*\.?\s+(\d{1,2})|(\d{1,2})/(\d{1,2}))"
    r"(?:st|nd|rd|th)?(?:\W+(\d{4}|\d{2}))?\W*$",
    re.I,
)
_ISO_RE = re.compile(r"^\W*(\d{4})-(\d{2})-(\d{2})\W*$")


def _heading_date(line, near):
    """The date a line names on its own ("Thursday, December 24"), taking
    the year closest to ``near`` when it has none."""
    iso = _ISO_RE.match(line)
    try:
        if iso:
            return datetime(*map(int, iso.groups())).date()
        m = _DATE_RE.match(line)
        if not m:
            return None
        month = _MONTHS.index(m[1].lower()) + 1 if m[1] else int(m[3])
        day = int(m[2] or m[4])
        if m[5]:
            year = int(m[5]) + (2000 if len(m[5]) == 2 else 0)
            return datetime(year, month, day).date()
        options = [datetime(near.year + n, month, day).date() for n in (-1, 0, 1)]
        return min(options, key=lambda d: abs((d - near).days))
    except ValueError:
        return None


def _minutes_of(word, hour, minute, half):
    """A written time as minutes after midnight and whether it said which
    half of the day, or None."""
    if word:
        return (720 if word.lower() == "noon" else 0), True
    hour, minute = int(hour), int(minute or 0)
    if hour > 24 or minute > 59 or (half and not 1 <= hour <= 12):
        return None
    if half:
        hour = hour % 12 + (12 if half.lower() == "p" else 0)
    return (hour % 24) * 60 + minute, bool(half) or hour > 12 or hour == 0


def _split_line(line):
    """``(start, until or None, the rest)`` of "6:00 PM - 7:00 PM Speaker"."""
    m = _TIME_RE.match(line)
    start = _minutes_of(*m.groups()) if m else None
    if start is None or not (m[1] or m[3] or m[4]):
        return None
    rest, until = line[m.end() :], None
    u = _UNTIL_RE.match(rest)
    # "8 PM - 12 Steps" has no second time: an end needs minutes or a half.
    if u and (u[1] or u[3] or u[4]):
        until = _minutes_of(*u.groups())
        rest = rest[u.end() :] if until else rest
    return start, until, rest.strip(" \t-–—:|,•*")


def _title_and_speaker(rest):
    """ "Gratitude | Jane S." and "Speaker: Jane S." in two fields."""
    parts = [p.strip() for p in re.split(r"\s*[|\t]\s*|\s+[–—]\s+|\s+-\s+", rest) if p.strip()]
    if len(parts) >= 2:
        return parts[0], re.sub(r"^(speaker|host|chair)\s*:\s*", "", ", ".join(parts[1:]), flags=re.I)
    return rest, ""


def _table(text):
    """The rows of a pasted spreadsheet whose first line names its columns."""
    head = text.strip().splitlines()[0] if text.strip() else ""
    sep = "\t" if "\t" in head else ","
    names = [n.strip().lower() for n in head.split(sep)]
    if len(names) < 2 or not ({"time", "start", "start time"} & set(names)):
        return None
    return list(
        csv.DictReader(
            io.StringIO("\n".join([sep.join(names), *text.strip().splitlines()[1:]])), delimiter=sep
        )
    )


def _table_lines(table):
    """Spreadsheet rows as ``(date text, line, extra fields)``."""
    for cells in table:
        cells = {k: (v or "").strip() for k, v in cells.items() if k and isinstance(v, str)}
        start = cells.get("time") or cells.get("start") or cells.get("start time") or ""
        end = cells.get("end") or cells.get("end time") or ""
        extra = {
            k: cells[k] for k in ("kind", "speaker", "host", "language", "room", "notes") if cells.get(k)
        }
        if cells.get("type"):
            extra.setdefault("kind", cells["type"])
        title = cells.get("title") or cells.get("meeting") or cells.get("name") or cells.get("topic") or ""
        yield (
            cells.get("date") or cells.get("day") or "",
            f"{start}{' - ' + end if end else ''}",
            {**extra, "title": title},
        )


def _text_lines(text):
    for line in text.splitlines():
        yield "", line, None


class _Reader:
    """Walks the lines, keeping the day and which half of it they are in."""

    def __init__(self, day):
        self.day, self.near, self.last, self.rows, self.skipped = day, day, None, [], []

    def on(self, day):
        self.day, self.last = day, None

    def _placed(self, start, said_half):
        # "11, 12, 1, 2" runs on: a time with no half goes after the last one.
        if not said_half and self.last is not None:
            while start <= self.last and start + 720 < MAX_MINUTES:
                start += 720
        if self.last is not None and start < self.last:
            self.day += timedelta(days=1)
        self.last = start
        return start

    def read(self, line, extra):
        found = _split_line(line)
        if not found:
            if line.strip():
                self.skipped.append(line.strip()[:120])
            return
        (start, half), until, rest = found
        # "6 - 7 PM": the end says which half both are in.
        if until and not half and until[1] and start < 720 <= until[0] and until[0] - start > 720:
            start += 720
        start = self._placed(start, half)
        length = (until[0] - start) % MAX_MINUTES if until else 0
        if until and not until[1] and length > 720:
            length -= 720
        title, speaker = _title_and_speaker(rest)
        row = {"title": title, "speaker": speaker, **(extra or {})}
        row = {k: str(v)[: TEXT[k]] for k, v in row.items() if k in TEXT}
        at = time(start // 60, start % 60).strftime("%H:%M")
        self.rows.append({**row, "date": self.day.isoformat(), "start": at, "minutes": length})


def parse(text, first_day, default_minutes=60):
    """``(rows, lines not understood)`` from a pasted list or spreadsheet.
    A meeting with no end runs up to the next one, two hours at most."""
    reader = _Reader(first_day)
    table = _table(text)
    for when, line, extra in _table_lines(table) if table else _text_lines(text):
        day = _heading_date(when or line, reader.near)
        if day and (not when or day != reader.day):
            reader.on(day)
        if day and not when:
            continue
        if len(reader.rows) >= MAX_ROWS:
            break
        reader.read(line, extra)
    rows = reader.rows
    starts = [datetime.fromisoformat(f"{r['date']}T{r['start']}") for r in rows]
    for i, row in enumerate(rows):
        if not row["minutes"]:
            following = starts[i + 1] - starts[i] if i + 1 < len(rows) else None
            to_next = int(following.total_seconds() // 60) if following else 0
            row["minutes"] = to_next if 0 < to_next <= 120 else default_minutes
    return rows, reader.skipped


# ———— Saving ————


def _times_of(row, tz_name):
    day = datetime.fromisoformat(f"{row.get('date', '')}T{row.get('start', '')}")
    minutes = int(row.get("minutes") or 0)
    if not 1 <= minutes <= MAX_MINUTES:
        raise ValueError
    start = times.to_utc(day.replace(tzinfo=None), tz_name)
    return start, start + timedelta(minutes=minutes)


def _web_address(value):
    return value if re.match(r"^https?://\S+$", value, re.I) else ""


def save(marathon, rows):
    """Make the marathon's meetings the given rows. Returns the problems by
    row number, and changes nothing when there are any."""
    problems, ready = {}, []
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        return {0: f"A marathon can hold up to {MAX_ROWS} meetings."}
    for i, row in enumerate(rows):
        row = row if isinstance(row, dict) else {}
        values = {k: str(row.get(k) or "").strip()[:size] for k, size in TEXT.items()}
        if values["zoom_url"] and not _web_address(values["zoom_url"]):
            problems[i] = "The meeting's own Zoom link must start with https://"
        try:
            values["starts_at"], values["ends_at"] = _times_of(row, marathon.timezone)
        except (ValueError, TypeError, OverflowError):
            problems[i] = "Give this meeting a date, a start time and a length."
        ready.append((row.get("id"), values))
    if problems:
        return problems
    existing = {m.id: m for m in marathon.meetings}
    kept = []
    for mid, values in ready:
        meeting = existing.pop(mid, None) if isinstance(mid, int) else None
        meeting = meeting or MarathonMeeting()
        for key, value in values.items():
            setattr(meeting, key, value)
        kept.append(meeting)
    marathon.meetings = kept
    fit(marathon)
    db.session.flush()
    return {}


def fit(marathon):
    """A marathon with meetings runs from its first one to its last."""
    if marathon.meetings:
        marathon.starts_at = min(m.starts_at for m in marathon.meetings)
        marathon.ends_at = max(m.ends_at for m in marathon.meetings)


def move(marathon, new_start, old_zone, new_zone):
    """Move the marathon and its meetings so it starts at ``new_start`` (a
    naive time on the new clock). Every meeting keeps its time of day even
    when the clocks change in between."""
    old_start = times.to_local(marathon.starts_at, old_zone).replace(tzinfo=None)
    by = new_start - old_start

    def moved(utc):
        return times.to_utc(times.to_local(utc, old_zone).replace(tzinfo=None) + by, new_zone)

    for meeting in marathon.meetings:
        length = meeting.ends_at - meeting.starts_at
        meeting.starts_at = moved(meeting.starts_at)
        meeting.ends_at = meeting.starts_at + length
    marathon.starts_at, marathon.ends_at = moved(marathon.starts_at), moved(marathon.ends_at)
