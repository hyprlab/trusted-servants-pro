# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the admin sidebar shows in the marathon edition: every screen of the
Marathon website, in the groups of its menu (app/marathons/menu.py), then the
admin's external links. TS Pro itself has its modules here and the website's
screens in a second menu beside the page."""

from .colors import slugify
from .fe_admin_nav import fe_subnav


def _links(nav_links):
    return [
        {
            "label": (link.title or "").strip() or link.url,
            "icon": "external-link",
            "href": link.url,
            "active": False,
            "new_tab": True,
        }
        for link in nav_links or []
    ]


def build_sidebar(site, user, nav_links):
    """``[(key, label or None, [item, ...]), ...]``, without empty groups. An
    item has label, icon, href and active, and may have ``chip``: one of the
    counts (app/attention.py) and what it says."""
    if not (user and user.is_authenticated):
        return []
    groups = fe_subnav(site) if user.can_edit_frontend() else []
    out = [(slugify(name or "top"), name, items) for name, items in groups]
    out.append(("external", "Links", _links(nav_links)))
    return [group for group in out if group[2]]
