# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uploaded artwork and logos. Every picture is made smaller and written again
as WebP: that drops hidden data (where a photo was taken), anything that isn't
a picture, and most of the size. The file as it was sent is never kept. A logo
with see-through parts becomes a PNG instead, which shows them everywhere.

Link previews, and apps that can't show WebP, get a JPEG version of it from
``jpeg``: the same name ending in .jpg, made when it is first asked for."""

import os
from io import BytesIO
from uuid import uuid4

from flask import current_app

from ..models import SiteSetting
from ..models.marathons import Marathon, MarathonAccount
from ..thumbnails import cleanup_for, ensure_jpeg, ensure_thumb
from . import settings

MAX_MB = 10
MAX_BYTES = MAX_MB * 1024 * 1024
MAX_REQUEST = MAX_BYTES + 1024 * 1024  # with the form around it
MAX_PIXELS = 60_000_000
MAX_SIDE = 2048
LOGO_SIDE = 800
WEBP_QUALITY = 82
KINDS = {"JPEG", "PNG", "WEBP", "GIF"}
PREFIX = "marathon-"


class ArtworkError(ValueError):
    """A picture that can't be used; its text tells the person why."""


def opened(data, kinds=frozenset(KINDS)):
    """The picture in a file, checked before it is read whole."""
    from PIL import Image, ImageOps

    try:
        im = Image.open(BytesIO(data))
        if im.format not in kinds:
            raise ArtworkError("Use a JPG, PNG, WebP or GIF picture.")
        if im.width * im.height > MAX_PIXELS:
            raise ArtworkError("That picture is too large. Use one under 60 megapixels.")
        # A large photo is read at a half or a quarter of its size, never under
        # MAX_SIDE, which spares the memory of a small server.
        im.draft(None, (MAX_SIDE, MAX_SIDE))
        im.load()
        ImageOps.exif_transpose(im, in_place=True)
        return im
    except ArtworkError:
        raise
    except Exception:  # noqa: BLE001 — Pillow raises many kinds for a bad file
        raise ArtworkError("That file couldn't be read as a picture. Use a JPG, PNG or WebP.") from None


def read(upload):
    data = upload.stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ArtworkError(f"That picture is over {MAX_MB} MB. Save a smaller copy and try again.")
    return data


def keep(data, ext):
    """Save a finished picture and return its stored name."""
    stored = f"{PREFIX}{uuid4().hex}.{ext}"
    with open(os.path.join(current_app.config["UPLOAD_FOLDER"], stored), "wb") as f:
        f.write(data)
    return stored


def store(upload, max_side=MAX_SIDE):
    """Save an uploaded picture as WebP and return its stored name."""
    return _keep_webp(_ready(upload, max_side))


def store_logo(upload):
    """Save a group's logo and return its stored name."""
    im = _ready(upload, LOGO_SIDE)
    if im.mode != "RGBA" or im.getchannel("A").getextrema()[0] == 255:
        return _keep_webp(im)
    data = BytesIO()
    im.save(data, "PNG", optimize=True)
    return keep(data.getvalue(), "png")


def _ready(upload, max_side):
    im = opened(read(upload))
    if im.mode in ("LA", "P", "PA"):
        im = im.convert("RGBA")
    elif im.mode.startswith("I"):  # 16-bit gray, which would turn out white
        im = im.convert("I").point(lambda value: value / 256).convert("L")
    im.thumbnail((max_side, max_side))
    return _in_web_colors(im)


def _keep_webp(im):
    data = BytesIO()
    im.save(data, "WEBP", quality=WEBP_QUALITY, method=4)
    return keep(data.getvalue(), "webp")


def _in_web_colors(im):
    """The picture in sRGB. Phones and print programs save in other color
    spaces, and what says so is dropped with the rest of the hidden data."""
    from PIL import ImageCms

    mode, profile = "RGBA" if im.mode == "RGBA" else "RGB", im.info.get("icc_profile")
    if profile:
        try:
            held = ImageCms.ImageCmsProfile(BytesIO(profile))
            return ImageCms.profileToProfile(im, held, ImageCms.createProfile("sRGB"), outputMode=mode)
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass  # a damaged profile, or one for another kind of picture
    return im.convert(mode)


def jpeg_name(stored):
    """What the JPEG version of a stored picture is called, "" for the icons
    and logos kept as PNG or ICO: everything shows those."""
    base, ext = os.path.splitext(stored or "")
    return f"{base}.jpg" if ext == ".webp" else ""


def sized(name, size=None):
    """The file to send for a picture's name, in a thumbnail's ``size`` when
    one is given. A name ending in .jpg is the JPEG version."""
    base, ext = os.path.splitext(name)
    if ext == ".jpg":
        return ensure_jpeg(f"{base}.webp", size)
    return (ensure_thumb(name, size) if size else None) or name


def is_ours(stored):
    """Whether a stored name is one of the pictures kept here."""
    return bool(stored) and stored.startswith(PREFIX) and os.path.basename(stored) == stored


def discard(stored):
    """Delete a picture nothing uses any more. A copied marathon shares its
    artwork with the original, so it stays while either has it."""
    if not is_ours(stored):
        return
    s = settings.get(SiteSetting.query.first())
    used = (
        Marathon.query.filter_by(artwork_filename=stored).first()
        or MarathonAccount.query.filter_by(logo_filename=stored).first()
        or stored in [s[name] for name in settings.PICTURES]
    )
    if used:
        return
    for name in filter(None, (stored, jpeg_name(stored))):
        cleanup_for(name)
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], name)
        if os.path.isfile(path):
            os.remove(path)
