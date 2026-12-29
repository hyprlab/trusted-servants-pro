# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving, copying and publishing a marathon, for the marathon editor."""

import re
from datetime import datetime, time, timedelta

from ..models import EntitySlugHistory, db
from ..models.marathons import Marathon, MarathonMeeting, MarathonProgram
from . import links, places, platforms, schedule_edit, times, timetable
from .accounts import clean_email, unique_slug, valid_email
from .vocab import FORMAT_NAMES, OCCASION_NAMES

TEXT = {
    "title": 200,
    "summary": 300,
    "description": 8000,
    "language": 60,
    "venue_name": 200,
    "address": 400,
    "location_notes": 2000,
    "map_url": 1000,
    "online_url": 1000,
    "online_id": 60,
    "online_passcode": 120,
    "online_phone": 300,
    "online_notes": 2000,
    "contact_name": 120,
    "contact_email": 254,
    "contact_phone": 60,
    "website": 500,
    "artwork_alt": 300,
    "status_note": 300,
}
LINKS = ("online_url", "map_url", "website")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_DAYS = 45
SLOT_MIN = 10
SLOT_EVERY = ("15", "30", "60")  # as RHYTHMS in static/marathons/js/span.js
SLUG_KIND = "marathon"


class Problems(ValueError):
    """What is wrong with a form, by field name."""

    def __init__(self, fields):
        super().__init__("; ".join(fields.values()))
        self.fields = fields


def _texts(form):
    values, problems = {}, {}
    for name, size in TEXT.items():
        if name in form:
            values[name] = form.get(name, "").replace("\r\n", "\n").strip()[:size]
    for name in LINKS:
        if name in values:
            checked = links.tidy(values[name])
            if checked is None:
                example = (
                    platforms.of("", form.get("platform")).example if name == "online_url" else links.EXAMPLE
                )
                problems[name] = links.problem(example)
            else:
                values[name] = checked
    if "title" in values and not values["title"]:
        problems["title"] = "Give the marathon a name."
    if values.get("contact_email") and not valid_email(values["contact_email"]):
        problems["contact_email"] = "That email address doesn't look right."
    if values.get("contact_email"):
        values["contact_email"] = clean_email(values["contact_email"])
    platforms.settle(values, form)
    return values, problems


JOINING = ("online_url", "online_id", "online_passcode")


def joining(marathon):
    """How people join the whole marathon, as an imported list has it."""
    return {name: getattr(marathon, name) or "" for name in JOINING}


def set_joining(marathon, given):
    """Change it to what came with an imported list, all of it at once: an ID
    doesn't go with another meeting's link. Problems when the link is wrong."""
    form = {name: str(given.get(name) or "") for name in (*JOINING, "platform")}
    values, problems = _texts(form)
    if problems:
        raise Problems(problems)
    for name, value in values.items():
        setattr(marathon, name, value)


def _choices(form):
    values = {}
    if form.get("format") in FORMAT_NAMES:
        values["format"] = form["format"]
    if "occasion" in form:
        values["occasion"] = form["occasion"] if form["occasion"] in OCCASION_NAMES else ""
    if "accent_color" in form:
        color = form["accent_color"].strip()
        own = form.get("own_color") == "1" and COLOR_RE.match(color)
        values["accent_color"] = color if own else None
    if "program_id" in form:
        raw = form["program_id"]
        program = db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None
        values["program_id"] = program.id if program else None
    return values


def _moment(form, name):
    try:
        return datetime.fromisoformat(f"{form.get(name + '_date', '')}T{form.get(name + '_time', '')}")
    except ValueError:
        return None


def _days_of_its_own(form, tz_name):
    """The times of one held once, from its first start to its last end."""
    problems = {}
    start, end = _moment(form, "start"), _moment(form, "end")
    if start is None:
        problems["start_date"] = "Enter the day and time it starts."
    if end is None:
        problems["end_date"] = "Enter the day and time it ends."
    elif start and end <= start:
        problems["end_date"] = "It has to end after it starts."
    elif start and end - start > timedelta(days=MAX_DAYS):
        problems["end_date"] = f"A marathon can last up to {MAX_DAYS} days."
    if problems:
        raise Problems(problems)
    return {
        "starts_at": times.to_utc(start, tz_name),
        "ends_at": times.to_utc(end, tz_name),
        "daily_minutes": 0,
    }


