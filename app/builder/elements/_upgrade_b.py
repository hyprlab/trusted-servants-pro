"""Helpers for the basic content elements' UPGRADE functions: version 1
props (flat keys, defaults merged in at render) into version 2 paths."""

from __future__ import annotations

import re

from .. import tree as T


def empty(v) -> bool:
    return v is None or v == "" or v == {} or v == []


def base(v):
    """A responsive value's desktop value (or the first one set)."""
    if T._responsive(v):
        if not empty(v.get("@base")):
            return v["@base"]
        return next((x for x in v.values() if not empty(x)), None)
    return v


def start(p: dict, defaults: dict) -> dict:
    """The old props over the old defaults, as version 1 rendered them."""
    out = dict(defaults)
    out.update(p or {})
    return out


def split_typo(v):
    """(color, typography without color) from an old typography value."""
    if T._responsive(v):
        colors = {k: x.get("color") for k, x in v.items() if isinstance(x, dict) and x.get("color")}
        typo = {k: {a: b for a, b in x.items() if a != "color"} for k, x in v.items() if isinstance(x, dict)}
        typo = {k: x for k, x in typo.items() if x}
        color = colors.get("@base") if set(colors) <= {"@base"} else colors
        return color or None, typo or None
    if not isinstance(v, dict):
        return None, None
    return v.get("color"), {a: b for a, b in v.items() if a != "color"} or None


def radius_value(v):
    """An old radius ({tl, tr...} or a length) as one length."""
    if isinstance(v, dict) and not T._responsive(v):
        if not empty(v.get("all")):
            return v["all"]
        return next((x for x in (v.get(k) for k in ("tl", "tr", "br", "bl")) if not empty(x)), None)
    return v


def focus_point(v):
    """An old object position ("50% 20%") as a focus point."""
    if not isinstance(v, str):
        return None
    parts = v.split()
    nums = []
    for part in parts[:2]:
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)%", part)
        if not m:
            return None
        n = float(m.group(1))
        nums.append(int(n) if n.is_integer() else n)
    if len(nums) == 1:
        nums.append(50)
    return {"x": nums[0], "y": nums[1]} if nums else None


class Out:
    """The props being built: put(path, value) skips empty values."""

    def __init__(self):
        self.p: dict = {}
        self.css: list[str] = []

    def put(self, path: str, v):
        if not empty(v):
            T.set_path(self.p, path, v)

    def typo(self, path: str, v, hover=None, hover_section: str | None = None):
        """An old typography value ({color, size...}, maybe per breakpoint)
        as a typography section: color beside the typography. A hover
        value goes beside it when the section has hover controls, else
        to ``hover_section`` (a section path)."""
        if not empty(v):
            color, typo = split_typo(v)
            self.put(path + ".color", color)
            self.put(path + ".typography", typo)
        if not empty(hover):
            hcolor, htypo = split_typo(hover)
            if hover_section:
                self.put(hover_section + ".color", hcolor)
                self.put(hover_section + ".typography", htypo)
            else:
                self.put(path + ".color_hover", hcolor)
                self.put(path + ".typography_hover", htypo)

    def typo_key(self, path: str, key: str, v):
        """One more key in a typography value, at every breakpoint it has
        (or at its base)."""
        if empty(v):
            return
        cur = T.get_path(self.p, path)
        if T._responsive(cur):
            cur = dict(cur)
            cur["@base"] = {**(cur.get("@base") or {}), key: v}
        else:
            cur = {**(cur if isinstance(cur, dict) else {}), key: v}
        T.set_path(self.p, path, cur)

    def custom_css(self, text: str):
        """CSS for something the element no longer has a setting for, kept
        under Settings > Advanced > Custom CSS where the owner sees it."""
        if text:
            self.css.append(text)

    def finish(self, rest: dict) -> dict:
        """The shared sections the old element had, under Settings."""
        rest = T.upgrade_common(rest)
        if rest.get("settings"):
            self.p = T.merge(self.p, {"settings": rest["settings"]})
        if self.css:
            before = T.get_path(self.p, "settings.advanced.css")
            text = "\n".join(([before] if isinstance(before, str) and before.strip() else []) + self.css)
            T.set_path(self.p, "settings.advanced.css", text)
        return self.p


def link_color_css(rest: dict, out: Out, selector: str = "%%SELECTOR%% a") -> None:
    """The old Link color settings as custom CSS."""
    c, ch = rest.pop("link_color", None), rest.pop("link_color:hover", None)
    if isinstance(c, str) and c:
        out.custom_css(f"{selector} {{ color: {c}; }}")
    if isinstance(ch, str) and ch:
        out.custom_css(f"{selector}:hover {{ color: {ch}; }}")
