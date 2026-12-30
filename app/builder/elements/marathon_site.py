# SPDX-License-Identifier: AGPL-3.0-or-later
"""The parts of the Marathon website's header and footer that the Fellowship
website has none of: the search, the buttons for its accounts, the light and dark button,
the time zone, the links that follow the menu and whoever is signed in, and
the donations section, which also goes on a page.

Like the parts both share (site_parts.py) they draw themselves with the
macros in templates/marathons/headers and footers, and are offered only where
they belong (builder_routes.hidden_types)."""

from __future__ import annotations

from flask import current_app
from markupsafe import Markup

from .site_parts import _el, _finish, _inner, _macros, _notice

# type: (the folder of its macro, the macro, label, icon, what it says)
PARTS = {
    "mx_site_search": (
        "headers",
        "header_search",
        "Search button",
        "search",
        "Opens a search field toward the left, with results as you type. Put it before the menu.",
    ),
    "mx_site_side": (
        "headers",
        "header_side",
        "Header buttons",
        "panel-right",
        "Its parts at the right end.",
    ),
    "mx_site_mode": (
        "headers",
        "header_mode",
        "Light and dark button",
        "sun-moon",
        "Shown while visitors can switch between light and dark (Design & branding > Style).",
    ),
    "mx_site_account": (
        "headers",
        "header_account",
        "Account buttons",
        "user",
        "Sign in and Post a marathon, or My marathons once signed in. Post a marathon shows while sign-up is open.",
    ),
    "mx_site_menu": (
        "footers",
        "footer_menu",
        "Footer menu links",
        "menu",
        "The links of the header's menu.",
    ),
    "mx_site_account_links": (
        "footers",
        "footer_account",
        "Footer account links",
        "user",
        "Sign in, Post a marathon and the contact email.",
    ),
    "mx_site_zone": (
        "footers",
        "footer_zone",
        "Time zone",
        "globe",
        "Visitors choose the clock times are in.",
    ),
}
DONATIONS = "mx_donations"
HEADER_TYPES = tuple(t for t, part in PARTS.items() if part[0] == "headers")
FOOTER_TYPES = tuple(t for t, part in PARTS.items() if part[0] == "footers")
TYPES = (*PARTS, DONATIONS)
LABELS = {**{t: part[2] for t, part in PARTS.items()}, DONATIONS: "Donations"}


def _donations(ctx):
    from ...marathons.context import site_context
    from ...marathons.donations import summary

    found = getattr(ctx, "site_vars", None) or site_context()
    d = summary(found["site"])
    return (
        current_app.jinja_env.get_template("marathons/_donations.html").render({**found, "d": d}) if d else ""
    )


def render(node, p, doc_id, ctx) -> Markup:
    kind = node.get("type") or ""
    if kind == DONATIONS:
        html = _donations(ctx)
    else:
        macro = getattr(_macros(ctx, PARTS[kind][0]), PARTS[kind][1])
        html = macro(_inner(node, doc_id, ctx)) if kind == "mx_site_side" else macro()
    return _finish(node, p, str(html).strip(), doc_id, ctx, LABELS[kind])


def _part(order, kind):
    folder, _macro, label, icon, about = PARTS[kind]
    category = "site_header" if folder == "headers" else "site_footer"
    return _el(
        kind,
        label,
        icon,
        category,
        order,
        [_notice(about.replace("&", "&amp;").replace(">", "&gt;"))],
        container=kind == "mx_site_side",
    )


ELEMENTS = [
    *(_part(30 + i, kind) for i, kind in enumerate(PARTS)),
    _el(
        DONATIONS,
        "Donations",
        "hand-coins",
        "marathons",
        20,
        [
            _notice(
                "What the site costs, how much has been given and the link to give, from the Donations screen. "
                "Nothing shows while donations are off."
            )
        ],
    ),
]
RENDERERS = dict.fromkeys(TYPES, render)
