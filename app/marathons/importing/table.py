# SPDX-License-Identifier: AGPL-3.0-or-later
"""A spreadsheet as CSV, or its cells pasted: finding its columns, guessing
what each holds, and reading the rows once the group has said it is right."""

import csv
import io
import re

from . import clock, words, zones
from .days import Days, only_a_day
from .placing import Placer, ReadError

MAX_BYTES = 100 * 1024
MAX_COLUMNS = 40
WIDEST = 1500  # characters of a cell that are read
# What a column can hold, in the order the choices are listed.
FIELDS = [
    ("date", "Date"),
    ("start", "Start time"),
    ("end", "End time"),
    ("minutes", "Length"),
    ("title", "Name or topic"),
    ("speaker", "Speaker or chair"),
    ("kind", "Kind"),
    ("host", "Hosted by"),
    ("language", "Language"),
    ("room", "Room"),
    ("notes", "Notes"),
    ("online_url", "Meeting link"),
    ("online_id", "Meeting ID"),
    ("online_passcode", "Passcode"),
]
_SAID = {
    "date": "date|day|when|fecha|start date|meeting date|event date",
    "start": "start|time|start time|starts|begin|begins|from|start at|time slot|slot|hour|hora|inicio",
    "end": "end|end time|ends|finish|to|until|end at|fin",
    "minutes": "minutes|length|duration|mins|min",
    "title": "title|meeting|name|topic|meeting name|event|subject|theme|meeting topic|session|tema",
    "speaker": "speaker|chair|chairperson|leader|lead|speaker or chair|speaker name|who|facilitator|orador",
    "kind": "kind|type|format|meeting type|category",
    "host": "host|hosted by|group|home group|hosting group|sponsor|committee",
    "language": "language|idioma",
    "room": "room|location|place|where|venue|sala",
    "notes": "notes|note|description|details|comments|info|remarks",
    "online_url": "zoom link|link|url|zoom|join link|zoom url|meeting link|join url|google meet|"
    "meet link|google meet link|teams|teams link|microsoft teams|discord|discord link|invite|invite link|room link|"
    "online link|video link",
    "online_id": "meeting id|zoom id|id|zoom meeting id",
    "online_passcode": "passcode|password|pwd|zoom password|zoom passcode|meeting password|meeting passcode",
}
_NAMES = {name: field for field, names in _SAID.items() for name in names.split("|")}


def _named(cell):
    """The field a column's name stands for, or ""."""
    name = " ".join(re.sub(r"[^a-z ]+", " ", re.sub(r"\([^)]*\)", " ", cell.lower())).split())
    name = name.split(" of ")[0]
    if name in _NAMES:
        return _NAMES[name]
    # "Meeting day" is a day: the last word says what it is.
    held = (
        [(m.end(), len(n), n) for n in _NAMES if (m := re.search(rf"\b{n}\b", name))]
        if len(name) <= 40
        else []
    )
    return _NAMES[max(held)[2]] if held else ""


def decode(data):
    """The text of an uploaded file, whichever program saved it."""
    if len(data) > MAX_BYTES:
        raise ReadError("That file is larger than 100 KB. Take out what isn't the schedule, or split it.")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if data[:2] == b"PK" or data[:4] == b"\xd0\xcf\x11\xe0":
        raise ReadError(
            "That is a spreadsheet file. In Excel, Numbers or Google Sheets, save it as CSV first."
        )
    if b"\0" in data or data[:4] == b"%PDF":
        raise ReadError("That isn't a CSV file.")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _split(text, sep):
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=sep, skipinitialspace=True))
    except csv.Error:
        return []
    rows = [[" ".join(c.split())[:WIDEST] for c in row] for row in rows]
    rows = [row for row in rows if any(row) and not all(re.fullmatch(r"[:\s-]*", c) for c in row)]
    width = max((len(r) for r in rows), default=0)
    rows = [row + [""] * (width - len(row)) for row in rows]
    used = [i for i in range(width) if any(row[i] for row in rows)]
    return [[row[i] for i in used] for row in rows]


