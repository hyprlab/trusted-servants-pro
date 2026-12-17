# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving and deleting uploaded files: blocked extensions, WebP conversion,
SVG sanitizing, and cleaning up files a save replaced."""

import hashlib
import os
import re
import re as _re
import uuid

from flask import abort, current_app, request
from flask_login import current_user
from werkzeug.utils import secure_filename

from .. import imgcache
from ..models import (
    BlogPost,
    LibraryItem,
    MediaItem,
    Meeting,
    MeetingFile,
    Page,
    Post,
    SiteSetting,
    Story,
    db,
)

_SVG_SANITIZE_PATTERNS = (
    _re.compile(r"<script\b[^>]*>.*?</script\s*>", _re.IGNORECASE | _re.DOTALL),
    _re.compile(r"<script\b[^>]*/\s*>", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*\"[^\"]*\"", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*'[^']*'", _re.IGNORECASE),
    _re.compile(r"\s+on\w+\s*=\s*[^\s>]+", _re.IGNORECASE),
    _re.compile(r"(href|xlink:href)\s*=\s*\"\s*javascript:[^\"]*\"", _re.IGNORECASE),
    _re.compile(r"(href|xlink:href)\s*=\s*'\s*javascript:[^']*'", _re.IGNORECASE),
)


# Element local names removed wholesale (with their subtrees) by the
# parser-based sanitizer. foreignObject embeds arbitrary HTML (and thus
# arbitrary script surface); the rest are non-SVG active content.
_SVG_STRIP_ELEMENTS = {"script", "foreignobject", "iframe", "embed", "object"}
# Dangerous scheme substrings looked for in *decoded* attribute values —
# after the XML parser has resolved character references, so encodings
# like "java&#115;cript:" can't slip past the way they did the regex.
_SVG_BAD_SCHEMES = ("javascript:", "vbscript:", "data:text/html")


def _svg_regex_scrub(text_bytes):
    """Legacy regex pass — retained only as the fallback for files the
    XML parser rejects (browsers render some malformed SVGs anyway)."""
    try:
        s = text_bytes.decode("utf-8")
    except UnicodeDecodeError:
        s = text_bytes.decode("utf-8", errors="ignore")
    for pat in _SVG_SANITIZE_PATTERNS:
        s = pat.sub("", s)
    return s.encode("utf-8")


def _sanitize_svg(text_bytes):
    """Parser-based SVG sanitizer.

    Parses the document as XML and prunes on the decoded tree: script /
    foreignObject subtrees, every ``on*`` event-handler attribute, and
    any attribute whose decoded value smuggles a javascript:/vbscript:
    scheme (covers href, xlink:href, and animation targets alike —
    character-reference encodings are already resolved at this point).
    Documents carrying DOCTYPE/ENTITY machinery are refused outright
    (nothing legitimate needs a DTD; it's how XML bombs arrive) and
    collapse to an empty SVG. Files the parser can't read at all fall
    back to the old regex scrub rather than passing through untouched."""
    import xml.etree.ElementTree as ET

    lowered = text_bytes[:65536].lower()
    if b"<!doctype" in lowered or b"<!entity" in lowered:
        return b'<svg xmlns="http://www.w3.org/2000/svg"/>'

    try:
        root = ET.fromstring(text_bytes)
    except ET.ParseError:
        return _svg_regex_scrub(text_bytes)

    def _local(name):
        return name.rsplit("}", 1)[-1].lower()

    def _prune(elem):
        for child in list(elem):
            if _local(child.tag) in _SVG_STRIP_ELEMENTS:
                elem.remove(child)
                continue
            _prune(child)
        for attr in list(elem.attrib):
            aname = _local(attr)
            if aname.startswith("on"):
                del elem.attrib[attr]
                continue
            # Normalise the decoded value the way browsers do (strip
            # whitespace + control chars) before the scheme check.
            val = "".join(c for c in str(elem.attrib[attr]) if not c.isspace() and ord(c) >= 0x20).lower()
            if any(bad in val for bad in _SVG_BAD_SCHEMES):
                del elem.attrib[attr]

    if _local(root.tag) in _SVG_STRIP_ELEMENTS:
        return b'<svg xmlns="http://www.w3.org/2000/svg"/>'
    _prune(root)

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    return ET.tostring(root, encoding="utf-8")


# Affinity Designer / Serif tools export with `width="100%" height="100%"`
# on the root <svg>, which leaves the file with no intrinsic pixel size —
# only an aspect ratio from the viewBox. An <img> pointing at such a file
# collapses to 0 width when placed inside a flex/grid item without a
# definite parent width. The normalizer below rewrites the root tag's
# width + height to the viewBox dimensions so the SVG has real intrinsic
# pixels and renders the same in any container.
_SVG_ROOT_TAG_RE = _re.compile(r"<svg\b([^>]*)>", _re.IGNORECASE)
_SVG_VIEWBOX_RE = _re.compile(
    r'viewBox\s*=\s*["\']\s*([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s+([-\d.eE]+)\s*["\']',
    _re.IGNORECASE,
)
_SVG_WIDTH_PCT_RE = _re.compile(r'(\bwidth\s*=\s*)(["\'])100%\2', _re.IGNORECASE)
_SVG_HEIGHT_PCT_RE = _re.compile(r'(\bheight\s*=\s*)(["\'])100%\2', _re.IGNORECASE)


def _normalize_svg_dimensions(svg_bytes):
    """Conservative rewrite: only fires when the root <svg> has BOTH
    width="100%" AND height="100%" AND a parseable viewBox. Partial or
    pixel-valued dimensions, inner <svg> elements, and viewBox-less files
    are left untouched."""
    try:
        s = svg_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return svg_bytes
    m = _SVG_ROOT_TAG_RE.search(s)
    if not m:
        return svg_bytes
    attrs = m.group(1)
    if not (_SVG_WIDTH_PCT_RE.search(attrs) and _SVG_HEIGHT_PCT_RE.search(attrs)):
        return svg_bytes
    vb = _SVG_VIEWBOX_RE.search(attrs)
    if not vb:
        return svg_bytes
    try:
        w = float(vb.group(3))
        h = float(vb.group(4))
    except (ValueError, TypeError):
        return svg_bytes
    if w <= 0 or h <= 0:
        return svg_bytes

    def _fmt(n):
        return str(int(n)) if n == int(n) else str(n)

    new_attrs = _SVG_WIDTH_PCT_RE.sub(rf'\g<1>"{_fmt(w)}"', attrs)
    new_attrs = _SVG_HEIGHT_PCT_RE.sub(rf'\g<1>"{_fmt(h)}"', new_attrs)
    return (s[: m.start(1)] + new_attrs + s[m.end(1) :]).encode("utf-8")


# --- helpers ---

BLOCKED_UPLOAD_EXTENSIONS = {
    # Executables / scripts that could be served back and run if the
    # upload dir ever leaks into an executable path.
    ".exe",
    ".msi",
    ".bat",
    ".cmd",
    ".com",
    ".scr",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".php",
    ".phtml",
    ".php3",
    ".php4",
    ".php5",
    ".phps",
    ".py",
    ".pyc",
    ".pyo",
    ".pl",
    ".cgi",
    ".rb",
    ".jsp",
    ".asp",
    ".aspx",
    ".ashx",
    ".jar",
    ".war",
    # HTML/XML can carry XSS if served inline; bleach output is only applied
    # at template time. Block raw HTML uploads to be safe.
    ".html",
    ".htm",
    ".xhtml",
    ".xml",
}
# SVG is allowed only for admins. It can contain inline <script> that
# executes when the file is opened directly, but admins already control
# site branding and can upload arbitrary content, so the risk is accepted
# in exchange for letting them upload vector logos.
ADMIN_ONLY_UPLOAD_EXTENSIONS = {".svg"}


def _to_webp_upload(uploaded):
    """Transcode an uploaded raster image to WebP, returning a fresh
    FileStorage the caller can hand straight to ``_save_upload``.

    Honours EXIF orientation and preserves alpha (RGBA/LA/palette).
    Anything that isn't a Pillow-decodable raster — SVG, an already-WebP
    file, or a decode failure — is returned UNCHANGED with its stream
    rewound, so the caller's save path proceeds with the original."""
    from io import BytesIO

    from werkzeug.datastructures import FileStorage

    ext = os.path.splitext(secure_filename(uploaded.filename or ""))[1].lower()
    if ext in (".webp", ".svg"):
        return uploaded
    try:
        from PIL import Image, ImageOps

        raw = uploaded.read()
        im = ImageOps.exif_transpose(Image.open(BytesIO(raw)))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
        elif im.mode != "RGB":
            im = im.convert("RGB")
        out = BytesIO()
        # quality 82 matches thumbnails.py; method 6 = best compression
        # (a one-time cost on upload that shrinks every later download).
        im.save(out, format="WEBP", quality=82, method=6)
        out.seek(0)
        base = os.path.splitext(uploaded.filename or "image")[0]
        return FileStorage(stream=out, filename=base + ".webp", content_type="image/webp")
    except Exception:
        # Not a convertible image (or Pillow choked) — fall back to the
        # original bytes. Rewind so _save_upload's read() sees the file.
        try:
            uploaded.stream.seek(0)
        except Exception:
            pass
        return uploaded


def _save_upload(uploaded):
    """Save a Werkzeug FileStorage to uploads; also create/reuse a MediaItem. Returns (stored, original).

    Streams to disk in 1 MiB chunks — uploads run to multiple GB (full
    restore bundles ride the same MAX_CONTENT_LENGTH), so the payload
    must never sit fully in RAM. SVGs are the exception: the sanitizer
    and dimension normaliser need the whole (small) document in memory."""
    original = secure_filename(uploaded.filename) or "upload"
    ext = os.path.splitext(original)[1].lower()
    if ext in BLOCKED_UPLOAD_EXTENSIONS:
        abort(400, description=f"File type '{ext}' is not allowed.")
    if ext in ADMIN_ONLY_UPLOAD_EXTENSIONS:
        if not getattr(current_user, "is_authenticated", False) or not current_user.is_admin():
            abort(400, description=f"File type '{ext}' is only allowed for admins.")
    # Advance the frontend image cache-bust token so returning visitors
    # pick up the new/replaced image immediately (committed with the
    # caller's transaction). No-op for non-images and when autobump is off.
    if ext in imgcache.IMAGE_EXTENSIONS:
        imgcache.note_image_change()
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    if ext == ".svg":
        # Strip <script>, on*= handlers, and javascript: hrefs BEFORE the
        # dimension normaliser touches the file. SVG uploads are
        # admin-only (see ADMIN_ONLY_UPLOAD_EXTENSIONS) but an admin
        # uploading a vector logo from a designer's hand-off shouldn't
        # be a vector for XSS against other admins / visitors who later
        # navigate to the file directly — browsers execute inline
        # <script> in standalone SVGs. Same _sanitize_svg() that the
        # Custom Icons upload path uses.
        data = _sanitize_svg(uploaded.read())
        data = _normalize_svg_dimensions(data)
        h = hashlib.sha256(data).hexdigest()
        existing = MediaItem.query.filter_by(content_hash=h).first()
        if existing:
            return existing.stored_filename, existing.original_filename
        stored = f"{uuid.uuid4().hex}{ext}"
        path = os.path.join(upload_dir, stored)
        with open(path, "wb") as f:
            f.write(data)
        size = len(data)
        # Auto-generate a same-stem PNG twin for raster contexts that
        # can't show SVG — notably the branded form-submission emails
        # (see public.site_footer_logo_png). Best-effort; a missing
        # rasterizer just leaves no PNG and callers fall back.
        from ..svg_raster import svg_bytes_to_png

        svg_bytes_to_png(data, os.path.splitext(path)[0] + ".png", output_width=640)
    else:
        # Hash while streaming to a temp file in the destination dir, then
        # rename into place (same filesystem, so the move is atomic).
        # Dedupe costs a throwaway temp file instead of a full buffer.
        hasher = hashlib.sha256()
        size = 0
        tmp_path = os.path.join(upload_dir, f".tmp-{uuid.uuid4().hex}")
        try:
            with open(tmp_path, "wb") as f:
                while True:
                    chunk = uploaded.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    hasher.update(chunk)
                    size += len(chunk)
                    f.write(chunk)
            h = hasher.hexdigest()
            existing = MediaItem.query.filter_by(content_hash=h).first()
            if existing:
                os.unlink(tmp_path)
                return existing.stored_filename, existing.original_filename
            stored = f"{uuid.uuid4().hex}{ext}"
            os.replace(tmp_path, os.path.join(upload_dir, stored))
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
    m = MediaItem(
        stored_filename=stored,
        original_filename=original,
        content_hash=h,
        size_bytes=size,
        mime_type=getattr(uploaded, "mimetype", None),
        uploaded_by=getattr(current_user, "id", None),
    )
    db.session.add(m)
    db.session.flush()
    return stored, original


def _media_json(m):
    return {
        "id": m.id,
        "stored_filename": m.stored_filename,
        "original_filename": m.original_filename,
        "size_bytes": m.size_bytes,
        "mime_type": m.mime_type,
        "type": _media_type(m.original_filename),
    }


def _apply_file_upload(obj, uploaded, media_id):
    """Set stored_filename/original_filename on a row from either an upload or a media id."""
    if uploaded and uploaded.filename:
        obj.stored_filename, obj.original_filename = _save_upload(uploaded)
        return
    mid = (media_id or "").strip()
    if mid.isdigit():
        m = db.session.get(MediaItem, int(mid))
        if m:
            obj.stored_filename, obj.original_filename = m.stored_filename, m.original_filename


# The File Browser's kind filter: each kind and the ``_media_type``
# buckets it covers ("zzz" is the SQL bucket for any other extension).
MEDIA_KINDS = {
    "img": ("img",),
    "doc": ("pdf", "doc", "xls", "ppt"),
    "vid": ("vid",),
    "aud": ("aud",),
    "lottie": ("lottie",),
    "other": ("zzz",),
}


def _media_type(name):
    if not name:
        return "file"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext == "pdf":
        return "pdf"
    if ext in ("doc", "docx", "rtf", "odt", "txt", "md"):
        return "doc"
    if ext in ("xls", "xlsx", "csv", "ods"):
        return "xls"
    if ext in ("ppt", "pptx", "odp"):
        return "ppt"
    if ext in ("jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "avif"):
        return "img"
    if ext in ("mp4", "mov", "avi", "mkv", "webm"):
        return "vid"
    if ext in ("mp3", "wav", "m4a", "ogg", "flac"):
        return "aud"
    return "file"


def _delete_upload(stored):
    if not stored:
        return
    path = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _interface_stored_filenames():
    """Stored filenames currently used by site-wide interface assets
    (branding logo, frontend logo, Open Graph image). These are hidden
    from the File Browser so administrative uploads don't clutter the
    content library."""
    s = SiteSetting.query.first()
    if not s:
        return set()
    names = set()
    if s.footer_logo_filename:
        names.add(s.footer_logo_filename)
    if s.frontend_logo_filename:
        names.add(s.frontend_logo_filename)
    if s.og_image_filename:
        names.add(s.og_image_filename)
    if s.frontend_og_image_filename:
        names.add(s.frontend_og_image_filename)
    if s.favicon_filename:
        names.add(s.favicon_filename)
    if s.frontend_favicon_filename:
        names.add(s.frontend_favicon_filename)
    if s.frontend_404_image_filename:
        names.add(s.frontend_404_image_filename)
    return names


_PUB_URL_RE = re.compile(r'/pub/([^\s"\'<>?#]+)')


def _extract_body_pub_originals(html):
    """Return the set of ``original_filename`` values referenced as
    ``/pub/<filename>`` inside an HTML body chunk. Empty / None HTML
    returns an empty set. The /pub Flask route resolves each token
    back to a ``MediaItem`` via ``original_filename`` — callers can
    look the row up and pull its ``stored_filename`` for cleanup."""
    if not html:
        return set()
    return set(_PUB_URL_RE.findall(html))


def _collect_body_inline_stored(html):
    """Resolve every ``/pub/<original_filename>`` inside a body HTML
    chunk to its current ``stored_filename`` via the MediaItem catalog.
    Returns a list (de-duplicated) of stored filenames that the inline
    images on this body reference — caller pipes each through
    ``_cleanup_retired_asset`` after the parent row is deleted so the
    reference-count scan inside the helper doesn't see the dying row."""
    originals = _extract_body_pub_originals(html)
    if not originals:
        return []
    rows = MediaItem.query.filter(MediaItem.original_filename.in_(originals)).all()
    seen = set()
    out = []
    for m in rows:
        if m.stored_filename and m.stored_filename not in seen:
            seen.add(m.stored_filename)
            out.append(m.stored_filename)
    return out


def _picked_image_filename(field):
    """The stored filename of the image a File Browser pick posted in
    ``field`` (a MediaItem id), or None when it is missing, unknown or
    not an image."""
    raw = (request.form.get(field) or "").strip()
    if not raw.isdigit():
        return None
    m = db.session.get(MediaItem, int(raw))
    if not m or not m.stored_filename:
        return None
    ext = os.path.splitext(m.stored_filename)[1].lower()
    return m.stored_filename if ext in imgcache.IMAGE_EXTENSIONS else None


def _cleanup_retired_asset(stored):
    """Delete a file from disk and its MediaItem row, but only if nothing
    else in the system still references it. References checked:

      - SiteSetting branding columns (logos, OG, favicon, 404)
      - MeetingFile.stored_filename
      - LibraryItem.stored_filename + thumbnail_filename
      - Meeting.logo_filename
      - Post / Story.featured_image_filename
      - Page.og_image_filename, live or in a draft
      - INLINE references inside Post / Story / BlogPost / Page body
        HTML (``/pub/<original_filename>`` tokens). The body scan
        protects inline screenshots a WP import (or block editor)
        pasted into one post that another post still embeds.

    Safe to call with None or a filename that's already gone."""
    if not stored:
        return
    s = SiteSetting.query.first()
    if s and stored in (
        s.footer_logo_filename,
        s.frontend_logo_filename,
        s.og_image_filename,
        s.frontend_og_image_filename,
        s.favicon_filename,
        s.frontend_favicon_filename,
        s.frontend_404_image_filename,
    ):
        return  # still referenced by another interface asset
    refs = (
        MeetingFile.query.filter_by(stored_filename=stored).count()
        + LibraryItem.query.filter_by(stored_filename=stored).count()
        + LibraryItem.query.filter_by(thumbnail_filename=stored).count()
        + Meeting.query.filter_by(logo_filename=stored).count()
        + Post.query.filter_by(featured_image_filename=stored).count()
        + Story.query.filter_by(featured_image_filename=stored).count()
        # Page preview images, live or in a saved draft.
        + Page.query.filter_by(og_image_filename=stored).count()
        + Page.query.filter(Page.draft_json.contains('"' + stored + '"')).count()
    )
    if refs > 0:
        return
    # Post gallery references — the column stores a JSON list of
    # stored filenames so a straight equality query doesn't work.
    # LIKE-scan against the JSON blob; this is rare enough (only
    # triggered on retire) that the table-scan cost doesn't show
    # up in latency budgets. Wrap the needle in quotes so a longer
    # filename that *contains* the stored name as a substring
    # doesn't generate a false positive.
    gallery_token = '"' + stored.replace('"', '\\"') + '"'
    gallery_refs = Post.query.filter(Post.gallery_json.contains(gallery_token)).count()
    if gallery_refs > 0:
        return
    # Inline body image survival — if any post / story / blog body
    # still embeds /pub/<original_filename> pointing at this stored
    # file, keep it alive. Resolve stored -> original through the
    # MediaItem catalog so the body LIKE-scan matches the URL shape
    # the public /pub route resolves on render.
    m_item = MediaItem.query.filter_by(stored_filename=stored).first()
    if m_item and m_item.original_filename:
        token = "/pub/" + m_item.original_filename
        body_refs = (
            Post.query.filter(Post.body.contains(token)).count()
            + Story.query.filter(Story.body.contains(token)).count()
            + BlogPost.query.filter(BlogPost.body.contains(token)).count()
            # Block-builder posts, and the block version kept
            # when a post is converted to Markdown.
            + BlogPost.query.filter(BlogPost.body_blocks_json.contains(token)).count()
            + BlogPost.query.filter(BlogPost.body_blocks_backup_json.contains(token)).count()
        )
        if body_refs > 0:
            return
    # Drop any cached thumbnails generated from this source so they
    # don't linger as orphans in the uploads dir.
    try:
        from .. import thumbnails

        thumbnails.cleanup_for(stored)
    except Exception:  # noqa: BLE001 — cleanup is best-effort
        pass
    _delete_upload(stored)
    # Drop the auto-generated PNG twin of a retired SVG (see _save_upload).
    # _delete_upload no-ops when the sibling doesn't exist, so this is safe
    # for SVGs uploaded before the twin existed.
    if stored.lower().endswith(".svg"):
        _delete_upload(os.path.splitext(stored)[0] + ".png")
    MediaItem.query.filter_by(stored_filename=stored).delete()
    db.session.flush()
