# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forgotten passwords: the public request form, the emailed single-use
reset link and the form it opens, with their rate limit."""

from datetime import datetime, timedelta

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_user, logout_user
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from ..models import LoginFailure, PasswordResetToken, SiteSetting, User, db
from .blueprint import bp
from .lockout import _failures_in_window, _prune_stale, clear_user_lockout
from .policy import validate_password_policy

# ---- Forgot / reset password (public) ---------------------------------------
# A two-step flow:
#   1. /forgot-password — user enters their email or username; we always
#      respond with the same generic success message regardless of match
#      (no account-enumeration). When a match is found AND SMTP is set
#      up, we generate a single-use token, persist its SHA-256 hash, and
#      email a /reset-password/<token> link.
#   2. /reset-password/<token> — token is validated (exists, unused, not
#      expired). Form: new password + confirm, with policy enforcement
#      identical to the admin reset modal. On success: hash the new
#      password, mark the token used, clear any active lockout, sign
#      the user in, and bounce to the dashboard.
RESET_TOKEN_TTL_HOURS = 1
# Per-IP / per-identifier rate limit for the request endpoint. Defends
# against someone spamming the form with random emails to trigger a
# wave of outbound mail (and against mail-bombing one account from
# rotating IPs). The window deliberately matches the login limiter's
# window so the constants stay coherent — and so ``_prune_stale`` can
# clean both families of buckets on the same cutoff.
_RESET_REQUEST_MAX_PER_WINDOW = 5


def _reset_request_rate_limited(ip, identifier):
    """True when either the requesting IP or the submitted identifier has
    already hit the per-window ceiling. Applies uniformly whether or not
    the identifier matches an account, so the limiter can't be used as
    an enumeration oracle."""
    for kind, key in (("reset_ip", ip or ""), ("reset_id", (identifier or "").lower()[:255])):
        if key and len(_failures_in_window(kind, key)) >= _RESET_REQUEST_MAX_PER_WINDOW:
            return True
    return False


def _record_reset_request(ip, identifier):
    """Count a forgot-password submission against both buckets. Rows live
    in ``login_failure`` alongside the login limiter's and age out on the
    same window."""
    now = datetime.utcnow()
    if ip:
        db.session.add(LoginFailure(kind="reset_ip", key=ip, failed_at=now))
    if identifier:
        db.session.add(LoginFailure(kind="reset_id", key=identifier.lower()[:255], failed_at=now))
    _prune_stale()
    db.session.commit()


def _hash_reset_token(token):
    import hashlib

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _purge_stale_reset_tokens():
    """Drop expired or already-used tokens. Run lazily on token issue
    so the table doesn't grow unbounded; the volume is too low to
    justify a scheduled job."""
    cutoff = datetime.utcnow() - timedelta(days=7)
    try:
        (
            PasswordResetToken.query.filter(
                (PasswordResetToken.expires_at < datetime.utcnow())
                | (PasswordResetToken.used_at.isnot(None))
                | (PasswordResetToken.created_at < cutoff)
            ).delete(synchronize_session=False)
        )
        db.session.commit()
    except Exception:
        db.session.rollback()


def _send_reset_email(user, token):
    from ..mail import send_mail

    site = SiteSetting.query.first()
    if not site or not site.smtp_host or not site.smtp_from_email:
        return False, "SMTP is not configured"
    if not user.email:
        return False, "User has no email address"
    from ..routes import _public_url_for

    link = _public_url_for("auth.reset_password", token=token)
    portal_name = (site.smtp_from_name or "Trusted Servants Pro").strip() or "Trusted Servants Pro"
    _ttl = f"{RESET_TOKEN_TTL_HOURS} hour{'s' if RESET_TOKEN_TTL_HOURS != 1 else ''}"
    body = (
        f"Hello {user.username},\n\n"
        f"Someone requested a password reset for your {portal_name} account. "
        f"If that was you, follow the link below to choose a new password. "
        f"The link is valid for {_ttl} and can only be used once.\n\n"
        f"  {link}\n\n"
        f"If you didn't request this, you can safely ignore this email — "
        f"your password will stay the same.\n\n"
        f"— Trusted Servants Pro"
    )
    from ..frontend import _render_branded_email

    body_html = _render_branded_email(
        site,
        title=f"Reset your {portal_name} password",
        intro=(
            f"Hello {user.username}, someone requested a password reset for your "
            f"{portal_name} account. If that was you, use the button below to choose "
            f"a new password. The link is valid for {_ttl} and can only be used once."
        ),
        cta_url=link,
        cta_label="Choose a new password",
        meta_text="If you didn't request this, you can safely ignore this email — your password will stay the same.",
    )
    return send_mail(site, user.email, f"Reset your {portal_name} password", body, body_html=body_html)


def send_existing_account_help(user, ip):
    """Email an access requester whose address already has an account:
    their username, a sign-in link and, when self-service reset is allowed
    on the account, a single-use reset link. The public form shows every
    requester the same reply, so only the inbox owner learns the account
    exists. Shares the forgot-password rate limit (keyed on the email) so
    the form can't be used to flood an inbox. Returns (sent, error)."""
    from ..mail import send_mail
    from ..routes import _public_url_for

    site = SiteSetting.query.first()
    if not site or not site.mail_ready() or not user.email:
        return False, "Mail is not configured"
    if _reset_request_rate_limited(ip, user.email):
        return False, "Rate limited"
    _record_reset_request(ip, user.email)

    reset_link = None
    if getattr(user, "password_reset_allowed", True):
        _purge_stale_reset_tokens()
        import secrets as _secrets

        token = _secrets.token_urlsafe(32)
        db.session.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=_hash_reset_token(token),
                expires_at=datetime.utcnow() + timedelta(hours=RESET_TOKEN_TTL_HOURS),
                requested_ip=(ip or "")[:64],
            )
        )
        db.session.commit()
        reset_link = _public_url_for("auth.reset_password", token=token)
    login_link = _public_url_for("auth.login")

    portal_name = (site.smtp_from_name or "Trusted Servants Pro").strip() or "Trusted Servants Pro"
    _ttl = f"{RESET_TOKEN_TTL_HOURS} hour{'s' if RESET_TOKEN_TTL_HOURS != 1 else ''}"
    greeting = user.name or user.username
    intro = (
        f"Hello {greeting}, someone asked for access to {portal_name} with this "
        f"email address, which already has an account. Your username is "
        f"{user.username}. "
    )
    if reset_link:
        intro += (
            f"Sign in below, or choose a new password if you've forgotten it. "
            f"The password link is valid for {_ttl} and can only be used once."
        )
    else:
        intro += "Sign in below. If you've forgotten your password, ask an administrator to reset it."
    note = (
        "If you need different access, an administrator has your request. "
        "If you didn't ask for access, you can ignore this email; nothing on "
        "your account has changed."
    )
    lines = [intro, "", f"Sign in: {login_link}"]
    if reset_link:
        lines.append(f"Choose a new password: {reset_link}")
    body = "\n".join(lines + ["", note])
    buttons = [{"url": login_link, "label": "Sign in", "style": "primary"}]
    if reset_link:
        buttons.append({"url": reset_link, "label": "Choose a new password", "style": "secondary"})
    from ..frontend import _render_branded_email

    body_html = _render_branded_email(
        site,
        title=f"You already have a {portal_name} account",
        intro=intro,
        buttons=buttons,
        meta_text=note,
    )
    from .. import activity

    activity.log(
        "access_request.existing_account",
        user=user,
        summary=(
            "Access request from an existing account's email; sent "
            + ("sign-in and reset links" if reset_link else "a sign-in link")
        ),
    )
    return send_mail(site, user.email, f"Your {portal_name} account", body, body_html=body_html)


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        if not identifier:
            flash("Enter the email or username on the account.", "danger")
            return render_template("forgot_password.html")

        # Rate limit before doing any work. The check-then-record order
        # means the ceiling applies to the NEXT request after the limit
        # is reached; both buckets (IP + identifier) count every
        # submission regardless of whether it matched an account.
        ip = request.remote_addr or "unknown"
        if _reset_request_rate_limited(ip, identifier):
            flash("Too many password-reset requests. Please wait a few minutes and try again.", "danger")
            return render_template("forgot_password.html"), 429
        _record_reset_request(ip, identifier)

        # Look up by email OR username, case-insensitive on both. Always
        # show the same success copy regardless of match so the form
        # can't be used as an account enumerator.
        user = User.query.filter(
            (func.lower(User.email) == identifier.lower()) | (func.lower(User.username) == identifier.lower())
        ).first()

        if user and getattr(user, "password_reset_allowed", True):
            _purge_stale_reset_tokens()
            import secrets as _secrets

            token = _secrets.token_urlsafe(32)
            row = PasswordResetToken(
                user_id=user.id,
                token_hash=_hash_reset_token(token),
                expires_at=datetime.utcnow() + timedelta(hours=RESET_TOKEN_TTL_HOURS),
                requested_ip=(request.remote_addr or "")[:64],
            )
            db.session.add(row)
            db.session.commit()
            from .. import activity

            activity.log(
                "password.forgot", user=user, summary=f"Requested password reset (matched on '{identifier}')"
            )
            ok, err = _send_reset_email(user, token)
            if not ok:
                # Surface the SMTP failure to server logs but never to the
                # browser — leaking "we tried to send to that address but
                # SMTP failed" still confirms the account exists. The user
                # sees the same generic success page either way.
                current_app.logger.warning("Password reset email failed for user_id=%s: %s", user.id, err)
        elif user:
            # Self-service reset disabled for this account. Log the
            # blocked attempt for the User Log audit, but render the
            # same generic success page so the form can't be used to
            # enumerate which accounts have the gate flipped off.
            from .. import activity

            activity.log(
                "password.forgot.blocked",
                user=user,
                summary=(
                    f"Forgot-password request blocked — "
                    f"reset disabled on this account "
                    f"(matched on '{identifier}')"
                ),
            )

        return render_template("forgot_password.html", submitted=True)
    return render_template("forgot_password.html")


