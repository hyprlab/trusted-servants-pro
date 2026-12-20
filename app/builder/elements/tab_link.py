"""Tab Link: Breakdance's Tab Link, a button that holds other elements.
Breakdance 2.5.2 keeps it for a tabs menu it doesn't ship (nothing may hold
it there), so it isn't offered in the Add panel; it renders and styles like
Breakdance's when a document has one."""

ELEMENT = {
    "type": "tab_link",
    "v": 2,
    "label": "Tab Link",
    "category": "advanced",
    "icon": "mouse-pointer-click",
    "container": True,
    "hidden": True,
    "default_children": [
        {"type": "text", "props": {"content": {"content": {"text": "Your tab link  text"}}}}
    ],
    "fixtures": [
        {
            "props": {
                "design": {
                    "design": {
                        "typography": {
                            "color": "#222",
                            "color_hover": "#f00",
                            "typography": {"size": "18px", "weight": "700"},
                        },
                        "spacing": {
                            "margin": {"top": "4px"},
                            "padding": {"top": "8px", "right": "16px", "bottom": "8px", "left": "16px"},
                        },
                        "background": {
                            "color": "#eee",
                            "layers": [{"type": "gradient", "gradient": "linear-gradient(#fff, #ddd)"}],
                        },
                        "layout_basic_flex": {
                            "stack": "horizontal",
                            "h_h_alignment": "space_between",
                            "h_v_alignment": "middle",
                        },
                    }
                }
            },
            "children": [],
        },
        {
            "props": {
                "design": {"design": {"layout_basic_flex": {"stack": "vertical", "alignment": "center"}}}
            },
            "children": [],
        },
    ],
}
