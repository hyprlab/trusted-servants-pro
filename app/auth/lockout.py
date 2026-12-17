# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sign-in throttling and account lockouts: failed attempts counted per IP
and per username in the database, and the lockout queries the Users
panel and the dashboard use."""

from datetime import datetime, timedelta

from sqlalchemy import func

from ..models import LoginFailure, db

# DB-backed login rate limiter. Rows persist across gunicorn workers and
# across restarts, so lockouts surface consistently in the Users panel and
# the dashboard widget regardless of which worker saw the failed attempts.
# Tracked on two dimensions: the client IP, and the submitted username
# (lowercased). Either bucket over threshold locks further attempts; this
# blocks distributed brute-forcing that a pure IP-based limiter would miss.
_LOGIN_WINDOW_SECONDS = 900  # 15 minutes
_LOGIN_MAX_FAILURES_IP = 5
_LOGIN_MAX_FAILURES_USER = 5
# Same per-username ceiling for every account, admins included (the old
# behavior exempted admins entirely, leaving admin password-spraying with
# no ceiling once the client IP could be rotated). Site policy: accept
# the small lockout-DoS risk on admin usernames in exchange for uniform
# brute-force protection.


def _cutoff():
    return datetime.utcnow() - timedelta(seconds=_LOGIN_WINDOW_SECONDS)


def _failures_in_window(kind, key):
    """Return the list of failed_at timestamps (oldest first) within the window."""
    rows = (
        db.session.query(LoginFailure.failed_at)
        .filter(LoginFailure.kind == kind, LoginFailure.key == key, LoginFailure.failed_at >= _cutoff())
        .order_by(LoginFailure.failed_at.asc())
        .all()
    )
    return [r[0] for r in rows]


def _prune_stale():
    """Delete old rows outside the window. Runs lazily on each failure write.
    Scoped to the kinds that share the 15-minute login window — other
    throttles piggy-backing on this table (e.g. the recovery-contacts
    relay) use longer windows and prune their own kinds."""
    try:
        (
            LoginFailure.query.filter(
                LoginFailure.kind.in_(("ip", "user", "reset_ip", "reset_id")),
                LoginFailure.failed_at < _cutoff(),
            ).delete(synchronize_session=False)
        )
    except Exception:
        db.session.rollback()


def _login_rate_limit_hit(ip, username=None):
    """Return (blocked, retry_after_seconds). Non-destructive read."""
    ip_times = _failures_in_window("ip", ip) if ip else []
    if len(ip_times) >= _LOGIN_MAX_FAILURES_IP:
        retry = int(
            (ip_times[0] + timedelta(seconds=_LOGIN_WINDOW_SECONDS) - datetime.utcnow()).total_seconds()
        )
        return True, max(retry, 0)
    if username:
        u_times = _failures_in_window("user", username.lower())
        if len(u_times) >= _LOGIN_MAX_FAILURES_USER:
            retry = int(
                (u_times[0] + timedelta(seconds=_LOGIN_WINDOW_SECONDS) - datetime.utcnow()).total_seconds()
            )
            return True, max(retry, 0)
    return False, 0


def _record_login_failure(ip, username=None):
    now = datetime.utcnow()
    if ip:
        db.session.add(LoginFailure(kind="ip", key=ip, failed_at=now))
    if username:
        db.session.add(LoginFailure(kind="user", key=username.lower(), failed_at=now))
    _prune_stale()
    db.session.commit()


def _clear_login_failures(ip=None, username=None):
    q = LoginFailure.query
    if ip is not None and username:
        q = q.filter(
            ((LoginFailure.kind == "ip") & (LoginFailure.key == ip))
            | ((LoginFailure.kind == "user") & (LoginFailure.key == username.lower()))
        )
    elif ip is not None:
        q = q.filter(LoginFailure.kind == "ip", LoginFailure.key == ip)
    elif username:
        q = q.filter(LoginFailure.kind == "user", LoginFailure.key == username.lower())
    else:
        return
    q.delete(synchronize_session=False)
    db.session.commit()


def user_is_locked(username):
    """True if a user's failure bucket is over threshold within the window."""
    if not username:
        return False
    return len(_failures_in_window("user", username.lower())) >= _LOGIN_MAX_FAILURES_USER


def user_lockout_expires_in(username):
    """Seconds until the user's lockout expires, or 0 if not locked."""
    if not username:
        return 0
    times = _failures_in_window("user", username.lower())
    if len(times) < _LOGIN_MAX_FAILURES_USER:
        return 0
    retry = int((times[0] + timedelta(seconds=_LOGIN_WINDOW_SECONDS) - datetime.utcnow()).total_seconds())
    return max(retry, 0)


def clear_user_lockout(username):
    if not username:
        return
    (
        LoginFailure.query.filter(LoginFailure.kind == "user", LoginFailure.key == username.lower()).delete(
            synchronize_session=False
        )
    )
    db.session.commit()


def currently_locked_usernames():
    """Set of lowercased usernames currently over threshold. One query."""
    rows = (
        db.session.query(LoginFailure.key)
        .filter(LoginFailure.kind == "user", LoginFailure.failed_at >= _cutoff())
        .group_by(LoginFailure.key)
        .having(func.count(LoginFailure.id) >= _LOGIN_MAX_FAILURES_USER)
        .all()
    )
    return {r[0] for r in rows}
