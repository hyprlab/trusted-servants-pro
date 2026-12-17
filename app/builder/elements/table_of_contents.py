"""Table Of Contents: Breakdance's Table Of Contents, a list of the page's
headings (the chosen levels, inside the Container Selector's element) that
marks the one being read, with a header that can fold it away. Breakdance
uses tocbot; Hyprweb builds the list with
static/site/components/table_of_contents.js. The builder shows an example."""

from .. import tree as T

ELEMENT = {
    "type": "table_of_contents",
    "v": 2,
    "label": "Table Of Contents",
    "category": "blocks",
    "icon": "table-of-contents",
    "fixtures": [
        {
            "props": {
                "content": {
                    "table": {
                        "included_headings": {"h1": True, "h2": True, "h5": False},
                        "title": "On <this> page",
                        "title_tag": "div",
                        "advanced": {"ignore_selectors": ".skip", "container_selector": "article"},
                    }
                },
                "design": {
                    "container": {
                        "width": {"@base": "320px", "@phone_portrait": "100%"},
                        "content_alignment": "right",
                        "background": "#f8f8f8",
                        "padding": {"padding": {"top": "16px", "bottom": "16px"}},
                        "borders": {"radius": {"all": "8px"}},
                    },
                    "header": {
                        "background": "#eee",
                        "typography": {"color": "#111", "typography": {"size": "18px"}},
                        "padding": {"padding": {"top": "10px", "bottom": "10px"}},
                        "accordion": True,
                        "icon": {
                            "icon": {"svg": '<path d="m6 9 6 6 6-6"/>', "kind": "stroke"},
                            "active_icon": {"svg": '<path d="m18 15-6-6-6 6"/>', "kind": "stroke"},
                            "size": "18px",
                            "color": "#666",
                        },
                    },
                    "list": {
                        "scroll_offset": "80px",
                        "heading_offset": "40px",
                        "collapse": True,
                        "style": "decimal",
                        "bar": {"background": "#ddd", "active": "#06c", "width": {"@base": "4px"}},
                        "indent": {"@base": "20px", "@phone_portrait": "10px"},
                        "between_items": 2,
                        "typography": {
                            "color": "#555",
                            "color_hover": "#000",
                            "typography": {"size": "15px"},
                        },
                        "active_typography": {"color": "#06c", "weight": "700", "size": "16px"},
                    },
                    "spacing": {"below_header": "12px", "wrapper": {"margin_top": "10px"}},
                },
            }
        },
        {"props": {"content": {"table": {"title": ""}}, "design": {"header": {"disable": True}}}},
        {"props": {}},
    ],
}


_LEVEL_SETS = {
    "h2": ["h2"],
    "h2,h3": ["h2", "h3"],
    "h2,h3,h4": ["h2", "h3", "h4"],
    "h1,h2,h3": ["h1", "h2", "h3"],
}


def UPGRADE(p: dict) -> dict:
    """Tables of contents saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    title = p.pop("title", "On this page")
    put("content.table.title", title)
    put("content.table.title_tag", "div")
    levels = _LEVEL_SETS.get(p.pop("levels", None) or "h2,h3", ["h2", "h3"])
    put("content.table.included_headings", {h: True for h in levels})
    put("content.table.advanced.container_selector", p.pop("source", None) or ".hw-main")
    put("content.table.advanced.ignore_selectors", ".toc-ignore")
    if p.pop("numbered", None):
        put("design.list.style", "decimal")
    p.pop("smooth", None)
    p.pop("highlight", None)
    offset = p.pop("scroll_offset", 24)
    if offset not in (None, ""):
        put("design.list.scroll_offset", f"{offset}px" if isinstance(offset, (int, float)) else offset)
    put(
        "design.header.typography.typography",
        p.pop("title_typography", None)
        or {"size": "0.875rem", "weight": "700", "transform": "uppercase", "letter_spacing": "0.06em"},
    )
    put("design.header.typography.color", "var(--hw-color-heading)")
    put("design.spacing.below_header", p.pop("title_gap", None) or "12px")
    put(
        "design.list.typography.typography",
        p.pop("link_typography", None) or {"size": "0.9375rem", "line_height": "1.5"},
    )
    put("design.list.typography.color", p.pop("link_color", None) or "var(--hw-color-text)")
    put("design.list.typography.color_hover", p.pop("link_color:hover", None) or "var(--hw-color-primary)")
    active = p.pop("active_color", None) or "var(--hw-color-primary)"
    put("design.list.active_typography.color", active)
    put("design.list.bar.active", active)
    put("design.list.bar.width", "0px")
    p.pop("item_gap", None)
    put("design.list.indent", p.pop("indent", None) or "1em")
    padding = p.pop("padding", None) or {"top": "20px", "right": "24px", "bottom": "20px", "left": "24px"}
    put("design.container.padding.padding", padding)
    put("design.header.padding.padding", {**padding, "bottom": "0px"} if isinstance(padding, dict) else None)
    bg = p.pop("background", None) or {"type": "color", "color": "var(--hw-color-alternate)"}
    put("design.container.background", bg.get("color") if isinstance(bg, dict) else bg)
    put("design.container.borders.radius", p.pop("radius", None) or "10px")
    p = T.upgrade_common(p)
    if p.get("settings"):
        out = T.merge(out, {"settings": p.pop("settings")})
    return out
