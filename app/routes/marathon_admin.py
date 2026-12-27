# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website in TS Pro admin: its overview, the marathons, the
groups and the fellowship types. The accounts are in marathon_accounts.py, its look and menu
in marathon_settings.py, the marathon editor in marathon_editor.py."""

from flask import flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from .. import website_overview
from ..marathons import accounts as fellowship_accounts
from ..marathons import artwork, claims, drafting, queries, search, times, timetable
from ..marathons import settings as marathon_settings
from ..marathons.context import art_url, base_url, cards, ink_on, join_url
from ..models import Marathon, MarathonAccount, MarathonProgram, db
from .core import _get_site_setting, admin_required, bp

WIDGETS = website_overview.MARATHON_WIDGETS
LIST_TABS = [("upcoming", "Coming up"), ("draft", "Drafts"), ("past", "Past"), ("all", "All")]


def render(name, folder="marathon_admin", **more):
    s = _get_site_setting()
    return render_template(
        f"{folder}/{name}.html",
        site=s,
        mx=marathon_settings.get(s),
        mx_art=art_url,
        mx_ink_on=ink_on,
        mx_max_mb=artwork.MAX_MB,
        zone=marathon_settings.default_zone(s),
        **more,
    )


# ———— Overview ————


@bp.route("/marathons")
@admin_required
def marathon_dashboard():
    s = _get_site_setting()
    now, zone = times.utcnow(), marathon_settings.default_zone(s)
    ahead = queries.public().filter(Marathon.ends_at > now).order_by(*queries.soonest(now))
    waiting = MarathonAccount.to_approve().order_by(MarathonAccount.created_at)
    order, hidden = website_overview.marathon_layout(current_user)
    return render(
        "overview",
        upcoming=cards(ahead.limit(6).all(), zone),
        upcoming_count=ahead.count(),
        live_count=ahead.filter(Marathon.id.in_(timetable.on_now(now))).count(),
        draft_count=Marathon.query.filter_by(status="draft").count(),
        account_count=MarathonAccount.query.filter_by(status="approved").count(),
        waiting=waiting.limit(6).all(),
        claims=claims.waiting().all(),
        waiting_count=waiting.count(),
        join_url=f"{base_url(s)}{join_url()}",
        mail_ready=s.mail_ready(),
        widget_order=[key for key in order if key not in hidden],
        widgets=[(f"show_{key}", name, about, key not in hidden) for key, name, about in WIDGETS],
        **website_overview.visitors(),
        **website_overview.pages(s),
        **website_overview.redirects(),
    )


@bp.route("/marathons/overview/customize", methods=["POST"])
@admin_required
def marathon_dashboard_customize():
    """Which widgets this admin sees, from the overview's Customize drawer."""
    hidden = [key for key, _, _ in WIDGETS if request.form.get(f"show_{key}") != "1"]
    website_overview.save_marathon_layout(current_user, hidden=hidden)
    current_user.fe_admin_autohide_sidebar = request.form.get("fe_admin_autohide_sidebar") == "1"
    db.session.commit()
    flash("Overview updated", "success")
    return redirect(url_for("main.marathon_dashboard"))


@bp.route("/marathons/overview/order", methods=["POST"])
@admin_required
def marathon_dashboard_order():
    """The order the widgets were dragged into (static/js/admin/dashboard.js)."""
    data = request.get_json(silent=True)
    order = data.get("order") if isinstance(data, dict) else None
    if not isinstance(order, list):
        return jsonify(ok=False), 400
    website_overview.save_marathon_layout(current_user, order=order)
    db.session.commit()
    return jsonify(ok=True)


# ———— Marathons ————


def _listed(show, text):
    now = times.utcnow()
    query = Marathon.query.join(MarathonAccount)
    if show == "upcoming":
        query = query.filter(Marathon.status != "draft", Marathon.ends_at > now)
        query = query.order_by(*queries.soonest(now))
    elif show == "draft":
        query = query.filter(Marathon.status == "draft").order_by(Marathon.updated_at.desc())
    elif show == "past":
        query = query.filter(Marathon.status != "draft", Marathon.ends_at <= now).order_by(
            Marathon.starts_at.desc()
        )
    else:
        query = query.order_by(Marathon.starts_at.desc())
    return search.marathons(query, text) if text else query


def _list_page(fellowship=None, group=None):
    """The marathons in tabs with a search: all of them, or those of one
    fellowship or group."""
    show = request.args.get("show") if request.args.get("show") in dict(LIST_TABS) else "upcoming"
    text = request.args.get("q", "").strip()[:120]
    found = _listed(show, text)
    if fellowship:
        found = found.filter(Marathon.program_id == fellowship.id)
    if group:
        found = found.filter(Marathon.account_id == group.id)
    zone = marathon_settings.default_zone(_get_site_setting())
    return render(
        "marathons",
        cards=cards(found.limit(200).all(), zone),
        total=found.count(),
        show=show,
        q=text,
        tab_items=LIST_TABS,
        fellowship=fellowship,
        group=group,
        claims=[] if fellowship or group else claims.waiting().all(),
    )


