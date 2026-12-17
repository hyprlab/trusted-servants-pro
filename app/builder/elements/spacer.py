"""Spacer: Hyprweb's own (Breakdance has none), empty space of a set height
between elements."""

from . import _layout as L

ELEMENT = {
    "type": "spacer",
    "v": 2,
    "label": "Spacer",
    "category": "basic",
    "icon": "move-vertical",
    "fixtures": [
        {"props": {"design": {"size": {"height": {"@base": "80px", "@phone_portrait": "32px"}}}}},
        {"props": {"height": "40px", "margin": {"top": "4px"}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Spacers saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}
    L.putter(out)("design.size.height", p.pop("height", None))
    return L.finish(out, p)
