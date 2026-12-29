# SPDX-License-Identifier: AGPL-3.0-or-later
"""The fellowship accounts of the Marathon website in TS Pro admin: who may
post, and what an admin can do for one that the Users screen does for a TS Pro
user. The accounts' own pages are in app/marathons/account_views.py."""

from flask import flash, redirect, request, url_for

from .. import activity
from ..auth.login import _is_safe_url
from ..auth.policy import (
    PASSWORD_GEN_ALPHABET,
    PASSWORD_GEN_DEFAULT_LENGTH,
    PASSWORD_GEN_LENGTHS,
    PASSWORD_MIN_LENGTH,
    PASSWORD_SYMBOLS,
    validate_password_policy,
)
from ..marathons import accounts as fellowship_accounts
from ..marathons import addresses, artwork, claims, drafting, links, mail, profile, queries, search, times
from ..marathons import settings as marathon_settings
from ..marathons.context import cards
from ..marathons.desk import ADMIN_LOOK
from ..models import db
from ..models.marathons import MarathonAccount, MarathonProgram
from .core import _get_site_setting, admin_required, bp
from .marathon_admin import render

ACCOUNT_TABS = [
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
        "pw_min_length": PASSWORD_MIN_LENGTH,
        "pw_symbols": PASSWORD_SYMBOLS,
        "pw_gen_lengths": PASSWORD_GEN_LENGTHS,
        "pw_gen_default": PASSWORD_GEN_DEFAULT_LENGTH,
        "pw_gen_alphabet_size": len(PASSWORD_GEN_ALPHABET),
    }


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
    return render(
        "accounts",
        rows=rows.order_by(order).all(),
        counts=counts,
        show=show,
        q=text,
        tab_items=ACCOUNT_TABS,
        signup_texts=marathon_settings.SIGNUPS,
        **_dialogs(),
    )


