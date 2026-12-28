# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the admin sidebar loads on its own: the live counts and its rows after
a save in Settings."""

from flask import jsonify, render_template, request
from flask_login import login_required

from .. import attention
from ..models import NavLink
from .core import _get_site_setting, admin_required, bp


def _links_template(name):
    links = NavLink.query.order_by(NavLink.position, NavLink.id).all()
    return render_template(name, site=_get_site_setting(), nav_links=links)


@bp.route("/_live/counts")
@login_required
def live_counts():
    """JSON map of every attention count, keyed by ``data-live-chip``
    key. Polled by the sidebar/dashboard so the number chips appear,
    update, and disappear without a page reload. ``?dash=1`` adds the
    overview's own chip (failed backups); the poller sets it only while
    the widgets are on screen so other pages don't pay for that query."""
    include_dash = request.args.get("dash") == "1"
    return jsonify(attention.counts(include_dashboard=include_dash))


@bp.route("/_sidebar/nav")
@login_required
def sidebar_nav_fragment():
    """The sidebar's rows, for the live refresh after a save in Settings."""
    return _links_template("_sidebar_nav.html")


@bp.route("/_sidebar/order-manual")
@admin_required
def sidebar_order_manual_fragment():
    """The list in Settings > Sidebar links, refreshed the same way."""
    return _links_template("_sidebar_order_manual.html")
