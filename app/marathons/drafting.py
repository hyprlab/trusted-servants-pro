# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving, copying and publishing a marathon, for the marathon editor."""

import re
from datetime import datetime, timedelta

from ..models import EntitySlugHistory, Marathon, MarathonMeeting, MarathonProgram, db
from . import places, schedule_edit, times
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
    "zoom_url": 1000,
    "zoom_id": 60,
    "zoom_passcode": 120,
    "zoom_phone": 300,
    "online_notes": 2000,
    "contact_name": 120,
    "contact_email": 254,
    "contact_phone": 60,
    "website": 500,
    "artwork_alt": 300,
    "status_note": 300,
}
LINKS = {
    "zoom_url": "The Zoom link",
    "map_url": "The map link",
    "website": "The website address",
}
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
MAX_DAYS = 45
SLUG_KIND = "marathon"


class Problems(ValueError):
    """What is wrong with a form, by field name."""

    def __init__(self, fields):
        super().__init__("; ".join(fields.values()))
        self.fields = fields


def web_address(value):
    """A web address with https:// put in front when it is missing, or None
    when it can't be one."""
    value = (value or "").strip()
    if not value:
        return ""
    if not re.match(r"^[a-z][a-z0-9+.-]*:", value, re.I):
        value = "https://" + value
    return value if re.match(r"^https?://[^\s/]+\.[^\s]+$", value, re.I) else None


def _texts(form):
    values, problems = {}, {}
    for name, size in TEXT.items():
        if name in form:
            values[name] = form.get(name, "").replace("\r\n", "\n").strip()[:size]
    for name, what in LINKS.items():
        if name in values:
            checked = web_address(values[name])
            if checked is None:
                like = "https://zoom.us/j/123456789" if name == "zoom_url" else "https://example.org"
                problems[name] = f"{what} should look like {like}"
            else:
                values[name] = checked
    if "title" in values and not values["title"]:
        problems["title"] = "Give the marathon a name."
    if values.get("contact_email") and not valid_email(values["contact_email"]):
        problems["contact_email"] = "That email address doesn't look right."
    if values.get("contact_email"):
        values["contact_email"] = clean_email(values["contact_email"])
    return values, problems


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


def read_times(form, *, need_end=True):
    """``(start, end, zone)`` as clock times, or Problems."""
    problems = {}
    start, end, tz_name = _moment(form, "start"), _moment(form, "end"), form.get("timezone", "")
    if not times.is_zone(tz_name):
        problems["timezone"] = "Choose a time zone."
    if start is None:
        problems["start_date"] = "Enter the day and time it starts."
    if need_end:
        if end is None:
            problems["end_date"] = "Enter the day and time it ends."
        elif start and end <= start:
            problems["end_date"] = "It has to end after it starts."
        elif start and end - start > timedelta(days=MAX_DAYS):
            problems["end_date"] = f"A marathon can last up to {MAX_DAYS} days."
    if problems:
        raise Problems(problems)
    return start, end, tz_name


def create(account, form, problems=None):
    """A new draft from the short form: name, days, clock and format.
    ``problems`` holds what is wrong with the account, if anything."""
    values, wrong = _texts(form)
    problems = {**(problems or {}), **wrong}
    values.setdefault("title", "")
    if not values["title"]:
        problems["title"] = "Give the marathon a name."
    try:
        start, end, tz_name = read_times(form)
    except Problems as e:
        problems.update(e.fields)
    if problems:
        raise Problems(problems)
    marathon = Marathon(
        account=account,
        program_id=account.program_id,
        timezone=tz_name,
        starts_at=times.to_utc(start, tz_name),
        ends_at=times.to_utc(end, tz_name),
        **{name: getattr(account, name) for name in places.KEPT},
        website=account.website,
        contact_name=account.contact_name,
        contact_email="",
    )
    chosen = {name: value for name, value in _choices(form).items() if value is not None}
    for name, value in {**values, **chosen}.items():
        setattr(marathon, name, value)
    marathon.slug = unique_slug(Marathon, _slug_text(marathon.title, start))
    db.session.add(marathon)
    db.session.commit()
    return marathon


def _slug_text(title, start):
    """The title, with the year when it doesn't say one."""
    return title if re.search(r"\b20\d\d\b", title) else f"{title} {start.year}"


def _apply_times(marathon, form):
    has_meetings = bool(marathon.meetings)
    start, end, tz_name = read_times(form, need_end=not has_meetings)
    if has_meetings:
        schedule_edit.move(marathon, start, marathon.timezone, tz_name)
        marathon.timezone = tz_name
        return
    marathon.timezone = tz_name
    marathon.starts_at, marathon.ends_at = times.to_utc(start, tz_name), times.to_utc(end, tz_name)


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
        if "start_date" in form:
            _apply_times(marathon, form)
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
    "timezone",
    "accent_color",
    *places.KEPT,
]
_COPIED += ["artwork_filename"]


def copy(marathon, first_day):
    """The same marathon as a new draft starting on another day, its
    meetings at the same times of day."""
    new = Marathon(account_id=marathon.account_id, starts_at=marathon.starts_at, ends_at=marathon.ends_at)
    for name in _COPIED:
        setattr(new, name, getattr(marathon, name))
    old_start = times.to_local(marathon.starts_at, marathon.timezone).replace(tzinfo=None)
    new.title = marathon.title.replace(str(old_start.year), str(first_day.year))
    fields = [*schedule_edit.TEXT, "starts_at", "ends_at"]
    new.meetings = [MarathonMeeting(**{f: getattr(m, f) for f in fields}) for m in marathon.meetings]
    start = datetime.combine(first_day, old_start.time())
    schedule_edit.move(new, start, marathon.timezone, marathon.timezone)
    new.slug = unique_slug(Marathon, _slug_text(new.title, start))
    db.session.add(new)
    db.session.commit()
    return new


def checklist(marathon):
    """What a visitor needs, each ``{key, label, done, needed, tab}``.
    ``needed`` ones block publishing."""
    online, in_person = marathon.is_online, marathon.is_in_person
    out = [("details", "Name, dates and time zone", bool(marathon.title), True)]
    if online:
        has_link = bool(marathon.zoom_url or marathon.zoom_id or marathon.zoom_phone)
        own = bool(marathon.meetings) and all(m.zoom_url or m.zoom_id for m in marathon.meetings)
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
    out.append(("schedule", "The meeting schedule", bool(marathon.meetings), False))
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
