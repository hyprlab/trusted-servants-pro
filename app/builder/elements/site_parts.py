# SPDX-License-Identifier: AGPL-3.0-or-later
"""The site header's and footer's parts as builder elements.

Each draws itself through the same macros the header and footer templates
use (templates/frontend/headers/_parts.html, footers/_parts.html), with
the public site's context (the Header screen's menu, the utility bar, the
footer's content...), so a header or footer converted to the builder
(app/builder/site_convert.py) looks exactly as the theme's or the layout's
did. The header's parts follow the theme (Classic, Recovery Blue or the
other themes' layout); the footer's are drawn in the form a footer layout
used, kept in their props.

They are offered only in the header's or the footer's builder
(builder_routes.hidden_types).
"""

from __future__ import annotations

import re

from flask import current_app
from markupsafe import Markup

from .. import render as R

HEADER_TYPES = (
    "site_header",
    "site_header_row",
    "site_logo",
    "site_menu",
    "site_menu_button",
    "site_utility_bar",
)

# The footer's blocks (templates/frontend/footers/blocks/_<block>.html) by
# element type, with their labels and icons.
FOOTER_BLOCKS = {
    "site_footer_brand": ("brand", "Footer brand", "badge"),
    "site_footer_links": ("link_columns", "Footer link columns", "columns-3"),
    "site_footer_social": ("social_row", "Footer social icons", "share-2"),
    "site_footer_secondary_nav": ("secondary_nav", "Footer secondary links", "list"),
    "site_footer_copyright": ("copyright", "Footer copyright", "copyright"),
    "site_footer_meeting_locations": ("meeting_locations", "Footer meeting locations", "map-pin"),
    "site_footer_contact": ("contact_section", "Footer contact", "mail"),
    "site_footer_divider": ("divider", "Footer divider", "minus"),
    "site_footer_spacer": ("spacer", "Footer spacer", "move-vertical"),
    "site_footer_powered_by": ("powered_by", "Footer powered by", "zap"),
    "site_footer_admin_login": ("admin_login", "Footer sign-in link", "log-in"),
    "site_footer_privacy_links": ("privacy_links", "Footer privacy links", "shield"),
}
BLOCK_ELEMENT = {block: t for t, (block, _, _) in FOOTER_BLOCKS.items()}
FOOTER_TYPES = ("site_footer", "site_footer_group") + tuple(FOOTER_BLOCKS)
TYPES = HEADER_TYPES + FOOTER_TYPES

# The forms a part comes in (footers/_parts.html).
FORMS = {
    "site_footer_links": [
        ("block", "Block"),
        ("grid", "Classic"),
        ("center", "Centered"),
        ("bare", "Columns only (Mega)"),
    ],
    "site_footer_copyright": [("block", "Block (only when set)"), ("plain", "Line"), ("padded", "Classic")],
    "site_footer_secondary_nav": [("block", "Block"), ("plain", "Line")],
    "site_footer_social": [("block", "Block"), ("plain", "Line"), ("center", "Centered")],
}
FOOTER_VARIANTS = [
    ("custom", "Custom layout"),
    ("classic", "Classic"),
    ("mega", "Mega"),
    ("minimal", "Minimal"),
    ("stacked", "Stacked"),
]
GROUP_KINDS = [
    ("row", "Row"),
    ("column", "Column"),
    ("stack", "Stack"),
    ("classic_grid", "Classic grid"),
    ("bottom", "Bottom bar"),
    ("mega_grid", "Mega grid"),
    ("mega_brand", "Mega brand column"),
    ("minimal_row", "Minimal row"),
    ("brand_center", "Centered brand"),
    ("bottom_center", "Centered bottom bar"),
]

HEADER_PARTIALS = {
    "frontend/headers/recovery-blue.html": "recovery",
    "frontend/headers/themed.html": "themed",
}


# ———— Context ————


def site_vars() -> dict:
    """What the public site's templates are given (frontend._frontend_context
    and the app's context processors)."""
    from ...frontend import _frontend_context, _site

    v = _frontend_context(_site())
    current_app.update_template_context(v)
    return v


def _vars(ctx) -> dict:
    v = getattr(ctx, "site_vars", None)
    if v is None:
        v = ctx.site_vars = site_vars()
    return v


def _macros(ctx, which: str):
    cache = getattr(ctx, "site_macros", None)
    if cache is None:
        cache = ctx.site_macros = {}
    if which not in cache:
        v = _vars(ctx)
        folder = v.get("site_parts_folder") or "frontend"
        cache[which] = current_app.jinja_env.get_template(f"{folder}/{which}/_parts.html").make_module(v)
    return cache[which]


def header_variant(vars_: dict) -> str:
    """The theme's header layout: classic, recovery (Recovery Blue) or
    themed (the other themes)."""
    return HEADER_PARTIALS.get(vars_.get("header_template_partial") or "", "classic")


