# SPDX-License-Identifier: AGPL-3.0-or-later
"""Forgotten passwords: the public request form with its rate limit, and the
page a password link opens.

That page doesn't let anyone choose a password. It shows a generated one, once,
and the account gets it when it has been typed back, which shows it was saved.
Until then the link and the old password keep working. The link itself only
opens the page: mail scanners that follow links change nothing."""

from datetime import datetime

from flask import current_app, flash, make_response, redirect, render_template, request, url_for
from flask_login import current_user, logout_user
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from .. import activity
from ..models import LoginFailure, SiteSetting, User, db
from . import password_emails, password_links
from .blueprint import bp
from .lockout import _failures_in_window, _prune_stale, clear_user_lockout
from .login import begin_sign_in
from .policy import generate_password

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


def send_existing_account_help(user, ip):
    """Email an access requester whose address already has an account:
    their username, a sign-in link and, when self-service reset is allowed
    on the account, a link for a new password. The public form shows every
    requester the same reply, so only the inbox owner learns the account
    exists. Shares the forgot-password rate limit (keyed on the email) so
    the form can't be used to flood an inbox. Returns (sent, error)."""
    site = SiteSetting.query.first()
    if not site or not site.mail_ready() or not user.email:
        return False, "Mail is not configured"
    if _reset_request_rate_limited(ip, user.email):
        return False, "Rate limited"
    _record_reset_request(ip, user.email)
    url = password_links.issue(user, "forgot")[1] if _may_reset(user) else None
    sent = "sign-in and password links" if url else "a sign-in link"
    activity.log(
        "access_request.existing_account",
        user=user,
        summary=f"Access request from an existing account's email; sent {sent}",
    )
    return password_emails.send_existing_account(user, url)


# ———— Asking for a link ————


def _may_reset(user):
    return user.password_reset_allowed and not user.disabled


def _send_forgotten(user, identifier):
    """Email the link, where the account may have one. What goes wrong is
    only logged: the page says the same thing whoever asked, so nobody
    learns which accounts exist."""
    if not _may_reset(user):
        activity.log(
            "password.forgot.blocked",
            user=user,
            summary=f"Password link not sent: reset is off or the account disabled (matched on '{identifier}')",
        )
        return
    _, url = password_links.issue(user, "forgot")
    activity.log(
        "password.forgot", user=user, summary=f"Requested password reset (matched on '{identifier}')"
    )
    ok, err = password_emails.send_link(user, "forgot", url)
    if not ok:
        current_app.logger.warning("Password reset email failed for user_id=%s: %s", user.id, err)


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method != "POST":
        return render_template("forgot_password.html")
    identifier = (request.form.get("identifier") or "").strip()
    if not identifier:
        flash("Enter the email or username on the account.", "danger")
        return render_template("forgot_password.html")
    # Counted whether or not it matches an account.
    ip = request.remote_addr or "unknown"
    if _reset_request_rate_limited(ip, identifier):
        flash("Too many password-reset requests. Please wait a few minutes and try again.", "danger")
        return render_template("forgot_password.html"), 429
    _record_reset_request(ip, identifier)
    user = User.query.filter(
        (func.lower(User.email) == identifier.lower()) | (func.lower(User.username) == identifier.lower())
    ).first()
    if user:
        _send_forgotten(user, identifier)
    return render_template(
        "forgot_password.html", submitted=True, valid_for=password_links.valid_for("forgot")
    )


# ———— The page it opens ————


def _page(status=200, **values):
    """The page, which may hold a password: kept out of every cache, and its
    address, which is the link, out of requests to other sites."""
    response = make_response(render_template("reset_password.html", **values), status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def _show_new(link):
    password = generate_password(username=link.user.username, email=link.user.email)
    link.pending_hash = generate_password_hash(password)
    db.session.commit()
    return _page(user=link.user, password=password)


def _save(link, typed):
    """The account's new password, once it has been typed back."""
    user = link.user
    if not link.pending_hash or not check_password_hash(link.pending_hash, typed.strip()):
        flash("That wasn't the password shown. Here is a new one.", "danger")
        return _show_new(link)
    if not password_links.use(link):
        return _page(400, invalid=True)
    clear_user_lockout(user.username)
    activity.close_session(user, reason="replaced")
    activity.log("password.reset.self", user=user, summary=f"Got a new password from a link ({link.kind})")
    flash("Your new password is set.", "success")
    return begin_sign_in(user, request.remote_addr or "unknown", None)


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    if current_user.is_authenticated:
        # The password is for the link's account, whoever is signed in here.
        logout_user()
    link = password_links.find(token)
    if link is None:
        return _page(400, invalid=True)
    if request.method != "POST":
        return _page(user=link.user)
    if "password" in request.form:
        return _save(link, request.form["password"])
    return _show_new(link)
