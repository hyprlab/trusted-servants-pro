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
        heading_font="inter",
        hero="dial",
        card="dial",
        mode="dark",
        corners=("lg", "sm"),
    ),
    Theme(
        "patchwork",
        "Patchwork",
        "A quilt: cotton prints cut into triangles that turn and settle into another pattern, and stitches around "
        "everything.",
        brand="#4b2618",
        accent="#ef9fb8",
        heading_font="bevan",
        hero="quilt",
        card="patch",
        corners=("sm", "sm"),
    ),
    Theme(
        "noticeboard",
        "Noticeboard",
        "The wall of a church basement: real flyers on pins that swing as you pass, tape, key tags and tear-off "
        "strips.",
        brand="#93cdb3",
        accent="#d8323c",
        heading_font="anton",
        hero="wall",
        card="flyer",
        corners=("none", "none"),
    ),
    Theme(
        "lava-lamp",
        "Lava Lamp",
        "Warm wax rising in the dark. It gathers under the mouse, drips off the edges of sections and holds the "
        "pictures.",
        brand="#4a0d1e",
        accent="#ff7038",
        heading_font="shrikhand",
        hero="lamp",
        card="wax",
        corners=("lg", "lg"),
    ),
    Theme(
        "accordion",
        "Accordion",
        "Nothing but type, as wide as the window: the letters and cards you point at stretch and the others make "
        "room.",
        brand="#27b765",
        accent="#ffb3dc",
        heading_font="anybody",
        hero="stretch",
        card="slat",
        corners=("none", "none"),
    ),
    Theme(
        "lights-on",
        "Lights On",
        "A street at dusk. Every building is a marathon and every lit window an hour with a meeting; the sun you "
        "move tells the time.",
        brand="#eeb19d",
        accent="#ffd0a0",
        heading_font="young-serif",
        hero="street",
        card="house",
        corners=("none", "sm"),
    ),
)
BY_KEY = {t.key: t for t in THEMES}
DEFAULT = BY_KEY["night-shift"]

# What a theme sets and an admin can change in it (settings.py keeps one set
# per theme).
LOOK = ("brand", "accent", "heading_font", "body_font", "mode")


def find(key):
    return BY_KEY.get(key, DEFAULT)
