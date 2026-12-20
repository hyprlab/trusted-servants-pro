"""Menu Builder: Breakdance's menu, a container of Menu Link, Menu Dropdown,
Menu Custom Dropdown, Menu Custom Area and Menu Button elements, with
desktop dropdowns and a mobile menu below a chosen breakpoint
(static/site/components/menu.css and menu.js, Breakdance's awesome menu).

Menus saved before it held elements kept their links in a list; UPGRADE
keeps that list at content.content.legacy_links, which the menu shows while
it holds no elements (an upgrade can't add elements to the tree)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from markupsafe import Markup

from .. import tree as T
from . import _menu as M

ICONS_FILE = Path(__file__).resolve().parent.parent.parent / "static/builder/data/icons-lucide.json"


@lru_cache(maxsize=1)
def _lucide() -> dict:
    try:
        return json.loads(ICONS_FILE.read_text())
    except (OSError, ValueError):
        return {}


def lucide(name: str) -> dict:
    """A Lucide icon as an icon prop (other elements' defaults use it)."""
    return {"name": name, "svg": (_lucide().get(name) or {}).get("s", ""), "kind": "stroke"}


_LINK = lambda url: {"type": "url", "url": url}  # noqa: E731
_AT = {"design": {"advanced": {"disable_desktop_styles_at": "tablet_landscape"}}}


ELEMENT = {
    "type": "menu",
    "v": 2,
    "label": "Menu Builder",
    "category": "site_menu",
    "icon": "menu",
    "container": True,
    "children": ["menu_link", "menu_dropdown", "menu_custom_dropdown", "menu_custom_area", "menu_button"],
    "default_children": [
        {"type": "menu_link", "props": {"content": {"content": {"text": "Home", "link": _LINK("/")}}}},
        {
            "type": "menu_link",
            "props": {"content": {"content": {"text": "Meetings", "link": _LINK("/meetings")}}},
        },
        {
            "type": "menu_link",
            "props": {"content": {"content": {"text": "Events", "link": _LINK("/events")}}},
        },
        {
            "type": "menu_link",
            "props": {"content": {"content": {"text": "Announcements", "link": _LINK("/announcements")}}},
        },
    ],
    "fixtures": "FIXTURES",
}

_ICON = {"svg": '<path d="M6 9l6 6 6-6"/>', "kind": "stroke"}
_TYPO = {"color": "#123456", "color_hover": "#ff0000", "typography": {"size": "15px", "weight": "600"}}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {"accessibility": {"attributes": [{"name": "aria-label", "value": "Main & more"}]}}
            },
            "design": {
                "desktop_menu": {
                    "links": {
                        "typography": _TYPO,
                        "effect": {
                            "effect_type": "underline",
                            "effect_direction": "left",
                            "thickness": "3px",
                            "color": "#f00",
                        },
                        "active": {
                            "effect_type": "background",
                            "color": "#eee",
                            "text_color": "#000",
                            "radius": "4px",
                        },
                        "size": {"padding": {"top": "10px", "bottom": "10px"}},
                        "space_between": {"@base": "8px", "@tablet_landscape": "4px"},
                        "dropdown_arrows": {
                            "color": "#333",
                            "color_hover": "#000",
                            "size": "12px",
                            "open_rotation": "180deg",
                            "custom_arrow": _ICON,
                        },
                    },
                    "dropdowns": {
                        "wrapper": {
                            "background": "#fafafa",
                            "placement": "center",
                            "width": 600,
                            "animation": "stripe",
                            "transition_duration": "200ms",
                            "offset": "10px",
                            "padding": {"padding": {"top": "20px", "left": "20px"}},
                            "borders": {
                                "radius": "12px",
                                "shadow": [{"x": 0, "y": 4, "blur": 8, "color": "#0003"}],
                            },
                        },
                        "links": {
                            "title": _TYPO,
                            "hover_background": "#eee",
                            "radius": "6px",
                            "padding": {"padding": {"top": "6px"}},
                            "spacing": {"after_graphic": "8px", "between_links": "4px"},
                            "graphic": {"size": "20px", "icon": "#f00", "radius": {"tl": "2px"}},
                        },
                        "columns": {
                            "title": {"color": "#999"},
                            "gap_between_columns": "40px",
                            "stack_vertically": True,
                        },
                        "additional_section": {
                            "background": "#f0f0f0",
                            "stack_horizontally": True,
                            "width": "300px",
                        },
                        "open_dropdowns_on_click": True,
                    },
                    "transition_duration": "250ms",
                },
                "mobile_menu": {
                    "show_at": "phone_landscape",
                    "mode": "offcanvas",
                    "offcanvas_position": "right",
                    "offcanvas_width": "320px",
                    "vertically_align_center": True,
                    "background": "#fff",
                    "top_bar": {
                        "logo": {"url": "/media/logo.png", "alt": "Logo"},
                        "logo_width": "90px",
                        "logo_on_right": True,
                        "logo_url": "/",
                        "logo_alt": {"alt": "custom", "custom_alt": "Home"},
                        "close_button": {"color": "#000", "size": "24px"},
                    },
                    "links": {
                        "background": "#fff",
                        "border": "#ddd",
                        "typography": {"level_1": {"color": "#111"}},
                        "padding": {"level_1": {"top": "14px", "bottom": "14px"}},
                        "active": {"color": "#f00"},
                        "remove_column_titles": True,
                        "dropdown_arrows": {"disable": True},
                        "horizontally_center_links": True,
                    },
                    "toggle": {
                        "icon": "#000",
                        "icon_hover": "#333",
                        "wrapper": "#eee",
                        "animation": "spin",
                        "wrapper_radius": "4px",
                        "wrapper_padding": {"padding": {"top": "6px"}},
                        "custom_icon": {"bar_width": "28px", "bar_height": "3px"},
                    },
                },
                "spacing": {"margin_top": "4px", "margin_bottom": {"@base": "8px", "@phone_portrait": "2px"}},
            },
        },
        "children": [
            {
                "type": "menu_link",
                "props": {"content": {"content": {"text": "About", "link": _LINK("/about"), "tag": "h3"}}},
            },
            {
                "type": "menu_dropdown",
                "props": {
                    "content": {
                        "content": {
                            "text": "Products",
                            "link": _LINK("/products"),
                            "show_another_section": True,
                            "columns": [
                                {
                                    "title": "Main",
                                    "links": [
                                        {
                                            "text": "One",
                                            "description": "First & best",
                                            "url": _LINK("/one"),
                                            "icon_or_image": "icon",
                                            "icon": _ICON,
                                            "advanced": {"graphic": {"background": "#eee", "size": "18px"}},
                                        },
                                        {
                                            "text": "Two",
                                            "url": _LINK("/two"),
                                            "icon_or_image": "image",
                                            "image": {"url": "/media/two.png", "alt": "Two"},
                                        },
                                    ],
                                }
                            ],
                            "columns_2": [{"links": [{"text": "Extra"}]}],
                        }
                    },
                    **_AT,
                },
            },
            {
                "type": "menu_button",
                "props": {
                    "content": {"content": {"text": "Sign up", "link": _LINK("/join")}},
                    "design": {"button": {"style": "secondary"}},
                },
            },
        ],
    },
    {
        "props": {
            "content": {
                "content": {
                    "legacy_links": [
                        {"label": "Home", "link": _LINK("/home")},
                        {
                            "label": "Services",
                            "children": [
                                {"label": "Design", "link": _LINK("/design"), "description": "Brands & sites"}
                            ],
                        },
                        {"label": "Blog", "link": {"type": "url", "url": "/blog", "new_tab": True}},
                    ]
                }
            },
            "design": {
                "desktop_menu": {
                    "vertical": True,
                    "vertical_mode": "accordion",
                    "vertical_alignment": "center",
                },
                "mobile_menu": {
                    "show_at": "base",
                    "mode": "fullscreen",
                    "top_bar": {"close_button": {"disable": True}},
                },
            },
        }
    },
    {
        "props": {
            "design": {
                "desktop_menu": {
                    "vertical": True,
                    "vertical_mode": "side",
                    "dropdowns": {"wrapper": {"placement": "full-width", "disable_caret": True}},
                },
                "mobile_menu": {"show_at": "", "links": {"no_border": True}},
            }
        },
        "children": [{"type": "menu_link", "props": {"content": {"content": {"text": "Only"}}}}],
    },
]


