# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pictures sent inside an email. A branded email (templates/email/
branded.html) names its logos by their public address. ``found`` reads those
from this install's own files, so that they show without being loaded from the
site. Any other picture keeps its address."""

import os
import re
from email.utils import make_msgid
from functools import lru_cache
from html import unescape
from io import BytesIO
from urllib.parse import urlsplit

from flask import current_app
from werkzeug.exceptions import HTTPException
from werkzeug.routing import RequestRedirect

EMAIL_BOX = (1320, 192)  # six times what the email gives it: sharp on every screen
_IMG = re.compile(r'<img\b[^>]*?\ssrc="(https?://[^"]+)"')


@lru_cache(maxsize=8)
def small_png(path):
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGBA")
    im.thumbnail(EMAIL_BOX, Image.Resampling.LANCZOS)
    out = BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue()


def _uploaded(filename):
    from .frontend.branded_email import _email_logo_file

    path = _email_logo_file(filename)
    return small_png(path) if path else None


def _bundled(site, filename):
    if filename != "img/logo_tspro_email.png":
        return None
    with open(os.path.join(current_app.static_folder, filename), "rb") as fh:
        return fh.read()


# The routes that serve a logo to emails, and how to read the same PNG here.
_LOGOS = {
    "public.site_frontend_logo_png": ("logo.png", lambda site: _uploaded(site.frontend_logo_filename)),
    "public.site_footer_logo_png": ("logo.png", lambda site: _uploaded(site.footer_logo_filename)),
    "static": ("trusted-servants-pro.png", _bundled),
}


def _logos(site):
    return {**_LOGOS, **(site.website.email_pictures if site else {})}


def _read(site, src):
    """``(filename, bytes)`` of the logo at an address, or None."""
    try:
        endpoint, values = current_app.url_map.bind("").match(urlsplit(unescape(src)).path)
        name, load = _logos(site)[endpoint]
        data = load(site, **values)
    except (HTTPException, RequestRedirect, KeyError):  # not one of ours
        return None
    except Exception:  # noqa: BLE001 — a picture never holds an email back
        current_app.logger.exception("a logo could not be put in an email; it stays a link")
        return None
    return (name, data) if data else None


def found(site, body_html):
    """The logos of an email as ``{"src", "filename", "data"}``, each once;
    ``src`` is the address exactly as the HTML has it."""
    pictures = []
    for src in dict.fromkeys(_IMG.findall(body_html or "")):
        logo = _read(site, src)
        if logo:
            pictures.append({"src": src, "filename": logo[0], "data": logo[1]})
    return pictures


def add_html(msg, body_html, pictures):
    """Add the HTML part to a message, with the pictures inside it."""
    domain = msg["From"].addresses[0].domain or "localhost"
    ids = [make_msgid(domain=domain) for _ in pictures]
    for picture, cid in zip(pictures, ids, strict=True):
        body_html = body_html.replace(f'src="{picture["src"]}"', f'src="cid:{cid[1:-1]}"')
    msg.add_alternative(body_html, subtype="html")
    part = msg.get_body(("html",))
    for picture, cid in zip(pictures, ids, strict=True):
        part.add_related(
            picture["data"],
            maintype="image",
            subtype="png",
            cid=cid,
            filename=picture["filename"],
            disposition="inline",
        )
