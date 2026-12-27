# SPDX-License-Identifier: AGPL-3.0-or-later
"""When a page stops being right. Browsers can show a page again as they left
it, when a visitor goes back. Each page carries a sign of what it was made
from, and static/js/site/back.js trusts it only while a new page has the same one."""

import calendar
from datetime import timedelta

from flask import g
from sqlalchemy import func

from .. import page_cache
from ..models import db
from ..models.marathons import Marathon, MarathonMeeting
from . import times

QUARTER = 900  # seconds: in every time zone, hours and days begin on one
LONGEST = timedelta(days=2)  # a meeting is a day long at most


def _latest(column, now, *where):
    return db.session.query(func.max(column)).filter(column <= now, *where).scalar()


def sign(who):
    """The same as long as nothing was saved, no meeting or marathon started
    or ended, no quarter of an hour went by, and the same account is open."""
    now = times.utcnow()
    turns = (
        _latest(Marathon.starts_at, now),
        _latest(Marathon.ends_at, now),
        _latest(MarathonMeeting.starts_at, now),
        _latest(MarathonMeeting.ends_at, now, MarathonMeeting.starts_at > now - LONGEST),
    )
    last = max((t for t in turns if t), default=now)
    save = g.get("page_save") or page_cache.last_save()
    return f"{save:x}.{last:%Y%m%d%H%M%S}.{calendar.timegm(now.timetuple()) // QUARTER}.{who}"
