"""Heading: Breakdance's Heading, a line of text in an h1 to h6 tag."""

from ._upgrade_b import Out, link_color_css, start

ELEMENT = {
    "type": "heading",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Heading",
    "category": "ts_content",
    "order": 13,
    "icon": "heading",
    "inline": {"key": "content.content.text", "mode": "inline"},
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "A <em>title</em> & more", "tags": "h3"}},
                "design": {
                    "typography": {
                        "color": {"@base": "#123", "@phone_portrait": "#456"},
                        "text_align": {"@base": "center", "@tablet_portrait": "left"},
                        "typography": {
                            "@base": {"size": "48px", "weight": "800"},
                            "@phone_portrait": {"size": "32px"},
                        },
                        "effects": {
                            "stroke_width": "1px",
                            "stroke_color": "#f00",
                            "fill": "gradient",
                            "gradient": {"value": "linear-gradient(red, blue)"},
                            "text_shadow": [{"x": 1, "y": 2, "blur": 3, "color": "#000"}],
                        },
                    },
                    "size": {"width": {"@base": "600px", "@phone_portrait": "100%"}},
                    "spacing": {
                        "margin_top": "10px",
                        "margin_bottom": {"@base": "20px", "@tablet_landscape": "8px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {
                        "text": "Linked",
                        "tags": "p",
                        "link": {"type": "url", "url": "/x", "new_tab": True},
                    }
                },
                "design": {
                    "typography": {
                        "effects": {
                            "fill": "image",
                            "image": {"url": "/m/a.jpg"},
                            "image_size": "custom",
                            "image_width": "20px",
                            "image_height": "30px",
                            "image_repeat": "repeat-x",
                            "image_position": "custom",
                            "image_top": "1px",
                            "image_left": "2px",
                        }
                    }
                },
            }
        },
    ],
}

TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "span"}


def UPGRADE(p: dict) -> dict:
    """Headings saved before Hyprweb took Breakdance's settings. A link
    stays (Breakdance's heading has none: its own link is kept as is)."""
    rest = start(p, {"text": "Write a heading", "tag": "h2"})
    out = Out()
    out.put("content.content.text", rest.pop("text", None))
    tag = rest.pop("tag", None)
    out.put("content.content.tags", tag if tag in TAGS else "h2")
    out.put("content.content.link", rest.pop("link", None))
    out.typo(
        "design.typography",
        rest.pop("typography", None),
        rest.pop("typography:hover", None),
        hover_section="settings.advanced.wrapper_hover.typography",
    )
    out.put("design.typography.text_align", rest.pop("align", None))
    out.typo_key("design.typography.typography", "wrap", rest.pop("text_wrap", None))
    link_color_css(rest, out)
    return out.finish(rest)
