# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fellowship accounts: who is signed in at /account, sign-in limits,
passwords and reset links. Kept apart from TS Pro admin: a fellowship account
is no TS Pro user, and signing in here opens nothing under /tspro."""

import hashlib
import secrets
from datetime import timedelta
from functools import wraps

from flask import g, redirect, request, session, url_for
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from ..auth.policy import _WEAK_PASSWORDS, _timing_equalizer_hash, is_email_username
from ..colors import slugify
from ..models import LoginFailure, db
from ..models.marathons import STAND_IN, MarathonAccount
from . import times

SESSION_KEY = "mx_account"
MIN_PASSWORD = 10
RESET_HOURS = 2
INVITE_HOURS = 24 * 7  # the link a new account chooses its first password with
# How many tries each address gets, by what is being tried (LoginFailure.kind).
WINDOW = timedelta(minutes=15)
LIMITS = {"mx_user": 8, "mx_code": 8, "mx_ip": 20, "mx_reset": 5, "mx_join": 5, "mx_send": 15}


def clean_email(value):
    return (value or "").strip().lower()


def by_email(email):
    return MarathonAccount.query.filter(func.lower(MarathonAccount.email) == clean_email(email)).first()


# ———— The session ————


def sign_in(account, *, by_admin=False):
    session[SESSION_KEY] = {"id": account.id, "v": account.session_version, "admin": by_admin}
    session.permanent = True
    g.pop("mx_account", None)
    if not by_admin:
        account.last_login_at = times.utcnow()
        db.session.commit()


def sign_out():
    session.pop(SESSION_KEY, None)
    g.pop("mx_account", None)


def current():
    """The account signed in on this browser, or None. An admin working in
    an account must still be signed in to TS Pro admin."""
    if "mx_account" in g:
        return g.mx_account
    g.mx_account = None
    data = session.get(SESSION_KEY)
    if isinstance(data, dict):
        account = db.session.get(MarathonAccount, data.get("id") or 0)
        ok = account is not None and account.session_version == data.get("v")
        if ok and data.get("admin"):
            ok = _admin_here()
        if ok:
            g.mx_account = account
        else:
            session.pop(SESSION_KEY, None)
    return g.mx_account


def _admin_here():
    from flask_login import current_user

    return bool(current_user.is_authenticated and current_user.is_admin())


def opened_by_admin():
    data = session.get(SESSION_KEY)
    return bool(isinstance(data, dict) and data.get("admin"))


def signed_in(view):
    """Only for a signed-in account; others sign in and come back."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if current() is None:
            if request.method == "GET":
                session["mx_next"] = request.path
            return redirect(url_for("marathons.sign_in"))
        return view(*args, **kwargs)

    return wrapped


def approved(view):
    """Only for an approved account; one still waiting sees where it stands."""

    @wraps(view)
    @signed_in
    def wrapped(*args, **kwargs):
        if not current().is_approved:
            return redirect(url_for("marathons.account_home"))
        return view(*args, **kwargs)

    return wrapped


# ———— Limits ————


def _since():
    return times.utcnow() - WINDOW


def limited(kind, key):
    if not key:
        return False
    tries = LoginFailure.query.filter(
        LoginFailure.kind == kind, LoginFailure.key == key[:255], LoginFailure.failed_at >= _since()
    )
    return tries.count() >= LIMITS[kind]


def count_try(**keys):
    """Count one try against each address: ``count_try(mx_ip=..., mx_user=...)``."""
    LoginFailure.query.filter(LoginFailure.kind.in_(LIMITS), LoginFailure.failed_at < _since()).delete(
        synchronize_session=False
    )
    for kind, key in keys.items():
        if key:
            db.session.add(LoginFailure(kind=kind, key=key[:255], failed_at=times.utcnow()))
    db.session.commit()


def is_locked(account):
    """Whether too many wrong passwords or codes keep the group out for now."""
    email = clean_email(account.email)
    return bool(account.reach) and (limited("mx_user", email) or limited("mx_code", email))


def clear_tries(email, *kinds):
    """Forget the wrong passwords and codes, or only those of ``kinds``."""
    LoginFailure.query.filter(
        LoginFailure.kind.in_(kinds or ("mx_user", "mx_code")), LoginFailure.key == clean_email(email)[:255]
    ).delete(synchronize_session=False)
    db.session.commit()


# ———— Passwords ————


def password_problem(password, email=""):
    """Why a password can't be used, or ""."""
    password = password or ""
    if len(password) < MIN_PASSWORD:
        return f"Use at least {MIN_PASSWORD} characters. A few unrelated words work well."
    lowered = password.lower()
    if lowered in _WEAK_PASSWORDS or lowered == clean_email(email) or len(set(lowered)) < 5:
        return "That password is too easy to guess. Try a few unrelated words."
    return ""


def set_password(account, password):
    account.password_hash = generate_password_hash(password)
    account.session_version = (account.session_version or 0) + 1
    account.reset_token_hash = None
    account.reset_expires_at = None


def check_password(account, password):
    """Takes as long for an address with no account as for one with."""
    stored = account.password_hash if account is not None else None
    good = check_password_hash(stored or _timing_equalizer_hash(), password or "")
    return bool(stored) and good


def _hashed(token):
    return hashlib.sha256(token.encode()).hexdigest()


def new_reset_token(account, hours=RESET_HOURS):
    """A single-use token for a link that sets the password."""
    token = secrets.token_urlsafe(32)
    account.reset_token_hash = _hashed(token)
    account.reset_expires_at = times.utcnow() + timedelta(hours=hours)
    db.session.commit()
    return token


def by_reset_token(token):
    account = MarathonAccount.query.filter_by(reset_token_hash=_hashed(token or "")).first()
    if account is None or not account.reset_expires_at or account.reset_expires_at < times.utcnow():
        return None
    return account


# ———— Making and editing one ————


def unique_slug(model, text, *, own_id=None, reserved=()):
    """``text`` as an address nothing else of ``model`` has."""
    base = slugify(text)[:100] if slugify(text) != "meeting" or (text or "").strip() else "marathon"
    slug, n = base, 2
    with db.session.no_autoflush:
        while slug in reserved or model.query.filter(model.slug == slug, model.id != (own_id or -1)).first():
            slug, n = f"{base}-{n}", n + 1
    return slug


def valid_email(value):
    value = clean_email(value)
    return is_email_username(value) and not value.endswith(STAND_IN)


def pick_list(*, kept=False):
    """The groups a marathon can be posted by, as ``(id, label)``. With ``kept``
    also those on hold that nobody signs in for (claims._set_aside)."""
    can = MarathonAccount.status == "approved"
    if kept:
        aside = MarathonAccount.status == "suspended", MarathonAccount.email.endswith(STAND_IN)
        can = db.or_(can, db.and_(*aside, ~MarathonAccount.marathons.any()))
    rows = MarathonAccount.query.filter(can).order_by(func.lower(MarathonAccount.group_name))
    return [(a.id, f"{a.group_name} ({a.reach or 'no account'})") for a in rows]


def made_by_admin(name, *, email="", **values):
    """A new account, approved from the start. With no ``email`` the group
    can't sign in: the admins post for it until they add one."""
    account = MarathonAccount(group_name=name, status="approved", reviewed_at=times.utcnow(), **values)
    account.slug = unique_slug(MarathonAccount, name)
    account.email = email or f"{secrets.token_hex(8)}{STAND_IN}"
    return account