# ———— Menus saved before the Menu Builder ————

_OLD_DEFAULTS = {
    "items": [
        {"label": "Home", "link": _LINK("/")},
        {"label": "About", "link": _LINK("/about")},
        {
            "label": "Services",
            "link": _LINK("/services"),
            "children": [
                {"label": "Design", "link": _LINK("/services/design")},
                {"label": "Development", "link": _LINK("/services/development")},
                {"label": "Support", "link": _LINK("/services/support")},
            ],
        },
        {"label": "Blog", "link": _LINK("/blog")},
        {"label": "Contact", "link": _LINK("/contact")},
    ],
    "menu_label": "Main",
    "collapse_at": "tablet_portrait",
    "mobile_style": "offcanvas",
    "offcanvas_side": "right",
    "dropdown_animation": "slide",
    "hover_style": "slide",
    "item_gap": "28px",
    "menu_align": "flex-start",
    "link_typography": {"size": "15px", "weight": "500"},
    "link_color": "var(--hw-color-heading)",
    "link_color:hover": "var(--hw-color-primary)",
    "current_color": "var(--hw-color-primary)",
    "link_padding": {"top": "8px", "bottom": "8px"},
    "underline_color": "var(--hw-color-primary)",
    "underline_thickness": "2px",
    "submenu_icon_size": "14px",
    "dropdown_width": "220px",
    "dropdown_background": {"type": "color", "color": "var(--hw-color-background)"},
    "dropdown_border": {
        "top": "1px",
        "right": "1px",
        "bottom": "1px",
        "left": "1px",
        "style": "solid",
        "color": "var(--hw-color-border)",
    },
    "dropdown_radius": {"tl": "10px", "tr": "10px", "br": "10px", "bl": "10px"},
    "dropdown_shadow": [{"x": 0, "y": 16, "blur": 40, "spread": -12, "color": "rgba(15, 23, 42, 0.25)"}],
    "dropdown_padding": {"top": "8px", "right": "8px", "bottom": "8px", "left": "8px"},
    "dropdown_offset": "8px",
    "sublink_typography": {"size": "14px", "weight": "500"},
    "sublink_color": "var(--hw-color-text)",
    "sublink_color:hover": "var(--hw-color-heading)",
    "sublink_hover_background": "var(--hw-color-alternate)",
    "sublink_padding": {"top": "8px", "right": "12px", "bottom": "8px", "left": "12px"},
    "sublink_radius": "6px",
    "toggle_color": "var(--hw-color-heading)",
    "toggle_size": "26px",
    "panel_background": "var(--hw-color-background)",
    "panel_width": "320px",
    "panel_divider": "var(--hw-color-border)",
}
_OLD_KEYS = set(_OLD_DEFAULTS) | {
    "items",
    "toggle_icon",
    "close_icon",
    "submenu_icon",
    "toggle_label",
    "mega_width",
    "mega_padding",
    "panel_padding",
    "backdrop_color",
    "description_typography",
}
_ANIMATION = {"none": "none", "fade": "fade", "slide": "fade", "scale": "scale-down"}
_HOVER = {
    "underline": ("underline", "none"),
    "slide": ("underline", "left"),
    "center": ("underline", "center"),
    "fade": ("underline", "none"),
}
_DEFAULT_ICONS = {"toggle_icon": "menu", "close_icon": "x", "submenu_icon": "chevron-down"}


