# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which widgets of the Marathon website's overview an admin sees, and in what
order."""

import json

# The widgets in their first order: (key, name, help).
WIDGETS = [
    ("visitors", "Visitors", "Five traffic tiles, the same numbers as Watchtower → Visitors."),
    ("upcoming", "Coming up", "The next marathons, with their dates, meetings and state."),
    ("invite", "Invite groups", "The sign-up link to send to groups."),
    ("pages", "Pages", "Published, draft and private counts, and the latest edits."),
    (
        "redirects",
        "Redirects and missing pages",
        "The missing pages visitors hit most, and the latest redirects.",
    ),
    ("backups", "Backups", "How the off-site backups are doing."),
    ("release-notes", "What's new", "The latest release notes of this app."),
]
KEYS = [key for key, _, _ in WIDGETS]


def _saved(user):
    try:
        saved = json.loads(user.marathon_dash_json or "{}")
    except ValueError:
        saved = {}
    return saved if isinstance(saved, dict) else {}


def _known(keys):
    """The widget keys in a list a browser or an older version wrote, once each."""
    return [k for k in dict.fromkeys(k for k in keys if isinstance(k, str)) if k in KEYS]


def layout(user):
    """``(order, hidden)``. A widget the admin never placed comes last."""
    saved = _saved(user)
    order = _known(saved.get("order") or [])
    return order + [k for k in KEYS if k not in order], _known(saved.get("hidden") or [])


def save_layout(user, order=None, hidden=None):
    old_order, old_hidden = layout(user)
    order = old_order if order is None else _known(order)
    # A drag only names the widgets on the page: the hidden ones keep their
    # place after them.
    order += [k for k in old_order if k not in order]
    hidden = old_hidden if hidden is None else _known(hidden)
    user.marathon_dash_json = json.dumps({"order": order, "hidden": hidden})
