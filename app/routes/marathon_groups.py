# SPDX-License-Identifier: AGPL-3.0-or-later
"""The groups that post on the Marathon website, in TS Pro admin: the list,
the page of one, and what an admin can do for its account that the Users
screen does for a TS Pro user. The groups' own pages are in
app/marathons/account_views.py."""

from flask import abort, flash, jsonify, redirect, request, url_for

from .. import activity
from ..auth.login import _is_safe_url
from ..auth.password_links import valid_for
from ..marathons import accounts as fellowship_accounts
from ..marathons import addresses, artwork, claims, drafting, links, mail, profile, queries, search, times
from ..marathons import settings as marathon_settings
from ..marathons.context import cards
from ..marathons.desk import ADMIN_LOOK
from ..models import db
from ..models.marathons import Marathon, MarathonAccount, MarathonProgram
from .core import _get_site_setting, admin_required, bp
from .marathon_admin import counts, render

TABS = [
    ("pending", "Waiting"),
    ("approved", "Approved"),
    ("suspended", "On hold"),
    ("declined", "Declined"),
]
ANSWERS = ("pending", "approved", "suspended", "declined")  # what an admin can set


def pending_accounts():
    return MarathonAccount.to_approve().count()


def _dialogs():
    """What the Add, Edit and Reset password dialogs need."""
    return {
        "programs": queries.programs(active_only=False),
        "mail_ready": _get_site_setting().mail_ready(),
        "is_locked": fellowship_accounts.is_locked,
    }


@bp.route("/marathons/groups")
@admin_required
def marathon_groups():
    """The groups, by what an admin answered them, with who may sign up."""
    by_status = db.session.query(MarathonAccount.status, db.func.count(MarathonAccount.id))
    by_status = dict(by_status.group_by(MarathonAccount.status))
    show = request.args.get("show", "")
    if show not in dict(TABS):
        show = "pending" if by_status.get("pending") else "approved"
    text = request.args.get("q", "").strip()[:120]
    rows = MarathonAccount.query.filter_by(status=show)
    if text:
        rows = search.groups(rows, text, MarathonAccount.email, MarathonAccount.contact_name)
    order = MarathonAccount.created_at if show == "pending" else db.func.lower(MarathonAccount.group_name)
    return render(
        "groups",
        rows=rows.order_by(order).all(),
        total=counts(Marathon.account_id),
        ahead=counts(Marathon.account_id, Marathon.status != "draft", Marathon.ends_at > times.utcnow()),
        counts=by_status,
        show=show,
        q=text,
        tab_items=TABS,
        signup_texts=marathon_settings.SIGNUPS,
        **_dialogs(),
    )


# ———— One group ————


def _its_marathons(group):
    """What it holds: those still ahead by date, then the past ones."""
    now = times.utcnow()
    ahead = sorted((m for m in group.marathons if m.ends_at > now), key=lambda m: m.starts_at)
    past = sorted((m for m in group.marathons if m.ends_at <= now), key=lambda m: m.starts_at, reverse=True)
    return cards(ahead + past, marathon_settings.default_zone(_get_site_setting()))


def _group_page(group, values, problems):
    lists = {**_dialogs(), **profile.choices(group, by_admin=True)}
    return render(
        "group",
        account=group,
        values=values,
        problems=problems,
        look=ADMIN_LOOK,
        by_admin=True,
        cards=_its_marathons(group),
        get_link=request.args.get("link") == "1",
        **lists,
    )


@bp.route("/marathons/groups/<slug>", methods=["GET", "POST"])
@admin_required
def marathon_group(slug):
    """All there is about a group: what visitors see, which it can change on
    its own profile too, how it signs in, and its marathons."""
    group = MarathonAccount.query.filter_by(slug=slug).first()
    if group is None:
        moved = addresses.moved_from(MarathonAccount, slug)
        if moved is None:
            abort(404)
        return _to_group(moved)
    values = profile.form_values(group)
    if request.method == "GET":
        return _group_page(group, values, {})
    problems = profile.save(group, request.form, request.files.get("logo"), by_admin=True)
    if problems:
        return _group_page(group, profile.typed_values(values, request.form), problems), 400
    _log("marathon_account.update", group, f"Edited the profile of {group.group_name}")
    flash(f"{group.group_name} saved", "success")
    return _to_group(group)


@bp.route("/marathons/accounts")
@bp.route("/marathons/accounts/<int:account_id>")
@bp.route("/marathons/accounts/<int:account_id>/profile")
@admin_required
def marathon_accounts_before(account_id=None):
    """The accounts had screens of their own. Emails still link to them."""
    if account_id is None:
        return redirect(url_for("main.marathon_groups", **request.args.to_dict()))
    return _to_group(db.get_or_404(MarathonAccount, account_id))


def _to_group(account, **more):
    return redirect(url_for("main.marathon_group", slug=account.slug, **more))


def _back(account):
    """To the screen a dialog or a menu was opened on."""
    asked = request.form.get("return_url", "")
    return redirect(asked) if asked and _is_safe_url(asked) else _to_group(account)


