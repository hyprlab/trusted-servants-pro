# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calendar downloads: a whole marathon as one entry (or one for each day of
meetings, with the nights between them free), every meeting as its own, or a
single meeting."""

from datetime import UTC, datetime

from ..calendar_export import _escape, _fmt_utc, _fold
from . import timetable


def _utc(value):
    return _fmt_utc(value.replace(tzinfo=UTC))


def _place(marathon):
    parts = [marathon.venue_name, marathon.address] if marathon.is_in_person else []
    return ", ".join(p for p in parts if p) or marathon.online_url or ""


def _join_lines(marathon, meeting=None):
    if not marathon.is_online:
        return []
    own = meeting if meeting is not None and (meeting.online_url or meeting.online_id) else marathon
    pairs = [
        (own.held_on.name or "Join", own.online_url),
        ("Meeting ID", own.online_id),
        ("Passcode", own.online_passcode),
    ]
    return [f"{label}: {value}" for label, value in pairs if value]


def _event(uid, title, start, end, about, place, url):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{_fmt_utc(datetime.now(UTC))}",
        f"DTSTART:{_utc(start)}",
        f"DTEND:{_utc(end)}",
        f"SUMMARY:{_escape(title)}",
        f"DESCRIPTION:{_escape(about)}",
        f"URL:{url}",
    ]
    if place:
        lines.append(f"LOCATION:{_escape(place)}")
    return [*lines, "END:VEVENT"]


def _meeting_event(marathon, meeting, url):
    title = f"{meeting.title or 'Meeting'} ({marathon.title})"
    speaker = [f"Speaker: {meeting.speaker}"] if meeting.speaker else []
    about = "\n".join([*speaker, *_join_lines(marathon, meeting), url])
    uid = f"marathon-meeting-{meeting.id}@tspro"
    return _event(uid, title, meeting.starts_at, meeting.ends_at, about, _place(marathon), url)


def calendar(marathon, url, *, meeting=None, every=False):
    """The file's text."""
    if meeting is not None:
        events = _meeting_event(marathon, meeting, f"{url}#m{meeting.id}")
    elif every and marathon.meetings:
        events = [x for m in marathon.meetings for x in _meeting_event(marathon, m, f"{url}#m{m.id}")]
    else:
        about = "\n".join([*([marathon.summary] if marathon.summary else []), *_join_lines(marathon), url])
        events = []
        for i, (start, end) in enumerate(timetable.of([marathon])[marathon.id].sittings):
            uid = f"marathon-{marathon.id}{f'-{i + 1}' if i else ''}@tspro"
            events += _event(uid, marathon.title, start, end, about, _place(marathon), url)
    head = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//tspro//Marathons//EN", "CALSCALE:GREGORIAN"]
    return "\r\n".join(_fold(x) for x in [*head, *events, "END:VCALENDAR"]) + "\r\n"
