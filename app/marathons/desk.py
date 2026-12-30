# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where the marathon editor (editor.py) is open: in a fellowship's own
account, or in TS Pro admin. A desk knows which marathons it may touch, where
its pages are and how they look; the editor is the same for both."""

from functools import partial, wraps

from flask import url_for

# The classes the editor's templates use, by desk: each side has its own.
SITE_LOOK = {
    "quiet": "mx-btn mx-btn--quiet",
    "main": "mx-btn mx-btn--brand",
    "big": "mx-btn mx-btn--brand mx-btn--big",
    "publish": "mx-btn mx-btn--accent mx-btn--big",
    "icon": "mx-icon-btn",
    "link": "mx-link",
    "tag": "mx-tag",
    "note": "mx-note",
}
ADMIN_LOOK = {
    "quiet": "btn",
    "main": "btn btn-primary",
    "big": "btn btn-primary",
    "publish": "btn btn-primary",
    "icon": "icon-btn",
    "link": "btn btn-sm",
    "tag": "chip",
    "note": "mxa-problem",
}


class Desk:
    """One place the editor is open. Subclasses answer for their own."""

    blueprint = ""
    names = ""  # in front of each view's name in its endpoint
    layout = ""
    look = SITE_LOOK
    is_admin = False
    one_page = False  # whether the editor has all its parts on one page, not in tabs

    def url(self, view, **values):
        return url_for(f"{self.blueprint}.{self.names}{view}", **values)

    def tab_url(self, marathon, tab):
        """Where a part of the editor is: a page of its own, or the place on
        the one page that opens it."""
        place = {"_anchor": tab} if self.one_page else {"tab": tab}
        return self.url("edit_marathon", marathon_id=marathon.id, **place)

    def home(self):
        """The address of the list this desk came from."""
        raise NotImplementedError

    def find(self, marathon_id):
        """The marathon, or 404 when this desk may not edit it."""
        raise NotImplementedError

    def render(self, name, **more):
        raise NotImplementedError

    def account_for(self, form):
        """``(account, problems)`` for a new marathon."""
        raise NotImplementedError

    def choices(self):
        """What this desk's forms need besides the shared lists."""
        return {}

    def start_values(self):
        """What an empty form for a new marathon starts with."""
        raise NotImplementedError

    def before_save(self, marathon, form):
        """Fields only this desk may change."""


def attach(bp, desk, guard, prefix, routes):
    """Register the editor's views on a blueprint for one desk. ``routes``
    is ``[(view, rule, methods, defaults)]``."""
    views = {view.__name__: guard(wraps(view)(partial(view, desk))) for view, *_rest in routes}
    for view, rule, methods, defaults in routes:
        name = view.__name__
        bp.add_url_rule(
            prefix + rule, desk.names + name, views[name], methods=methods, defaults=defaults or {}
        )
