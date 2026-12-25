# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website in TS Pro admin: its overview, the marathons, the
fellowship accounts that post them, and the fellowship types. Its look and
menu are in marathon_settings.py. The accounts' own pages are in
app/marathons/ (account_views.py, marathon editor is shared: marathon_editor.py)."""

from flask import flash, jsonify, redirect, render_template, request, url_for

from ..marathons import accounts as fellowship_accounts
from ..marathons import artwork, drafting, mail, queries, search, times
from ..marathons import settings as marathon_settings
from ..marathons.context import art_url, base_url, cards, ink_on, join_url
from ..models import Marathon, MarathonAccount, MarathonProgram, db
from .core import _get_site_setting, admin_required, bp

ACCOUNT_TABS = [
    ("pending", "Waiting"),
    ("approved", "Approved"),
    ("suspended", "On hold"),
    ("declined", "Declined"),
]
LIST_TABS = [("upcoming", "Coming up"), ("draft", "Drafts"), ("past", "Past"), ("all", "All")]


def pending_accounts():
    return MarathonAccount.query.filter_by(status="pending").count()


def _render(name, folder="marathon_admin", **more):
    s = _get_site_setting()
    return render_template(
        f"{folder}/{name}.html",
        site=s,
        mx=marathon_settings.get(s),
        mx_art=art_url,
        mx_ink_on=ink_on,
        zone=marathon_settings.default_zone(s),
        **more,
    )


# ———— Overview ————


@bp.route("/marathons")
@admin_required
def marathon_dashboard():
    s = _get_site_setting()
    now, zone = times.utcnow(), marathon_settings.default_zone(s)
    ahead = queries.public().filter(Marathon.ends_at > now).order_by(Marathon.starts_at)
    waiting = MarathonAccount.query.filter_by(status="pending").order_by(MarathonAccount.created_at)
    return _render(
        "overview",
        upcoming=cards(ahead.limit(6).all(), zone),
        upcoming_count=ahead.count(),
        live_count=ahead.filter(Marathon.starts_at <= now).count(),
        draft_count=Marathon.query.filter_by(status="draft").count(),
        account_count=MarathonAccount.query.filter_by(status="approved").count(),
        waiting=waiting.limit(6).all(),
        waiting_count=waiting.count(),
        join_url=f"{base_url(s)}{join_url()}",
        mail_ready=s.mail_ready(),
    )


# ———— Marathons ————


def _listed(show, text):
    now = times.utcnow()
    query = Marathon.query.join(MarathonAccount)
    if show == "upcoming":
        query = query.filter(Marathon.status != "draft", Marathon.ends_at > now).order_by(Marathon.starts_at)
    elif show == "draft":
        query = query.filter(Marathon.status == "draft").order_by(Marathon.updated_at.desc())
    elif show == "past":
        query = query.filter(Marathon.status != "draft", Marathon.ends_at <= now).order_by(
            Marathon.starts_at.desc()
        )
    else:
        query = query.order_by(Marathon.starts_at.desc())
    return search.marathons(query, text) if text else query


@bp.route("/marathons/list")
@admin_required
def marathon_list():
    show = request.args.get("show") if request.args.get("show") in dict(LIST_TABS) else "upcoming"
    text = request.args.get("q", "").strip()[:120]
    found = _listed(show, text)
    zone = marathon_settings.default_zone(_get_site_setting())
    return _render(
        "marathons",
        cards=cards(found.limit(200).all(), zone),
        total=found.count(),
        show=show,
        q=text,
        tab_items=LIST_TABS,
    )


def _back_to_list():
    return redirect(url_for("main.marathon_list", show=request.form.get("show") or None))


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


# ———— Accounts ————


@bp.route("/marathons/accounts")
@admin_required
def marathon_accounts():
    counts = dict(
        db.session.query(MarathonAccount.status, db.func.count(MarathonAccount.id)).group_by(
            MarathonAccount.status
        )
    )
    show = request.args.get("show", "")
    if show not in dict(ACCOUNT_TABS):
        show = "pending" if counts.get("pending") else "approved"
    text = request.args.get("q", "").strip()[:120]
    rows = MarathonAccount.query.filter_by(status=show)
    if text:
        rows = search.groups(rows, text, MarathonAccount.email, MarathonAccount.contact_name)
    order = MarathonAccount.created_at if show == "pending" else MarathonAccount.group_name
    return _render(
        "accounts",
        rows=rows.order_by(order).all(),
        counts=counts,
        show=show,
        q=text,
        tab_items=ACCOUNT_TABS,
        programs=queries.programs(),
    )


@bp.route("/marathons/accounts/<int:account_id>")
@admin_required
def marathon_account_view(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    zone = marathon_settings.default_zone(_get_site_setting())
    listed = sorted(account.marathons, key=lambda m: m.starts_at, reverse=True)
    return _render(
        "account",
        account=account,
        cards=cards(listed, zone),
        statuses=dict(ACCOUNT_TABS),
        password_link=request.args.get("link", ""),
        programs=queries.programs(active_only=False),
        mail_ready=_get_site_setting().mail_ready(),
    )


def _to_account(account, **more):
    return redirect(url_for("main.marathon_account_view", account_id=account.id, **more))


def _tell(account, first_answer):
    """Email a group what became of its account: ``(sent, token)``. The
    token is for the link an approved one chooses its first password with."""
    s, token = _get_site_setting(), ""
    if account.is_approved and account.reach and not account.password_hash:
        token = fellowship_accounts.new_reset_token(account, hours=fellowship_accounts.INVITE_HOURS)
        return mail.approved(s, account, token), token
    if first_answer and account.status in ("approved", "declined"):
        return getattr(mail, account.status)(s, account), token
    return False, token


@bp.route("/marathons/accounts/<int:account_id>/status", methods=["POST"])
@admin_required
def marathon_account_status(account_id):
    account, status = db.get_or_404(MarathonAccount, account_id), request.form.get("status")
    if status not in dict(ACCOUNT_TABS):
        return _to_account(account)
    first_answer = account.status == "pending"
    account.status, account.reviewed_at = status, times.utcnow()
    account.status_note = request.form.get("note", "").strip()[:1200] or None
    db.session.commit()
    sent, token = _tell(account, first_answer)
    said = {"approved": "can post marathons", "declined": "is declined", "suspended": "is on hold"}
    news = f". An email went to {account.email}" if sent else ""
    flash(f"{account.group_name} {said.get(status, 'is waiting again')}{news}", "success")
    if token and not sent:
        flash("No email went out. Copy the link below and send it to the group", "warning")
        return _to_account(account, link=token)
    if first_answer and pending_accounts():
        return redirect(url_for("main.marathon_accounts", show="pending"))
    return _to_account(account)


@bp.route("/marathons/accounts/add", methods=["POST"])
@admin_required
def marathon_account_add():
    """An account made by the admin: approved at once, its password chosen
    by the group through a link."""
    s = _get_site_setting()
    email = fellowship_accounts.clean_email(request.form.get("email"))
    name = request.form.get("group_name", "").strip()[:160]
    if not name or not fellowship_accounts.valid_email(email):
        flash("Enter the group's name and an email address", "danger")
        return redirect(url_for("main.marathon_accounts"))
    existing = fellowship_accounts.by_email(email)
    if existing is not None:
        flash("That email address has an account already", "warning")
        return _to_account(existing)
    raw = request.form.get("program_id", "")
    account = fellowship_accounts.made_by_admin(
        name,
        email=email,
        contact_name=request.form.get("contact_name", "").strip()[:120],
        program_id=int(raw) if raw.isdigit() and db.session.get(MarathonProgram, int(raw)) else None,
        timezone=marathon_settings.default_zone(s),
    )
    db.session.add(account)
    db.session.commit()
    return _password_link(s, account)


def _password_link(s, account):
    """Send a link that sets the password, or show it to pass on."""
    token = fellowship_accounts.new_reset_token(account, hours=fellowship_accounts.INVITE_HOURS)
    if mail.invited(s, account, token):
        flash(f"A link to choose a password went to {account.email}", "success")
        return _to_account(account)
    flash("Copy the link below and send it to the group. It works for seven days", "success")
    return _to_account(account, link=token)


@bp.route("/marathons/accounts/<int:account_id>/password-link", methods=["POST"])
@admin_required
def marathon_account_password(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    if not account.reach:  # a group the admins posted for gets its own sign-in
        email = fellowship_accounts.clean_email(request.form.get("email"))
        if not fellowship_accounts.valid_email(email):
            flash("Enter the group's email address", "danger")
            return _to_account(account)
        if fellowship_accounts.by_email(email) is not None:
            flash("Another account uses that email address", "danger")
            return _to_account(account)
        account.email = email
        db.session.commit()
    return _password_link(_get_site_setting(), account)


@bp.route("/marathons/accounts/<int:account_id>/open", methods=["POST"])
@admin_required
def marathon_account_open(account_id):
    """Work in the account as its group does."""
    account = db.get_or_404(MarathonAccount, account_id)
    fellowship_accounts.sign_in(account, by_admin=True)
    return redirect(url_for("marathons.account_home"))


@bp.route("/marathons/accounts/<int:account_id>/delete", methods=["POST"])
@admin_required
def marathon_account_delete(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    name, logo = account.group_name, account.logo_filename
    for marathon in list(account.marathons):
        drafting.delete(marathon)
    db.session.delete(account)
    db.session.commit()
    artwork.discard(logo)
    flash(f"{name} and its marathons deleted", "success")
    return redirect(url_for("main.marathon_accounts"))


# ———— Fellowship types ————


@bp.route("/marathons/types")
@admin_required
def marathon_programs():
    used = db.session.query(Marathon.program_id, db.func.count(Marathon.id)).group_by(Marathon.program_id)
    return _render("programs", programs=queries.programs(active_only=False), used=dict(used))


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