@bp.route("/marathons/list")
@admin_required
def marathon_list():
    return _list_page()


def _counts(column, *where):
    """How many marathons each fellowship type or group (``column``) has."""
    rows = db.session.query(column, db.func.count(Marathon.id)).filter(*where)
    return dict(rows.group_by(column))


@bp.route("/marathons/groups")
@admin_required
def marathon_groups():
    """The approved groups by name, each with its fellowship type."""
    text = request.args.get("q", "").strip()[:120]
    groups = MarathonAccount.query.filter_by(status="approved")
    if text:
        groups = search.groups(groups, text)
    return render(
        "groups",
        groups=groups.order_by(db.func.lower(MarathonAccount.group_name)).all(),
        total=_counts(Marathon.account_id),
        ahead=_counts(Marathon.account_id, Marathon.status != "draft", Marathon.ends_at > times.utcnow()),
        q=text,
    )


@bp.route("/marathons/groups/<slug>")
@admin_required
def marathon_group(slug):
    return _list_page(group=MarathonAccount.query.filter_by(slug=slug).first_or_404())


@bp.route("/marathons/fellowships/<slug>")
@admin_required
def marathon_fellowship(slug):
    return _list_page(MarathonProgram.query.filter_by(slug=slug).first_or_404())


def _back_to_list():
    show = request.form.get("show") or None
    for kind in ("group", "fellowship"):
        if request.form.get(kind):
            return redirect(url_for(f"main.marathon_{kind}", slug=request.form[kind], show=show))
    return redirect(url_for("main.marathon_list", show=show))


@bp.route("/marathons/<int:marathon_id>/flag", methods=["POST"])
@admin_required
def marathon_flag(marathon_id):
    """Feature or hide a marathon, or undo either."""
    marathon = db.get_or_404(Marathon, marathon_id)
    on = request.form.get("on") == "1"
    if request.form.get("flag") == "hidden":
        marathon.is_hidden = on
        flash(f"{marathon.title} is {'hidden from visitors' if on else 'shown again'}", "success")
    else:
        marathon.is_featured = on
        flash(f"{marathon.title} is {'featured first' if on else 'no longer featured'}", "success")
    db.session.commit()
    return _back_to_list()


@bp.route("/marathons/<int:marathon_id>/delete", methods=["POST"])
@admin_required
def marathon_delete(marathon_id):
    marathon = db.get_or_404(Marathon, marathon_id)
    title = marathon.title
    drafting.delete(marathon)
    flash(f"{title} deleted", "success")
    return _back_to_list()


# ———— Fellowship types ————


@bp.route("/marathons/types")
@admin_required
def marathon_programs():
    return render("programs", programs=queries.programs(active_only=False), used=_counts(Marathon.program_id))


@bp.route("/marathons/types/save", methods=["POST"])
@admin_required
def marathon_program_save():
    raw, form = request.form.get("program_id", ""), request.form
    code, name = form.get("code", "").strip()[:24], form.get("name", "").strip()[:160]
    if not code:
        flash("Enter a short name such as AA", "danger")
        return redirect(url_for("main.marathon_programs"))
    program = db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None
    if program is None:
        last = db.session.query(db.func.max(MarathonProgram.position)).scalar() or 0
        program = MarathonProgram(position=last + 1)
        program.slug = fellowship_accounts.unique_slug(MarathonProgram, code)
        db.session.add(program)
    program.code, program.name = code, name or code
    program.is_active = form.get("is_active") == "1"
    if marathon_settings.HEX_RE.match(form.get("color", "")):
        program.color = form["color"]
    db.session.commit()
    flash(f"{code} saved", "success")
    return redirect(url_for("main.marathon_programs"))


@bp.route("/marathons/types/reorder", methods=["POST"])
@admin_required
def marathon_program_reorder():
    """The order the rows were dragged into (static/js/admin/lists.js)."""
    data = request.get_json(silent=True)
    order = [str(i) for i in data.get("order") or []] if isinstance(data, dict) else []
    rows = queries.programs(active_only=False)
    rows.sort(key=lambda p: order.index(str(p.id)) if str(p.id) in order else len(order))
    for i, row in enumerate(rows):
        row.position = i
    db.session.commit()
    return jsonify(ok=True)


@bp.route("/marathons/types/<int:program_id>/delete", methods=["POST"])
@admin_required
def marathon_program_delete(program_id):
    program = db.get_or_404(MarathonProgram, program_id)
    in_use = (
        Marathon.query.filter_by(program_id=program.id).first()
        or MarathonAccount.query.filter_by(program_id=program.id).first()
    )
    if in_use:
        flash(f"{program.code} is in use. Hide it instead", "danger")
    else:
        db.session.delete(program)
        db.session.commit()
        flash(f"{program.code} deleted", "success")
    return redirect(url_for("main.marathon_programs"))
