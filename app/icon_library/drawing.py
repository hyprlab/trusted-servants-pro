# SPDX-License-Identifier: AGPL-3.0-or-later
"""Draws the icons, as HTML to put on a page. A picture is small and part of
the page, so a list of accounts asks for nothing more. One of Iconify's in a
single color is drawn in line, in the color of the text or its own."""

import base64
import io
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from flask import url_for
from PIL import Image

from ..models import CustomIcon, db
from .names import ICONIFY
from .store import Unreachable, store

REF = re.compile(
    r"custom:\d{1,9}|(?!custom:)[a-z0-9][a-z0-9-]{0,60}:[a-z0-9][a-z0-9._-]{0,120}(#[0-9a-f]{6})?"
)
FOLDER = "drawn"
SIZE = 128
MOST_PIXELS = 4096 * 4096
# jsDelivr turns down files it hasn't kept once a project is past its limit.
LOGO_FROM = (
    "https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons@main/webp/{}.webp",
    "https://raw.githubusercontent.com/homarr-labs/dashboard-icons/main/webp/{}.webp",
)


def is_ref(text):
    return bool(REF.fullmatch(text or ""))


# ———— App logos ————


def _shade(picture):
    """Whether a logo is nearly all "pale" or "dark", and is lost on a
    background of the same shade."""
    small = picture.resize((16, 16)).convert("RGBA")
    seen = [(0.2126 * r + 0.7152 * g + 0.0722 * b, a) for r, g, b, a in small.get_flattened_data()]
    solid = sum(a for _light, a in seen)
    average = sum(light * a for light, a in seen) / solid / 255 if solid else 0.5
    return "pale" if average > 0.78 else "dark" if average < 0.27 else ""


def _picture(data):
    try:
        with Image.open(io.BytesIO(data), formats=("WEBP",)) as opened:
            if opened.width * opened.height > MOST_PIXELS:
                raise Unreachable("too large")
            picture = opened.convert("RGBA")
    except (OSError, ValueError) as error:
        raise Unreachable("not a picture") from error
    picture.thumbnail((SIZE, SIZE))
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=88)
    inside = base64.b64encode(out.getvalue()).decode("ascii")
    return {"html": f'<img src="data:image/webp;base64,{inside}" alt="">', "shade": _shade(picture)}


def _logo(kept, name):
    for address in LOGO_FROM:
        try:
            return _picture(kept.download(address.format(name)))
        except Unreachable:
            continue
    return None


# ———— Iconify ————

_TAGS = """
circle clipPath defs ellipse feBlend feColorMatrix feComposite feFlood feGaussianBlur feMerge feMergeNode
feMorphology feOffset filter g line linearGradient marker mask path pattern polygon polyline radialGradient
rect stop symbol use
"""
_DRAWS = set(_TAGS.split())
_SVG = "http://www.w3.org/2000/svg"
_XLINK = "http://www.w3.org/1999/xlink"


def _is_safe(name, value):
    """Whether an attribute only draws: no script, and nothing from elsewhere."""
    said = re.sub(r"\s", "", value).lower()
    if name == "href":
        return said.startswith("#")
    outside = re.search(r"url\((?!['\"]?#)", said)
    return not (name.lower().startswith("on") or outside or "javascript:" in said or "@import" in said)


def _clean(element):
    for child in list(element):
        if child.tag.rpartition("}")[2] in _DRAWS:
            _clean(child)
        else:
            element.remove(child)
    for name, value in list(element.attrib.items()):
        if not _is_safe(name.rpartition("}")[2], value):
            del element.attrib[name]


