# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving the rows of the schedule editor, and moving a marathon with its
meetings. Reading a schedule from elsewhere is in importing/.

A row travels as plain text, on the marathon's own clock:
``{id, date: "2026-12-24", start: "18:00", minutes: 60, title, kind, speaker,
host, language, room, notes, online_url, online_id, online_passcode}``."""

from datetime import datetime, timedelta

from ..models import db
from ..models.marathons import MarathonMeeting
from . import links, times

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
    "online_url": 1000,
    "online_id": 60,
    "online_passcode": 120,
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


# ———— Saving ————


def _times_of(row, tz_name):
    day = datetime.fromisoformat(f"{row.get('date', '')}T{row.get('start', '')}")
    minutes = int(row.get("minutes") or 0)
    if not 1 <= minutes <= MAX_MINUTES:
        raise ValueError
    start = times.to_utc(day.replace(tzinfo=None), tz_name)
    return start, start + timedelta(minutes=minutes)


def save(marathon, rows):
    """Make the marathon's meetings the given rows. Returns the problems by
    row number, and changes nothing when there are any."""
    problems, ready = {}, []
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        return {0: f"A marathon can hold up to {MAX_ROWS} meetings."}
    for i, row in enumerate(rows):
        row = row if isinstance(row, dict) else {}
        values = {k: str(row.get(k) or "").strip()[:size] for k, size in TEXT.items()}
        link = links.tidy(values["online_url"])
        if link is None:
            problems[i] = f"The meeting's own link should look like {marathon.held_on.example}"
        values["online_url"] = link or ""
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
    """No meeting is outside its marathon."""
    if marathon.meetings:
        marathon.starts_at = min(marathon.starts_at, *(m.starts_at for m in marathon.meetings))
        marathon.ends_at = max(marathon.ends_at, *(m.ends_at for m in marathon.meetings))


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
