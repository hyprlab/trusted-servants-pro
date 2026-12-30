# SPDX-License-Identifier: AGPL-3.0-or-later
"""The marathon editor: a short form to start, then five tabs (details, where,
schedule, artwork, publish) that save one by one. Every view takes the desk it
is open at (desk.py): a fellowship's account here, TS Pro admin in
app/routes/marathon_editor.py, where all of them are on one page."""

from datetime import datetime, timedelta

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from ..models import SiteSetting, db
from ..models.marathons import Marathon
from . import (
    accounts,
    artwork,
    drafting,
    files,
    importing,
    links,
    places,
    platforms,
    queries,
    schedule_edit,
    times,
    timetable,
)
from .accounts import approved
from .blueprint import bp
from .context import account_page as page
from .context import base_url, card
from .desk import Desk, attach
from .vocab import FORMATS, MEETING_KINDS, OCCASIONS

TABS = [
    ("details", "Details", "Name, summary and contact"),
    ("where", "Where", "Meeting link or address"),
    ("schedule", "Schedule", "Dates, times and meetings"),
    ("artwork", "Artwork", "Flyer, color and logo"),
    ("publish", "Publish", "Its link and its state"),
]
TAB_KEYS = [key for key, *_rest in TABS]


class AccountDesk(Desk):
    """A fellowship editing its own marathons."""

    blueprint = "marathons"
    layout = "marathons/account/base.html"

    def home(self):
        return self.url("account_home")

    def find(self, marathon_id):
        marathon = db.session.get(Marathon, marathon_id)
        if marathon is None or marathon.account_id != accounts.current().id:
            abort(404)
        return marathon

    def render(self, name, **more):
        return page(name, **more)

    def account_for(self, form):
        return accounts.current(), {}

    def start_values(self):
        account = accounts.current()
        kind = "hybrid" if account.meets_online else "in_person"
        return {
            "timezone": account.timezone,
            "format": kind if account.meets_in_person else "online",
            "program_id": account.program_id,
        }


def _to_tab(desk, marathon, tab):
    return redirect(desk.tab_url(marathon, tab))


def _choices(desk, current_zone):
    common, rest = times.zone_choices(current_zone)
    return {
        "programs": queries.programs(),
        "occasions": OCCASIONS,
        "formats": FORMATS,
        "countries": places.countries(),
        "link_problem": links.problem,
        "platforms": platforms.PLATFORMS,
        "zones": common,
        "more_zones": rest,
        **desk.choices(),
    }


# ———— Starting ————


def _tabs(marathon=None):
    """The tabs as the editor lists them, with what is done."""
    done = dict(drafting.parts(marathon), publish=marathon.status != "draft") if marathon else {}
    return [{"key": k, "label": label, "about": about, "done": done.get(k)} for k, label, about in TABS]


def new_marathon(desk):
    problems, values = {}, {"around_the_clock": "1", **desk.start_values()}
    zone = values["timezone"]
    if request.method == "POST":
        account, wrong = desk.account_for(request.form)
        try:
            marathon = drafting.create(account, request.form, wrong)
            return _to_tab(desk, marathon, "where")
        except drafting.Problems as e:
            problems, values = e.fields, request.form
    status = 400 if problems else 200
    more = {"tabs": _tabs(), "values": values, "problems": problems, **_choices(desk, zone)}
    return desk.render("new", desk=desk, **more), status


# ———— The tabs ————


def _when(marathon):
    """The start and end as the forms have them. One held every day gets a
    start and end around today as well, for whoever turns that off."""
    start, end = (times.to_local(t, marathon.timezone) for t in (marathon.starts_at, marathon.ends_at))
    values = {"every_day": "", "around_the_clock": "1", "daily_from": "", "daily_to": ""}
    if marathon.is_daily:
        today = times.to_local(times.utcnow(), marathon.timezone).date()
        start = datetime.combine(today, start.time())
        end = start + timedelta(minutes=marathon.daily_minutes)
        values["every_day"] = "1"
        if marathon.daily_minutes < timetable.DAY:
            values.update(around_the_clock="", daily_from=f"{start:%H:%M}", daily_to=f"{end:%H:%M}")
    for name, moment in (("start", start), ("end", end)):
        values[f"{name}_date"], values[f"{name}_time"] = f"{moment:%Y-%m-%d}", f"{moment:%H:%M}"
    return values


