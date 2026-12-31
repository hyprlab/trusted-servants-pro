# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book as one page to print or to keep as a PDF: it is needed most when
the server it lives on is down."""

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
MAX_PICTURE = 25 * 1024 * 1024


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


def fonts():
    """The admin's typeface, for a PDF: the server has only DejaVu, which is
    much wider and stays for the scripts these two files don't have."""
    folder = os.path.join(current_app.static_folder, "fonts", "inter")
    faces = []
    for part in ("latin", "latin-ext"):
        with open(os.path.join(folder, f"InterVariable-{part}.woff2"), "rb") as f:
            data = base64.b64encode(f.read()).decode("ascii")
        faces.append(
            f'@font-face {{ font-family: "Inter {part}"; font-weight: 100 900;'
            f' src: url("data:font/woff2;base64,{data}") format("woff2"); }}'
        )
    return Markup("\n".join(faces))


def pdf(html):
    """The page as a PDF, with its pictures in it, small enough to email."""
    from weasyprint import HTML

    from ..pdf_fetch import PdfUrlFetcher

    page = HTML(string=str(with_pictures(html)), url_fetcher=PdfUrlFetcher())
    return page.write_pdf(optimize_images=True, jpeg_quality=85, dpi=200)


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