def _lookup_reset_token(token):
    """Resolve a plaintext token from the URL to its DB row, or None.
    Centralises the hash + validity check so both GET and POST handlers
    can short-circuit on the same logic."""
    if not token or len(token) > 128:
        return None
    row = PasswordResetToken.query.filter_by(token_hash=_hash_reset_token(token)).first()
    if not row or not row.is_valid():
        return None
    return row


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        # Don't bind the new password to whoever happens to be logged in
        # on this browser — sign them out first so the reset truly applies
        # to the account named by the token.
        logout_user()
    row = _lookup_reset_token(token)
    if row is None:
        return render_template("reset_password.html", token=token, invalid=True), 400
    user = db.session.get(User, row.user_id)
    if user is None:
        return render_template("reset_password.html", token=token, invalid=True), 400

    if request.method == "POST":
        pw1 = request.form.get("password", "")
        pw2 = request.form.get("password_confirm", "")
        # Re-resolve the row inside the POST so a token used in another
        # tab in the same second can't double-spend.
        row = _lookup_reset_token(token)
        if row is None:
            return render_template("reset_password.html", token=token, invalid=True), 400
        errors = []
        if pw1 != pw2:
            errors.append("The two passwords don't match.")
        ok_pol, pol_errs = validate_password_policy(pw1, username=user.username, email=user.email)
        if not ok_pol:
            errors.extend(pol_errs)
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("reset_password.html", token=token, user=user)

        user.password_hash = generate_password_hash(pw1)
        row.used_at = datetime.utcnow()
        # Invalidate any other live tokens on this account — once you've
        # successfully reset, every previously-issued link is moot.
        (
            PasswordResetToken.query.filter(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.id != row.id,
                PasswordResetToken.used_at.is_(None),
            ).update({"used_at": datetime.utcnow()}, synchronize_session=False)
        )
        db.session.commit()
        clear_user_lockout(user.username)
        session.permanent = True
        login_user(user, remember=True)
        from .. import activity

        activity.open_session(user)
        activity.log("password.reset.self", user=user, summary="Reset password via emailed link")
        flash("Password updated. You're signed in.", "success")
        return redirect(url_for("main.index"))

    return render_template("reset_password.html", token=token, user=user)
