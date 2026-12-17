"""Basic Slider: Breakdance's Basic Slider, slides made from a list (a
background, a title, text and a button each) on the slider atom
(_swiper.css, _swiper.html, static/site/components/slider.js)."""

ELEMENT = {
    "type": "basic_slider",
    "v": 2,
    "label": "Basic Slider",
    "category": "blocks",
    "icon": "gallery-horizontal-end",
    "fixtures": "FIXTURES",
}

_SLIDES = [
    {
        "title": "One & <two>",
        "text": "<p>Some <strong>rich</strong> text.</p>",
        "background": {
            "image": {"url": "/media/a.jpg", "alt": "A", "width": 1200, "height": 800},
            "lazy_load": True,
            "size": "large",
            "alt": "Custom alt",
            "overlay": "rgba(0,0,0,.4)",
            "color": "#123456",
        },
        "button": {"text": "Read more", "link": {"type": "url", "url": "/more"}},
    },
    {
        "title": "Two",
        "background": {
            "color": {"value": "linear-gradient(red, blue)"},
            "overlay": {"value": "linear-gradient(#0000, #000)"},
            "image": {"url": "/media/b.jpg"},
        },
        "button": {"text": "Go"},
    },
    {"text": "<p>No title</p>"},
]
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {"content": {"slides": _SLIDES, "title_html_tag": "H1"}},
            "design": {
                "size": {
                    "width": {"@base": "80%", "@phone_portrait": "100%"},
                    "height": "custom",
                    "custom_height": {"@base": "500px", "@phone_portrait": "300px"},
                },
                "slider": {
                    "settings": {"effect": "flip", "autoplay": "enabled"},
                    "arrows": {"overlay": True, "color": "#000"},
                    "pagination": {"type": "bullets", "overlay": True, "bullets": {"color": "#000"}},
                },
                "slide": {
                    "align_children": "left",
                    "vertical_align_children": "bottom",
                    "padding": {"padding": {"@base": {"top": "20px", "left": "20px"}}},
                    "content_width": {"@base": "600px", "@tablet_portrait": "100%"},
                },
                "typography": {
                    "title": {
                        "color": "#fff",
                        "text_align": "center",
                        "typography": {"size": "40px", "weight": "700"},
                    },
                    "text": {
                        "color": {"@base": "#eee", "@phone_portrait": "#ddd"},
                        "effects": {"stroke_width": "1px", "stroke_color": "#000"},
                    },
                },
                "button": {
                    "style": "custom",
                    "custom": {
                        "background": "#fff",
                        "background_hover": "#000",
                        "typography": {"color": "#000"},
                    },
                },
                "spacing": {
                    "after_title": "10px",
                    "after_text": {"@base": "20px", "@phone_portrait": "8px"},
                    "container": {"margin_top": "12px", "margin_bottom": "24px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"slides": _SLIDES[:1]}},
            "design": {
                "size": {"height": "viewport"},
                "slide": {"align_children": "right", "vertical_align_children": "top"},
                "button": {"style": "text", "text": {"arrow": {"arrow": "arrow-2"}}},
                "slider": {"pagination": {"type": "fraction"}},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"slides": _SLIDES[1:], "title_html_tag": "div"}},
            "design": {
                "slide": {"align_children": "center", "vertical_align_children": "middle"},
                "button": {"style": "secondary"},
            },
        }
    },
]
