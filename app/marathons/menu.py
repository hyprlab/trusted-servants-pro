# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's menu in TS Pro admin (app/fe_admin_nav.py): its own
screens, and the ones every website has."""

_LOOK = ("emails",)
_STRUCTURE = ("header", "footer")
_CONTENT = ("homepage", "pages")
_SITE = ("maintenance", "redirects", "caching", "cookies", "library", "metrics")

# (key, name, icon, endpoint, the endpoints it is the current entry on)
_MARATHONS = [
    (
        "marathons",
        "Marathons",
        "calendar",
        "main.marathon_list",
        (
            "main.marathon_list",
            "main.marathon_desk_new_marathon",
            "main.marathon_desk_edit_marathon",
        ),
    ),
    (
        "groups",
        "Groups",
        "heart",
        "main.marathon_groups",
        ("main.marathon_groups", "main.marathon_group", "main.marathon_fellowship"),
    ),
    (
        "accounts",
        "Accounts",
        "users",
        "main.marathon_accounts",
        ("main.marathon_accounts", "main.marathon_account_view"),
    ),
    (
        "programs",
        "Fellowship types",
        "tag",
        "main.marathon_programs",
        ("main.marathon_programs",),
    ),
]


def sections(rows):
    """``rows`` are the shared entries, by key."""
    return [
        (
            None,
            [
                (
                    "overview",
                    "Overview",
                    "layout-grid",
                    "main.marathon_dashboard",
                    ("main.marathon_dashboard",),
                )
            ],
        ),
        (
            "Marathons",
            _MARATHONS,
        ),
        (
            "Look",
            [
                ("design", "Design & branding", "sliders", "main.marathon_design", ("main.marathon_design",)),
                *(rows[key] for key in _LOOK),
            ],
        ),
        (
            "Structure",
            [
                *(rows[key] for key in _STRUCTURE),
                (
                    "donations",
                    "Donations",
                    "hand-coins",
                    "main.marathon_donations",
                    ("main.marathon_donations",),
                ),
            ],
        ),
        ("Content", [rows[key] for key in _CONTENT]),
        ("Site", [rows[key] for key in _SITE]),
    ]
