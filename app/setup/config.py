# SPDX-License-Identifier: AGPL-3.0-or-later
"""Configuration from the environment (data and upload paths, secret key,
cookies, session lifetime, upload cap) and the Flask extensions it sets up:
the database, sign-in and CSRF protection."""

import hashlib
import os
from datetime import timedelta

from flask import request
from flask.sessions import SecureCookieSessionInterface
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from itsdangerous import Signer as _ItsdangerousSigner

from .. import demo, websites
from ..models import User, db
from . import database

login_manager = LoginManager()


class _Sha512Sessions(SecureCookieSessionInterface):
    """Flask's cookie sessions, signed with HMAC-SHA512."""

    digest_method = staticmethod(hashlib.sha512)


login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"
csrf = CSRFProtect()


def load_user(user_id):
    uid = str(user_id).split("-", 1)[0]
    u = db.session.get(User, int(uid)) if uid.isdigit() else None
    # From before the password changed (User.get_id).
    if u is not None and u.get_id() != str(user_id):
        return None
    # Disabled accounts get evicted on the next request — returning
    # None here makes ``current_user`` anonymous so any
    # ``@login_required`` route bounces them to /login. Without this
    # the toggle would only take effect at next sign-in.
    if u is not None and getattr(u, "disabled", False):
        return None
    return u


