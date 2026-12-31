# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing in and out: the login form with its Cloudflare Turnstile check,
finishing a sign-in once every factor is satisfied, and logout."""

from datetime import datetime
from urllib.parse import urljoin, urlparse

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash

from ..crypto import decrypt
from ..models import SiteSetting, User, db
from .blueprint import bp
from .lockout import _clear_login_failures, _login_rate_limit_hit, _record_login_failure
from .policy import _timing_equalizer_hash

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


def _is_safe_url(target):
    """Allow only same-host relative redirects for ?next=."""
    if not target:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, target))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc


def _verify_turnstile(site, token, remote_ip):
    """Returns (ok, error_message). Fails closed on any failure."""
    import requests

    secret = decrypt(site.turnstile_secret_key_enc) if site.turnstile_secret_key_enc else ""
    if not secret:
        return False, "Turnstile is enabled but no secret key is configured"
    if not token:
        return False, "Please complete the security check"
    try:
        resp = requests.post(
            TURNSTILE_VERIFY_URL,
            data={"secret": secret, "response": token, "remoteip": remote_ip or ""},
            timeout=5,
        )
        data = resp.json()
    except Exception as exc:
        current_app.logger.warning("Turnstile verify failed: %s", exc)
        return False, "Security check failed — please try again"
    if data.get("success"):
        return True, None
    return False, "Security check failed — please try again"


def _finalize_login(user, ip, next_url):
    """Start the real session once authentication is fully satisfied —
    shared by the password-only path and the MFA-completed path so both
    clear the lockout buckets, stamp presence, and log identically.

    Returns the post-login redirect response.
    """
    _clear_login_failures(ip=ip, username=user.username)
    session.permanent = True
    login_user(user, remember=True)
    # Stamp `last_seen_at` here (in addition to the throttled after_request
    # hook in app/routes/presence.py::_track_last_seen) so the user shows up in the
    # Currently-Online widget on the very next 5-second poll — even when the
    # post-login redirect's GET lands on a non-page response the request
    # tracker skips, or the visitor closes the tab before it resolves.
    user.last_seen_at = datetime.utcnow()
    from .. import activity

    activity.open_session(user)
    activity.log("login", user=user, summary=f"Signed in from {ip}")
    if next_url and _is_safe_url(next_url):
        return redirect(next_url)
    return redirect(url_for("main.index"))


def _await_second_step(marker, user, next_url, action, summary):
    """Remember, for a few minutes, who has given the right password and
    still has a step to go (mfa.py). The failure counts stay until then, so
    a stolen password can't clear the lockout by itself."""
    from .. import activity

    session[marker] = {
        "uid": user.id,
        "ts": datetime.utcnow().timestamp(),
        "next": next_url if next_url and _is_safe_url(next_url) else None,
    }
    activity.log(action, user=user, summary=summary)


def begin_sign_in(user, ip, next_url):
    """Where someone goes who has shown they have the password: into TS Pro,
    or to their second factor or its setup first."""
    if user.mfa_active():
        said = f"Password accepted; awaiting MFA code from {ip}"
        _await_second_step("mfa_pending", user, next_url, "login.mfa.challenge", said)
        return redirect(url_for("auth.mfa_challenge"))
    if user.mfa_setup_pending():
        said = f"Password accepted; 2FA setup wizard shown to {user.email}"
        _await_second_step("mfa_setup", user, next_url, "login.mfa.setup", said)
        return redirect(url_for("auth.mfa_setup"))
    return _finalize_login(user, ip, next_url)


def _refuse(message, status=200):
    flash(message, "danger")
    return render_template("login.html"), status


def _refuse_credentials(user, ip, bucket, summary):
    """The same answer whatever was wrong. The activity log says what it
    was, against the account when there is one."""
    from .. import activity

    _record_login_failure(ip, bucket)
    activity.log("login.failed", user=user, summary=summary)
    return _refuse("Invalid credentials")


def _password_ok(user, password):
    """An unknown name, or an account without a password, takes as long to
    refuse as a wrong password."""
    if user is None or not user.has_password:
        check_password_hash(_timing_equalizer_hash(), password)
        return False
    return user.check_password(password)


def _sign_in(ip):
    typed = request.form.get("username", "").strip()
    user = User.by_sign_in(typed)
    # Both limits apply to every account, admins included. An account has one
    # count, whichever of its names was typed.
    bucket = user.username if user else typed
    blocked, retry = _login_rate_limit_hit(ip, bucket)
    if blocked:
        return _refuse(f"Too many failed attempts. Try again in {max(retry, 1) // 60 + 1} minutes.", 429)
    site = SiteSetting.query.first()
    if site and site.turnstile_enabled:
        ok, err = _verify_turnstile(site, request.form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            _record_login_failure(ip, bucket)
            return _refuse(err)
    if not _password_ok(user, request.form.get("password", "")):
        who = f" attempt for '{typed}'" if typed else ""
        return _refuse_credentials(user, ip, bucket, f"Failed sign-in{who} from {ip}")
    if user.disabled:
        said = f"Disabled account sign-in blocked for '{user.email}' from {ip}"
        return _refuse_credentials(user, ip, bucket, said)
    return begin_sign_in(user, ip, request.args.get("next") or request.form.get("next"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        return _sign_in(request.remote_addr or "unknown")
    return render_template("login.html")


@bp.route("/logout")
@login_required
def logout():
    from .. import activity

    actor = (
        current_user._get_current_object() if hasattr(current_user, "_get_current_object") else current_user
    )
    activity.log("logout", user=actor, summary="Signed out")
    activity.close_session(actor, reason="logout")
    # Drop the user from the live "Currently online" widget on their
    # next-poll. _online_users() filters on User.last_seen_at within
    # ONLINE_WINDOW; clearing the column here means other admins watching
    # the widget see the row disappear within ~5 seconds rather than
    # waiting out the full window after sign-out.
    try:
        actor.last_seen_at = None
        actor.last_endpoint = None
        actor.last_path = None
        db.session.commit()
    except Exception:
        db.session.rollback()
    logout_user()
    # Optional ``?next=`` redirect target. Mega-menu + footer logout
    # links pass `next=/` so signing out from a public page returns
    # the visitor to the homepage instead of bouncing them to the
    # admin login screen. Validate strictly: must be a path-only
    # value (`/...`) without a scheme or protocol-relative `//` to
    # close any open-redirect smuggle. Default behaviour for admin
    # surfaces (no `next` provided) is unchanged — login screen.
    nxt = (request.args.get("next") or "").strip()
    if (
        nxt
        and nxt.startswith("/")
        and not nxt.startswith("//")
        and "\\" not in nxt
        and not any(ord(c) < 0x20 for c in nxt)
    ):
        # Backslash check matters: browsers fold "/\" into "//", turning
        # "/\evil.com" into a protocol-relative offsite hop.
        return redirect(nxt)
    return redirect(url_for("auth.login"))
