# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing in and out: the login form with its Cloudflare Turnstile check,
finishing a sign-in once every factor is satisfied, and logout."""

from datetime import datetime
from urllib.parse import urljoin, urlparse

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func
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


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    site = SiteSetting.query.first()
    ip = request.remote_addr or "unknown"
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        # Look up the user early for the generic-error/activity-log paths
        # below. IP-based and per-username lockout apply uniformly to every
        # account, admins included (the old full exemption left admin
        # password-spraying with no ceiling once IPs could be rotated).
        user = User.query.filter(func.lower(User.username) == username.lower()).first()
        blocked, retry = _login_rate_limit_hit(ip, username)
        if blocked:
            flash(f"Too many failed attempts. Try again in {max(retry, 1) // 60 + 1} minutes.", "danger")
            return render_template("login.html"), 429
        if site and site.turnstile_enabled:
            token = request.form.get("cf-turnstile-response", "")
            ok, err = _verify_turnstile(site, token, request.remote_addr)
            if not ok:
                _record_login_failure(ip, username)
                flash(err, "danger")
                return render_template("login.html")
        # Verify against a dummy hash when the username is unknown so both
        # paths pay the same scrypt cost (no timing-based enumeration).
        password_ok = check_password_hash(user.password_hash if user else _timing_equalizer_hash(), password)
        if user and password_ok:
            if user.disabled:
                # Don't enumerate: same generic invalid-credentials
                # response an unknown username produces. The activity
                # log captures the attempt for admin visibility.
                _record_login_failure(ip, username)
                from .. import activity

                activity.log(
                    "login.failed",
                    user=user,
                    summary=(f"Disabled account sign-in blocked for '{user.username}' from {ip}"),
                )
                flash("Invalid credentials", "danger")
                return render_template("login.html")
            next_url = request.args.get("next") or request.form.get("next")
            # Second factor. If this (admin) account has TOTP enabled, the
            # password alone isn't enough: stash a short-lived "password
            # OK, awaiting code" marker and bounce to the MFA challenge.
            # Crucially we do NOT clear the failure buckets yet — that only
            # happens once the code verifies (see _finalize_login), so a
            # stolen password can't reset the lockout budget by itself.
            safe_next = next_url if (next_url and _is_safe_url(next_url)) else None
            if user.mfa_active():
                session["mfa_pending"] = {
                    "uid": user.id,
                    "ts": datetime.utcnow().timestamp(),
                    "next": safe_next,
                }
                from .. import activity

                activity.log(
                    "login.mfa.challenge",
                    user=user,
                    summary=f"Password accepted; awaiting MFA code from {ip}",
                )
                return redirect(url_for("auth.mfa_challenge"))
            # 2FA required but not yet enrolled → the one-time setup wizard.
            # Still half-authenticated until they finish or skip it.
            if user.mfa_setup_pending():
                session["mfa_setup"] = {
                    "uid": user.id,
                    "ts": datetime.utcnow().timestamp(),
                    "next": safe_next,
                }
                from .. import activity

                activity.log(
                    "login.mfa.setup",
                    user=user,
                    summary=f"Password accepted; 2FA setup wizard shown to {user.username}",
                )
                return redirect(url_for("auth.mfa_setup"))
            return _finalize_login(user, ip, next_url)
        _record_login_failure(ip, username)
        from .. import activity

        # Log the failed attempt against the matched user when one
        # exists (so the User Log shows attempts even on accounts
        # that aren't currently signed in); fall back to a None
        # user_id when the username is unknown so we don't drop the
        # signal entirely.
        activity.log(
            "login.failed",
            user=user,
            summary=(
                f"Failed sign-in attempt for '{username}' from {ip}"
                if username
                else f"Failed sign-in from {ip}"
            ),
        )
        flash("Invalid credentials", "danger")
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
