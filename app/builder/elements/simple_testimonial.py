"""Simple Testimonial: Breakdance's Simple Testimonial, a quote between
quote marks with the author, the author's details and a photo (plain,
in an outlined circle or masked by a shape from static/site/masks)."""

ELEMENT = {
    "type": "simple_testimonial",
    "v": 2,
    "label": "Simple Testimonial",
    "category": "blocks",
    "icon": "quote",
    "fixtures": "FIXTURES",
}

_IMAGE = {"url": "/media/dana.jpg", "alt": "Dana", "width": 300, "height": 300}
ELEMENT["fixtures"] = [
    {
        "props": {
            "content": {
                "content": {
                    "image": _IMAGE,
                    "image_options": {"alt": "Dana <W>", "lazy_load": True},
                    "author": "Dana & co",
                    "author_info": "Owner",
                    "testimonial": "It's <fine>.",
                }
            },
            "design": {
                "layout": {
                    "width": {"@base": "600px", "@phone_portrait": "100%"},
                    "alignment": {"@base": "left", "@phone_portrait": "center"},
                    "image_position": "author",
                },
                "image": {
                    "style": "standard",
                    "size": {"@base": "100px", "@phone_portrait": "60px"},
                    "shape_outline": {
                        "shape": "rounded",
                        "border_radius": "12px",
                        "border_width": "2px",
                        "border_color": "#f00",
                    },
                    "shadow": [{"x": 0, "y": 4, "blur": 8, "color": "#0003"}],
                    "black_white": True,
                },
                "quotes": {
                    "style": "quotes-1",
                    "color": "#ccc",
                    "size": {"@base": "50px"},
                    "horizontal_offset": {"@base": "10px", "@phone_portrait": "0px"},
                    "vertical_offset": "8px",
                    "hide_below": "phone_landscape",
                },
                "typography": {
                    "testimonial": {"color": "#111", "typography": {"size": "24px"}},
                    "author": {"typography": {"weight": "800"}},
                    "author_info": {"color": {"@base": "#666", "@phone_portrait": "#999"}},
                },
                "spacing": {
                    "below_image": "10px",
                    "below_testimonial": "20px",
                    "below_author": "4px",
                    "below_author_info": "2px",
                    "wrapper": {"margin_top": "8px", "margin_bottom": "16px"},
                },
            },
        }
    },
    {
        "props": {
            "content": {"content": {"image": _IMAGE, "testimonial": "Masked."}},
            "design": {
                "layout": {"image_position": "bottom", "alignment": "right"},
                "image": {"style": "masked", "mask": "star2", "shadow": [{"x": 0, "y": 1, "color": "#000"}]},
                "quotes": {"style": "quotes-2"},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"image": _IMAGE, "testimonial": "Outlined.", "author": "A"}},
            "design": {
                "layout": {"image_position": "top"},
                "image": {
                    "style": "outlined-circle",
                    "outline": {
                        "width": "3px",
                        "color": "#0af",
                        "offset_width": "2px",
                        "offset_color": "#fff",
                    },
                },
                "quotes": {"style": "quotes-3", "vertical_offset": "4px"},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"image": _IMAGE, "testimonial": "No author, outlined, no color."}},
            "design": {
                "layout": {"image_position": "top"},
                "image": {"style": "outlined-circle"},
                "quotes": {"style": "quotes-4", "vertical_offset": "6px"},
            },
        }
    },
    {
        "props": {
            "content": {"content": {"testimonial": "No position set.", "author_info": "Info"}},
            "design": {"image": {"shape_outline": {"shape": "square"}}, "quotes": {"style": "quotes-5"}},
        }
    },
    {
        "props": {
            "content": {"content": {"image": _IMAGE, "testimonial": "Circle."}},
            "design": {
                "image": {"style": "standard", "shape_outline": {"shape": "circle"}},
                "quotes": {"vertical_offset": "6px"},
            },
        }
    },
]
