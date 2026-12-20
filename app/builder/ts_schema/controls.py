# SPDX-License-Identifier: AGPL-3.0-or-later
"""Building blocks for the TS Pro element schemas: control and section
nodes, option lists, colors with their dark twins, conditions, the
typography section, and ``element()``, which registers each element in
``TYPES``."""

from __future__ import annotations

# ———— Building controls ————


def _kw(kw):
    """Keyword arguments as node fields: ``if_`` is the node's ``if``."""
    if "if_" in kw:
        kw["if"] = kw.pop("if_")
    return kw


def C(key, label, type_="text", **kw):
    return {"key": key, "label": label, "type": type_, **_kw(kw)}


def S(key, label, children, **kw):
    return {"type": "section", "key": key, "label": label, "children": children, **_kw(kw)}


def opts(*pairs):
    return [{"value": v, "label": lbl} for v, lbl in pairs]


def hidden(key):
    """A field another control edits (a color's dark twin): placed so the
    conversion knows where it lives, drawn by nothing."""
    return C(key, key, "ts_hidden")


def color(key, label, dark=True, **kw):
    """A TS Pro color: a hex or a design token (``token:<key>``), and with
    ``dark`` its dark-mode twin (``<key>_dark``) and how that is chosen
    (``<key>_dark_mode``: same, auto or manual)."""
    out = [
        C(
            key,
            label,
            "ts_color",
            **({"dark": f"{key}_dark", "mode": f"{key}_dark_mode"} if dark else {}),
            **kw,
        )
    ]
    if dark:
        out += [hidden(f"{key}_dark"), hidden(f"{key}_dark_mode")]
    return out


def when(path, op, value=None):
    cond = {
        "path": f"%%CURRENTPATH%%.{path}" if not path.startswith(("content.", "design.")) else path,
        "op": op,
    }
    if value is not None:
        cond["value"] = value
    return cond


ALIGN = opts(("", "Auto"), ("left", "Left"), ("center", "Center"), ("right", "Right"))
WEIGHTS = opts(("", "Auto"), ("400", "400"), ("500", "500"), ("600", "600"), ("700", "700"), ("800", "800"))
SHADOWS = opts(("", "None"), ("sm", "Small"), ("md", "Medium"), ("lg", "Large"), ("xl", "Extra large"))
CONT_SHADOWS = opts(
    ("none", "None"), ("sm", "Small"), ("md", "Medium"), ("lg", "Large"), ("xl", "Extra large")
)
ANIMATIONS = opts(("fade", "Fade"), ("slide", "Slide"), ("none", "None"))


def typography(align=True):
    kids = [
        C("font_family", "Font", "select", options_from="fonts"),
        C("font_size", "Size", "text", placeholder="Default, e.g. 1.25rem or 20px"),
        C("line_height", "Line height", "text", placeholder="Default, e.g. 1.5"),
        C("font_weight", "Weight", "select", options=WEIGHTS),
        *color("color", "Color"),
    ]
    if align:
        kids.append(
            C(
                "align",
                "Alignment",
                "buttonbar",
                layout="vertical",
                options=ALIGN + opts(("justify", "Justify")),
            )
        )
    return S("typography", "Typography", kids)


# ———— The elements ————
# Each: label, icon (Lucide), category, the controls by tab, and the data a
# new block starts with (the old editor's blank block).

TYPES: dict[str, dict] = {}


def element(type_, label, icon, category, content=(), design=(), blank=None, **kw):
    TYPES[type_] = {
        "label": label,
        "icon": icon,
        "category": category,
        "content": list(content),
        "design": list(design),
        "blank": blank or {},
        **kw,
    }


TYPO_BLANK = {
    "font_family": "",
    "font_size": "",
    "font_weight": "",
    "color": "",
    "align": "",
    "line_height": "",
}
