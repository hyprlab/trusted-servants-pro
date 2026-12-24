# SPDX-License-Identifier: AGPL-3.0-or-later
"""The marathon editor of a fellowship's account: a short form to start, then
five tabs (details, where, schedule, artwork, publish) that save one by one."""

from datetime import datetime

from flask import abort, flash, jsonify, redirect, request, url_for

from ..models import Marathon, db
from . import accounts, artwork, drafting, queries, schedule_edit, times
from .account_views import approved, page
from .blueprint import bp
from .context import base_url, card, site_context
from .vocab import FORMATS, MEETING_KINDS, OCCASIONS

TABS = [
    ("details", "Details"),
    ("where", "Where"),
    ("schedule", "Schedule"),
    ("artwork", "Artwork"),
    ("publish", "Publish"),
]
TAB_KEYS = [key for key, _label in TABS]


def _mine(marathon_id):
    """The signed-in account's marathon, else 404."""
    marathon = db.session.get(Marathon, marathon_id)
    if marathon is None or marathon.account_id != accounts.current().id:
        abort(404)
    return marathon


def _tab_url(marathon, tab):
    return url_for("marathons.edit_marathon", marathon_id=marathon.id, tab=tab)


def _choices(current_zone):
    common, rest = times.zone_choices(current_zone)
    return {
        "programs": queries.programs(),
        "occasions": OCCASIONS,
        "formats": FORMATS,
        "zones": common,
        "more_zones": rest,
    }


# ———— Starting ————


@bp.route("/account/marathons/new", methods=["GET", "POST"])
@approved
def new_marathon():
    account, problems = accounts.current(), {}
    values = {"timezone": account.timezone, "format": "online", "program_id": account.program_id}
    if request.method == "POST":
        try:
            marathon = drafting.create(account, request.form)
            return redirect(_tab_url(marathon, "where"))
        except drafting.Problems as e:
            problems, values = e.fields, request.form
    status = 400 if problems else 200
    return page("new", values=values, problems=problems, **_choices(account.timezone)), status


# ———— The tabs ————


def _values(marathon):
    """The marathon's fields as its forms show them."""
    names = [*drafting.TEXT, "format", "occasion", "program_id", "timezone", "accent_color", "slug"]
    values = {name: getattr(marathon, name) if getattr(marathon, name) is not None else "" for name in names}
    values["own_color"] = "1" if marathon.accent_color else ""
    for name, moment in (("start", marathon.starts_at), ("end", marathon.ends_at)):
        local = times.to_local(moment, marathon.timezone)
        values[f"{name}_date"], values[f"{name}_time"] = local.strftime("%Y-%m-%d"), local.strftime("%H:%M")
    return values


def _editor(marathon, tab, problems=None, values=None):
    ctx = site_context()
    checks = drafting.checklist(marathon)
    return page(
        f"tab_{tab}",
        marathon=marathon,
        c=card(marathon, marathon.timezone, {marathon.id: len(marathon.meetings)}),
        tab=tab,
        tabs=[
            (
                key,
                label,
                all(i["done"] for i in checks if i["tab"] == key and (i["needed"] or key != "details")),
            )
            for key, label in TABS
        ],
        next_tab=(TAB_KEYS + [""])[TAB_KEYS.index(tab) + 1],
        checks=checks,
        can_publish=drafting.can_publish(marathon),
        link=f"{base_url(ctx['site'])}{url_for('marathons.marathon_page', slug=marathon.slug)}",
        values={**_values(marathon), **(values or {})},
        problems=problems or {},
        rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings]
        if tab == "schedule"
        else [],
        kinds=MEETING_KINDS,
        zone_name=times.zone_label(marathon.timezone, marathon.starts_at),
        **_choices(marathon.timezone),
    )


@bp.route("/account/marathons/<int:marathon_id>", defaults={"tab": "details"}, methods=["GET", "POST"])
@bp.route(
    "/account/marathons/<int:marathon_id>/<any(details, where, schedule, artwork, publish):tab>",
    methods=["GET", "POST"],
)
@approved
def edit_marathon(marathon_id, tab):
    marathon = _mine(marathon_id)
    if request.method == "GET":
        return _editor(marathon, tab)
    try:
        drafting.update(marathon, request.form)
    except drafting.Problems as e:
        return _editor(marathon, tab, e.fields, request.form.to_dict()), 400
    after = request.form.get("after", "")
    if after in TAB_KEYS:
        return redirect(_tab_url(marathon, after))
    flash("Saved. Visitors see the change now." if marathon.is_public else "Saved.", "success")
    return redirect(_tab_url(marathon, tab))


