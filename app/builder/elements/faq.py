"""Frequently Asked Questions: Breakdance's FAQ, questions and rich text
answers (each with an optional button) in one list, opened like an
accordion by static/site/components/faq.js. Hyprweb adds FAQ Schema, the
FAQPage structured data its accordion offers too."""

_PLUS = {"name": "lucide:plus", "svg": '<path d="M5 12h14"/><path d="M12 5v14"/>', "kind": "stroke"}
_MINUS = {"name": "lucide:minus", "svg": '<path d="M5 12h14"/>', "kind": "stroke"}

ELEMENT = {
    "type": "faq",
    "v": 2,
    "label": "FAQ",
    "category": "ts_site",
    "order": 31,
    "icon": "message-circle",
    "fixtures": [
        {
            "props": {
                "content": {
                    "settings": {
                        "items": [
                            {
                                "question": "Is it </script> safe & sound?",
                                "answer": "<p>Yes &amp; <em>no</em> &lt;b&gt;</p>",
                                "button": {"text": "Read more", "link": {"type": "url", "url": "/more"}},
                            },
                            {"question": "Two", "answer": ""},
                        ],
                        "accordion": True,
                        "first_tab_opened": True,
                        "faq_schema": True,
                    }
                },
                "design": {
                    "wrapper": {"width": {"@base": "700px", "@phone_portrait": "100%"}, "background": "#fff"},
                    "item": {
                        "horizontal_padding": {"@base": "20px"},
                        "vertical_padding": "12px",
                        "button": {
                            "style": "custom",
                            "custom": {"background": "#000", "typography": {"color": "#fff"}},
                        },
                        "icon": {
                            "icon": _PLUS,
                            "active_icon": _MINUS,
                            "size": "18px",
                            "color": "#888",
                            "active_color": "#06c",
                        },
                        "background": "#fafafa",
                        "active_background": "#eef",
                        "below_title": "8px",
                        "above_button": "12px",
                        "after_item": {"@base": "10px"},
                        "transition_duration": "200ms",
                    },
                    "typography": {
                        "title_tag": "h4",
                        "title": {"color": "#111", "typography": {"size": "18px"}},
                        "active_title": "#06c",
                        "content": {"color": "#444", "text_align": "left"},
                    },
                    "borders": {"border_color": "#ddd", "border_width": "1px", "border_radius": "8px"},
                    "spacing": {"margin_top": "10px", "margin_bottom": "20px"},
                },
            }
        },
        {
            "props": {
                "content": {"settings": {"items": [{"question": "Q", "answer": "<p>A</p>"}]}},
                "design": {
                    "item": {"icon": {"icon": _PLUS}},
                    "borders": {"below_only": True},
                    "typography": {"title_tag": "nope"},
                },
            }
        },
        {"props": {"content": {"settings": {"items": [{"question": "Q"}]}}}},
    ],
}
