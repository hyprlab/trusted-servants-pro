# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public site's blueprint, its visitor-metrics tap, and the registry
of top-level public sections that /siteindex lists.
"""

from flask import Blueprint, request

bp = Blueprint("frontend", __name__)


@bp.before_request
def _which_website():
    """The Marathon website answers these addresses while it is on."""
    from ..marathons.dispatch import before_fellowship

    return before_fellowship()


@bp.before_request
def _record_visitor_event():
    """Anonymous visitor-metrics tap. Logs one VisitorEvent row per
    real human page view; logged-in users, bots, asset requests, and
    prefetches are dropped inside the recorder. The recorder is
    fully defensive — any failure is swallowed so a flaky write
    can't break the public site."""
    from .. import visitor_metrics

    if request.environ.get("tspro.mcp_token_id"):
        return  # an agent checking its work (app/mcp/), not a visitor
    visitor_metrics.record_visit()


# ---------------------------------------------------------------------------
# Public-section registry.
#
# Every top-level template page on the public site (Home, Meetings,
# Hyperlist, Events, Archive, Announcements, Stories, Blog, Library,
# Print list, Submit form, Contact) registers itself here via the
# ``@public_section`` decorator below. /siteindex's Sections group
# iterates over this registry instead of a hardcoded list — so adding
# a new top-level page is just a matter of adding the decorator to the
# new route, and the sitemap picks it up automatically.
#
# Each entry pairs the route's endpoint with the same gate predicate
# the route itself uses for its 404, so the index never advertises a
# page that would 404.
# ---------------------------------------------------------------------------
_PUBLIC_SECTIONS = []


def public_section(title, gate=None):
    """Mark a frontend route as a top-level public section page.

    The route is auto-included in /siteindex's Sections group. ``gate``
    is a callable ``(site) -> bool`` mirroring the route's own enable
    check (so the index hides pages the route would 404 on). Defaults
    to always-on. Decorate BELOW ``@bp.route`` so the endpoint name
    is already bound by the time we record it.
    """

    def deco(fn):
        _PUBLIC_SECTIONS.append(
            {
                "title": title,
                "endpoint": "frontend." + fn.__name__,
                "gate": gate or (lambda _site: True),
            }
        )
        return fn

    return deco