# ———— Drawing ————

_FIRST_TAG = re.compile(r"\s*<([a-zA-Z][a-zA-Z0-9-]*)")


def _inner(node, doc_id, ctx) -> Markup:
    """The children: rendered, or in the builder's canvas a marker in each
    one's place (the canvas draws them itself)."""
    kids = node.get("children") or []
    if getattr(ctx, "keep_markers", False):
        return Markup("\n".join(f"<!--tc:{c['id']}-->" for c in kids))
    out = []
    for c in kids:
        html = R.render_element(c, doc_id, ctx)
        if html:
            out.append(str(html))
    return Markup("\n".join(out))


def _roots(html: str) -> int:
    """How many elements the HTML has at its top (scripts aside)."""
    depth, roots = 0, 0
    voids = {"img", "br", "hr", "input", "meta", "link", "source", "wbr", "area", "col", "embed", "track"}
    for m in re.finditer(
        r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)[^>]*?(/?)>",
        re.sub(r"<!--.*?-->|<script\b.*?</script>", "", html, flags=re.S),
    ):
        closing, tag, selfclose = m.group(1), m.group(2).lower(), m.group(3)
        if closing:
            depth -= 1
        else:
            if depth == 0:
                roots += 1
            if tag not in voids and not selfclose:
                depth += 1
    return roots


def _finish(node, p, html: str, doc_id, ctx, label: str) -> Markup:
    """The element's own settings (classes, ID, custom CSS) on its first
    tag, and in the canvas the id that selects it; a part that draws
    nothing shows its name there."""
    from ..ts_render import _inject, _settings_used

    t = node.get("type") or ""
    used = _settings_used(p) or _settings_used({"settings": p.get("design")})
    if used:
        R.style(t, p, R.element_class(doc_id, node["id"]), ctx)
    if not (ctx.builder or used):
        return Markup(html)
    if ctx.builder:
        if not html.strip():
            html = f'<div class="hw-site-empty">{R.esc(label)}</div>'
        elif _roots(html) != 1:
            # Several elements (Mega's link columns): one box around them
            # in the canvas only, which lays nothing out.
            html = f'<div style="display:contents">{html}</div>'
    return Markup(_inject(html, str(R.attrs_for(t, node["id"], doc_id, p, ctx.builder)())))


def _c(p: dict, key: str, default=""):
    site = (p.get("content") or {}).get("site") or {}
    v = site.get(key)
    return default if v in (None, "") else v


def _utility_bar(ctx) -> str:
    v = _vars(ctx)
    name = v.get("utility_bar_partial") or "frontend/_utility_bar.html"
    return current_app.jinja_env.get_template(name).render(v)


def _header_part(node, doc_id, ctx) -> str:
    t = node["type"]
    if t == "site_utility_bar":
        return _utility_bar(ctx)
    m, variant = _macros(ctx, "headers"), header_variant(_vars(ctx))
    holds = {"site_header": "header_shell", "site_header_row": "header_row"}
    if t in holds:
        return getattr(m, holds[t])(variant, _inner(node, doc_id, ctx))
    draws = {"site_logo": "header_logo", "site_menu": "header_menu", "site_menu_button": "header_menu_button"}
    return getattr(m, draws[t])(variant)


def _footer_group(node, p, doc_id, ctx) -> str:
    inner = _inner(node, doc_id, ctx)
    if _c(p, "hide_empty", False) and not getattr(ctx, "keep_markers", False) and not str(inner).strip():
        return ""
    return _macros(ctx, "footers").footer_group(_c(p, "kind", "column"), inner, _c(p, "cols", 1))


def _footer_part(node, p, doc_id, ctx) -> str:
    t = node["type"]
    if t == "site_footer_group":
        return _footer_group(node, p, doc_id, ctx)
    m = _macros(ctx, "footers")
    if t == "site_footer":
        return m.footer_shell(_c(p, "variant", "custom"), _inner(node, doc_id, ctx))
    formed = {
        "site_footer_links": m.footer_links,
        "site_footer_copyright": m.footer_copyright,
        "site_footer_secondary_nav": m.footer_secondary_nav,
        "site_footer_social": m.footer_social,
    }
    return formed[t](_c(p, "form", "block")) if t in formed else m.footer_block(FOOTER_BLOCKS[t][0])


def render(node, p, doc_id, ctx) -> Markup:
    t = node.get("type") or ""
    in_header = t in HEADER_TYPES
    html = str(_header_part(node, doc_id, ctx) if in_header else _footer_part(node, p, doc_id, ctx))
    return _finish(node, p, html if in_header else html.strip(), doc_id, ctx, LABELS.get(t, t))


# ———— Definitions ————


