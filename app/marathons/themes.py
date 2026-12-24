# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's themes. A theme sets the colors, the heading font
and the shape of everything (static/marathons/css/themes/<key>.css), and
which form its hero (templates/marathons/heroes/) and its marathon cards
(templates/marathons/cards/) take. Interface text is Inter in all of them.

An admin's own colors and fonts are kept per theme, so returning to one
brings back what was changed in it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    description: str
    brand: str
    accent: str
    heading_font: str
    hero: str
    card: str
    mode: str = "system"
    body_font: str = "inter"
    # The page builder's corner sizes for cards and buttons.
    corners: tuple = ("lg", "md")


THEMES = (
    Theme(
        "daybreak",
        "Daybreak",
        "The sky at the end of the night: a tall centered hero, floating tiles, and marathons as posters in their "
        "own colors.",
        brand="#8a1f4b",
        accent="#ff6f4e",
        heading_font="bricolage",
        hero="sky",
        card="poster",
    ),
    Theme(
        "transit",
        "Transit",
        "Subway signs: fellowships are lines, marathons are routes, and what is next hangs on a departure board.",
        brand="#17181b",
        accent="#e4362a",
        heading_font="inter",
        hero="lines",
        card="route",
        corners=("sm", "sm"),
    ),
    Theme(
        "playbill",
        "Playbill",
        "Printed posters: flat blocks of color edge to edge, square corners and very large capitals.",
        brand="#df3b1f",
        accent="#c3b2ff",
        heading_font="archivo-black",
        hero="bill",
        card="poster",
        corners=("none", "none"),
    ),
    Theme(
        "evergreen",
        "Evergreen",
        "Quiet and book-like: a framed hero beside the next marathon, serif headings, thin rules and plenty of room.",
        brand="#1f4a38",
        accent="#b02e47",
        heading_font="fraunces",
        hero="frame",
        card="story",
        corners=("sm", "sm"),
    ),
    Theme(
        "night-shift",
        "Night Shift",
        "Dark from the start: a 24-hour dial shows which hours have a meeting, and every marathon wears its own.",
        brand="#0d3b3e",
        accent="#ff9377",
        heading_font="space-grotesk",
        hero="dial",
        card="dial",
        mode="dark",
        corners=("lg", "sm"),
    ),
)
BY_KEY = {t.key: t for t in THEMES}
DEFAULT = THEMES[0]

# What a theme sets and an admin can change in it (settings.py keeps one set
# per theme).
LOOK = ("brand", "accent", "heading_font", "body_font", "mode")


def find(key):
    return BY_KEY.get(key, DEFAULT)
