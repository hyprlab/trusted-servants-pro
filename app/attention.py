# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every live "needs attention" count, keyed by the ``data-live-chip`` keys
the templates use.

The one source for the number chips: the first render (``inject_globals``)
and the ``/_live/counts`` poller both read it, so a chip's polled value can't
drift from the page. Each count is gated by role exactly like its chip."""

from flask_login import current_user

from . import websites
from .models import BackupTarget, SiteSetting

KEYS = (
    "locked_accounts",
    "notifications",
    *(key for website in websites.added() for key in website.counts),
)


def _or(fallback, count, *args):
    """A count, or ``fallback`` when its query fails: a chip never breaks a page."""
    try:
        return count(*args)
    except Exception:  # noqa: BLE001
        return fallback


def _locked_accounts():
    from .auth import currently_locked_usernames

    return len(currently_locked_usernames())


def _admin_counts():
    return {"locked_accounts": _or(0, _locked_accounts)}


def _website_counts(user, site):
    if not (site and user.can_edit_frontend()):
        return {}
    return site.website.attention(user, site)


def _failed_backups():
    return sum(1 for t in BackupTarget.query.all() if t.last_status == "failed")


def _dashboard_counts(user):
    return {"backups_failed": _or(0, _failed_backups) if user.is_admin() else 0}


def _notifications(user):
    from .notifications import unread_count

    return unread_count(user)


def counts(*, include_dashboard=False):
    """The current user's counts. ``include_dashboard`` adds the one only the
    overview shows (failed backups), so other pages don't pay for its query."""
    out = dict.fromkeys(KEYS, 0)
    user = current_user
    if not user.is_authenticated:
        return {**out, **({"backups_failed": 0} if include_dashboard else {})}
    site = _or(None, SiteSetting.query.first)
    if user.is_admin():
        out.update(_or({}, _admin_counts))
    out.update(_or({}, _website_counts, user, site))
    out["notifications"] = _or(0, _notifications, user)
    if include_dashboard:
        out.update(_dashboard_counts(user))
    return out
