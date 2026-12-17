"""Pulse Dot: Breakdance's Pulse Dot, a dot with a ring that pulses out of
it (static/site/components/pulse_dot.css)."""

ELEMENT = {
    "type": "pulse_dot",
    "v": 2,
    "label": "Pulse Dot",
    "category": "blocks",
    "icon": "circle-dot",
    "fixtures": [
        {
            "props": {
                "design": {
                    "pulse_dot": {
                        "color": "#e00",
                        "size": {"@base": "20px", "@phone_portrait": "12px"},
                        "radius": "4px",
                        "pulse_duration": {"@base": "1500ms"},
                        "pulse_scale": {"@base": 2.5, "@phone_portrait": 1.5},
                    }
                }
            }
        },
    ],
}