def _evenness(rows):
    """How much a separator makes a table: rows with three cells or more
    count, one long line with a comma in it hardly does."""
    if not rows or len(rows[0]) < 2:
        return 0
    filled = [sum(map(bool, row)) for row in rows]
    return sum(min(n, 6) for n in filled if n > 1) / len(rows)


class Table:
    def __init__(self, text, clue, *, header=None):
        text = text.replace("\0", "")
        options = [_split(text, sep) for sep in ("\t", ",", ";", "|")]
        self.rows, self.clue = max(options, key=_evenness), clue
        if self.rows and len(self.rows[0]) > MAX_COLUMNS:
            raise ReadError(f"That has more than {MAX_COLUMNS} columns. Take out the ones you don't need.")
        self.names, self.found = self._header(header)
        self.above = self.rows[: self.names] if self.names is not None else []
        self.body = self.rows[self.names + 1 :] if self.names is not None else self.rows

    def _header(self, wanted):
        """The row with the columns' names, and whether that is sure. A title
        or two may stand above it."""
        if wanted is False or not self.rows:
            return None, False
        known = [len({_named(c) for c in row} - {""}) for row in self.rows[:12]]
        best = max(known)
        if best >= 2 and not self._is_meeting(self.rows[known.index(best)]):
            return known.index(best), True
        first_is_names = not self._is_meeting(self.rows[0]) and all(self.rows[0]) and len(self.rows) > 1
        return (0, False) if wanted or first_is_names else (None, False)

    @staticmethod
    def _is_meeting(row):
        return any(clock.find(cell) for cell in row)

    @property
    def looks_right(self):
        """Whether pasted text is a table, and not a list with commas in it."""
        rows = self.rows
        if len(rows) < 2 or len(rows[0]) < 2:
            return False
        full = sum(1 for row in rows if sum(map(bool, row)) >= 3)
        times = sum(1 for row in self.body if clock.cell(row[0], "") or self._is_meeting(row[1:]))
        return self.found or (
            full >= len(rows) * 0.6 and times >= len(self.body) * 0.5 and self._tidy_cells()
        )

    def _tidy_cells(self):
        """In a table the time has a cell of its own."""
        alone = [
            c
            for row in self.body
            for c in row
            if c and (f := clock.find(c)) and f.begin == 0 and f.end == len(c)
        ]
        return len(alone) >= len(self.body) * 0.5

    # ———— What each column holds ————

    def _samples(self, i):
        return [row[i] for row in self.body if row[i]]

    def _looks_like(self, i, days):
        """The field a column's cells speak for, without a name to go by."""
        cells = self._samples(i)[:40]

        def mostly(test):
            return bool(cells) and sum(1 for c in cells if test(c)) >= len(cells) * 0.6

        tests = [
            ("online_url", lambda c: words.LINK.search(c)),
            ("online_id", lambda c: re.fullmatch(r"\d{3}[ -]?\d{3,4}[ -]?\d{3,4}(?:[ -]?\d{1,4}){0,2}", c)),
            ("start", lambda c: (f := clock.find(c)) and f.begin == 0),
            ("date", lambda c: only_a_day(days.lead(c)[2]) and days.lead(c)[0]),
            ("minutes", lambda c: 10 <= clock.cell_minutes(c) <= 240),
            ("speaker", words.is_person),
            ("kind", words.known_kind),
        ]
        return next((field for field, test in tests if mostly(test)), "title" if mostly(_has_words) else "")

    def guess(self):
        """The most likely field of every column; "" for one to leave out."""
        width = len(self.rows[0]) if self.rows else 0
        out = [_named(c) for c in self.rows[self.names]] if self.names is not None else [""] * width
        out = [field if field not in out[:i] else "" for i, field in enumerate(out)]
        days = Days(self.clue.start.date(), " ".join(" ".join(row) for row in self.body[:200]))
        for i in range(width):
            field = "" if out[i] else self._looks_like(i, days)
            if field == "start" and "start" in out and "end" not in out:
                field = "end"
            if field == "kind" and "title" not in out:
                field = "title"
            if field and field not in out:
                out[i] = field
        return out

    def columns(self):
        fields = self.guess()
        names = self.rows[self.names] if self.names is not None else [""] * len(fields)
        return [
            {
                "name": name[:80],
                "field": fields[i],
                "samples": [c[:80] for c in dict.fromkeys(self._samples(i))][:3],
            }
            for i, name in enumerate(names)
        ]

    # ———— Its meetings ————

    def read(self, fields):
        """``{rows, left}`` with the columns holding ``fields``."""
        known = {field for field, _label in FIELDS}
        if len(fields) != len(self.rows[0] if self.rows else []) or not set(fields) <= known | {""}:
            raise ReadError("The columns have changed. Choose the file again.")
        if "start" not in fields and "date" not in fields:
            raise ReadError("Choose the column with the start times.")
        reader = _Rows(self, fields)
        for row in self.above:
            reader.placer.leave(" ".join(row))
        for row in self.body:
            reader.take(row)
        return reader.placer.result()


