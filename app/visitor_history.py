# SPDX-License-Identifier: AGPL-3.0-or-later
"""How long visits are kept. Each one is a row until its day is over a year
old, the longest Watchtower looks back, or there are too many of them. Then
its day becomes one row with the day's totals, which is kept for good."""

import logging
import time
from datetime import datetime, timedelta

from sqlalchemy import func

from .models import VisitorDay, VisitorEvent, db

KEEP_DAYS = 366
KEEP_ROWS = 500_000  # about 225 MB, and as much in every backup
AT_ONCE = 1000  # rows deleted in one go
PAUSE = 0.05  # seconds between two goes: a save never waits long for its turn

logger = logging.getLogger(__name__)

# Rows under /api/ are from before those requests stopped being counted.
NO_API = VisitorEvent.path.notlike("/api/%")


def _totals(query):
    hits, people = func.count(VisitorEvent.id), func.count(func.distinct(VisitorEvent.visitor_hash))
    rows = query.filter(NO_API).with_entities(VisitorEvent.day, hits, people).group_by(VisitorEvent.day)
    return {day: (int(views), int(uniques)) for day, views, uniques in rows}


def by_day(since=""):
    """{day: (views, unique visitors)} from a day on, or of all time. Visitors
    are told apart within a day only, so those of more days are the sum."""
    folded = VisitorDay.query.filter(VisitorDay.day >= since)
    return {
        **_totals(VisitorEvent.query.filter(VisitorEvent.day >= since)),
        **{row.day: (row.views, row.uniques) for row in folded},
    }


def _fold(day):
    """Turn a day's rows into its totals. They are saved first: a day that is
    in both places counts by its totals."""
    if db.session.get(VisitorDay, day) is None:
        views, uniques = _totals(VisitorEvent.query.filter_by(day=day)).get(day, (0, 0))
        db.session.add(VisitorDay(day=day, views=views, uniques=uniques))
        db.session.commit()
    some = db.session.query(VisitorEvent.id).filter_by(day=day).limit(AT_ONCE)
    while VisitorEvent.query.filter(VisitorEvent.id.in_(some.scalar_subquery())).delete(
        synchronize_session=False
    ):
        db.session.commit()
        time.sleep(PAUSE)
    db.session.commit()


def tidy():
    """Fold the days that are too old, or too many, oldest first. Today and
    yesterday always stay. Returns how many days it folded."""
    now = datetime.utcnow().date()
    oldest, recent = str(now - timedelta(days=KEEP_DAYS)), str(now - timedelta(days=1))
    count = func.count(VisitorEvent.id)
    days = (
        db.session.query(VisitorEvent.day, count).group_by(VisitorEvent.day).order_by(VisitorEvent.day).all()
    )
    left, folded = sum(n for _day, n in days), 0
    for day, n in days:
        if day >= recent or (day >= oldest and left <= KEEP_ROWS):
            break
        _fold(day)
        left, folded = left - n, folded + 1
    if folded:
        logger.info("visits: kept only the totals of %d days", folded)
    return folded
