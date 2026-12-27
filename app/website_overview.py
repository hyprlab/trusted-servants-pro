# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the overviews of the public websites share: the numbers behind their
widgets."""

from . import visitor_metrics, watchtower
from .models import Page, UrlRedirect

VISITOR_DAYS = 30  # as on the full metrics page, so the numbers match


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
