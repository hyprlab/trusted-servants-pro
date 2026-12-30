# SPDX-License-Identifier: AGPL-3.0-or-later
"""The marathon edition: TS Pro with the Marathon website and nothing else.

``main`` has the other modules, and this branch gets them with every merge of
a TS Pro release. They stay in the source, so a merge doesn't conflict in
files this edition never uses, but nobody can reach them: ``closed.py`` lists
what doesn't answer, and ``settle`` keeps their switches off."""

from .closed import is_closed, register

__all__ = ["is_closed", "register", "settle"]

# The switches in SiteSetting of the modules this edition leaves out.
_SWITCHES = (
    "blog_enabled",
    "intergroup_enabled",
    "intergroup_module_enabled",
    "posts_enabled",
    "recovery_contacts_enabled",
    "runbook_enabled",
    "stories_enabled",
    "trusted_servants_enabled",
    "zoom_tech_enabled",
)


def settle(site):
    """At each start, and after a restore: the Marathon website is on and every
    other module off, whatever install the database came from. Their data
    stays. Artwork uploaded before the File Browser listed it is added there.
    The caller commits."""
    from ..marathons.website import KIND
    from ..site_kind import turn_on

    if site.site_kind != KIND or not site.frontend_module_enabled:
        turn_on(site, KIND)
    for name in _SWITCHES:
        if getattr(site, name):
            setattr(site, name, False)
    site.website.list_files()
