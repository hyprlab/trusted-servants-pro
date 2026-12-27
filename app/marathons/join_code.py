# SPDX-License-Identifier: AGPL-3.0-or-later
"""A sign-up form that was sent in, kept until the code from the email is
typed. Nothing of it is an account before that (joining.py). The browser that
sent the form holds the key to it, so the code works nowhere else."""

import hashlib
import hmac
import json
import re
import secrets
from datetime import timedelta

from flask import current_app, session
from werkzeug.datastructures import MultiDict

from ..models import db
from ..models.marathons import MarathonSignup
from . import times

SESSION_KEY = "mx_signup"
CODE_LIFE = timedelta(minutes=15)
KEPT = timedelta(days=1)  # to go on with, or to correct the form
TRIES = 5  # for one code
CLAIM = "claim"  # the field with the marathon it claims, by its address
NOT_KEPT = ("csrf_token", "cf-turnstile-response", "company", CLAIM)


def _hashed(*parts):
    key = current_app.config["SECRET_KEY"]
    key = key if isinstance(key, bytes) else key.encode()
    return hmac.new(key, ":".join(("marathon-signup", *parts)).encode(), hashlib.sha256).hexdigest()


def current():
    """The form this browser sent in, or None."""
    key = session.get(SESSION_KEY)
    row = MarathonSignup.query.filter_by(key_hash=_hashed(str(key))).first() if key else None
    return row if row and row.created_at > times.utcnow() - KEPT else None


def form_of(row):
    return MultiDict((name, value) for name, value in json.loads(row.form_json))


def keep(form, email, claim=None):
    """Keep a form in place of the one this browser sent before."""
    forget()
    MarathonSignup.query.filter(MarathonSignup.created_at < times.utcnow() - KEPT).delete(
        synchronize_session=False
    )
    session[SESSION_KEY] = secrets.token_urlsafe(32)
    fields = [(k, v) for k, v in form.items(multi=True) if k not in NOT_KEPT]
    fields += [(CLAIM, claim)] if claim else []
    row = MarathonSignup(
        key_hash=_hashed(session[SESSION_KEY]),
        email=email,
        form_json=json.dumps(fields),
        created_at=times.utcnow(),
    )
    db.session.add(row)
    db.session.commit()
    return row


def forget():
    key = session.pop(SESSION_KEY, None)
    if key:
        MarathonSignup.query.filter_by(key_hash=_hashed(str(key))).delete(synchronize_session=False)
        db.session.commit()


def new_code(row):
    """Six digits to email. The code before them stops working."""
    code = f"{secrets.randbelow(10**6):06d}"
    row.code_hash, row.tries = _hashed(row.key_hash, code), 0
    row.code_expires_at = times.utcnow() + CODE_LIFE
    db.session.commit()
    return code


def problem(row, typed):
    """What is wrong with a code, or "" for the right one."""
    code = re.sub(r"\D", "", typed or "")
    if len(code) != 6:
        return "Type the six digits from the email."
    # Counted in the database first, so that tries sent at once all count.
    counted = MarathonSignup.query.filter(
        MarathonSignup.id == row.id,
        MarathonSignup.tries < TRIES,
        MarathonSignup.code_expires_at > times.utcnow(),
    ).update({"tries": MarathonSignup.tries + 1}, synchronize_session=False)
    db.session.commit()
    if not counted:
        return "That code no longer works. Send a new one."
    if not hmac.compare_digest(row.code_hash, _hashed(row.key_hash, code)):
        return "That code isn't right. Check the newest email from us."
    return ""
