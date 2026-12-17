"""Image Accordion: Breakdance's Image Accordion, images side by side (or
stacked) where the one under the pointer grows and shows its content."""

ELEMENT = {
    "type": "image_accordion",
    "v": 2,
    "label": "Image Accordion",
    "category": "blocks",
    "icon": "columns-3",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "images": [
                            {
                                "image": {"url": "/media/a.jpg", "alt": "A"},
                                "image_options": {"alt": "Spa & more", "lazy_load": True},
                                "icon": {"svg": '<path d="M5 12h14"/>', "kind": "stroke"},
                                "title": 'Spa "Day"',
                                "text": "Massages and more.",
                                "link": {"type": "url", "url": "/spa?a=1&b=2"},
                            },
                            {"image": {"url": "/media/b.jpg"}, "title": "Watersports"},
                            {"title": "", "text": ""},
                        ]
                    }
                },
                "design": {
                    "layout": {
                        "width": "100%",
                        "height": {"@base": "450px", "@tablet_portrait": "650px"},
                        "orientation": "horizontal",
                        "vertical_at": "tablet_portrait",
                    },
                    "image": {
                        "expand_on_hover": "150%",
                        "scale_on_hover": 1.05,
                        "overlay": {"value": "linear-gradient(0deg, #186f8e, #000)"},
                        "overlay_opacity": 0.2,
                        "overlay_hover": "#000",
                        "overlay_opacity_hover": 0.6,
                        "shadow": [{"x": 0, "y": 2, "blur": 4, "color": "rgba(0,0,0,.2)"}],
                        "shadow_hover": [{"x": 0, "y": 8, "blur": 16, "color": "rgba(0,0,0,.3)"}],
                        "transition_duration": "500ms",
                        "border_radius": {"@base": "8px", "@phone_portrait": "0px"},
                    },
                    "content": {
                        "hide_until_hover": True,
                        "hover_effect": "slide-up",
                        "icon_color": "#fff",
                        "icon_size": "30px",
                        "title_typography": {"color": "#fff", "typography": {"size": "20px"}},
                        "text_typography": {"color": "#eee"},
                    },
                    "spacing": {
                        "between_images": {"@base": "20px", "@phone_portrait": "8px"},
                        "below_icon": "10px",
                        "below_title": "10px",
                        "wrapper": {"margin_top": "10px"},
                    },
                },
            }
        },
        {
            "props": {
                "content": {"content": {"images": [{"title": "One"}, {"title": "Two"}]}},
                "design": {"layout": {"orientation": "vertical"}, "content": {"hide_until_hover": True}},
            }
        },
    ],
}
