# SPDX-License-Identifier: AGPL-3.0-or-later
"""The marathon editor: a short form to start, then five tabs (details, where,
schedule, artwork, publish) that save one by one. Every view takes the desk it
is open at (desk.py): a fellowship's account here, TS Pro admin in
app/routes/marathon_editor.py."""

from datetime import datetime

from flask import abort, flash, jsonify, redirect, request, url_for

from ..models import Marathon, SiteSetting, db
from . import accounts, artwork, drafting, places, queries, schedule_edit, times
from .account_views import approved, page
from .blueprint import bp
from .context import base_url, card
from .desk import Desk, attach
from .vocab import FORMATS, MEETING_KINDS, OCCASIONS

TABS = [
    ("details", "Details", "Name, dates and contact"),
    ("where", "Where", "Zoom link or address"),
    ("schedule", "Schedule", "Every meeting and speaker"),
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
    return redirect(desk.url("edit_marathon", marathon_id=marathon.id, tab=tab))


def _choices(desk, current_zone):
    common, rest = times.zone_choices(current_zone)
    return {
        "programs": queries.programs(),
        "occasions": OCCASIONS,
        "formats": FORMATS,
        "countries": places.countries(),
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
    problems, values = {}, desk.start_values()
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
        "accent_color",
        "slug",
    ]
    values = {name: getattr(marathon, name) if getattr(marathon, name) is not None else "" for name in names}
    values["country"] = values["country"] or places.country_of(marathon.timezone)
    values["own_color"] = "1" if marathon.accent_color else ""
    for name, moment in (("start", marathon.starts_at), ("end", marathon.ends_at)):
        local = times.to_local(moment, marathon.timezone)
        values[f"{name}_date"], values[f"{name}_time"] = local.strftime("%Y-%m-%d"), local.strftime("%H:%M")
    return values


def _editor(desk, marathon, tab, problems=None, values=None):
    checks = drafting.checklist(marathon)
    return desk.render(
        f"tab_{tab}",
        desk=desk,
        marathon=marathon,
        c=card(marathon, marathon.timezone, {marathon.id: len(marathon.meetings)}),
        tab=tab,
        tabs=_tabs(marathon),
        next_tab=(TAB_KEYS + [""])[TAB_KEYS.index(tab) + 1],
        checks=checks,
        can_publish=drafting.can_publish(marathon),
        link=f"{base_url(SiteSetting.query.first())}{url_for('marathons.marathon_page', slug=marathon.slug)}",
        values={**_values(marathon), **(values or {})},
        problems=problems or {},
        rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings]
        if tab == "schedule"
        else [],
        kinds=MEETING_KINDS,
        zone_name=times.zone_label(marathon.timezone, marathon.starts_at),
        **_choices(desk, marathon.timezone),
    )


def edit_marathon(desk, marathon_id, tab):
    marathon = desk.find(marathon_id)
    if request.method == "GET":
        return _editor(desk, marathon, tab)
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
    marathon = desk.find(marathon_id)
    problems = schedule_edit.save(marathon, _body().get("rows"))
    if problems:
        db.session.rollback()
        return jsonify(ok=False, problems={str(k): v for k, v in problems.items()}), 400
    db.session.commit()
    db.session.refresh(marathon)
    return jsonify(ok=True, rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings])


def fill_schedule(desk, marathon_id):
    """Rows for the hours asked for. Nothing is saved until Save."""
    desk.find(marathon_id)
    data = _body()
    try:
        first = datetime.fromisoformat(f"{data.get('from_date')}T{data.get('from_time')}")
        last = datetime.fromisoformat(f"{data.get('to_date')}T{data.get('to_time')}")
        minutes, gap = int(data.get("minutes") or 60), int(data.get("gap") or 0)
    except (ValueError, TypeError):
        return jsonify(ok=False, error="Enter when the first meeting starts and the last one ends."), 400
    rows = schedule_edit.fill(first, last, minutes, gap, str(data.get("title") or ""))
    if not rows:
        return jsonify(ok=False, error="No meeting fits between those times."), 400
    return jsonify(ok=True, rows=rows)


def read_schedule(desk, marathon_id):
    """Rows from a pasted list. Nothing is saved until Save."""
    marathon, data = desk.find(marathon_id), _body()
    first = times.to_local(marathon.starts_at, marathon.timezone).date()
    raw = str(data.get("minutes") or "")
    minutes = max(5, min(600, int(raw))) if raw.isdigit() else 60
    rows, skipped = schedule_edit.parse(str(data.get("text") or "")[:100_000], first, minutes)
    if not rows:
        error = "No meeting times were found. Put each meeting on its own line, starting with a time such as 6:00 PM."
        return jsonify(ok=False, error=error), 400
    return jsonify(ok=True, rows=rows, skipped=skipped[:20])


# ———— Artwork ————


def _change_picture(holder, field, max_side):
    """Store or remove the picture a form sent, in ``holder.field``."""
    upload, old = request.files.get("picture"), getattr(holder, field)
    if request.form.get("remove") == "1":
        setattr(holder, field, None)
    elif upload and upload.filename:
        try:
            setattr(holder, field, artwork.store(upload, max_side))
        except artwork.ArtworkError as e:
            flash(str(e), "danger")
            return
    else:
        flash("Choose a picture first.", "danger")
        return
    db.session.commit()
    artwork.discard(old)


def upload_artwork(desk, marathon_id):
    marathon = desk.find(marathon_id)
    _change_picture(marathon, "artwork_filename", artwork.MAX_SIDE)
    return _to_tab(desk, marathon, "artwork")


def upload_logo(desk, marathon_id):
    """The group's logo, the same one as in its profile."""
    marathon = desk.find(marathon_id)
    _change_picture(marathon.account, "logo_filename", artwork.LOGO_SIDE)
    return _to_tab(desk, marathon, "artwork")


# ———— Publishing, copying, deleting ————

_STATUS_SAID = {
    "published": "It is published. Copy its link below and share it.",
    "draft": "It is a draft again. Visitors can't see it.",
    "canceled": "It is marked as canceled. Its page stays up so people find out.",
}


def marathon_status(desk, marathon_id):
    marathon, status = desk.find(marathon_id), request.form.get("status", "")
    if status not in _STATUS_SAID:
        abort(400)
    if status == "published" and not drafting.can_publish(marathon):
        flash("Finish the items marked as needed first.", "danger")
        return _to_tab(desk, marathon, "publish")
    if "status_note" in request.form:
        marathon.status_note = request.form["status_note"].strip()[: drafting.TEXT["status_note"]]
    drafting.set_status(marathon, status)
    flash(_STATUS_SAID[status], "success")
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
    (fill_schedule, f"{_ONE}/schedule/fill", ["POST"], None),
    (read_schedule, f"{_ONE}/schedule/read", ["POST"], None),
    (upload_artwork, f"{_ONE}/artwork/upload", ["POST"], None),
    (upload_logo, f"{_ONE}/artwork/logo", ["POST"], None),
    (marathon_status, f"{_ONE}/status", ["POST"], None),
    (copy_marathon, f"{_ONE}/copy", ["POST"], None),
    (delete_marathon, f"{_ONE}/delete", ["POST"], None),
]

attach(bp, AccountDesk(), approved, "/account/marathons", ROUTES)