def _data_dirs():
    """The data and upload directories, created when missing."""
    data_dir = os.path.abspath(
        os.environ.get("TSP_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "data"))
    )
    upload_dir = os.path.abspath(os.environ.get("TSP_UPLOAD_DIR", os.path.join(data_dir, "uploads")))
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(upload_dir, exist_ok=True)
    return data_dir, upload_dir


def _secret_key():
    """TSP_SECRET_KEY and whether debug mode is on. Outside debug mode a
    missing key stops the app."""
    # Secret key: fail loudly in production if unset or still the placeholder.
    secret_key = os.environ.get("TSP_SECRET_KEY", "").strip()
    is_debug = os.environ.get("TSP_DEBUG", "").lower() in ("1", "true", "yes")
    if not secret_key or secret_key == "dev-secret-change-me":
        if is_debug:
            secret_key = secret_key or "dev-secret-change-me"
        else:
            raise RuntimeError(
                "TSP_SECRET_KEY is required. Set a random 32+ byte value via "
                "environment variable. The bundled installer generates one automatically."
            )
    return secret_key, is_debug


def _cookie_names(secret_key):
    """This instance's session and remember-me cookie names."""
    # Per-instance cookie names. Browsers scope cookies by hostname only
    # (NOT by port), so two instances on the same host — e.g. localhost:8090
    # prod + localhost:8091 test — collide on the default ``session`` cookie:
    # whichever side last set the cookie wins, and the other side can't
    # validate the CSRF token in any form rendered before the swap (the
    # token was signed with one TSP_SECRET_KEY; the cookie now says the
    # session belongs to the other). The visible symptom is a 400 "CSRF
    # token is missing/invalid" the moment you switch tabs and submit a
    # form. Suffixing the cookie name with a stable hash of TSP_SECRET_KEY
    # keeps each instance on its own cookie (different secret → different
    # name → no overlap) without needing any per-env config. An explicit
    # ``TSP_SESSION_COOKIE_NAME`` / ``TSP_REMEMBER_COOKIE_NAME`` env var
    # still wins when set.
    import hashlib as _hashlib

    _cookie_suffix = _hashlib.blake2b(secret_key.encode("utf-8"), digest_size=4).hexdigest()
    session_cookie_name = os.environ.get("TSP_SESSION_COOKIE_NAME", f"tspro_session_{_cookie_suffix}")
    remember_cookie_name = os.environ.get("TSP_REMEMBER_COOKIE_NAME", f"tspro_remember_{_cookie_suffix}")
    return session_cookie_name, remember_cookie_name


def _upload_cap_mb():
    # Upload cap. Default is generous (4 GiB) so full-portal restore bundles
    # — which carry the whole uploads dir + the SQLite DB inside a single
    # multipart POST — aren't truncated to HTTP 413 the moment a deployment
    # accumulates non-trivial media. Override via ``TSP_MAX_UPLOAD_MB``
    # (megabytes) for installs that need a tighter ceiling. The previous
    # 256 MiB default was a foot-gun: any prod export much past a few-hundred
    # media uploads silently failed to import on the destination.
    try:
        _max_upload_mb = int(os.environ.get("TSP_MAX_UPLOAD_MB", "4096"))
    except ValueError:
        _max_upload_mb = 4096
    return _max_upload_mb


def _session_lifetime_days():
    # Session / remember-me lifetime. The 180-day default matches the
    # long-standing "don't re-prompt volunteers for months" UX; deployers
    # with a tighter security posture can shorten it (e.g.
    # TSP_SESSION_DAYS=7) without a code change. CSRF tokens are tied to
    # the session (WTF_CSRF_TIME_LIMIT=None), so this is also the
    # effective CSRF-token lifetime.
    try:
        _session_days = max(1, int(os.environ.get("TSP_SESSION_DAYS", "180")))
    except ValueError:
        _session_days = 180
    return _session_days


def _limit_requests():
    """Anyone may have an account on the website of a module, and a large file
    would be taken in whole before a view could refuse it."""
    most = next((w.most_sent for w in websites.added() if w.blueprint == request.blueprint), 0)
    if most:
        request.max_content_length = most


def configure(app):
    """Configure the app from the environment and set up its extensions."""
    data_dir, upload_dir = _data_dirs()
    secret_key, is_debug = _secret_key()

    # Secure cookies when not running in debug mode (HTTPS expected in prod).
    cookie_secure = not is_debug
    session_cookie_name, remember_cookie_name = _cookie_names(secret_key)

    db_path = os.path.join(data_dir, "tsp.db")
    _max_upload_mb = _upload_cap_mb()
    _session_days = _session_lifetime_days()
    app.config.update(
        SECRET_KEY=secret_key,
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{db_path}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS={"connect_args": {"timeout": database.WAIT}},
        DATA_DIR=data_dir,
        DB_PATH=db_path,
        UPLOAD_FOLDER=upload_dir,
        MAX_CONTENT_LENGTH=_max_upload_mb * 1024 * 1024,
        PERMANENT_SESSION_LIFETIME=timedelta(days=_session_days),
        REMEMBER_COOKIE_DURATION=timedelta(days=_session_days),
        REMEMBER_COOKIE_NAME=remember_cookie_name,
        REMEMBER_COOKIE_SAMESITE="Lax",
        REMEMBER_COOKIE_HTTPONLY=True,
        REMEMBER_COOKIE_SECURE=cookie_secure,
        SESSION_COOKIE_NAME=session_cookie_name,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=cookie_secure,
        WTF_CSRF_TIME_LIMIT=None,  # tie to session lifetime, not a 1-hour window
    )

    demo.configure(app)  # TSP demo overlay: before db.init_app, for the per-session engine

    # Sign the session cookie, and everything else itsdangerous signs here
    # (Flask-WTF's CSRF tokens), with HMAC-SHA512 in place of the libraries'
    # default HMAC-SHA1. Sessions signed before 4.0 stop verifying, so each
    # browser signs in once more; a "remember me" cookie, which Flask-Login
    # already signs with SHA-512, does that without asking.
    app.session_interface = _Sha512Sessions()
    _ItsdangerousSigner.default_digest_method = staticmethod(hashlib.sha512)

    db.init_app(app)
    with app.app_context():
        database.set_up(app, db.engine)
    login_manager.init_app(app)
    app.before_request(_limit_requests)  # before CSRF reads the form
    csrf.init_app(app)