# ———— Schedule ————


def _body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


@bp.route("/account/marathons/<int:marathon_id>/schedule/save", methods=["POST"])
@approved
def save_schedule(marathon_id):
    marathon = _mine(marathon_id)
    problems = schedule_edit.save(marathon, _body().get("rows"))
    if problems:
        db.session.rollback()
        return jsonify(ok=False, problems={str(k): v for k, v in problems.items()}), 400
    db.session.commit()
    db.session.refresh(marathon)
    return jsonify(ok=True, rows=[schedule_edit.as_row(m, marathon.timezone) for m in marathon.meetings])


@bp.route("/account/marathons/<int:marathon_id>/schedule/fill", methods=["POST"])
@approved
def fill_schedule(marathon_id):
    """Rows for the hours asked for. Nothing is saved until Save."""
    _mine(marathon_id)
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


@bp.route("/account/marathons/<int:marathon_id>/schedule/read", methods=["POST"])
@approved
def read_schedule(marathon_id):
    """Rows from a pasted list. Nothing is saved until Save."""
    marathon, data = _mine(marathon_id), _body()
    first = times.to_local(marathon.starts_at, marathon.timezone).date()
    raw = str(data.get("minutes") or "")
    minutes = max(5, min(600, int(raw))) if raw.isdigit() else 60
    rows, skipped = schedule_edit.parse(str(data.get("text") or "")[:100_000], first, minutes)
    if not rows:
        error = "No meeting times were found. Put each meeting on its own line, starting with a time such as 6:00 PM."
        return jsonify(ok=False, error=error), 400
    return jsonify(ok=True, rows=rows, skipped=skipped[:20])


# ———— Artwork ————


@bp.route("/account/marathons/<int:marathon_id>/artwork/upload", methods=["POST"])
@approved
def upload_artwork(marathon_id):
    marathon, upload = _mine(marathon_id), request.files.get("artwork")
    old = marathon.artwork_filename
    if request.form.get("remove") == "1":
        marathon.artwork_filename = None
    elif upload and upload.filename:
        try:
            marathon.artwork_filename = artwork.store(upload)
        except artwork.ArtworkError as e:
            flash(str(e), "danger")
            return redirect(_tab_url(marathon, "artwork"))
    else:
        flash("Choose a picture first.", "danger")
        return redirect(_tab_url(marathon, "artwork"))
    db.session.commit()
    artwork.discard(old)
    return redirect(_tab_url(marathon, "artwork"))


# ———— Publishing, copying, deleting ————

_STATUS_SAID = {
    "published": "Your marathon is published. Copy its link below and share it.",
    "draft": "Your marathon is a draft again. Visitors can't see it.",
    "canceled": "Your marathon is marked as canceled. Its page stays up so people find out.",
}


@bp.route("/account/marathons/<int:marathon_id>/status", methods=["POST"])
@approved
def marathon_status(marathon_id):
    marathon, status = _mine(marathon_id), request.form.get("status", "")
    if status not in _STATUS_SAID:
        abort(400)
    if status == "published" and not drafting.can_publish(marathon):
        flash("Finish the items marked as needed first.", "danger")
        return redirect(_tab_url(marathon, "publish"))
    if "status_note" in request.form:
        marathon.status_note = request.form["status_note"].strip()[: drafting.TEXT["status_note"]]
    drafting.set_status(marathon, status)
    flash(_STATUS_SAID[status], "success")
    return redirect(_tab_url(marathon, "publish"))


@bp.route("/account/marathons/<int:marathon_id>/copy", methods=["POST"])
@approved
def copy_marathon(marathon_id):
    marathon = _mine(marathon_id)
    first_day = queries.parse_date(request.form.get("first_day"))
    if first_day is None or not 2000 <= first_day.year <= 2100:
        flash("Choose the day the new marathon starts.", "danger")
        return redirect(url_for("marathons.account_home"))
    new = drafting.copy(marathon, first_day)
    flash("Here is your copy. Check the details, then publish it.", "success")
    return redirect(_tab_url(new, "details"))


@bp.route("/account/marathons/<int:marathon_id>/delete", methods=["POST"])
@approved
def delete_marathon(marathon_id):
    marathon = _mine(marathon_id)
    title = marathon.title
    drafting.delete(marathon)
    flash(f"{title} is deleted.", "success")
    return redirect(url_for("marathons.account_home"))
