# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book as one page to print or to keep as a file: it is needed most
when the server it lives on is down."""

import base64
import mimetypes
import os
import re
from html import unescape
from urllib.parse import unquote, urlsplit

from flask import current_app
from markupsafe import Markup

from ..models import MediaItem, RunbookAccount, RunbookPage, RunbookPayment, RunbookPerson, RunbookService
from . import due

PICTURE = re.compile(r'(<img\b[^>]*?\bsrc=")([^"]+)(")')
MAX_PICTURE = 8 * 1024 * 1024


def _stored_name(address):
    """The file in the uploads folder that a picture's address stands for."""
    path = unquote(urlsplit(unescape(address)).path)
    if path.startswith("/pub/"):
        found = (
            MediaItem.query.filter_by(original_filename=path[5:])
            .order_by(MediaItem.created_at.desc())
            .first()
        )
        return found.stored_filename if found else None
    for start in ("/tspro/uploads/", "/uploads/"):
        if path.startswith(start):
            return path[len(start) :]
    return None


def _inside(match):
    """The picture itself in place of its address, when it is one of ours."""
    name = _stored_name(match[2])
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], os.path.basename(name or ""))
    kind = mimetypes.guess_type(path)[0] or ""
    if (
        not name
        or not kind.startswith("image/")
        or not os.path.isfile(path)
        or os.path.getsize(path) > MAX_PICTURE
    ):
        return match[0]
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return f"{match[1]}data:{kind};base64,{data}{match[3]}"


def with_pictures(html):
    """HTML whose pictures no longer need the server."""
    return Markup(PICTURE.sub(_inside, str(html)))


def everything(now):
    """All of the run book, in the order it is printed."""
    services = RunbookService.query.filter_by(is_done=False)
    return {
        "people": RunbookPerson.query.filter_by(has_left=False).order_by(RunbookPerson.name).all(),
        "pages": in_order(RunbookPage.query.all()),
        "accounts": RunbookAccount.query.order_by(RunbookAccount.name).all(),
        "services": sorted(services, key=lambda s: due.renews_on(s, now)),
        "payments": sorted(RunbookPayment.query, key=lambda p: p.name.lower()),
    }


def in_order(pages):
    """The ones kept at the top, then by section and title; those in no
    section come last."""
    return sorted(pages, key=lambda p: (not p.is_pinned, not p.section, p.section.lower(), p.title.lower()))