def _every_day(form, tz_name):
    """The times of one held every day of the year. It has been on since
    yesterday, so that a night that is under way counts."""
    if form.get("around_the_clock") == "1":
        opens = closes = time()
    else:
        try:
            opens, closes = (time.fromisoformat(form.get(name) or "") for name in ("daily_from", "daily_to"))
        except ValueError:
            raise Problems({"daily_from": "Enter when it starts and ends each day."}) from None
    minutes = (closes.hour - opens.hour) * 60 + closes.minute - opens.minute
    first = times.to_local(times.utcnow(), tz_name).date() - timedelta(days=1)
    return {
        "starts_at": times.to_utc(datetime.combine(first, opens), tz_name),
        "ends_at": times.FOREVER,
        "daily_minutes": minutes % timetable.DAY or timetable.DAY,
    }


def read_times(form):
    """When it is on, by the marathon's columns, or Problems."""
    tz_name = form.get("timezone", "")
    known = times.is_zone(tz_name)
    read = _every_day if form.get("every_day") == "1" else _days_of_its_own
    try:
        values = read(form, tz_name)
        problems = {}
    except Problems as e:
        values, problems = {}, e.fields
    if not known:
        problems = {"timezone": "Choose a time zone.", **problems}
    if problems:
        raise Problems(problems)
    return {"timezone": tz_name, **values}


def create(account, form, problems=None):
    """A new draft from the short form: name, days, clock and format.
    ``problems`` holds what is wrong with the account, if anything."""
    values, wrong = _texts(form)
    problems = {**(problems or {}), **wrong}
    values.setdefault("title", "")
    if not values["title"]:
        problems["title"] = "Give the marathon a name."
    try:
        when = read_times(form)
    except Problems as e:
        problems.update(e.fields)
    if problems:
        raise Problems(problems)
    marathon = Marathon(
        account=account,
        program_id=account.program_id,
        **when,
        **{name: getattr(account, name) for name in places.KEPT},
        website=account.website,
        contact_name=account.contact_name,
        contact_email="",
    )
    chosen = {name: value for name, value in _choices(form).items() if value is not None}
    for name, value in {**values, **chosen}.items():
        setattr(marathon, name, value)
    marathon.slug = unique_slug(Marathon, _slug_text(marathon))
    db.session.add(marathon)
    db.session.commit()
    return marathon


def _slug_text(marathon):
    """The title, with the year when it has one and doesn't say it."""
    if marathon.is_daily or re.search(r"\b20\d\d\b", marathon.title):
        return marathon.title
    return f"{marathon.title} {times.to_local(marathon.starts_at, marathon.timezone).year}"


def set_times(marathon, form):
    """The start, end, clock and slot length above a schedule, for its editor
    to save with the meetings. Problems when they can't be right."""
    for name, value in read_times(form).items():
        setattr(marathon, name, value)
    if marathon.is_daily:
        return
    minutes = str(form.get("slot_minutes", ""))
    if not minutes.isdigit() or not SLOT_MIN <= int(minutes) <= schedule_edit.MAX_MINUTES:
        raise Problems({"slot_minutes": f"Enter {SLOT_MIN} minutes or more."})
    marathon.slot_minutes = int(minutes)
    every = str(form.get("slot_every", ""))
    fits = every in SLOT_EVERY and int(every) > marathon.slot_minutes
    marathon.slot_every = int(every) if fits else 0


def update(marathon, form, more=None):
    """Save whichever fields the form has, and what ``more(marathon, form)``
    takes from it. Nothing changes on a Problem."""
    values, problems = _texts(form)
    if "city" in form and form.get("format") != "online":
        place, wrong = places.check(form)
        values.update(place)
        problems.update(wrong)
    try:
        if more:
            more(marathon, form)
    except Problems as e:
        problems.update(e.fields)
    if problems:
        db.session.rollback()
        raise Problems(problems)
    for name, value in {**values, **_choices(form)}.items():
        setattr(marathon, name, value)
    if form.get("slug", "").strip():
        _change_slug(marathon, form["slug"])
    db.session.commit()


