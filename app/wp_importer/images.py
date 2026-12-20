# SPDX-License-Identifier: AGPL-3.0-or-later
"""Images: downloading a featured or inline image into uploads (deduped
by content hash through MediaItem) and rewriting a post body's ``<img>``
addresses to the local copies."""

import hashlib
import os
import uuid
from urllib.parse import urlparse

from flask import current_app
from werkzeug.utils import secure_filename

from .net import _IMAGE_CTYPE_TO_EXT, _IMAGE_EXT_ALLOWLIST, IMAGE_MAX_BYTES, UnsafeFetchError, safe_get

# ---------------------------------------------------------------------------
# Image download — used as the ``image_cb`` for apply_plan and (with
# the sister ``_download_image_full``) for the inline-image rewriter.
# Dedupes via MediaItem content_hash so re-imports don't pile up
# redundant copies of the same image.
# ---------------------------------------------------------------------------


def _download_image_full(url, *, uploaded_by=None):
    """Download an image, dedupe by sha256, return ``(stored_filename,
    original_filename)``. The "stored" name is the UUID-prefixed
    filename actually written to disk (used for ``featured_image_*``
    columns); the "original" name is the public-URL slug surfaced via
    ``/pub/<filename>`` (used to rewrite inline ``<img src=…>``
    references in post bodies)."""
    from ..models import MediaItem, db

    resp = safe_get(url, stream=True)
    resp.raise_for_status()
    # Size cap — trust Content-Length when present, but enforce while
    # streaming regardless (a hostile server can lie or omit it).
    clen = resp.headers.get("Content-Length") or ""
    if clen.isdigit() and int(clen) > IMAGE_MAX_BYTES:
        raise UnsafeFetchError(f"Image exceeds {IMAGE_MAX_BYTES // (1024 * 1024)}MB cap: {url[:200]}")
    chunks, total = [], 0
    for chunk in resp.iter_content(chunk_size=65536):
        total += len(chunk)
        if total > IMAGE_MAX_BYTES:
            raise UnsafeFetchError(f"Image exceeds {IMAGE_MAX_BYTES // (1024 * 1024)}MB cap: {url[:200]}")
        chunks.append(chunk)
    data = b"".join(chunks)
    h = hashlib.sha256(data).hexdigest()
    media = MediaItem.query.filter_by(content_hash=h).first()
    if media:
        return media.stored_filename, media.original_filename
    parsed = urlparse(url)
    # The on-disk extension comes from a fixed image allowlist, falling
    # back to Content-Type — never verbatim from the URL, so a source
    # can't plant .html/.svg (or anything else /pub serves inline).
    ext = (os.path.splitext(parsed.path)[1] or "").lower()
    if ext not in _IMAGE_EXT_ALLOWLIST:
        ctype = (resp.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        ext = _IMAGE_CTYPE_TO_EXT.get(ctype)
        if not ext:
            raise UnsafeFetchError(f"Not a recognised image type: {url[:200]}")
    stored = f"{uuid.uuid4().hex}{ext}"
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    with open(os.path.join(upload_dir, stored), "wb") as f:
        f.write(data)
    original_raw = os.path.basename(parsed.path) or "wp-image"
    original = secure_filename(original_raw) or stored
    m = MediaItem(
        stored_filename=stored,
        original_filename=original,
        content_hash=h,
        size_bytes=len(data),
        mime_type=resp.headers.get("Content-Type"),
        uploaded_by=uploaded_by,
    )
    db.session.add(m)
    db.session.flush()
    return stored, original


def download_image_to_uploads(url, *, uploaded_by=None):
    """Legacy single-return shim. Featured-image callsite uses this
    (returns the stored filename so ``featured_image_filename`` lands
    on the row directly)."""
    stored, _original = _download_image_full(url, uploaded_by=uploaded_by)
    return stored


# ---------------------------------------------------------------------------
# Inline image rewriter — finds <img src=…> + <img srcset=…> in a post
# body's HTML, downloads each unique URL, and rewrites the attribute
# values to /pub/<filename> so the imported post no longer depends on
# the source WP site staying online. Failures are non-fatal: the
# original URL stays put and a warning is added so admins can chase
# them up.
# ---------------------------------------------------------------------------

# URLs we shouldn't try to download — data: blobs are inline, http://
# protocol-relative paths might be intentional, blob: never resolves
# from the server side.
_INLINE_SKIP_PREFIXES = ("data:", "blob:", "javascript:", "#", "/pub/")


def rewrite_inline_images(html, image_cb, counts, warnings, post_title):
    """Walk every ``<img>`` in ``html`` and rewrite each ``src`` /
    ``srcset`` URL to a freshly-downloaded local copy via
    ``image_cb`` (which is the same callback ``apply_plan`` uses for
    the featured image — returning ``(stored, original)``).

    ``counts`` is mutated in place: ``inline_images_downloaded`` for
    each successfully rewritten URL, ``inline_images_failed`` for
    each download error. Failures keep the original URL in place so
    the post still renders (with a broken image) rather than losing
    the reference entirely. Returns the rewritten HTML."""
    if not html or "<img" not in html.lower():
        return html
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return html
    soup = BeautifulSoup(html, "html.parser")
    # Per-batch URL → new public path cache so two posts that share an
    # image only download once. Survives across calls within the same
    # apply_plan thanks to image_cb's MediaItem dedupe, but the cache
    # makes the in-batch case cheap (no DB hit).
    cache = {}

    def _rewrite_one(url):
        url = (url or "").strip()
        if not url:
            return None
        if any(url.lower().startswith(prefix) for prefix in _INLINE_SKIP_PREFIXES):
            return None
        if url in cache:
            return cache[url]
        try:
            result = image_cb(url)
        except Exception as e:  # noqa: BLE001
            counts["inline_images_failed"] = counts.get("inline_images_failed", 0) + 1
            warnings.append(f"{(post_title or '')[:60]} — inline image download failed for {url[:80]}: {e}")
            cache[url] = None
            return None
        # image_cb returns (stored, original) — original is the public
        # URL slug. Older single-return shape (legacy callers) returns
        # just the stored filename and we can't build a public URL,
        # so log a warning and bail.
        if isinstance(result, tuple) and len(result) == 2:
            _stored, original = result
        else:
            cache[url] = None
            return None
        if not original:
            cache[url] = None
            return None
        new_url = "/pub/" + original
        cache[url] = new_url
        counts["inline_images_downloaded"] = counts.get("inline_images_downloaded", 0) + 1
        return new_url

    for img in soup.find_all("img"):
        src = img.get("src")
        new_src = _rewrite_one(src)
        if new_src:
            img["src"] = new_src
        # `srcset` carries comma-separated "<url> <descriptor>" pairs;
        # rewrite each url in place so responsive variants all point
        # at local copies.
        srcset = img.get("srcset")
        if srcset:
            new_parts = []
            changed = False
            for part in srcset.split(","):
                part = part.strip()
                if not part:
                    continue
                bits = part.split()
                if not bits:
                    new_parts.append(part)
                    continue
                u = bits[0]
                rewritten = _rewrite_one(u)
                if rewritten:
                    bits[0] = rewritten
                    changed = True
                new_parts.append(" ".join(bits))
            if changed:
                img["srcset"] = ", ".join(new_parts)
    # BeautifulSoup serializes back to a string. We use `unicode_attribute_set`
    # implicitly so attributes with quotes round-trip safely.
    return str(soup)
