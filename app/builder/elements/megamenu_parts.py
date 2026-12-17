# SPDX-License-Identifier: AGPL-3.0-or-later
"""A mega menu's columns and blocks as builder elements.

A mega menu made in the builder (FrontendNavItem.megamenu_tree) is a row
of columns, each holding the blocks the Header screen's mega menu editor
offered (a link, a title, a button, a section heading, a search bar, the
sign-in buttons) and any other element. Each draws itself through the
macros of the theme's mega menu template (templates/frontend/megamenus/,
``mm_col`` and ``mm_block``), so a mega menu converted to the builder
(app/builder/megamenu.py) looks exactly as it did.

They are offered only in a mega menu's builder (builder_routes.hidden_types).
"""

from __future__ import annotations

import re

from flask import current_app
from markupsafe import Markup

from .site_parts import _finish, _inner, _vars

# The blocks by element type: the kind FrontendNavLink stored, label, icon.
BLOCKS = {
    "mm_link": ("link", "Mega menu link", "link"),
    "mm_title": ("title", "Mega menu title", "heading"),
    "mm_button": ("button", "Mega menu button", "mouse-pointer-click"),
    "mm_section": ("section", "Mega menu section", "align-left"),
    "mm_search": ("search", "Mega menu search", "search"),
    "mm_login": ("admin_login", "Mega menu sign-in", "log-in"),
}
TYPE_OF_KIND = {kind: t for t, (kind, _, _) in BLOCKS.items()}
TYPES = ("mm_column",) + tuple(BLOCKS)

# What a block keeps (content.mm), as FrontendNavLink names it.
FIELDS = (
    "label",
    "url",
    "icon_before",
    "icon_before_color",
    "icon_before_size",
    "icon_after",
    "icon_after_color",
    "icon_after_size",
    "link_size_pct",
    "custom_color",
    "button_style",
    "open_in_new_tab",
    "form_trigger",
)


def _module(ctx):
    """The theme's mega menu template, imported for its macros. Without
    ``ni`` it draws nothing itself."""
    mod = getattr(ctx, "mm_module", None)
    if mod is None:
        v = {k: val for k, val in _vars(ctx).items() if k != "ni"}
        name = v.get("megamenu_template_partial") or "frontend/megamenus/recovery-blue.html"
        mod = ctx.mm_module = current_app.jinja_env.get_template(name).make_module(v)
    return mod


_COLOR = re.compile(r"^(#[0-9a-fA-F]{3,8}|token:[a-z0-9_]+)$")
_KEY = re.compile(r"^[a-z0-9_-]{1,64}$")
_SIZES = {"icon_before_size": (8, 64), "icon_after_size": (8, 64), "link_size_pct": (50, 200)}


def _color(value):
    """A hex color or a design token (as CSS), else None: the template puts
    it in a style attribute."""
    v = str(value or "").strip()
    return current_app.jinja_env.filters["css_color"](v) if _COLOR.match(v) else None


def _int(value, lo, hi):
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return None
    return max(lo, min(n, hi))


def link_of(node: dict) -> dict:
    """The block's props as the template's ``link`` (a FrontendNavLink),
    held to the values the Header screen's editor could save."""
    mm = ((node.get("props") or {}).get("content") or {}).get("mm") or {}
    link = {k: (mm.get(k) if mm.get(k) not in ("", None) else None) for k in FIELDS}
    link["kind"] = BLOCKS[node["type"]][0]
    for k in ("icon_before_color", "icon_after_color", "custom_color"):
        link[k] = _color(link[k])
    for k, (lo, hi) in _SIZES.items():
        link[k] = _int(link[k], lo, hi) if link[k] is not None else None
    for k in ("label", "url", "icon_before", "icon_after"):
        link[k] = str(link[k]) if link[k] is not None else None
    link["label"] = link["label"] or ""
    link["override_color"] = bool(link["custom_color"])
    link["open_in_new_tab"] = bool(link["open_in_new_tab"])
    link["button_style"] = link["button_style"] if link["button_style"] in ("pill", "rounded") else "pill"
    ft = str(link["form_trigger"] or "")
    link["form_trigger"] = ft if _KEY.match(ft) else None
    return link


def render(node, p, doc_id, ctx) -> Markup:
    t = node.get("type") or ""
    m = _module(ctx)
    if t == "mm_column":
        html = m.mm_col(_inner(node, doc_id, ctx))
        return _finish(node, p, str(html).strip(), doc_id, ctx, "Mega menu column")
    index = (getattr(ctx, "mm_index", None) or {}).get(node.get("id"), 0)
    html = m.mm_block(link_of(node), index)
    return _finish(node, p, str(html).strip(), doc_id, ctx, BLOCKS[t][1])


