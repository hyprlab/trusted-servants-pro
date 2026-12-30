# SPDX-License-Identifier: AGPL-3.0-or-later
"""The emails the Marathon website sends its admins (app/alerts.py). Who gets
them is with the website's other settings."""

from .. import alerts
from . import settings


class SiteAlert(alerts.Alert):
    """An alert whose recipients and switch are in the website's settings."""

    def read(self, site, name):
        return settings.get(site)[name]

    def write(self, site, name, value):
        settings.save(site, {name: value})


ALERTS = (
    SiteAlert(
        "groups",
        "Groups to approve",
        "When a group asks for an account and you approve them yourself.",
        "user-plus",
        field="notify",
    ),
    SiteAlert(
        "joined",
        "New groups",
        "When a group opens its own account, with nothing to approve.",
        "users",
        switch="signup_tell",
        same_as="groups",
    ),
    SiteAlert(
        "claims",
        "Claimed marathons",
        "When a group says that a marathon is its own.",
        "flag",
        field="claims_to",
        then=(("notify", "the people who get groups to approve"),),
    ),
)


def told(site, key):
    """Who gets an alert, as a screen names them: groups, then addresses."""
    shown = alerts.preview(alerts.find(site, key), site)
    names = {g["token"]: g["name"] for g in shown["groups"]}
    return ", ".join(names.get(token, token) for token in shown["goes_to"])