@bp.route("/marathons/accounts/<int:account_id>")
@admin_required
def marathon_account_view(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    zone = marathon_settings.default_zone(_get_site_setting())
    listed = sorted(account.marathons, key=lambda m: m.starts_at, reverse=True)
    return render(
        "account",
        account=account,
        cards=cards(listed, zone),
        statuses=dict(ACCOUNT_TABS),
        password_link=request.args.get("link", ""),
        **_dialogs(),
    )


def _to_account(account, **more):
    return redirect(url_for("main.marathon_account_view", account_id=account.id, **more))


def _back(account):
    """To the screen a dialog or a menu was opened on."""
    asked = request.form.get("return_url", "")
    return redirect(asked) if asked and _is_safe_url(asked) else _to_account(account)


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
    if status not in ANSWERS:
        return _to_account(account)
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
        flash("No email went out. Copy the link below and send it to the group", "warning")
        return _to_account(account, link=token)
    if first_answer and pending_accounts():
        return redirect(url_for("main.marathon_accounts", show="pending"))
    return _to_account(account)


# ———— Adding and editing one ————


def _read_account(form, own=None):
    """The fields of the Add and Edit forms as ``(values, email, problem)``."""
    raw, website = form.get("program_id", ""), links.tidy(form.get("website"))
    values = {
        "group_name": form.get("group_name", "").strip()[:160],
        "contact_name": form.get("contact_name", "").strip()[:120],
        "phone": form.get("phone", "").strip()[:60] or None,
        "website": website,
        "program_id": int(raw) if raw.isdigit() and db.session.get(MarathonProgram, int(raw)) else None,
    }
    email = fellowship_accounts.clean_email(form.get("email"))
    other = fellowship_accounts.by_email(email) if email else None
    if not values["group_name"]:
        return values, email, "Enter the group's name"
    if website is None:
        return values, email, links.problem()
    if not email and own is not None and not own.reach:
        return values, email, ""  # the admins go on posting for it
    if not fellowship_accounts.valid_email(email):
        return values, email, "Enter the group's email address"
    if other is not None and other is not own:
        return values, email, f"{other.group_name} uses that email address already"
    return values, email, ""


def _log(action, account, summary):
    activity.log(action, entity_type="marathon_account", entity_id=account.id, summary=summary)


@bp.route("/marathons/accounts/add", methods=["POST"])
@admin_required
def marathon_account_add():
    """An account made by the admin: approved at once, its password set here
    or chosen by the group through a link."""
    s = _get_site_setting()
    values, email, problem = _read_account(request.form)
    password = request.form.get("password", "")
    if not problem and password:
        problem = _refused(password, email)
    if problem:
        flash(problem, "danger")
        return redirect(url_for("main.marathon_accounts"))
    account = fellowship_accounts.made_by_admin(
        values.pop("group_name"), email=email, timezone=marathon_settings.default_zone(s), **values
    )
    if password:
        fellowship_accounts.set_password(account, password)
    db.session.add(account)
    db.session.commit()
    _log("marathon_account.create", account, f"Added the fellowship account {account.group_name}")
    if not password:
        return _password_link(s, account)
    flash(f"{account.group_name} added", "success")
    if request.form.get("send_email") == "1":
        if mail.new_password(s, account, password, created=True):
            flash(f"Sign-in details sent to {account.email}", "success")
        else:
            flash("No email went out. Send the group its password yourself", "warning")
    return _to_account(account)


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
    account = db.get_or_404(MarathonAccount, account_id)
    values, email, problem = _read_account(request.form, own=account)
    if problem:
        flash(problem, "danger")
        return _back(account)
    for name, value in values.items():
        setattr(account, name, value)
    account.password_reset_allowed = request.form.get("password_reset_allowed") == "1"
    was_required = account.mfa_required
    _set_two_factor(account, request.form.get("mfa_required") == "1")
    moved = bool(email) and email != account.email
    if moved:
        account.email = email
    # A link already sent went to the old address, or may not be used any more.
    if moved or (account.password_hash and not account.password_reset_allowed):
        account.reset_token_hash = account.reset_expires_at = None
    db.session.commit()
    _log("marathon_account.update", account, f"Edited the fellowship account {account.group_name}")
    if account.mfa_required != was_required:
        turned = "Required" if account.mfa_required else "Turned off"
        _log("marathon_account.mfa", account, f"{turned} two-factor sign-in for {account.group_name}")
    flash(f"{account.group_name} saved", "success")
    return _back(account)


@bp.route("/marathons/accounts/<int:account_id>/profile", methods=["GET", "POST"])
@admin_required
def marathon_account_profile(account_id):
    """All that a group can change on its own profile, and its address."""
    account, problems = db.get_or_404(MarathonAccount, account_id), {}
    values = profile.form_values(account)
    if request.method == "POST":
        problems = profile.save(account, request.form, request.files.get("logo"), by_admin=True)
        if not problems:
            _log("marathon_account.update", account, f"Edited the profile of {account.group_name}")
            flash(f"{account.group_name} saved", "success")
            return _to_account(account)
        values = profile.typed_values(values, request.form)
    lists = profile.choices(account, by_admin=True)
    page = render("profile", account=account, values=values, problems=problems, look=ADMIN_LOOK, **lists)
    return page, 400 if problems else 200


# ———— Its password ————


def _refused(password, email):
    """Why TS Pro won't take this password for an account, or ""."""
    ok, errors = validate_password_policy(password, email=email)
    return "" if ok else "Password rejected: " + " ".join(errors)


@bp.route("/marathons/accounts/<int:account_id>/reset_password", methods=["POST"])
@admin_required
def marathon_account_reset(account_id):
    """Set the password an admin generated or typed, and email it unless told
    not to. As for TS Pro users (auth.users_reset_password), nothing changes
    when that email fails."""
    account, password = db.get_or_404(MarathonAccount, account_id), request.form.get("password", "")
    by_mail = request.form.get("send_email", "1") == "1"
    problem = _refused(password, account.email) if account.reach else "Add an email address first"
    if not problem and by_mail and not mail.new_password(_get_site_setting(), account, password):
        problem = "The email couldn't be sent, so the password wasn't changed. Use Save without emailing"
    if problem:
        flash(problem, "danger")
        return _back(account)
    fellowship_accounts.set_password(account, password)
    db.session.commit()
    fellowship_accounts.clear_tries(account.email)
    _log(
        "marathon_account.password",
        account,
        f"Reset the password of {account.group_name} (email_sent={'yes' if by_mail else 'no'})",
    )
    flash(f"Password reset for {account.group_name}", "success")
    if by_mail:
        flash(f"It was sent to {account.email}", "success")
    else:
        flash(f"No email was sent. The new password is: {password}", "success")
    return _back(account)


@bp.route("/marathons/accounts/<int:account_id>/unlock", methods=["POST"])
@admin_required
def marathon_account_unlock(account_id):
    account = db.get_or_404(MarathonAccount, account_id)
    fellowship_accounts.clear_tries(account.email)
    _log("marathon_account.unlock", account, f"Unlocked sign-in for {account.group_name}")
    flash(f"{account.group_name} can try to sign in again", "success")
    return _back(account)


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
    if not account.reach:
        flash("Add an email address first", "danger")
        return _to_account(account)
    return _password_link(_get_site_setting(), account)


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
    return redirect(url_for("main.marathon_accounts"))


@bp.route("/marathons/accounts/bulk", methods=["POST"])
@admin_required
def marathon_accounts_bulk():
    """Delete the accounts ticked in the list, and stay on its tab."""
    ids = {int(raw) for raw in request.form.getlist("ids") if raw.isdigit()}
    rows = MarathonAccount.query.filter(MarathonAccount.id.in_(ids)).all() if ids else []
    names = [_delete(account) for account in rows] if request.form.get("action") == "delete" else []
    if len(names) == 1:
        flash(f"{names[0]} and its marathons deleted", "success")
    elif names:
        flash(f"{len(names)} accounts and their marathons deleted", "success")
    else:
        flash("No accounts were selected", "info")
    show = request.form.get("show", "")
    return redirect(url_for("main.marathon_accounts", show=show if show in dict(ACCOUNT_TABS) else None))
