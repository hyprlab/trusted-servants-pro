# SPDX-License-Identifier: AGPL-3.0-or-later
"""The website's logo: one version for light backgrounds and one for dark.
A page carries both with the brightness of their parts, and js/header.js
shows the one that reads best on the color it lies on. Emails get theirs from
``on_color``, as a small PNG."""

import os
from functools import lru_cache
from io import BytesIO

from flask import current_app

from ..login_bg import luminance
from . import artwork, icons

# Which backgrounds each setting's logo is made for.
MADE_FOR = {"logo_dark": "dark", "logo": "light"}
BOX = (1000, 256)  # four times the tallest a header shows it
PARTS = 20
WHITE_TEXT_UNTIL = 0.3  # as in js/header.js
EMAIL_BOX = (1320, 192)  # six times what the email gives it: sharp on every screen


def store(upload):
    """Save an uploaded logo as a PNG and return its stored name."""
    data = artwork.read(upload)
    if upload.filename.lower().endswith(".svg"):
        data = icons.drawing(data, output_height=BOX[1])
    im = artwork.opened(data).convert("RGBA")
    im.thumbnail(BOX)
    out = BytesIO()
    im.save(out, "PNG", optimize=True)
    return artwork.keep(out.getvalue(), "png")


@lru_cache(maxsize=32)
def _tones(path):
    """The brightness of a logo's parts from dark to light, each as much of it
    as the next. Empty for one that fills its box: it has a background of its
    own, so what is behind it says nothing about how it reads."""
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGBA")
        im.thumbnail((64, 64))
        pixels = list(im.getdata())
    seen = sorted(luminance(f"#{r:02x}{g:02x}{b:02x}") for r, g, b, a in pixels if a > 127)
    if not seen or len(seen) > 0.97 * len(pixels):
        return ""
    return " ".join(f"{seen[int((i + 0.5) * len(seen) / PARTS)]:.3f}" for i in range(PARTS))


def path_of(stored):
    return os.path.join(current_app.config["UPLOAD_FOLDER"], stored)


def tones(stored):
    try:
        return _tones(path_of(stored))
    except OSError:  # not uploaded yet, as in the live preview
        return ""


def versions(settings):
    """The logos a site has, as the header and the footer show them."""
    kept = [(settings[name], made_for) for name, made_for in MADE_FOR.items() if settings[name]]
    return [{"stored": stored, "made_for": made_for, "tones": tones(stored)} for stored, made_for in kept]


def _reads(version, ground):
    """How well the parts that are hardest to see stand out, as in
    js/header.js: 1 is not at all, and past 4.5 more makes no difference."""
    parts = [float(tone) for tone in version["tones"].split()]
    ratios = sorted((max(p, ground) + 0.05) / (min(p, ground) + 0.05) for p in parts)
    return min(4.5, sum(ratios[:2]) / 2)


def on_color(settings, color):
    """The logo to show on a color, or None: the one made for such a
    background, unless the other reads clearly better on it."""
    ground = luminance(color)
    side = "light" if ground > WHITE_TEXT_UNTIL else "dark"
    found = sorted(versions(settings), key=lambda v: v["made_for"] != side)
    if len(found) == 2 and all(v["tones"] for v in found):
        made, other = found
        if _reads(other, ground) > 1.25 * _reads(made, ground):
            return other
    return found[0] if found else None


@lru_cache(maxsize=8)
def _small_png(path):
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGBA")
    im.thumbnail(EMAIL_BOX, Image.Resampling.LANCZOS)
    out = BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()


def email_png(settings, made_for):
    """The logo for light or dark backgrounds as mail apps get it, or None."""
    stored = next((settings[name] for name, side in MADE_FOR.items() if side == made_for), "")
    try:
        return _small_png(path_of(stored)) if stored else None
    except OSError:
        return None