def _notice(text: str) -> dict:
    return {
        "key": "about",
        "label": "About",
        "type": "alert",
        "layout": "vertical",
        "style": "info",
        "text": f"<p>{text}</p>",
    }


def _section(children: list) -> list:
    return [
        {"key": "site", "label": "Content", "type": "section", "layout": "vertical", "children": children}
    ]


def _select(key: str, label: str, options: list, **extra) -> dict:
    return {
        "key": key,
        "label": label,
        "type": "select",
        "layout": "inline",
        "responsive": False,
        "options": [{"value": v, "label": lab} for v, lab in options],
        **extra,
    }


THEME_NOTE = (
    "Drawn as the site theme draws it. Its size and width are set on the Design screen, "
    "and the menu on the Header screen."
)
FOOTER_NOTE = "Its content is set on the Footer screen; how it looks on the Design screen."


def _el(
    t: str, label: str, icon: str, category: str, order: int, content: list, *, container=False, defaults=None
) -> dict:
    return {
        "type": t,
        "v": 2,
        "label": label,
        "icon": icon,
        "category": category,
        "order": order,
        # "theme": drawn with the site's own markup and classes, styled by
        # the theme, needing nothing of the builder's runtime (render.is_theme).
        "ssr": True,
        "container": container,
        "site_part": True,
        "theme": True,
        "controls": {"content": _section(content) if content else [], "design": []},
        "defaults": {"content": {"site": defaults or {}}},
    }


ELEMENTS = [
    _el(
        "site_header",
        "Site header",
        "panel-top",
        "site_header",
        1,
        [
            _notice(
                "The site's header bar: it stays at the top of the window as the theme's does. " + THEME_NOTE
            )
        ],
        container=True,
    ),
    _el(
        "site_header_row",
        "Header row",
        "rows-3",
        "site_header",
        2,
        [
            _notice(
                "The header's main row, at the header's width: put the logo, the menu and the menu button in it. "
                + THEME_NOTE
            )
        ],
        container=True,
    ),
    _el(
        "site_logo",
        "Site logo",
        "image",
        "site_header",
        3,
        [_notice("The website's logo, or its name, linking to the home page.")],
    ),
    _el(
        "site_menu",
        "Site menu",
        "menu",
        "site_header",
        4,
        [
            _notice("The menu from the Header screen's Menu tab."),
            {
                "key": "megamenus",
                "label": "Mega menus",
                "type": "ts_megamenus",
                "layout": "vertical",
                "responsive": False,
            },
        ],
    ),
    _el(
        "site_menu_button",
        "Menu button",
        "square-menu",
        "site_header",
        5,
        [_notice("Opens the site menu on phones and small windows.")],
    ),
    _el(
        "site_utility_bar",
        "Utility bar",
        "panel-top-dashed",
        "site_header",
        6,
        [_notice("The bar from the Header screen's Utility bar tab; nothing shows while it is off.")],
    ),
    _el(
        "site_footer",
        "Site footer",
        "panel-bottom",
        "site_footer",
        1,
        [
            _notice("The footer with its background. " + FOOTER_NOTE),
            _select(
                "variant",
                "Layout style",
                FOOTER_VARIANTS,
                help="The theme styles each footer layout its own way; keep the one it was made from.",
            ),
        ],
        container=True,
        defaults={"variant": "custom"},
    ),
    _el(
        "site_footer_group",
        "Footer group",
        "layout-grid",
        "site_footer",
        2,
        [
            _select("kind", "Layout", GROUP_KINDS),
            _select(
                "cols",
                "Columns",
                [(1, "1"), (2, "2"), (3, "3"), (4, "4")],
                **{"if": {"path": "content.site.kind", "op": "equals", "value": "row"}},
            ),
            {
                "key": "hide_empty",
                "label": "Hide when empty",
                "type": "toggle",
                "layout": "inline",
                "responsive": False,
            },
        ],
        container=True,
        defaults={"kind": "row", "cols": 2},
    ),
]
# Structure names a footer group by its layout (canvas.js labelOf).
ELEMENTS[-1]["label_from"] = {"key": "kind", "labels": dict(GROUP_KINDS)}
for _i, (_t, (_block, _label, _icon)) in enumerate(FOOTER_BLOCKS.items()):
    _content = [_notice(FOOTER_NOTE)]
    if _t in FORMS:
        _content.append(
            _select(
                "form",
                "Form",
                FORMS[_t],
                help="The way a footer layout draws it; the theme styles each its own way.",
            )
        )
    ELEMENTS.append(
        _el(
            _t,
            _label,
            _icon,
            "site_footer",
            10 + _i,
            _content,
            defaults={"form": "block"} if _t in FORMS else None,
        )
    )

LABELS = {el["type"]: el["label"] for el in ELEMENTS}
RENDERERS = {t: render for t in TYPES}
