# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two-factor sign-in: the TOTP or recovery-code challenge after the
password, and the enrolment wizard for accounts that must set it up."""

from datetime import datetime

from flask import flash, redirect, render_template, request, session, url_for
from flask_login import current_user

from ..crypto import decrypt
from ..models import SiteSetting, User, db
from .blueprint import bp
from .lockout import _login_rate_limit_hit, _record_login_failure
from .login import _finalize_login

# How long a "password OK, awaiting second factor" state stays valid. Long
# enough to fish a phone out of a pocket and read a code, short enough that a
# walked-away-from session can't be completed by someone else much later.
_MFA_PENDING_TTL = 600  # seconds


def _consume_recovery_code(user, code):
    """If ``code`` matches one of ``user``'s unused recovery codes, remove
    it (single-use) and return True. The change is staged on the session;
    the caller's commit (via _finalize_login) persists it. Returns False on
    no match or no codes."""
    import json

    from .. import totp

    raw = user.mfa_recovery_codes_json
    if not raw:
        return False
    try:
        hashes = json.loads(raw)
    except (ValueError, TypeError):
        return False
    h = totp.hash_recovery_code(code)
    if h not in hashes:
        return False
    hashes.remove(h)
    user.mfa_recovery_codes_json = json.dumps(hashes)
    return True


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
        from .. import totp

        ok_totp = totp.verify(decrypt(user.mfa_secret_enc), code)
        ok_recovery = _consume_recovery_code(user, code) if not ok_totp else False
        if ok_totp or ok_recovery:
            session.pop("mfa_pending", None)
            from .. import activity

            activity.log(
                "login.mfa.recovery" if ok_recovery else "login.mfa.ok",
                user=user,
                summary=("Signed in with a recovery code" if ok_recovery else "MFA code verified")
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


@bp.route("/mfa-setup", methods=["GET", "POST"])
def mfa_setup():
    """One-time 2FA enrolment wizard shown at login when an account is
    flagged ``mfa_required`` but hasn't enrolled yet. Runs on the same
    half-authenticated ``mfa_setup`` session marker as the challenge.
    The user can enrol or skip; skipping signs them in without 2FA (the
    wizard reappears next login until they enrol or turn 2FA off in
    Settings)."""
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    ip = request.remote_addr or "unknown"
    pending = session.get("mfa_setup")

    def _expired():
        session.pop("mfa_setup", None)
        session.pop("mfa_setup_wizard_secret", None)
        flash("Your sign-in attempt timed out. Please sign in again.", "danger")
        return redirect(url_for("auth.login"))

    if not pending or (datetime.utcnow().timestamp() - pending.get("ts", 0)) > _MFA_PENDING_TTL:
        return _expired()
    user = db.session.get(User, pending.get("uid"))
    if not user or user.disabled:
        return _expired()

    from .. import activity, totp

    if request.method == "POST":
        action = request.form.get("action")
        # ``skip`` (decline) and ``finish`` (Continue after the recovery-codes
        # step) just complete the half-authenticated session — they must work
        # regardless of whether enrolment has happened, so they're handled
        # before the setup-pending check below.
        if action in ("skip", "finish"):
            # Admins can't decline — 2FA is mandatory for the admin role,
            # so the wizard is a wall for them, not a suggestion.
            if action == "skip" and user.is_admin():
                flash(
                    "Two-factor authentication is required for admin accounts — finish setup to continue.",
                    "danger",
                )
                return redirect(url_for("auth.mfa_setup"))
            session.pop("mfa_setup", None)
            session.pop("mfa_setup_wizard_secret", None)
            if action == "skip":
                activity.log(
                    "login.mfa.setup.skip", user=user, summary=f"Skipped the 2FA setup wizard from {ip}"
                )
            return _finalize_login(user, ip, pending.get("next"))
        if action == "enroll":
            secret = session.get("mfa_setup_wizard_secret")
            if not secret:
                return _expired()
            code = (request.form.get("code") or "").strip()
            if not totp.verify(secret, code):
                uri = totp.provisioning_uri(secret, user.username, _mfa_issuer())
                return render_template(
                    "mfa_setup.html",
                    qr=totp.qr_data_uri(uri),
                    secret=secret,
                    must_enroll=user.is_admin(),
                    error="That code didn't match. Check the app and try again.",
                )
            codes = user.enroll_mfa(secret)
            db.session.commit()
            session.pop("mfa_setup_wizard_secret", None)
            activity.log(
                "login.mfa.setup.enrolled", user=user, summary="Enrolled in 2FA via the login setup wizard"
            )
            return render_template("mfa_setup.html", recovery_codes=codes)
        # Unknown action — fall through and re-render the enrol step.

    # If 2FA is no longer pending for this account (enrolment finished in
    # another tab, or an admin cleared the requirement), there's nothing to
    # set up — just complete the sign-in.
    if not user.mfa_setup_pending():
        session.pop("mfa_setup", None)
        session.pop("mfa_setup_wizard_secret", None)
        return _finalize_login(user, ip, pending.get("next"))

    # GET (or fall-through): keep a stable provisional secret for this
    # wizard session so a reload doesn't churn the QR.
    secret = session.get("mfa_setup_wizard_secret")
    if not secret:
        secret = totp.generate_secret()
        session["mfa_setup_wizard_secret"] = secret
    uri = totp.provisioning_uri(secret, user.username, _mfa_issuer())
    return render_template(
        "mfa_setup.html", qr=totp.qr_data_uri(uri), secret=secret, must_enroll=user.is_admin()
    )
