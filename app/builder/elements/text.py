"""Text: Breakdance's Text, a block of text; its tag is set under Settings."""

from ._upgrade_b import Out, link_color_css, start

ELEMENT = {
    "type": "text",
    "v": 2,
    # TS Pro: drawn as its block was, styled by the site theme (render.is_theme),
    # and drawn by the server in the canvas too.
    "theme": True,
    "ssr": True,
    "label": "Text",
    "category": "ts_content",
    "order": 14,
    "icon": "type",
    "inline": {"key": "content.content.text", "mode": "inline"},
    "tag_options": ["div", "span", "p", "figcaption"],
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "Some <strong>bold</strong> & plain text"}},
                "design": {
                    "size": {"width": {"@base": "500px", "@phone_landscape": "100%"}},
                    "typography": {
                        "color": "#333",
                        "text_align": "justify",
                        "typography": {"size": "18px", "line_height": "1.7"},
                        "effects": {"stroke_width": {"@base": "1px", "@tablet_portrait": "0px"}},
                    },
                    "spacing": {"margin_top": "4px"},
                },
                "settings": {"advanced": {"tag": "p"}},
            }
        },
        {
            "props": {
                "content": {"content": {"text": "Caption"}},
                "settings": {"advanced": {"tag": "figcaption"}},
            }
        },
    ],
}

TAGS = {"div", "span", "p", "figcaption", "blockquote", "address", "small"}


def UPGRADE(p: dict) -> dict:
    """Text saved before Hyprweb took Breakdance's settings."""
    rest = start(p, {"text": "Write something here. Double-click to edit the text where it is.", "tag": "p"})
    out = Out()
    out.put("content.content.text", rest.pop("text", None))
    tag = rest.pop("tag", None)
    out.put("settings.advanced.tag", tag if tag in TAGS else "p")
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