def _has_words(cell):
    return len(re.findall(r"[^\W\d]", cell)) >= 3


class _Rows:
    def __init__(self, table, fields):
        self.fields, self.zone = fields, table.clue.zone
        dates = [row[i] for row in table.body for i, f in enumerate(fields) if f in ("date", "start")]
        self.days = Days(table.clue.start.date(), "\n".join(dates))
        starts = [f for row in table.body if (f := clock.cell(self._held(row).get("start", ""), self.zone))]
        halves = " ".join(self._held(row).get("start", "") for row in table.body)
        by_24 = (
            bool(starts)
            and max(f.minute for f in starts) >= 780
            and not re.search(r"[ap]\.?m?\b", halves, re.I)
        )
        names = table.rows[table.names] if table.names is not None else []
        zone = next(
            (z for f, n in zip(fields, names, strict=False) if f == "start" and (z := zones.of_name(n))), ""
        )
        above = "\n".join(" ".join(row) for row in table.above)
        self.placer = Placer(table.clue, by_24, zone or zones.of_text(above))

    def _held(self, row):
        """The cells of a row by field; columns that share one are joined."""
        out = {}
        for field, cell in zip(self.fields, row, strict=True):
            if field and cell:
                out[field] = f"{out[field]} {cell}" if field in out else cell
        return out

    def _day(self, held):
        """``(day or None, the text its start is in)``."""
        day, rest = self.days.cell(held.pop("date", ""))
        start = held.pop("start", "") or rest
        if not day:
            day, start = self.days.cell(start)
        return day, start.strip(" ,T")

    def take(self, row):
        filled = [c for c in row if c]
        held = self._held(row)
        day, start = self._day(held)
        heading = self.days.lead(filled[0]) if len(filled) == 1 else (None, False, "")
        if heading[0] and only_a_day(heading[2]):
            self._on(heading[0])
            return
        found = clock.cell(start, self.zone)
        if day and day != self.placer.day:
            self._on(day)
        if not found:
            self.placer.leave(" · ".join(filled))
            return
        self._add(held, found, bool(day))

    def _on(self, day):
        self.days.name(day)
        self.placer.on(day)

    def _add(self, held, found, dated):
        length = clock.cell_minutes(held.pop("minutes", "")) or found.length
        _day, end = self.days.cell(held.pop("end", ""))
        until = clock.cell(end.strip(" ,T"), self.zone)
        starts = self.placer.place(found.minute, found.said, dated)
        if until:
            minute = starts.hour * 60 + starts.minute
            length = (until.minute - minute) % (clock.DAY if until.said or self.placer.by_24 else clock.HALF)
        self.placer.add(starts, length, _details(held), found.zone)


def _details(held):
    """The cells as a row has them: a title may name its speaker, and a link's
    cell hold the whole invitation."""
    if held.get("title") and not held.get("speaker"):
        held |= words.read(held["title"])
    if zoom := held.pop("online_url", ""):
        said = {k: v for k, v in words.read(zoom).items() if k.startswith("online_")}
        held = {**said, **held}
        if not said:
            held["notes"] = " ".join(filter(None, [held.get("notes"), zoom]))
    if held.get("kind"):
        held["kind"] = words.known_kind(held["kind"]) or held["kind"]
    return held
