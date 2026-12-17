"""Menu Button: a button in the Menu Builder (Breakdance's Menu Button, the
Button element in a list item)."""

from . import _menu as M

ELEMENT = {
    "type": "menu_button",
    "v": 2,
    "label": "Menu Button",
    "category": "site_menu",
    "icon": "mouse-pointer-click",
    "parent": ["menu"],
    "inline": {"key": "content.content.text", "mode": "plain", "selector": ".hw-btn__text"},
    "fixtures": [
        {
            "props": {
                "content": {"content": {"text": "Join", "link": {"type": "url", "url": "/join"}}},
                "design": {
                    "button": {
                        "style": "custom",
                        "custom": {
                            "background": "#111",
                            "background_hover": "#333",
                            "corners": "round",
                            "typography": {"color": "#fff"},
                            "size": {"size": "small", "full_width_at": "phone_landscape"},
                        },
                    },
                    "spacing": {"margin_top": "4px"},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"text": "More"}},
                "design": {
                    "button": {
                        "style": "text",
                        "text": {"fancy_underline": "style-1", "arrow": {"arrow": "arrow-2"}},
                    }
                },
            }
        },
    ],
}


def RENDER(node, p, doc_id, ctx):
    return M.render("menu_button", node, p, doc_id, ctx)