def _values(marathon):
    """The marathon's fields as its forms show them."""
    names = [
        *drafting.TEXT,
        *places.TYPED,
        "account_id",
        "format",
        "occasion",
        "program_id",
        "timezone",
        "slot_minutes",
        "slot_every",
        "accent_color",
        "slug",
    ]
    values = {name: getattr(marathon, name) if getattr(marathon, name) is not None else "" for name in names}
    values["country"] = values["country"] or places.country_of(marathon.timezone)
    values["platform"] = marathon.platform or (marathon.held_on.key if marathon.online_url else "")
    values["own_color"] = "1" if marathon.accent_color else ""
    return {**values, **_when(marathon)}


def _editor(desk, marathon, tab, problems=None, values=None):
    checks = drafting.checklist(marathon)
    return desk.render(
        "marathon" if desk.one_page else f"tab_{tab}",
        desk=desk,
        marathon=marathon,
        c=card(marathon, marathon.timezone),
        tab=tab,
        tabs=_tabs(marathon),
        next_tab=(TAB_KEYS + [""])[TAB_KEYS.index(tab) + 1],
        checks=checks,
        can_publish=drafting.can_publish(marathon),
        link=f"{base_url(SiteSetting.query.first())}{url_for('marathons.marathon_page', slug=marathon.slug)}",
        values={**_values(marathon), **(values or {})},
        problems=problems or {},
        rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings]
        if tab == "schedule" or desk.one_page
        else [],
        kinds=MEETING_KINDS,
        import_fields=importing.table.FIELDS,
        **_choices(desk, marathon.timezone),
    )


def edit_marathon(desk, marathon_id, tab):
    marathon = desk.find(marathon_id)
    if request.method == "GET":
        own = desk.one_page and tab != TAB_KEYS[0]  # a link to one of the tabs
        return _to_tab(desk, marathon, tab) if own else _editor(desk, marathon, tab)
    try:
        drafting.update(marathon, request.form, desk.before_save)
    except drafting.Problems as e:
        return _editor(desk, marathon, tab, e.fields, request.form.to_dict()), 400
    after = request.form.get("after", "")
    if after in TAB_KEYS:
        return _to_tab(desk, marathon, after)
    flash("Saved. Visitors see the change now." if marathon.is_public else "Saved.", "success")
    return _to_tab(desk, marathon, tab)


# ———— Schedule ————


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def save_schedule(desk, marathon_id):
    """The times above the schedule and every meeting, all or nothing."""
    marathon, data = desk.find(marathon_id), _body()
    try:
        drafting.set_times(marathon, data.get("when") if isinstance(data.get("when"), dict) else {})
    except drafting.Problems as e:
        db.session.rollback()
        return jsonify(ok=False, when=e.fields), 400
    problems = schedule_edit.save(marathon, [] if marathon.is_daily else data.get("rows"))
    if problems:
        db.session.rollback()
        return jsonify(ok=False, problems={str(k): v for k, v in problems.items()}), 400
    if isinstance(data.get("online"), dict):
        try:
            drafting.set_joining(marathon, data["online"])
        except drafting.Problems as e:
            db.session.rollback()
            return jsonify(ok=False, error=str(e)), 400
    db.session.commit()
    db.session.refresh(marathon)
    return jsonify(ok=True, rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings])


def read_schedule(desk, marathon_id):
    """A pasted list or a CSV file, read. Nothing is saved until Save."""
    marathon = desk.find(marathon_id)
    start = times.to_local(marathon.starts_at, marathon.timezone).replace(tzinfo=None)
    zone = request.form.get("timezone", "")
    zone = zone if times.is_zone(zone) else marathon.timezone
    try:
        found = importing.answer(request.form, request.files.get("file"), start, zone, marathon.is_online)
    except importing.ReadError as e:
        return jsonify(ok=False, error=str(e)), 400
    if found.get("online"):
        found["online"] = _offer(marathon, found["online"])
    return jsonify(ok=True, **found)