def _tell(account, first_answer):
    """Email a group what became of its account: ``(sent, token)``. The
    token is for the link an approved one gets its first password with."""
    s, token = _get_site_setting(), ""
    if account.is_approved and account.reach and not account.password_hash:
        token = fellowship_accounts.new_link(account, "invite")
        return mail.approved(s, account, token), token
    if first_answer and account.status in ("approved", "declined"):
        return getattr(mail, account.status)(s, account), token
    return False, token


@bp.route("/marathons/accounts/<int:account_id>/status", methods=["POST"])
@admin_required
def marathon_account_status(account_id):
    account, status = db.get_or_404(MarathonAccount, account_id), request.form.get("status")
    if status not in ANSWERS:
        return _to_group(account)
    first_answer = account.status == "pending"
    account.status, account.reviewed_at = status, times.utcnow()
    if "note" in request.form:
        account.status_note = request.form["note"].strip()[:1200] or None
    if status == "declined":
        claims.drop(account)
    db.session.commit()
    sent, token = _tell(account, first_answer)
    said = {"approved": "can post marathons", "declined": "is declined", "suspended": "is on hold"}
    news = f". An email went to {account.email}" if sent else ""
    flash(f"{account.group_name} {said.get(status, 'is waiting again')}{news}", "success")
    if token and not sent:
        return _get_link(account)
    if first_answer and pending_accounts():
        return redirect(url_for("main.marathon_groups", show="pending"))
    return _to_group(account)


# ———— Adding one, and its sign-in ————


def _read_email(form, own=None):
    """The address a group signs in with, as ``(email, problem)``. A new
    group, or one that has none, can go without: the admins post for it."""
    email = fellowship_accounts.clean_email(form.get("email"))
    if not email and (own is None or not own.reach):
        return "", ""
    if not fellowship_accounts.valid_email(email):
        return email, "Enter the group's email address"
    other = fellowship_accounts.by_email(email)
    if other is not None and other is not own:
        return email, f"{other.group_name} uses that email address already"
    return email, ""


def _read_new(form):
    """The fields of the Add form as ``(values, email, problem)``."""
    raw, website = form.get("program_id", ""), links.tidy(form.get("website"))
    values = {
        "group_name": form.get("group_name", "").strip()[:160],
        "contact_name": form.get("contact_name", "").strip()[:120],
        "website": website,
        "program_id": int(raw) if raw.isdigit() and db.session.get(MarathonProgram, int(raw)) else None,
    }
    email, problem = _read_email(form)
    if not values["group_name"]:
        problem = "Enter the group's name"
    elif website is None:
        problem = links.problem()
    return values, email, problem


def _log(action, account, summary):
    activity.log(action, entity_type="marathon_account", entity_id=account.id, summary=summary)


@bp.route("/marathons/accounts/add", methods=["POST"])
@admin_required
def marathon_account_add():
    """A group made by the admin: approved at once. With an email address
    it gets its password from a link."""
    s = _get_site_setting()
    values, email, problem = _read_new(request.form)
    if problem:
        flash(problem, "danger")
        return redirect(url_for("main.marathon_groups"))
    account = fellowship_accounts.made_by_admin(
        values.pop("group_name"), email=email, timezone=marathon_settings.default_zone(s), **values
    )
    db.session.add(account)
    db.session.commit()
    _log("marathon_account.create", account, f"Added the fellowship account {account.group_name}")
    flash(f"{account.group_name} added", "success")
    if not email:
        return _to_group(account)
    if request.form.get("send_email") != "1":
        return _to_group(account, link=1)
    token = fellowship_accounts.new_link(account, "invite")
    if not mail.password_link(s, account, "invite", token):
        return _get_link(account)
    flash(f"Link sent to {email}. It works for {valid_for('invite')}", "success")
    return _to_group(account)


def _set_two_factor(account, required):
    """On, the group sets it up at its next sign-in; off clears what it set
    up, which also helps one that lost its phone and its recovery codes."""
    if required:
        account.mfa_required = True
    elif account.mfa_required or account.mfa_enabled:
        account.clear_mfa()


@bp.route("/marathons/accounts/<int:account_id>/edit", methods=["POST"])
@admin_required
def marathon_account_edit(account_id):
    """How a group signs in. The rest is on its page."""
    account = db.get_or_404(MarathonAccount, account_id)
    email, problem = _read_email(request.form, own=account)
    if problem:
        flash(problem, "danger")
        return _back(account)
    could_reset, was_required = account.password_reset_allowed, account.mfa_required
    account.password_reset_allowed = request.form.get("password_reset_allowed") == "1"
    _set_two_factor(account, request.form.get("mfa_required") == "1")
    moved = bool(email) and email != account.email
    if moved:
        account.email = email
    # A link already sent went to the old address, or may not be used any more.
    if moved or (account.password_hash and could_reset and not account.password_reset_allowed):
        fellowship_accounts.cancel_link(account)
    db.session.commit()
    _log("marathon_account.update", account, f"Edited the sign-in of {account.group_name}")
    if account.mfa_required != was_required:
        turned = "Required" if account.mfa_required else "Turned off"
        _log("marathon_account.mfa", account, f"{turned} two-factor sign-in for {account.group_name}")
    flash(f"{account.group_name} saved", "success")
    return _back(account)