def _number(v):
    try:
        return int(float(str(v).replace("px", "").strip()))
    except (TypeError, ValueError):
        return None


def _custom_icon(v, key):
    if not isinstance(v, dict) or not (v.get("svg") or v.get("url")) or v.get("name") == _DEFAULT_ICONS[key]:
        return None
    return {k: v[k] for k in ("svg", "kind", "url", "name") if v.get(k)}


def UPGRADE(p: dict) -> dict:
    """A menu saved with its links in a list and flat settings."""
    if p and not any(k in _OLD_KEYS for k in p):
        return T.upgrade_common(p)
    p = {**_OLD_DEFAULTS, **p}
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    d, m = "design.desktop_menu.", "design.mobile_menu."
    items = p.pop("items", None)
    put(
        "content.content.legacy_links",
        [i for i in items if isinstance(i, dict)] if isinstance(items, list) else None,
    )
    label = p.pop("menu_label", None)
    if label:
        put("content.content.accessibility.attributes", [{"name": "aria-label", "value": label}])
    at = p.pop("collapse_at", None)
    put(m + "show_at", {"never": None, "always": "base"}.get(at, at))
    put(m + "mode", "offcanvas" if p.pop("mobile_style", None) == "offcanvas" else "default")
    put(m + "offcanvas_position", p.pop("offcanvas_side", None))
    put(d + "dropdowns.wrapper.animation", _ANIMATION.get(p.pop("dropdown_animation", None) or ""))
    hover = _HOVER.get(p.pop("hover_style", None) or "")
    if hover:
        put(d + "links.effect.effect_type", hover[0])
        put(d + "links.effect.effect_direction", hover[1])
    put(d + "links.effect.color", p.pop("underline_color", None))
    put(d + "links.effect.thickness", p.pop("underline_thickness", None))
    put(m + "toggle.custom_icon.open_icon", _custom_icon(p.pop("toggle_icon", None), "toggle_icon"))
    put(m + "toggle.custom_icon.close_icon", _custom_icon(p.pop("close_icon", None), "close_icon"))
    put(d + "links.dropdown_arrows.custom_arrow", _custom_icon(p.pop("submenu_icon", None), "submenu_icon"))
    put(d + "links.dropdown_arrows.size", p.pop("submenu_icon_size", None))
    put(d + "links.space_between", p.pop("item_gap", None))
    put(d + "links.typography.typography", p.pop("link_typography", None))
    put(d + "links.typography.color", p.pop("link_color", None))
    put(d + "links.typography.color_hover", p.pop("link_color:hover", None))
    put(d + "links.active.text_color", p.pop("current_color", None))
    pad = p.pop("link_padding", None)
    if isinstance(pad, dict) and not T._responsive(pad):
        pad = {s: pad.get(s) or "0px" for s in ("top", "right", "bottom", "left")}
    put(d + "links.size.padding", pad)
    width = _number(p.pop("dropdown_width", None))
    put(d + "dropdowns.wrapper.width", width + 40 if width else None)
    put(d + "dropdowns.wrapper.offset", p.pop("dropdown_offset", None))
    bg = p.pop("dropdown_background", None)
    put(d + "dropdowns.wrapper.background", bg.get("color") if isinstance(bg, dict) else bg)
    put(d + "dropdowns.wrapper.borders.border", T._map_resp(p.pop("dropdown_border", None), T._v1_border))
    put(d + "dropdowns.wrapper.borders.radius", p.pop("dropdown_radius", None))
    put(d + "dropdowns.wrapper.borders.shadow", p.pop("dropdown_shadow", None))
    put(d + "dropdowns.wrapper.padding.padding", p.pop("dropdown_padding", None))
    put(d + "dropdowns.links.title.typography", p.pop("sublink_typography", None))
    put(d + "dropdowns.links.title.color", p.pop("sublink_color", None))
    put(d + "dropdowns.links.title.color_hover", p.pop("sublink_color:hover", None))
    put(d + "dropdowns.links.hover_background", p.pop("sublink_hover_background", None))
    put(d + "dropdowns.links.padding.padding", p.pop("sublink_padding", None))
    put(d + "dropdowns.links.radius", p.pop("sublink_radius", None))
    put(d + "dropdowns.links.description.typography", p.pop("description_typography", None))
    put(m + "toggle.icon", p.pop("toggle_color", None))
    put(m + "toggle.custom_icon.bar_width", p.pop("toggle_size", None))
    put(m + "background", p.pop("panel_background", None))
    put(m + "offcanvas_width", p.pop("panel_width", None))
    put(m + "links.border", p.pop("panel_divider", None))
    align = p.pop("menu_align", None)
    for k in ("toggle_label", "mega_width", "mega_padding", "panel_padding", "backdrop_color"):
        p.pop(k, None)
    rest = T.upgrade_common(p)
    flat = align.get("@base") if T._responsive(align) else align
    if flat in ("center", "flex-end"):
        put("settings.advanced.wrapper.layout.display", "flex")
        put("settings.advanced.wrapper.layout.justify_content", flat)
    if rest.get("settings"):
        out = T.merge(out, {"settings": rest.pop("settings")})
    return out


