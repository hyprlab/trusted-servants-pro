# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two-factor sign-in: the TOTP or recovery-code challenge after the
password, and the enrolment wizard for accounts that must set it up."""

from datetime import datetime

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from ..models import SiteSetting, User, db
from . import setup_secret
from .blueprint import bp
from .lockout import _login_rate_limit_hit, _record_login_failure
from .login import _finalize_login, begin_sign_in

# How long a "password OK, awaiting second factor" state stays valid. Long
# enough to fish a phone out of a pocket and read a code, short enough that a
# walked-away-from session can't be completed by someone else much later.
_MFA_PENDING_TTL = 600  # seconds


@bp.route("/mfa", methods=["GET", "POST"])
def mfa_challenge():
    """Second step of an MFA sign-in. Reachable only with a valid, unexpired
    ``mfa_pending`` marker set by ``login()`` after a correct password —
    accepts a 6-digit TOTP code or a single-use recovery code."""
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    ip = request.remote_addr or "unknown"
    pending = session.get("mfa_pending")

    def _expired():
        session.pop("mfa_pending", None)
        flash("Your sign-in attempt timed out. Please sign in again.", "danger")
        return redirect(url_for("auth.login"))

    if not pending or (datetime.utcnow().timestamp() - pending.get("ts", 0)) > _MFA_PENDING_TTL:
        return _expired()
    user = db.session.get(User, pending.get("uid"))
    # Re-validate eligibility on every hit: the account could have been
    # disabled, demoted, or had MFA turned off between the password step
    # and now. Any of those drops us back to a clean login.
    if not user or user.disabled or not user.mfa_active():
        return _expired()

    if request.method == "POST":
        # MFA only applies to admins, who are exempt from the per-username
        # lockout (see login()), so only the IP bucket guards this step.
        blocked, retry = _login_rate_limit_hit(ip, None)
        if blocked:
            flash(f"Too many attempts. Try again in {max(retry, 1) // 60 + 1} minutes.", "danger")
            return render_template("mfa_challenge.html"), 429
        code = (request.form.get("code") or "").strip()
        found = user.check_second_factor(code)
        if found:
            session.pop("mfa_pending", None)
            from .. import activity

            activity.log(
                "login.mfa.recovery" if found == "recovery" else "login.mfa.ok",
                user=user,
                summary=("Signed in with a recovery code" if found == "recovery" else "MFA code verified")
                + f" from {ip}",
            )
            return _finalize_login(user, ip, pending.get("next"))
        _record_login_failure(ip, None)
        from .. import activity

        activity.log("login.mfa.failed", user=user, summary=f"Incorrect MFA code from {ip}")
        flash("Invalid authentication code.", "danger")

    return render_template("mfa_challenge.html")


def _mfa_issuer():
    site = SiteSetting.query.first()
    name = ((site.smtp_from_name if site else None) or "Trusted Servants Pro").strip()
    return name or "Trusted Servants Pro"


def _setup_expired():
    session.pop("mfa_setup", None)
    setup_secret.drop(setup_secret.WIZARD)
    flash("Your sign-in attempt timed out. Please sign in again.", "danger")
    return redirect(url_for("auth.login"))


def _setup_user(pending):
    """Whose password was right a moment ago, or None."""
    if not pending or (datetime.utcnow().timestamp() - pending.get("ts", 0)) > _MFA_PENDING_TTL:
        return None
    user = db.session.get(User, pending.get("uid"))
    return user if user and not user.disabled else None


def _leave_setup(user, ip, pending):
    """On from the wizard, once the account has nothing left to set up. Only
    the session that enrolled goes straight in. Any other that was waiting
    here has shown no more than the password, and the account may have a
    second factor by now."""
    session.pop("mfa_setup", None)
    setup_secret.drop(setup_secret.WIZARD)
    if pending.get("enrolled"):
        return _finalize_login(user, ip, pending.get("next"))
    return begin_sign_in(user, ip, pending.get("next"))


def _skip_setup(user, ip, pending):
    """Sign in without 2FA; the wizard is back at the next sign-in. Admins
    can't: for them the wizard is a wall, not a suggestion."""
    if user.is_admin():
        flash("Two-factor authentication is required for admin accounts. Finish setup to continue.", "danger")
        return redirect(url_for("auth.mfa_setup"))
    from .. import activity

    session.pop("mfa_setup", None)
    setup_secret.drop(setup_secret.WIZARD)
    activity.log("login.mfa.setup.skip", user=user, summary=f"Skipped the 2FA setup wizard from {ip}")
    return _finalize_login(user, ip, pending.get("next"))


def _setup_page(user, error=None):
    """The QR code to scan. Its secret stays the same for this session, so a
    reload doesn't change the code."""
    from .. import totp

    secret = setup_secret.held(setup_secret.WIZARD)
    if not secret:
        secret = totp.generate_secret()
        setup_secret.hold(setup_secret.WIZARD, secret)
    qr = totp.qr_data_uri(totp.provisioning_uri(secret, user.email, _mfa_issuer()))
    return render_template("mfa_setup.html", qr=qr, secret=secret, must_enroll=user.is_admin(), error=error)


def _enroll(user, pending):
    """Turn 2FA on if the app shows the right code, and show the recovery
    codes. Their Continue button posts ``finish``, which signs in."""
    from .. import activity, totp

    secret = setup_secret.held(setup_secret.WIZARD)
    if not secret:
        return _setup_expired()
    if not totp.verify(secret, (request.form.get("code") or "").strip()):
        return _setup_page(user, error="That code didn't match. Check the app and try again.")
    codes = user.enroll_mfa(secret)
    db.session.commit()
    setup_secret.drop(setup_secret.WIZARD)
    session["mfa_setup"] = {**pending, "enrolled": True}
    activity.log("login.mfa.setup.enrolled", user=user, summary="Enrolled in 2FA via the login setup wizard")
    return render_template("mfa_setup.html", recovery_codes=codes)


@bp.route("/mfa-setup", methods=["GET", "POST"])
def mfa_setup():
    """One-time 2FA enrolment wizard shown at login when an account is
    flagged ``mfa_required`` but hasn't enrolled yet, on the
    half-authenticated ``mfa_setup`` session marker."""
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    ip = request.remote_addr or "unknown"
    pending = session.get("mfa_setup")
    user = _setup_user(pending)
    if user is None:
        return _setup_expired()
    if not user.mfa_setup_pending():
        return _leave_setup(user, ip, pending)
    action = request.form.get("action")
    if action == "skip":
        return _skip_setup(user, ip, pending)
    if action == "enroll":
        return _enroll(user, pending)
    # Including a ``finish`` from an account that hasn't enrolled.
    return _setup_page(user)
