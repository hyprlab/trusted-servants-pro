"""WeasyPrint resource fetcher for every server-side PDF render.

The renders pass ``base_url=request.url_root`` so site-relative URLs in
the HTML resolve, and ``url_root`` comes from the request's ``Host`` (or
``X-Forwarded-Host``). With WeasyPrint's default fetcher a forged host
would make the server fetch from wherever the request said. This fetcher
never goes over the network: it answers ``data:`` URIs and our own files
straight from disk, and refuses everything else, which renders as a
missing image.

Imported lazily by the PDF routes, like WeasyPrint itself.
"""

import mimetypes
import os
from urllib.parse import unquote, urlparse

from flask import current_app
from weasyprint.urls import URLFetcher, URLFetcherResponse

from .models import MediaItem, SiteSetting


class PdfUrlFetcher(URLFetcher):
    """Serve ``data:`` URIs, this portal's own ``/pub/<name>`` files and
    the frontend logo (``/site-branding/frontend-logo``) from the uploads
    folder, whatever host the URL names. Raise for anything else."""

    def __init__(self):
        super().__init__(allowed_protocols={"data"}, allow_redirects=False)

    def fetch(self, url, headers=None):
        if url.startswith("data:"):
            return super().fetch(url, headers)
        folder = current_app.config["UPLOAD_FOLDER"]
        path = urlparse(url).path or ""
        stored, mime = None, None
        if "/pub/" in path:
            name = unquote(path.split("/pub/", 1)[1])
            if name and ".." not in name and not name.startswith("/"):
                m = (
                    MediaItem.query.filter_by(original_filename=name)
                    .order_by(MediaItem.created_at.desc())
                    .first()
                )
                if m:
                    stored, mime = m.stored_filename, m.mime_type
        elif path == "/site-branding/frontend-logo":
            s = SiteSetting.query.first()
            stored = s.frontend_logo_filename if s else None
        full = os.path.join(folder, stored) if stored else None
        if full and os.path.isfile(full):
            mime = mime or mimetypes.guess_type(stored)[0]
            return URLFetcherResponse(url, open(full, "rb"), headers={"Content-Type": mime} if mime else None)
        raise ValueError(f"Blocked external resource in PDF render: {url[:200]}")
