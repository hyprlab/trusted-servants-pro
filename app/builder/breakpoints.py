"""The breakpoints every responsive control can hold a value for.

Desktop first: ``base`` applies everywhere, and each smaller breakpoint
overrides it below its ``max`` width. The builder's canvas shows each one at
``preview`` pixels wide. static/builder/js/compiler.js has the same list.
"""

# TS Pro's devices, as its pages have always used them (app/responsive.py):
# Tablet applies at 1024px and narrower, Phone at 720px and narrower.
BREAKPOINTS = [
    {"id": "base", "label": "Desktop", "max": None, "preview": 0, "icon": "monitor"},
    {"id": "tablet", "label": "Tablet", "max": 1024, "preview": 768, "icon": "tablet"},
    {"id": "phone", "label": "Phone", "max": 720, "preview": 390, "icon": "smartphone"},
]
# Hyprweb's five breakpoints, for elements and designs made there: each
# reads as the TS Pro device that covers it.
ALIASES = {
    "tablet_landscape": "tablet",
    "tablet_portrait": "tablet",
    "phone_landscape": "phone",
    "phone_portrait": "phone",
}
IDS = [b["id"] for b in BREAKPOINTS]


def is_responsive(value) -> bool:
    """A value set per breakpoint: {"@base": ..., "@phone_portrait": ...}."""
    return isinstance(value, dict) and any(isinstance(k, str) and k.startswith("@") for k in value)


def at(value, bp: str = "base"):
    """The value set exactly at a breakpoint (None when it isn't)."""
    if is_responsive(value):
        return value.get("@" + bp)
    return value if bp == "base" else None


def effective(value, bp: str = "base"):
    """The value that applies at a breakpoint: its own, else the nearest
    larger one's."""
    if not is_responsive(value):
        return value
    idx = IDS.index(bp) if bp in IDS else 0
    for b in reversed(IDS[: idx + 1]):
        v = value.get("@" + b)
        if v not in (None, "", {}, []):
            return v
    return None


def media_query(bp: str) -> str | None:
    for b in BREAKPOINTS:
        if b["id"] == bp:
            return f"@media (max-width: {b['max']}px)" if b["max"] else None
    return None


def range_query(bp: str) -> str:
    """Only this breakpoint's own range, for "hide on" choices."""
    idx = IDS.index(bp)
    upper = BREAKPOINTS[idx]["max"]
    lower = BREAKPOINTS[idx + 1]["max"] + 1 if idx + 1 < len(BREAKPOINTS) else None
    parts = []
    if lower:
        parts.append(f"(min-width: {lower}px)")
    if upper:
        parts.append(f"(max-width: {upper}px)")
    return "@media " + " and ".join(parts) if parts else "@media all"


# Which of Hyprweb's values a TS Pro device keeps when both are set: the
# one whose range is closer to the device's (tablet 1024, phone 720).
_PREFER = {"tablet": ("tablet_portrait", "tablet_landscape"), "phone": ("phone_landscape", "phone_portrait")}


def normalize(value):
    """A value with Hyprweb's breakpoint ids read as TS Pro's: "@tablet_portrait"
    keys become "@tablet", and a breakpoint chosen by id ("stack at
    phone_landscape") becomes "phone". Values already in TS Pro's ids are
    returned as they are."""
    if isinstance(value, str):
        return ALIASES.get(value, value)
    if isinstance(value, list):
        return [normalize(v) for v in value]
    if not isinstance(value, dict):
        return value
    if not any(isinstance(k, str) and k[1:] in ALIASES for k in value if k.startswith("@")):
        return {k: normalize(v) for k, v in value.items()}
    out = {}
    for k, v in value.items():
        if not (isinstance(k, str) and k.startswith("@") and k[1:] in ALIASES):
            out[k] = normalize(v)
    for device, names in _PREFER.items():
        if "@" + device in out:
            continue
        for name in names:
            if "@" + name in value:
                out["@" + device] = normalize(value["@" + name])
                break
    return out
