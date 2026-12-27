# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which public website is on (app/websites/). Only one is at a time, and each
remembers whether it was live."""

from . import websites


def label(site):
    return websites.of(site).label


def face(site):
    """How the website that is on shows itself in a search result: its name,
    description and browser tab icon, and the admin screen that sets them."""
    website = websites.of(site)
    return {**website.face(site), "screen": website.branding[1]}


def overview_endpoint(site):
    return websites.of(site).overview


def is_live(site, kind):
    """Whether ``kind`` is live, or would be once it is turned on."""
    if not site or websites.of(site).kind == kind:
        return bool(site and site.frontend_enabled)
    return bool(_remembered(site)[1].get(kind))


def _remembered(site):
    """The website that keeps which ones were live, and what it keeps."""
    for website in websites.added():
        live = website.remembered(site)
        if live is not None:
            return website, live
    return None, {}


def turn_on(site, kind):
    """Make ``kind`` the website that is on. The one turned off keeps its
    pages, settings and whether it was live, and gets them back when it is
    turned on again; one never used before starts off the air."""
    keeper, live = _remembered(site)
    if site.site_kind != kind:
        live = {**live, site.site_kind: bool(site.frontend_enabled)}
        site.site_kind = kind
        site.frontend_enabled = bool(live.get(kind))
        if keeper:
            keeper.remember(site, live)
    site.frontend_module_enabled = True


def leave_missing(site):
    """When the module of the website that was on is gone from this install,
    the Fellowship website takes its place, off the air until an admin has
    looked at it. Nothing of the other one is deleted."""
    if site is None or websites.by_kind(site.site_kind):
        return False
    site.site_kind, site.frontend_enabled = websites.FELLOWSHIP.kind, False
    return True
