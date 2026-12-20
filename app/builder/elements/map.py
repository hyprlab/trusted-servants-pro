"""Google Map: Breakdance's Google Map, an embedded map of an address. Hyprweb
has no Maps API key, so the map is Google's keyless embed (Breakdance's "Use
Without API Key"); OpenStreetMap, by latitude and longitude, is Hyprweb's
own addition."""

from .. import tree as T

ELEMENT = {
    "type": "map",
    "v": 2,
    "label": "Google Map",
    "category": "blocks",
    "icon": "map-pin",
    "fixtures": [
        {
            "props": {
                "content": {
                    "content": {
                        "provider": "osm",
                        "latitude": 48.8584,
                        "longitude": 2.2945,
                        "zoom": 12,
                        "marker": True,
                        "title": "Tower",
                    }
                },
                "design": {
                    "size": {"width": "100%", "height": {"@base": "450px", "@phone_portrait": "300px"}},
                    "spacing": {"margin_top": "10px"},
                },
            }
        },
        {
            "props": {
                "content": {
                    "content": {"provider": "osm", "latitude": -33.8568, "longitude": -151.2153, "zoom": 3}
                }
            }
        },
        {"props": {"content": {"content": {"address": "10 Downing St & Co,\r\nLondon (UK)", "zoom": 30}}}},
        {"props": {"content": {"content": {"provider": "osm", "latitude": 0, "longitude": 0, "zoom": 0}}}},
        {
            "props": {
                "content": {
                    "content": {
                        "provider": "osm",
                        "latitude": "51.5",
                        "longitude": "-0.12",
                        "zoom": 20,
                        "marker": True,
                    }
                }
            }
        },
        {"props": {"content": {"content": {"address": ""}}}},
    ],
}


def UPGRADE(p: dict) -> dict:
    """Maps saved before Hyprweb took Breakdance's settings."""
    p = dict(p)
    out: dict = {}

    def put(path, v):
        if v not in (None, "", {}, []):
            T.set_path(out, path, v)

    c = "content.content."
    put(c + "provider", p.pop("provider", None) or "google")
    put(c + "address", p.pop("address", None))
    put(c + "latitude", p.pop("latitude", None))
    put(c + "longitude", p.pop("longitude", None))
    put(c + "zoom", p.pop("zoom", None))
    put(c + "title", p.pop("map_title", None))
    marker = p.pop("osm_marker", True)
    put(c + "marker", True if marker in (None, True) else None)
    put("design.size.height", p.pop("map_height", None))
    if "width" not in p:
        put("design.size.width", "100%")
    gray, back = p.pop("grayscale", None), p.pop("color_on_hover", None)
    radius = p.pop("map_radius", None)
    p = T.upgrade_common(p)
    if gray:
        put("settings.advanced.wrapper.effects.filter", [{"type": "grayscale", "amount": "100%"}])
        if back:
            put("settings.advanced.wrapper_hover.effects.filter", [{"type": "grayscale", "amount": "0%"}])
            put(
                "settings.advanced.wrapper.effects.transition",
                [{"duration": "300ms", "timing_function": "ease", "property": "all"}],
            )
    if radius not in (None, "", {}):
        put("settings.advanced.wrapper.borders.radius", radius)
    if p.get("settings"):
        out = T.merge({"settings": p["settings"]}, out)
    return out
