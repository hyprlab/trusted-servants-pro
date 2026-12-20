"""Code Block: Breakdance's Code Block, HTML, CSS and JavaScript of the
owner's own. Breakdance's PHP has no counterpart: the code is HTML."""

from ._upgrade_b import Out

ELEMENT = {
    "type": "code_block",
    "v": 2,
    "label": "Code Block",
    "category": "ts_content",
    "order": 22,
    "icon": "code-xml",
    "tag_options": [
        "div",
        "span",
        "p",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "footer",
        "nav",
        "aside",
    ],
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "php_code": '<div class="x">Hi & <b>bye</b></div>',
                        "css_code": "%%SELECTOR%% .x{color:red}\n@media (max-width: 600px) { %%SELECTOR%% .x { color: blue; } }",
                        "javascript_code": "console.log('a < b && c')",
                        "builder_label": "My <code>",
                    }
                },
                "design": {
                    "wrapper": {
                        "width": {"@base": "600px", "@phone_portrait": "100%"},
                        "background": "#f5f5f5",
                        "borders": {"radius": "8px"},
                        "padding": {"padding": {"top": "10px", "bottom": "10px"}},
                    },
                    "layout_v2": {
                        "layout": "horizontal",
                        "h_align": "space-between",
                        "h_vertical_align": "center",
                        "h_gap": "12px",
                        "h_vertical_at": "phone_landscape",
                        "h_alignment_when_vertical": "flex-start",
                    },
                    "typography": {
                        "color": "#333",
                        "text_align": "center",
                        "typography": {"family": "monospace"},
                    },
                    "spacing": {"margin_bottom": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "php_code": "<p>A</p>",
                        "disable_builder_label": True,
                        "execute_javascript": 1700000000000,
                        "javascript_code": "1",
                    }
                },
                "design": {
                    "layout_v2": {
                        "layout": "grid",
                        "g_items_per_row": {"@base": 3, "@phone_portrait": 1},
                        "g_space_between_items": "10px",
                        "advanced": {"item_vertical_alignment": "center"},
                    }
                },
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "grid",
                        "a_g_grid_template": "auto / 1fr 2fr",
                        "a_g_gap": "4px",
                        "a_g_grid_auto_flow": "row dense",
                    }
                }
            }
        },
        {"props": {"design": {"layout_v2": {"layout": "vertical", "v_align": "center", "v_gap": "8px"}}}},
        {
            "props": {
                "design": {
                    "layout": {
                        "align": "right",
                        "gap": "5px",
                        "horizontal": {"vertical_at": "tablet_portrait"},
                    }
                }
            }
        },
        {
            "props": {
                "design": {
                    "layout_v2": {
                        "layout": "advanced",
                        "a_display": "flex",
                        "a_f_flex_direction": "row",
                        "a_f_flex_wrap": "wrap",
                        "a_f_gap": "6px",
                    }
                }
            }
        },
    ],
}


def UPGRADE(p: dict) -> dict:
    """Code saved before Hyprweb took Breakdance's settings."""
    rest = dict(p)
    out = Out()
    out.put("content.content.php_code", rest.pop("html", None))
    out.put("content.content.css_code", rest.pop("css", None))
    out.put("content.content.javascript_code", rest.pop("js", None))
    return out.finish(rest)