def _svg(icon, size):
    """Iconify's drawing, cleaned: it comes from somewhere else and is put in
    the page. ``size`` has what the set says for all of its icons."""
    left, top = icon.get("left", 0), icon.get("top", 0)
    wide, high = icon.get("width", size[0]), icon.get("height", size[1])
    middle = f"{left + wide / 2} {top + high / 2}"
    turns = [f"rotate({icon['rotate'] % 4 * 90} {middle})"] if icon.get("rotate") else []
    if icon.get("hFlip"):
        turns.append(f"translate({left * 2 + wide} 0) scale(-1 1)")
    if icon.get("vFlip"):
        turns.append(f"translate(0 {top * 2 + high}) scale(1 -1)")
    body = f'<g transform="{" ".join(turns)}">{icon["body"]}</g>' if turns else icon["body"]
    try:
        root = ET.fromstring(
            f'<svg xmlns="{_SVG}" xmlns:xlink="{_XLINK}" viewBox="{left} {top} {wide} {high}">{body}</svg>'
        )
    except ET.ParseError:
        return None
    _clean(root)
    ET.register_namespace("", _SVG)
    ET.register_namespace("xlink", _XLINK)
    drawn = ET.tostring(root, encoding="unicode")
    if "currentColor" in drawn:
        return {"html": drawn, "shade": ""}
    # With colors of its own it is a picture, apart from the page and its ids.
    return {"html": f'<img src="data:image/svg+xml,{quote(drawn)}" alt="">', "shade": ""}


def _named(found, name, depth=0):
    """An icon of a set, by its name or by another one it goes by."""
    icon, alias = found.get("icons", {}).get(name), found.get("aliases", {}).get(name)
    if icon or not alias or depth > 5:
        return icon
    parent = _named(found, alias.get("parent"), depth + 1)
    if not parent:
        return None
    turned = {"rotate": parent.get("rotate", 0) + alias.get("rotate", 0)}
    flipped = {flip: parent.get(flip, False) != alias.get(flip, False) for flip in ("hFlip", "vFlip")}
    return {**parent, **alias, **turned, **flipped}


def _glyphs(kept, prefix, names):
    """Several icons of one set, in one request."""
    try:
        found = kept.download_json(f"{ICONIFY}/{prefix}.json", icons=",".join(names))
    except Unreachable:
        return {}
    size = found.get("width", 16), found.get("height", 16)
    icons = {name: _named(found, name) for name in names}
    return {name: _svg(icon, size) if icon else None for name, icon in icons.items()}


# ———— Any of them ————


def _file(base):
    return FOLDER, base.replace(":", "--") + ".json"


def _upload(ref):
    icon = db.session.get(CustomIcon, int(ref.partition(":")[2]))
    if not icon:
        return None
    return {"html": f'<img src="{url_for("public.public_custom_icon", cid=icon.id)}" alt="">', "shade": ""}


def _in_color(drawn, color):
    if drawn and color and drawn["html"].startswith("<svg "):
        return {**drawn, "html": drawn["html"].replace("<svg ", f'<svg style="color:#{color}" ', 1)}
    return drawn


def kept(ref):
    """A drawing that is here already: ``{"html", "shade"}``, or None."""
    if not is_ref(ref):
        return None
    if ref.startswith("custom:"):
        return _upload(ref)
    base, _, color = ref.partition("#")
    return _in_color(store().read(*_file(base)), color)


def _download(kept_in, bases):
    """Draw and keep icons that aren't here yet, several at a time."""
    asks = [(prefix, name) for prefix, _, name in (base.partition(":") for base in bases)]
    sets = {}
    for prefix, name in asks:
        if prefix != "logo":
            sets.setdefault(prefix, []).append(name)
    with ThreadPoolExecutor(8) as pool:
        logos = {name: pool.submit(_logo, kept_in, name) for prefix, name in asks if prefix == "logo"}
        glyphs = {prefix: pool.submit(_glyphs, kept_in, prefix, names) for prefix, names in sets.items()}
    drawn = {f"logo:{name}": answer.result() for name, answer in logos.items()}
    for prefix, answer in glyphs.items():
        drawn.update((f"{prefix}:{name}", icon) for name, icon in answer.result().items())
    for base, icon in drawn.items():
        if icon:
            kept_in.write(icon, *_file(base))


def draw(refs):
    """``{ref: {"html", "shade"}}`` for each of them, or None for one there
    isn't. What isn't here yet is downloaded."""
    refs = [ref for ref in dict.fromkeys(refs) if is_ref(ref)]
    here = store()
    bases = {ref.partition("#")[0] for ref in refs if not ref.startswith("custom:")}
    if missing := [base for base in bases if here.age(*_file(base)) is None]:
        _download(here, missing)
        here.prune(FOLDER)
    return {ref: kept(ref) for ref in refs}
