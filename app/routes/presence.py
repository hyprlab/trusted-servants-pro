# SPDX-License-Identifier: AGPL-3.0-or-later
"""Who is online: recording each signed-in user's last page view and
listing the users seen recently."""

from datetime import datetime, timedelta

from flask import request
from flask_login import current_user

from ..models import User, db
from .core import bp

ONLINE_WINDOW = timedelta(minutes=5)
# Idle window — users seen between ONLINE_WINDOW and IDLE_WINDOW are
# kept in the live "Currently online" list but rendered greyed-out with
# a "no activity in Xm" label. Beyond IDLE_WINDOW they drop off
# entirely. Lets the admin keep visibility on who was recently in the
# portal without conflating them with people actively working in it
# right now.
IDLE_WINDOW = timedelta(hours=1)
LAST_SEEN_THROTTLE = timedelta(seconds=60)


@bp.after_app_request
def _track_last_seen(response):
    """Throttled last_seen_at update for the authenticated user.

    Also captures the user's current navigation location (endpoint +
    path) so the User Log live widget can show where each online
    person is right now — but *only* for navigations to a real,
    rendered backend page. The "is this a page?" test is the response
    itself: a ``200 text/html`` body is a page someone actually
    landed on; anything else (an icon or other image, a PDF, a file
    download, a JSON API/metrics poll, a 30x redirect, a 4xx/5xx) is a
    sub-resource the page loaded or a non-navigation, and must not
    flip the user's "where they are right now" pointer or keep them
    counted as Currently Online.

    Running as an ``after_request`` hook (rather than the old
    ``before_request`` blocklist of endpoint-name suffixes / file
    extensions) is what makes this robust: we no longer have to
    enumerate every asset route — the apple-touch-icon, favicons, font
    assets, logos, and any future asset endpoint are all excluded for
    free because none of them return ``text/html``. Skips:

      • Non-GET requests — POSTs redirect to the destination, whose
        GET re-fires this hook with the friendlier final URL.
      • Anything that isn't a ``200 text/html`` response — files,
        icons, images, PDFs, JSON API/metrics polling, redirects,
        and error pages.

    Within those rules the location is written either when it
    actually changed (snappy: navigation flips inside one tick of the
    5-second poll) OR when the standard last-seen throttle lapses
    (keeps a pure idle user's row warm enough that they don't drop
    off the online list)."""
    if request.method != "GET":
        return response
    if not getattr(current_user, "is_authenticated", False):
        return response
    # An agent reading screens through the MCP server isn't the admin
    # being online (app/mcp.py).
    if request.environ.get("tspro.mcp_token_id"):
        return response
    # The definitive "actual page" gate: only a successfully rendered
    # HTML page counts as presence. This is what restricts Currently
    # Online to real pages and excludes files/icons regardless of how
    # the serving endpoint or its URL is named.
    if response.status_code != 200 or response.mimetype != "text/html":
        return response
    now = datetime.utcnow()
    last_seen = getattr(current_user, "last_seen_at", None)
    last_path = getattr(current_user, "last_path", None)
    path = request.path[:500]
    path_changed = path != last_path
    seen_throttled = last_seen is not None and (now - last_seen) < LAST_SEEN_THROTTLE
    if not path_changed and seen_throttled:
        return response
    try:
        current_user.last_seen_at = now
        current_user.last_endpoint = (request.endpoint or "")[:128] or None
        current_user.last_path = path or None
        db.session.commit()
        # Touch the open login session too so the User Log's session
        # table reflects the user's freshness without an extra hook.
        from .. import activity

        activity.touch_session(current_user)
    except Exception:
        db.session.rollback()
    return response


def _online_users():
    """Return ``(active_count, users)`` for the live widget.

    ``users`` is every account seen within IDLE_WINDOW (1 hour),
    newest-first. ``active_count`` is the subset within ONLINE_WINDOW
    (5 minutes) — what the widget header / dashboard tile reports as
    "currently online", since idle users are technically still on
    the list but visibly distinct in the UI.
    """
    now = datetime.utcnow()
    active_cutoff = now - ONLINE_WINDOW
    idle_cutoff = now - IDLE_WINDOW
    users = (
        User.query.filter(User.last_seen_at.isnot(None))
        .filter(User.last_seen_at >= idle_cutoff)
        .order_by(User.last_seen_at.desc())
        .all()
    )
    active_count = sum(1 for u in users if u.last_seen_at >= active_cutoff)
    return active_count, users
