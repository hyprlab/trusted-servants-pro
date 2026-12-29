# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calendar downloads: a whole marathon as one entry (or one for each day of
meetings, with the nights between them free), every meeting as its own, or a
single meeting. One held every day is one entry that comes back daily."""

from datetime import UTC, datetime, timedelta

from ..calendar_export import _escape, _fmt_utc, _fold
from . import times, timetable

CLOCK_YEARS = timedelta(days=3 * 366)


def _utc(value):
    return _fmt_utc(value.replace(tzinfo=UTC))


def _wall(local):
    return local.strftime("%Y%m%dT%H%M%S")


def _ends(start, end):
    return ("DTSTART", start), ("DTEND", end)


def _clock(tz_name, start):
    """The clock a daily entry goes by, with each time it changes in the years
    ahead: calendars want it written out."""
    lines, at, now = ["BEGIN:VTIMEZONE", f"TZID:{tz_name}"], start, times.to_local(start, tz_name)
    changes = [(now.replace(tzinfo=None), now, now)]
    while at < start + CLOCK_YEARS:
        at += timedelta(hours=1)
        later = times.to_local(at, tz_name)
        if later.utcoffset() != now.utcoffset():
            changes.append((at.replace(minute=0) + now.utcoffset(), now, later))
        now = later
    for since, before, after in changes:
        kind = "DAYLIGHT" if after.dst() else "STANDARD"
        lines += [
            f"BEGIN:{kind}",
            f"DTSTART:{_wall(since)}",
            f"TZOFFSETFROM:{before:%z}",
            f"TZOFFSETTO:{after:%z}",
            f"END:{kind}",
        ]
    return [*lines, "END:VTIMEZONE"]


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


def _event(uid, title, start, end, about, place, url, daily=""):
    """One entry. With ``daily``, a time zone, it comes back every day at the
    same time on that clock."""
    if daily:
        span = [f"{name};TZID={daily}:{_wall(times.to_local(t, daily))}" for name, t in _ends(start, end)]
        span.append("RRULE:FREQ=DAILY")
    else:
        span = [f"{name}:{_utc(t)}" for name, t in _ends(start, end)]
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{_fmt_utc(datetime.now(UTC))}",
        *span,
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
        table, events = timetable.of([marathon])[marathon.id], []
        zone = marathon.timezone if marathon.is_daily else ""
        if zone:
            events += _clock(zone, table.sittings[0][0])
        for i, (start, end) in enumerate(table.sittings):
            uid = f"marathon-{marathon.id}{f'-{i + 1}' if i else ''}@tspro"
            events += _event(uid, marathon.title, start, end, about, _place(marathon), url, zone)
    head = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//tspro//Marathons//EN", "CALSCALE:GREGORIAN"]
    return "\r\n".join(_fold(x) for x in [*head, *events, "END:VCALENDAR"]) + "\r\n"
