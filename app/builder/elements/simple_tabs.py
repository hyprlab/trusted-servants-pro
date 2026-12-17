"""Tabs: Breakdance's Tabs, tabs whose titles and rich text contents are
all in one list. The tab list is the tabs atom (_tabs.html, _tabs.css),
opened by static/site/components/tabs.js."""

ELEMENT = {
    "type": "simple_tabs",
    "v": 2,
    "label": "Tabs",
    "category": "blocks",
    "icon": "app-window",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "tabs": [
                            {
                                "title": "One & two",
                                "content": "<p>First <strong>body</strong></p>",
                                "icon": {"svg": '<path d="M5 12h14"/>', "kind": "stroke"},
                            },
                            {"title": "", "content": ""},
                            {"title": "Three", "content": "<ul><li>x</li></ul>"},
                        ],
                        "active_tab": 3,
                        "open_on_hover": True,
                    }
                },
                "design": {
                    "tabs": {
                        "vertical": True,
                        "horizontal_at": "phone_portrait",
                        "style": "pills",
                        "tabs_width": "200px",
                        "position_vertical": "left",
                        "pill_radius": "4px",
                        "text": {"typography": {"color": "#444"}, "active": "#fff", "hover": "#000"},
                        "background": {"active": "#06c", "hover": "#eee"},
                        "responsive": {"show_as_dropdown": True},
                    },
                    "content": {
                        "color": "#333",
                        "text_align": {"@base": "left", "@phone_portrait": "center"},
                        "typography": {"size": "16px", "line_height": "1.6"},
                    },
                    "size": {"width": {"@base": "800px", "@phone_portrait": "100%"}},
                    "spacing": {"wrapper": {"margin_top": "10px", "margin_bottom": "30px"}},
                },
            }
        },
        {
            "props": {
                "content": {"content": {"tabs": [{"title": "Only"}], "active_tab": 0}},
                "design": {"tabs": {"style": "bar", "position": "flex-start"}},
            }
        },
        {"props": {"content": {"content": {"tabs": []}}}},
    ],
}