def RENDER(node, p, doc_id, ctx):
    mega = []
    legacy = T.get_path(p, "content.content.legacy_links")
    if not node.get("children") and isinstance(legacy, list):
        mega = [
            M.global_block(it.get("mega"), ctx) if isinstance(it, dict) and it.get("mega") else Markup("")
            for it in legacy
        ]
    return M.render("menu", node, p, doc_id, ctx, container=True, legacy_mega=mega)


def UPGRADE_NODE(node: dict) -> dict:
    """An old menu's link list as Menu Link and Menu Dropdown children, as
    Breakdance's menu holds them. Lists with global-block mega menus stay a
    list (the menu still shows it)."""
    from .. import render as R

    props = node.get("props") or {}
    legacy = T.get_path(props, "content.content.legacy_links")
    if node.get("children") or not isinstance(legacy, list) or not legacy:
        return node
    if any(isinstance(it, dict) and it.get("mega") for it in legacy):
        return node
    kids = []
    for it in legacy:
        if not isinstance(it, dict):
            continue
        content: dict = {"text": it.get("label") or "Link"}
        if it.get("link"):
            content["link"] = it["link"]
        subs = [c for c in it.get("children") or [] if isinstance(c, dict)]
        if subs:
            links = []
            for c in subs:
                lk = {"text": c.get("label") or "Link"}
                if c.get("link"):
                    lk["url"] = c["link"]
                if c.get("description"):
                    lk["description"] = c["description"]
                links.append(lk)
            content["columns"] = [{"links": links}]
            kids.append(
                {
                    "id": R.new_id(),
                    "type": "menu_dropdown",
                    "props": {"content": {"content": content}},
                    "children": [],
                }
            )
        else:
            kids.append(
                {
                    "id": R.new_id(),
                    "type": "menu_link",
                    "props": {"content": {"content": content}},
                    "children": [],
                }
            )
    props = json.loads(json.dumps(props))
    T.set_path(props, "content.content.legacy_links", None)
    return {**node, "props": props, "children": kids}