def _change_slug(marathon, text):
    """A new address; the old one keeps leading here."""
    new = unique_slug(Marathon, text, own_id=marathon.id)
    if new == marathon.slug:
        return
    EntitySlugHistory.query.filter_by(entity_type=SLUG_KIND, old_slug=new).delete(synchronize_session=False)
    db.session.add(
        EntitySlugHistory(entity_type=SLUG_KIND, entity_id=marathon.id, old_slug=marathon.slug, new_slug=new)
    )
    marathon.slug = new


def moved_from(slug):
    """The marathon that used to have this address, or None."""
    row = (
        EntitySlugHistory.query.filter_by(entity_type=SLUG_KIND, old_slug=slug)
        .order_by(EntitySlugHistory.changed_at.desc())
        .first()
    )
    return db.session.get(Marathon, row.entity_id) if row else None


_COPIED = [c for c in TEXT if c != "status_note"] + [
    "program_id",
    "occasion",
    "format",
    "platform",
    "timezone",
    "daily_minutes",
    "slot_minutes",
    "slot_every",
    "accent_color",
    *places.KEPT,
]
_COPIED += ["artwork_filename"]


def copy(marathon, first_day):
    """The same marathon as a new draft starting on another day, its
    meetings at the same times of day. One held every day has no other day."""
    new = Marathon(account_id=marathon.account_id, starts_at=marathon.starts_at, ends_at=marathon.ends_at)
    for name in _COPIED:
        setattr(new, name, getattr(marathon, name))
    old_start = times.to_local(marathon.starts_at, marathon.timezone).replace(tzinfo=None)
    new.title = marathon.title.replace(str(old_start.year), str(first_day.year))
    fields = [*schedule_edit.TEXT, "starts_at", "ends_at"]
    new.meetings = [MarathonMeeting(**{f: getattr(m, f) for f in fields}) for m in marathon.meetings]
    start = datetime.combine(first_day, old_start.time())
    if not new.is_daily:
        schedule_edit.move(new, start, marathon.timezone, marathon.timezone)
    new.slug = unique_slug(Marathon, _slug_text(new))
    db.session.add(new)
    db.session.commit()
    return new


def checklist(marathon):
    """What a visitor needs, each ``{key, label, done, needed, tab}``.
    ``needed`` ones block publishing."""
    online, in_person = marathon.is_online, marathon.is_in_person
    out = [("details", "Its name", bool(marathon.title), True)]
    if online:
        has_link = bool(marathon.online_url or marathon.online_id or marathon.online_phone)
        own = bool(marathon.meetings) and all(m.online_url or m.online_id for m in marathon.meetings)
        out.append(("where", "How to join online", has_link or own, True))
    if in_person:
        out.append(
            (
                "where",
                "Where it is held",
                bool(marathon.city and (marathon.address or marathon.venue_name)),
                True,
            )
        )
    scheduled = marathon.is_daily or bool(marathon.meetings)
    out.append(("schedule", "Its hours" if marathon.is_daily else "The meeting schedule", scheduled, False))
    out.append(("artwork", "Artwork", bool(marathon.artwork_filename), False))
    out.append(("details", "A short summary", bool(marathon.summary), False))
    return [{"tab": t, "label": label, "done": done, "needed": needed} for t, label, done, needed in out]


def parts(marathon):
    """The parts of a marathon an account fills in, each ``(key, done)``."""
    items = checklist(marathon)
    return [
        (key, all(i["done"] for i in items if i["tab"] == key and (i["needed"] or key != "details")))
        for key in ("details", "where", "schedule", "artwork")
    ]


def can_publish(marathon):
    return all(item["done"] for item in checklist(marathon) if item["needed"])


def set_status(marathon, status):
    marathon.status = status
    if status == "published" and marathon.published_at is None:
        marathon.published_at = times.utcnow()
    db.session.commit()


def delete(marathon):
    from . import artwork

    stored = marathon.artwork_filename
    EntitySlugHistory.query.filter_by(entity_type=SLUG_KIND, entity_id=marathon.id).delete(
        synchronize_session=False
    )
    db.session.delete(marathon)
    db.session.commit()
    artwork.discard(stored)
