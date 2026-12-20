"""Menu Link: a link in the Menu Builder (Breakdance's Menu Link, a Text
Link in a list item), marked active on the page it points at."""

from . import _menu as M

ELEMENT = {
    "type": "menu_link",
    "v": 2,
    "label": "Menu Link",
    "category": "site_menu",
    "icon": "link",
    "parent": ["menu"],
    "inline": {"key": "content.content.text", "mode": "plain", "selector": ".hw-nav-link"},
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "text": "About & us",
                        "link": {"type": "url", "url": "/about", "new_tab": True},
                        "tag": "h4",
                    }
                }
            }
        },
        {"props": {"content": {"content": {"text": "", "tag": "bad"}}}},
    ],
}


def RENDER(node, p, doc_id, ctx):
    return M.render("menu_link", node, p, doc_id, ctx)
