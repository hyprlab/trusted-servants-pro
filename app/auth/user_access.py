# SPDX-License-Identifier: AGPL-3.0-or-later
"""An admin's controls over one account's access: unlocking it, sending it a
link for a new password or assigning one, allowing self-service reset, and requiring
or resetting two-factor sign-in."""

from datetime import datetime

from flask import flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required
from werkzeug.security import generate_password_hash

from ..models import User, db
from . import password_emails, password_links
from .blueprint import bp
from .lockout import clear_user_lockout
from .login import _is_safe_url
from .policy import generate_password


@bp.route("/users/<int:uid>/unlock", methods=["POST"])
@login_required
def users_unlock(uid):
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    u = db.session.get(User, uid)
    if u:
        clear_user_lockout(u.username)
        from .. import activity

        activity.log(
            "user.unlock",
            entity_type="user",
            entity_id=u.id,
            summary=f"Cleared login lockout for {u.email}",
        )
        flash(f"Login lockout cleared for {u.display_name}", "success")
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


def _back():
    """To the page the dialog was opened on, or the Users panel."""
    to = (request.form.get("return_url") or "").strip()
    if to and _is_safe_url(to):
        return redirect(to)
    return redirect(url_for("auth.users", embed=1 if request.form.get("embed") == "1" else None))


def _stop_password(user):
    """The account has no password until its link is used."""
    from .. import activity

    user.set_password_hash("")
    db.session.commit()
    activity.close_session(user, reason="admin_reset")


def _log_link(user, *, emailed, stopped):
    from .. import activity

    how = f"Emailed {user.email} a password link" if emailed else f"Made a password link for {user.email}"
    said = f"{how}{' and stopped the old password' if stopped else ''}"
    activity.log("password.link", entity_type="user", entity_id=user.id, summary=said)


def _assign_password(user):
    """Give the account a generated password at once and return it, for the
    admin to pass on. Every link it has stops working."""
    from .. import activity

    password = generate_password(email=user.email)
    user.set_password_hash(generate_password_hash(password))
    password_links.cancel(user)
    db.session.commit()
    clear_user_lockout(user.username)
    activity.close_session(user, reason="admin_reset")
    said = f"Assigned {user.email} a new password"
    activity.log("password.assign", entity_type="user", entity_id=user.id, summary=said)
    return password


def _send_link(user, by_email, refuse):
    kind = "admin" if user.has_password else "invite"
    link, url = password_links.issue(user, kind, by=current_user)
    if by_email:
        ok, err = password_emails.send_link(user, kind, url)
        if not ok:
            link.cancelled_at = datetime.utcnow()
            db.session.commit()
            return refuse(f"The link wasn't sent: {err}. Nothing has changed.")
    password_links.cancel(user, but=link)
    db.session.commit()
    stopped = request.form.get("stop_password") == "1" and user.id != current_user.id
    if stopped:
        _stop_password(user)
    _log_link(user, emailed=by_email, stopped=stopped)
    if not by_email:
        return jsonify(url=url, valid_for=password_links.valid_for(kind))
    flash(f"Link sent to {user.email}. It works once, for {password_links.valid_for(kind)}.", "success")
    return _back()


@bp.route("/users/<int:uid>/reset_password", methods=["POST"])
@login_required
def users_reset_password(uid):
    """Send an account a link for a new password. With ``send_email=0`` the
    answer is the link itself, as JSON, for the admin to pass on: for
    someone without email, or an install that can't send any. With
    ``assign=1`` it is a password the account has from then on, for someone
    who can't open a link either."""
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    assign = request.form.get("assign") == "1"
    by_email = not assign and request.form.get("send_email", "1") == "1"

    def refuse(message, status=400):
        if not by_email:
            return jsonify(error=message), status
        flash(message, "danger")
        return _back()

    user = db.session.get(User, uid)
    if user is None:
        return refuse("User not found.", 404)
    if user.disabled:
        return refuse(f"{user.display_name} is disabled, so it can't sign in. Turn the account on first.")
    if assign:
        if user.id == current_user.id:
            return refuse("Get a link for your own password.")
        return jsonify(password=_assign_password(user))
    return _send_link(user, by_email, refuse)


@bp.route("/users/<int:uid>/reset-allowed", methods=["POST"])
@login_required
def users_set_reset_allowed(uid):
    """Toggle the per-user ``password_reset_allowed`` flag. Posted by
    the small switch on each row of Settings → Users. Returns JSON for
    the AJAX caller; falls back to a redirect for noscript form posts."""
    if not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "not found"}), 404
    allowed = request.form.get("allowed") == "1"
    u.password_reset_allowed = allowed
    # Off also stops the links they asked for, not those an admin sent.
    if not allowed:
        password_links.cancel(u, kinds=("forgot",))
    db.session.commit()
    from .. import activity

    activity.log(
        "user.reset_gate",
        entity_type="user",
        entity_id=u.id,
        summary=(f"{'Enabled' if allowed else 'Disabled'} self-service password reset for {u.email}"),
    )
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, allowed=allowed)
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


@bp.route("/users/<int:uid>/reset-mfa", methods=["POST"])
@login_required
def users_reset_mfa(uid):
    """For someone who lost their authenticator and their recovery codes:
    both stop working, and they set up a new one at their next sign-in, once
    their password is accepted. One's own is replaced in Your Access, which
    takes the password."""
    from .. import activity

    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    user = db.session.get(User, uid)
    if user is None:
        flash("User not found", "danger")
    elif user.id == current_user.id:
        flash("Reset your own two-factor in Your Access", "danger")
    elif not user.mfa_enabled:
        flash(f"{user.display_name} has no two-factor to reset", "danger")
    else:
        user.forget_authenticator()
        user.mfa_required = True
        db.session.commit()
        said = f"Reset two-factor for {user.email}"
        activity.log("mfa.reset", entity_type="user", entity_id=user.id, summary=said)
        flash(f"Two-factor reset. {user.display_name} sets it up again at the next sign-in.", "success")
    return _back()


@bp.route("/users/<int:uid>/mfa", methods=["POST"])
@login_required
def users_set_mfa(uid):
    """Admin toggle for whether an account uses two-factor authentication.
    Turning it ON sets the requirement — the user enrols via the one-time
    wizard at their next login. Turning it OFF fully clears 2FA (requirement,
    enrolment, secret, recovery codes). Posted by the per-row switch in
    Settings → Users; returns JSON for the AJAX caller."""
    if not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "not found"}), 404
    want = request.form.get("required") == "1"
    if want:
        u.mfa_required = True
    elif u.is_admin():
        # 2FA is mandatory for the admin role — demote the account first
        # if it genuinely shouldn't have a second factor.
        return jsonify({"error": "Two-factor authentication can't be turned off for admin accounts."}), 400
    else:
        # Full off — clears any in-progress or completed enrolment too.
        u.clear_mfa()
    db.session.commit()
    from .. import activity

    activity.log(
        "user.mfa_gate",
        entity_type="user",
        entity_id=u.id,
        summary=(f"{'Enabled' if want else 'Disabled'} two-factor authentication for {u.email}"),
    )
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, required=want)
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )
