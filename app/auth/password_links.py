# SPDX-License-Identifier: AGPL-3.0-or-later
"""The single-use links that give an account a password. No password is ever
emailed: whoever opens the link gets a generated one (password_reset.py). For
someone who can't open a link, an admin assigns one (user_access.py)."""

import hashlib
import secrets
from datetime import datetime, timedelta

from flask import request

from ..models import PasswordResetToken, db

HOURS = {"forgot": 1, "admin": 24, "invite": 24 * 7}
KEEP_DAYS = 30  # what Watchtower lists


def valid_for(kind):
    """How long a kind of link works, in words."""
    hours = HOURS[kind]
    n, unit = (hours // 24, "day") if hours > 24 else (hours, "hour")
    return f"{n} {unit}{'' if n == 1 else 's'}"


def _hashed(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue(user, kind, *, by=None):
    """A new link for an account, as ``(row, address)``. Links it already
    has keep working; see ``cancel_others``."""
    from ..routes import _public_url_for

    old = datetime.utcnow() - timedelta(days=KEEP_DAYS)
    PasswordResetToken.query.filter(PasswordResetToken.created_at < old).delete(synchronize_session=False)
    token = secrets.token_urlsafe(32)
    row = PasswordResetToken(
        user_id=user.id,
        token_hash=_hashed(token),
        kind=kind,
        issued_by_id=by.id if by else None,
        expires_at=datetime.utcnow() + timedelta(hours=HOURS[kind]),
        requested_ip=(request.remote_addr or "")[:64],
    )
    db.session.add(row)
    db.session.commit()
    return row, _public_url_for("auth.reset_password", token=token)


def find(token):
    """The row of a link that works, or None."""
    if not token or len(token) > 128:
        return None
    row = PasswordResetToken.query.filter_by(token_hash=_hashed(token)).first()
    if row is None or not row.is_valid() or row.user is None or row.user.disabled:
        return None
    return row


def cancel(user, *, kinds=tuple(HOURS), but=None):
    """Stop an account's links of these kinds. The caller commits."""
    live = PasswordResetToken.query.filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.kind.in_(kinds),
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.cancelled_at.is_(None),
    )
    if but is not None:
        live = live.filter(PasswordResetToken.id != but.id)
    live.update({"cancelled_at": datetime.utcnow()}, synchronize_session=False)


def use(row):
    """Give the account the password the link's page showed. False when the
    link was used a moment ago in another window."""
    password_hash = row.pending_hash
    claimed = PasswordResetToken.query.filter_by(id=row.id, used_at=None, cancelled_at=None).update(
        {"used_at": datetime.utcnow(), "pending_hash": None}, synchronize_session=False
    )
    if not claimed:
        db.session.rollback()
        return False
    row.user.set_password_hash(password_hash)
    cancel(row.user, but=row)
    db.session.commit()
    return True


def recent():
    """The links of the last month, newest first."""
    since = datetime.utcnow() - timedelta(days=KEEP_DAYS)
    rows = PasswordResetToken.query.filter(PasswordResetToken.created_at >= since)
    return [row for row in rows.order_by(PasswordResetToken.created_at.desc()).limit(100) if row.user]
