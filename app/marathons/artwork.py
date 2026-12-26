# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uploaded artwork and logos. Every picture is opened and written again as
WebP: that drops hidden data (where a photo was taken), anything that isn't a
picture, and most of the size. Visitors never get the file as it was sent."""

import os
from io import BytesIO
from uuid import uuid4

from flask import current_app

from ..models import Marathon, MarathonAccount, SiteSetting
from ..thumbnails import cleanup_for
from . import settings

MAX_BYTES = 20 * 1024 * 1024
MAX_PIXELS = 60_000_000
MAX_SIDE = 2400
LOGO_SIDE = 800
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
        im.load()
        return ImageOps.exif_transpose(im)
    except ArtworkError:
        raise
    except Exception:  # noqa: BLE001 — Pillow raises many kinds for a bad file
        raise ArtworkError("That file couldn't be read as a picture. Use a JPG, PNG or WebP.") from None


def read(upload):
    data = upload.stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ArtworkError("That picture is over 20 MB. Save a smaller copy and try again.")
    return data


def keep(data, ext):
    """Save a finished picture and return its stored name."""
    stored = f"{PREFIX}{uuid4().hex}.{ext}"
    with open(os.path.join(current_app.config["UPLOAD_FOLDER"], stored), "wb") as f:
        f.write(data)
    return stored


def store(upload, max_side=MAX_SIDE):
    """Save an uploaded picture and return its stored name."""
    im = opened(read(upload))
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    im.thumbnail((max_side, max_side))
    data = BytesIO()
    im.save(data, "WEBP", quality=88, method=4)
    return keep(data.getvalue(), "webp")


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
    cleanup_for(stored)
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    if os.path.isfile(path):
        os.remove(path)