# ———— Definitions ————


def _c(key, label, type_="text", **kw):
    if "if_" in kw:
        kw["if"] = kw.pop("if_")
    return {"key": key, "label": label, "type": type_, "layout": "vertical", "responsive": False, **kw}


def _icons() -> list:
    return [
        _c("icon_before", "Icon before", "ts_icon"),
        _c("icon_before_color", "Icon before color", "ts_color"),
        _c("icon_before_size", "Icon before size (px)", "number", min=8, max=64),
        _c("icon_after", "Icon after", "ts_icon"),
        _c("icon_after_color", "Icon after color", "ts_color"),
        _c("icon_after_size", "Icon after size (px)", "number", min=8, max=64),
    ]


SIZE = _c(
    "link_size_pct",
    "Own text size (%)",
    "number",
    min=50,
    max=200,
    step=5,
    help="Leave empty to follow Design > Mega menu's link size; 100 matches it.",
)
COLOR = _c(
    "custom_color",
    "Own color",
    "ts_color",
    help="Applied in light mode; a lighter variant is worked out for dark mode.",
)
STYLE = _c(
    "button_style",
    "Style",
    "select",
    options=[{"value": "pill", "label": "Pill"}, {"value": "rounded", "label": "Rounded"}],
)
NEW_TAB = _c("open_in_new_tab", "Open in a new tab", "toggle")
FORM = _c(
    "form_trigger",
    "Opens a form",
    "select",
    options_from="forms",
    help="Clicking it opens the form's popup instead of following the link.",
)

CONTENT = {
    "mm_link": [_c("label", "Text"), _c("url", "Link"), *_icons(), SIZE, COLOR, NEW_TAB, FORM],
    "mm_title": [_c("label", "Title")],
    "mm_button": [_c("label", "Text"), _c("url", "Link"), *_icons(), STYLE, NEW_TAB, FORM],
    "mm_section": [_c("label", "Heading")],
    "mm_search": [
        _c("label", "Placeholder", help="Typing in it opens the site search with the words entered.")
    ],
    "mm_login": [
        {
            "key": "about",
            "label": "About",
            "type": "alert",
            "layout": "vertical",
            "style": "info",
            "text": "<p>Login and Request access for visitors, Return to dashboard and Logout once "
            "signed in.</p>",
        },
        *_icons(),
        SIZE,
        STYLE,
    ],
}
DEFAULTS = {
    "mm_link": {"label": "New link", "url": "/"},
    "mm_title": {"label": "Title"},
    "mm_button": {"label": "Button", "url": "/", "button_style": "pill"},
    "mm_section": {"label": "Section"},
    "mm_search": {"label": "Search"},
    "mm_login": {"button_style": "pill"},
}


def _el(t, label, icon, order, content, *, container=False, defaults=None, parent=None) -> dict:
    el = {
        "type": t,
        "v": 2,
        "label": label,
        "icon": icon,
        "category": "megamenu",
        "order": order,
        "ssr": True,
        "container": container,
        "site_part": True,
        "theme": True,
        "controls": {
            "content": [
                {
                    "key": "mm",
                    "label": "Content",
                    "type": "section",
                    "layout": "vertical",
                    "children": content,
                }
            ]
            if content
            else [],
            "design": [],
        },
        "defaults": {"content": {"mm": defaults or {}}},
    }
    if parent:
        el["parent"] = parent
    return el


ELEMENTS = [
    _el(
        "mm_column",
        "Mega menu column",
        "columns-3",
        1,
        [
            {
                "key": "about",
                "label": "About",
                "type": "alert",
                "layout": "vertical",
                "style": "info",
                "text": "<p>A column of the mega menu: the theme lays the columns out side by side. Its colors "
                "and sizes are set in Design &gt; Mega menu.</p>",
            }
        ],
        container=True,
        parent=["root"],
    ),
]
for _i, (_t, (_kind, _label, _icon)) in enumerate(BLOCKS.items()):
    ELEMENTS.append(_el(_t, _label, _icon, 2 + _i, CONTENT[_t], defaults=DEFAULTS[_t], parent=["mm_column"]))
    if _t != "mm_login":
        # Structure names a block by its text (canvas.js labelOf).
        ELEMENTS[-1]["label_from"] = {"key": "label", "group": "mm", "text": True}

RENDERERS = {t: render for t in TYPES}
