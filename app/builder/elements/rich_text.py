"""Rich Text: Breakdance's Rich Text, formatted text with its own styles for
headings, paragraphs, links and lists."""

from ..csstpl import typography as typo_css
from ._upgrade_b import Out, link_color_css, split_typo, start

ELEMENT = {
    "type": "rich_text",
    "v": 2,
    "label": "Rich Text",
    "category": "basic",
    "icon": "pilcrow",
    "inline": {"key": "content.content.text", "mode": "rich"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "text": '<h2>Title</h2><p>Body &amp; <a href="/x">link</a></p>'
                        "<ul><li><p>One</p></li></ul>"
                    }
                },
                "design": {
                    "size": {"width": {"@base": "640px", "@phone_portrait": "100%"}},
                    "typography": {
                        "default": {"color": "#222", "text_align": "left", "typography": {"size": "17px"}},
                        "h1": {"color": "#111", "typography": {"size": "40px"}},
                        "h2": {
                            "typography": {"@base": {"size": "32px"}, "@phone_portrait": {"size": "26px"}}
                        },
                        "h3": {"color": "#333"},
                        "h4": {"typography": {"weight": "700"}},
                        "paragraph": {"typography": {"line_height": "1.8"}},
                        "link": {
                            "color": "blue",
                            "color_hover": "navy",
                            "typography": {"decoration": "none"},
                            "typography_hover": {"decoration": "underline"},
                            "effects": {"stroke_width": "1px", "stroke_width_hover": "2px"},
                        },
                        "list": {"color": "#555"},
                    },
                    "spacing": {
                        "wrapper": {"margin_top": "8px", "margin_bottom": "16px"},
                        "h1": {"margin_block_start": "0.5em", "margin_block_end": "0.25em"},
                        "h2": {"margin_block_start": "1em"},
                        "h3": {"margin_block_end": "4px"},
                        "h4": {"margin_block_start": "2px"},
                        "paragraph": {"margin_block_end": "1.2em"},
                        "list": {
                            "margin_block_start": "0",
                            "padding_inline_start": "1.5em",
                            "list_item_p": {"margin_block_end": "0.2em"},
                        },
                    },
                },
            }
        },
    ],
}

OLD_HTML = (
    "<p>Rich text holds paragraphs, <strong>bold</strong> and <em>italic</em> words, "
    "links, lists and headings.</p>"
)


def UPGRADE(p: dict) -> dict:
    """Rich text saved before Hyprweb took Breakdance's settings."""
    rest = start(p, {"html": OLD_HTML})
    out = Out()
    t = "design.typography."
    out.put("content.content.text", rest.pop("html", None))
    out.typo(t + "default", rest.pop("typography", None))
    out.put(t + "default.text_align", rest.pop("align", None))
    gap = rest.pop("paragraph_spacing", None)
    out.put("design.spacing.paragraph.margin_block_end", gap)
    out.put("design.spacing.list.margin_block_end", gap)
    if gap not in (None, ""):
        out.custom_css(f"%%SELECTOR%% > blockquote {{ margin-bottom: {gap}; }}")
    heading = rest.pop("heading_typography", None)
    for h in ("h1", "h2", "h3", "h4"):
        out.typo(t + h, heading)
    color, typo = split_typo(heading)
    if (
        isinstance(typo, dict)
        and not any(str(k).startswith("@") for k in typo)
        and isinstance(color, (str, type(None)))
    ):
        decls = typo_css({**typo, **({"color": color} if color else {})})
        if decls:
            out.custom_css(f"%%SELECTOR%% h5, %%SELECTOR%% h6 {{ {decls} }}")
    out.put(t + "link.color", rest.pop("link_color", None))
    out.put(t + "link.color_hover", rest.pop("link_color:hover", None))
    out.typo(t + "link", rest.pop("link_typography", None))
    out.put("design.spacing.list.padding_inline_start", rest.pop("list_indent", None))
    marker = rest.pop("marker_color", None)
    if isinstance(marker, str) and marker:
        out.custom_css(f"%%SELECTOR%% li::marker {{ color: {marker}; }}")
    link_color_css(rest, out)
    return out.finish(rest)