# ———— Its password ————


def _get_link(account):
    """To its page, with the pane open that makes a link to pass on."""
    flash("No email went out. Get a link here and send it to the group", "warning")
    return _to_group(account, link=1)


def _log_link(account, *, emailed, stopped):
    said = f"{'Emailed' if emailed else 'Made'} a password link for {account.group_name}"
    if stopped:
        said += " and stopped the old password"
    _log("marathon_account.password", account, said)


@bp.route("/marathons/accounts/<int:account_id>/reset_password", methods=["POST"])
@admin_required
def marathon_account_reset(account_id):
    """Email a group a link for a new password. With ``send_email=0`` the
    answer is the link itself, as JSON, for the admin to pass on, and with
    ``assign=1`` a password the group has from then on, as for TS Pro users
    (auth.users_reset_password)."""
    account = db.get_or_404(MarathonAccount, account_id)
    problem = "" if account.reach else "Add an email address first"
    if request.form.get("assign") == "1" and not problem:
        password = fellowship_accounts.assign_password(account)
        _log("marathon_account.password", account, f"Assigned {account.group_name} a new password")
        return jsonify(password=password)
    return _send_link(account, problem)


def _send_link(account, problem):
    by_mail = request.form.get("send_email", "1") == "1" and request.form.get("assign") != "1"
    kind = "admin" if account.password_hash else "invite"
    token = "" if problem else fellowship_accounts.new_link(account, kind)
    if token and by_mail and not mail.password_link(_get_site_setting(), account, kind, token):
        problem = "The link wasn't sent. Get a link instead and pass it on"
    if problem and not by_mail:
        return jsonify(error=problem), 400
    if problem:
        flash(problem, "danger")
        return _back(account)
    stopped = request.form.get("stop_password") == "1" and kind == "admin"
    if stopped:
        fellowship_accounts.stop_password(account)
        db.session.commit()
    _log_link(account, emailed=by_mail, stopped=stopped)
    if not by_mail:
        # At the address the admin is on, which a staging copy needs.
        url = url_for("marathons.reset_password", token=token, _external=True)
        return jsonify(url=url, valid_for=valid_for(kind))
    flash(f"Link sent to {account.email}. It works once, for {valid_for(kind)}", "success")
    return _back(account)


@bp.route("/marathons/accounts/<int:account_id>/unlock", methods=["POST"])
@admin_required
def marathon_account_unlock(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    fellowship_accounts.clear_tries(account.email)
    _log("marathon_account.unlock", account, f"Unlocked sign-in for {account.group_name}")
    flash(f"{account.group_name} can try to sign in again", "success")
    return _back(account)


@bp.route("/marathons/accounts/<int:account_id>/open", methods=["POST"])
@admin_required
def marathon_account_open(account_id):
    """Work in the account as its group does."""
    account = db.get_or_404(MarathonAccount, account_id)
    fellowship_accounts.sign_in(account, by_admin=True)
    return redirect(url_for("marathons.account_home"))


# ———— Deleting ————


def _delete(account):
    """The account with its marathons, their artwork and its logo."""
    name, logo, account_id = account.group_name, account.logo_filename, account.id
    for marathon in list(account.marathons):
        drafting.delete(marathon)
    addresses.forget(account)
    db.session.delete(account)
    db.session.commit()
    artwork.discard(logo)
    activity.log(
        "marathon_account.delete",
        entity_type="marathon_account",
        entity_id=account_id,
        summary=f"Deleted the fellowship account {name}",
    )
    return name


@bp.route("/marathons/accounts/<int:account_id>/delete", methods=["POST"])
@admin_required
def marathon_account_delete(account_id):
    name = _delete(db.get_or_404(MarathonAccount, account_id))
    flash(f"{name} and its marathons deleted", "success")
    return redirect(url_for("main.marathon_groups"))


@bp.route("/marathons/accounts/bulk", methods=["POST"])
@admin_required
def marathon_accounts_bulk():
    """Delete the groups ticked in the list, and stay on its tab."""
    ids = {int(raw) for raw in request.form.getlist("ids") if raw.isdigit()}
    rows = MarathonAccount.query.filter(MarathonAccount.id.in_(ids)).all() if ids else []
    names = [_delete(account) for account in rows] if request.form.get("action") == "delete" else []
    if len(names) == 1:
        flash(f"{names[0]} and its marathons deleted", "success")
    elif names:
        flash(f"{len(names)} groups and their marathons deleted", "success")
    else:
        flash("No groups were selected", "info")
    show = request.form.get("show", "")
    return redirect(url_for("main.marathon_groups", show=show if show in dict(TABS) else None))