def _offer(marathon, online):
    """What a list says of joining the marathon, with how to put it. None when
    the marathon has it already."""
    now, platform = drafting.joining(marathon), platforms.BY_KEY[online["platform"]]
    if all(now[name] == online[name] for name in now):
        return None
    number = f"{platform.name} meeting ID" if platform.name else "Meeting ID"
    names = {"online_url": platform.link, "online_id": number, "online_passcode": "Passcode"}
    says = [f"{label} {online[name]}" for name, label in names.items() if online[name]]
    return {**online, "says": says, "instead": any(now.values())}


# ———— Artwork ————


def _change_picture(desk, holder, field, store):
    """Store or remove the picture a form sent, in ``holder.field``."""
    upload, old = request.files.get("picture"), getattr(holder, field)
    if request.form.get("remove") == "1":
        setattr(holder, field, None)
    elif upload and upload.filename:
        try:
            setattr(holder, field, store(upload))
        except artwork.ArtworkError as e:
            flash(str(e), "danger")
            return
    else:
        flash("Choose a picture first.", "danger")
        return
    files.add_missing(uploaded_by=current_user.id if desk.is_admin else None)
    db.session.commit()
    artwork.discard(old)


def upload_artwork(desk, marathon_id):
    marathon = desk.find(marathon_id)
    _change_picture(desk, marathon, "artwork_filename", artwork.store)
    return _to_tab(desk, marathon, "artwork")


def upload_logo(desk, marathon_id):
    """The group's logo, the same one as in its profile."""
    marathon = desk.find(marathon_id)
    _change_picture(desk, marathon.account, "logo_filename", artwork.store_logo)
    return _to_tab(desk, marathon, "artwork")


# ———— Publishing, copying, deleting ————

_STATUSES = ("published", "draft", "canceled")


def marathon_status(desk, marathon_id):
    marathon, status = desk.find(marathon_id), request.form.get("status", "")
    if status not in _STATUSES:
        abort(400)
    if status == "published" and not drafting.can_publish(marathon):
        flash("Finish the items marked as needed first.", "danger")
        return _to_tab(desk, marathon, "publish")
    if "status_note" in request.form:
        marathon.status_note = request.form["status_note"].strip()[: drafting.TEXT["status_note"]]
    drafting.set_status(marathon, status)
    if status == "draft":  # the tab itself says the others
        flash("It's a draft again. Visitors can't see it.", "success")
    return _to_tab(desk, marathon, "publish")


def copy_marathon(desk, marathon_id):
    marathon = desk.find(marathon_id)
    first_day = queries.parse_date(request.form.get("first_day"))
    if first_day is None or not 2000 <= first_day.year <= 2100:
        flash("Choose the day the new marathon starts.", "danger")
        return redirect(desk.home())
    new = drafting.copy(marathon, first_day)
    flash("Here is your copy. Check the details, then publish it.", "success")
    return _to_tab(desk, new, "details")


def delete_marathon(desk, marathon_id):
    marathon = desk.find(marathon_id)
    title = marathon.title
    drafting.delete(marathon)
    flash(f"{title} is deleted.", "success")
    return redirect(desk.home())


# ———— The addresses ————

_ONE = "/<int:marathon_id>"
ROUTES = [
    (new_marathon, "/new", ["GET", "POST"], None),
    (edit_marathon, _ONE, ["GET", "POST"], {"tab": "details"}),
    (
        edit_marathon,
        f"{_ONE}/<any(details, where, schedule, artwork, publish):tab>",
        ["GET", "POST"],
        None,
    ),
    (save_schedule, f"{_ONE}/schedule/save", ["POST"], None),
    (read_schedule, f"{_ONE}/schedule/read", ["POST"], None),
    (upload_artwork, f"{_ONE}/artwork/upload", ["POST"], None),
    (upload_logo, f"{_ONE}/artwork/logo", ["POST"], None),
    (marathon_status, f"{_ONE}/status", ["POST"], None),
    (copy_marathon, f"{_ONE}/copy", ["POST"], None),
    (delete_marathon, f"{_ONE}/delete", ["POST"], None),
]

attach(bp, AccountDesk(), approved, "/account/marathons", ROUTES)
