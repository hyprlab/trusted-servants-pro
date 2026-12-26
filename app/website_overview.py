# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the two website overviews share: the numbers behind their widgets, and
which widgets of the Marathon website's overview an admin sees, in what order.
The Fellowship website's has a column on ``User`` for each of its widgets."""

import json

from . import visitor_metrics, watchtower
from .models import Page, UrlRedirect

VISITOR_DAYS = 30  # as on the full metrics page, so the numbers match

# The Marathon website's widgets in their first order: (key, name, help).
MARATHON_WIDGETS = [
    ("visitors", "Visitors", "Five traffic tiles, the same numbers as Watchtower → Visitors."),
    ("upcoming", "Coming up", "The next marathons, with their dates, meetings and state."),
    ("invite", "Invite groups", "The sign-up link to send to groups."),
    ("pages", "Pages", "Published, draft and private counts, and the latest edits."),
    (
        "redirects",
        "Redirects and missing pages",
        "The missing pages visitors hit most, and the latest redirects.",
    ),
]
MARATHON_KEYS = [key for key, _, _ in MARATHON_WIDGETS]


def visitors():
    """An empty table or a failed query must not take the overview down."""
    try:
        summary = visitor_metrics.summary(days=VISITOR_DAYS)
        daily = visitor_metrics.daily_series(days=VISITOR_DAYS)
    except Exception:  # noqa: BLE001
        summary, daily = None, []
    return {"vm_window": VISITOR_DAYS, "vm_summary": summary, "vm_daily": daily}


def pages(site):
    rows, private = Page.for_site(site), Page.is_private
    return {
        "page_counts": {
            "published": rows.filter(Page.is_published.is_(True), private.is_(False)).count(),
            "private": rows.filter(private.is_(True)).count(),
            "draft": rows.filter(Page.is_published.is_(False), private.is_(False)).count(),
            "unpublished_changes": rows.filter(Page.draft_json.isnot(None)).count(),
        },
        "recent_pages": rows.order_by(Page.updated_at.desc()).limit(6).all(),
    }


def redirects():
    try:
        missing = watchtower.top_missing_paths(days=30, limit=5)
        total = (watchtower.not_found_summary(days=30) or {}).get("total_window", 0)
    except Exception:  # noqa: BLE001
        missing, total = [], 0
    return {
        "missing_paths": missing,
        "missing_total": total,
        "redirects_count": UrlRedirect.query.count(),
        "recent_redirects": UrlRedirect.query.order_by(UrlRedirect.created_at.desc()).limit(5).all(),
    }


def _saved(user):
    try:
        saved = json.loads(user.marathon_dash_json or "{}")
    except ValueError:
        saved = {}
    return saved if isinstance(saved, dict) else {}


def _known(keys):
    """The widget keys in a list a browser or an older version wrote, once each."""
    return [k for k in dict.fromkeys(k for k in keys if isinstance(k, str)) if k in MARATHON_KEYS]


def marathon_layout(user):
    """``(order, hidden)``. A widget the admin never placed comes last."""
    saved = _saved(user)
    order = _known(saved.get("order") or [])
    return order + [k for k in MARATHON_KEYS if k not in order], _known(saved.get("hidden") or [])


def save_marathon_layout(user, order=None, hidden=None):
    old_order, old_hidden = marathon_layout(user)
    order = old_order if order is None else _known(order)
    # A drag only names the widgets on the page: the hidden ones keep their
    # place after them.
    order += [k for k in old_order if k not in order]
    hidden = old_hidden if hidden is None else _known(hidden)
    user.marathon_dash_json = json.dumps({"order": order, "hidden": hidden})
