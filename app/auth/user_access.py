# SPDX-License-Identifier: AGPL-3.0-or-later
"""An admin's controls over one account's access: unlocking it, resetting
or generating its password, allowing self-service reset and requiring
two-factor sign-in."""

from datetime import datetime

from flask import flash, redirect, request, url_for
from flask_login import current_user, login_required
from werkzeug.security import generate_password_hash

from ..models import PasswordResetToken, User, db
from .blueprint import bp
from .lockout import clear_user_lockout
from .login import _is_safe_url
from .policy import PASSWORD_GEN_DEFAULT_LENGTH, _generate_password, validate_password_policy
from .users import _send_welcome_email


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
            summary=f"Cleared login lockout for {u.username}",
        )
        flash(f"Login lockout cleared for {u.username}", "success")
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


@bp.route("/users/<int:uid>/reset_password", methods=["POST"])
@login_required
def users_reset_password(uid):
    """Admin action: set a user's password to either a freshly-generated
    random string or an admin-supplied custom value, then resend the
    welcome email so the recipient knows what changed. Replaces the
    earlier "resend welcome" route."""
    if not current_user.is_admin():
        return redirect(url_for("main.index"))

    # Honor a same-host return_url so the modal can be invoked from
    # pages other than the Users panel (e.g. Access Requests). Falls
    # back to the Users panel — preserving the embed=1 hint when the
    # request came from inside the Settings iframe.
    def _bounce():
        ru = (request.form.get("return_url") or "").strip()
        if ru and _is_safe_url(ru):
            return redirect(ru)
        if request.form.get("embed") == "1":
            return redirect(url_for("auth.users", embed=1))
        return redirect(url_for("auth.users"))

    u = db.session.get(User, uid)
    if not u:
        flash("User not found", "danger")
        return _bounce()
    send_email = request.form.get("send_email", "1") == "1"
    if send_email and not u.email:
        flash(f"{u.username} has no email address on file — set one or use Save without emailing.", "warning")
        return _bounce()

    # The modal posts the actual password value in both modes — the
    # previewed "generated" value is now the one that gets saved (was:
    # server re-rolled at submit, throwing away whatever the admin
    # had on screen). ``mode`` survives only so the activity-log entry
    # can still record which path the admin chose.
    mode = request.form.get("mode", "generate")
    new_pw = request.form.get("password", "")
    ok_pol, errs = validate_password_policy(new_pw, username=u.username, email=u.email)
    if not ok_pol:
        flash("Password rejected: " + " ".join(errs), "danger")
        return _bounce()

    if send_email:
        # Send first; only persist on success so an SMTP failure doesn't
        # silently invalidate the user's existing password and lock them
        # out of an account they were otherwise still using.
        ok, err = _send_welcome_email(u, new_pw, reason="reset")
        if not ok:
            flash(f"Could not send password reset email: {err} — password was not changed.", "danger")
            return _bounce()

    u.password_hash = generate_password_hash(new_pw)
    # Invalidate every live forgot-password token on this account — an
    # admin-driven reset supersedes any pending email link the user
    # may still have in their inbox, and the Access Requests page reads
    # exactly this signal to decide whether to surface a "pending reset"
    # row, so consuming the token here clears that row in one motion.
    (
        PasswordResetToken.query.filter(
            PasswordResetToken.user_id == u.id, PasswordResetToken.used_at.is_(None)
        ).update({"used_at": datetime.utcnow()}, synchronize_session=False)
    )
    db.session.commit()
    # Clear any active lockout — the user is getting a fresh start.
    clear_user_lockout(u.username)
    from .. import activity

    activity.log(
        "password.reset.admin",
        entity_type="user",
        entity_id=u.id,
        summary=(
            f"Admin reset password for {u.username} (mode={mode}, email_sent={'yes' if send_email else 'no'})"
        ),
    )
    if send_email:
        # Two separate flashes → two separate toasts (rather than one
        # combined notice) so the outcome and the email confirmation read
        # as distinct messages.
        flash(f"Password reset for {u.username}.", "success")
        flash(f"Password reset email sent to {u.email}.", "success")
    elif mode == "custom":
        flash(
            f"Password reset for {u.username}. No email was sent — share the new password with them through another channel.",
            "success",
        )
    else:
        # Generated password without email is a footgun: the admin needs
        # to be told the value, since neither the user nor the database
        # holds it in plaintext anywhere else.
        flash(
            f"Password reset for {u.username}. No email was sent — the new password is: {new_pw}", "success"
        )
    return _bounce()


@bp.route("/users/generate-password", methods=["POST"])
@login_required
def users_generate_password():
    """JSON endpoint behind the Reset Password modal's readout and the
    Create User form's Generate button. Optional ``length``, and the
    account's ``username`` / ``email`` so the result never contains
    them (the policy would reject it on submit). Admin-only."""
    from flask import jsonify

    if not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    pw = _generate_password(
        request.form.get("length", PASSWORD_GEN_DEFAULT_LENGTH),
        username=(request.form.get("username") or "").strip() or None,
        email=(request.form.get("email") or "").strip() or None,
    )
    resp = jsonify({"password": pw})
    # A credential in the body: keep it out of every cache.
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/users/<int:uid>/reset-allowed", methods=["POST"])
@login_required
def users_set_reset_allowed(uid):
    """Toggle the per-user ``password_reset_allowed`` flag. Posted by
    the small switch on each row of Settings → Users. Returns JSON for
    the AJAX caller; falls back to a redirect for noscript form posts."""
    from flask import jsonify

    if not current_user.is_admin():
        return jsonify({"error": "forbidden"}), 403
    u = db.session.get(User, uid)
    if not u:
        return jsonify({"error": "not found"}), 404
    allowed = request.form.get("allowed") == "1"
    u.password_reset_allowed = allowed
    # When toggling reset OFF, invalidate any live tokens already in
    # the user's inbox — keeping them around would defeat the gate.
    if not allowed:
        (
            PasswordResetToken.query.filter(
                PasswordResetToken.user_id == u.id, PasswordResetToken.used_at.is_(None)
            ).update({"used_at": datetime.utcnow()}, synchronize_session=False)
        )
    db.session.commit()
    from .. import activity

    activity.log(
        "user.reset_gate",
        entity_type="user",
        entity_id=u.id,
        summary=(f"{'Enabled' if allowed else 'Disabled'} self-service password reset for {u.username}"),
    )
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, allowed=allowed)
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


@bp.route("/users/<int:uid>/mfa", methods=["POST"])
@login_required
def users_set_mfa(uid):
    """Admin toggle for whether an account uses two-factor authentication.
    Turning it ON sets the requirement — the user enrols via the one-time
    wizard at their next login. Turning it OFF fully clears 2FA (requirement,
    enrolment, secret, recovery codes). Posted by the per-row switch in
    Settings → Users; returns JSON for the AJAX caller."""
    from flask import jsonify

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
        summary=(f"{'Enabled' if want else 'Disabled'} two-factor authentication for {u.username}"),
    )
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, required=want)
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )
