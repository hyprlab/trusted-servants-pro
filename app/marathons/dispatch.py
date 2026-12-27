# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which website answers a public address. Both keep their routes registered;
the one that is off steps aside before a view runs."""

from flask import abort, current_app, request

from ..frontend.context import _frontend_gate
from ..models import SiteSetting

# The Fellowship website's routes that serve both: the homepage, builder pages
# and their previews.
SHARED = {"frontend.index", "frontend.page_detail", "frontend.page_preview"}


def _page_at(path):
    """The builder page at a one-part address ("/calendar")."""
    from ..frontend.views_pages import page_detail

    slug = path.strip("/")
    if not slug or "/" in slug:
        abort(404)
    return page_detail(slug)


def before_fellowship():
    """On the Fellowship website's blueprint: with the Marathon website on,
    only the shared routes answer, and a page may use any other address."""
    site = SiteSetting.query.first()
    if site is None or not site.is_marathon or request.endpoint in SHARED:
        return None
    if request.path == "/fellowships":  # both websites have a page there
        gate = _frontend_gate(site)  # called here, the view's own blueprint doesn't check
        return gate if gate is not None else current_app.view_functions["marathons.fellowships"]()
    if request.method == "POST":  # the sign-up form is all a page here sends
        from .joining import sent_to_page

        return sent_to_page()
    return _page_at(request.path)


def before_marathon():
    """On the Marathon website's blueprint: with the Fellowship website on,
    its pages keep addresses such as /calendar and /account."""
    site = SiteSetting.query.first()
    if site is not None and site.is_marathon:
        return None
    return _page_at(request.path)
