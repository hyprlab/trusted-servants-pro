# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's public blueprint and what runs before its views."""

from flask import Blueprint, request

from ..frontend.context import _frontend_gate, _inject_cookie_compliance, _inject_popups
from ..models import SiteSetting
from .dispatch import before_marathon

bp = Blueprint("marathons", __name__)

# A Fellowship website page at one of these addresses needs them (dispatch.py).
bp.context_processor(_inject_popups)
bp.context_processor(_inject_cookie_compliance)

# Served whatever the site's state: a picture has no page to gate.
_OPEN = {"marathons.artwork_file", "marathons.email_logo"}


@bp.before_request
def _count_visit():
    from .. import visitor_metrics

    if not request.path.startswith("/account") and request.endpoint != "marathons.quick_search":
        visitor_metrics.record_visit()


@bp.before_request
def _this_website_only():
    if request.endpoint in _OPEN:
        return None
    return before_marathon()


@bp.before_request
def _gate():
    """Off the air, only admins see the site (and its account pages)."""
    if request.endpoint in _OPEN:
        return None
    return _frontend_gate(SiteSetting.query.first())


# The view modules register their routes on ``bp`` as they load.
from . import account_views, claim_views, editor, joining, views  # noqa: E402, F401
