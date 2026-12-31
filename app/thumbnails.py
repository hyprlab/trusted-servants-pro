# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lazy server-side thumbnail generation for uploaded images.

Used to keep admin and public list pages fast — instead of having every
row load the full-size featured image (often 1–4 MB each), the route
serving featured images takes a ``?thumb=<size>`` query param that
returns a fitted-into-<size>x<size> thumbnail. The first request for a
size generates the thumbnail file and writes it next to the source in
``UPLOAD_FOLDER``; subsequent requests just `send_from_directory` the
cached file.

Filename convention: a source uploaded as ``ab12cd34.jpg`` gets a
240px thumb at ``ab12cd34_thumb_240.jpg``. The ``_thumb_<N>`` suffix
makes thumbnails easy to identify + clean up when the source image is
retired (see ``thumbnails.cleanup_for(filename)``).

Animated GIFs and SVGs (vector) are returned as the source — Pillow
handles them poorly for our use case, and they're already small
enough.
"""

import os
import threading

from flask import current_app

# Sizes the public + admin templates may request. Anything not in this
# allowlist falls back to the source image — keeps the on-disk cache
# from ballooning when a malicious / sloppy template requests
# arbitrary sizes.
ALLOWED_SIZES = (120, 240, 400, 720, 1080, 1920)

# Pillow's `thumbnail()` is not thread-safe across the same source
# file. A boot-wide lock is plenty since thumbnail generation is rare
# (one-off per image-size combo).
_LOCK = threading.Lock()


def thumb_filename_for(filename, size):
    """Compute the on-disk thumb filename for a source + size. Pure —
    doesn't touch the filesystem. JPEG / WebP / PNG keep their
    extension; everything else gets `.jpg` since we'll re-encode."""
    if not filename or size not in ALLOWED_SIZES:
        return None
    base, ext = os.path.splitext(filename)
    ext_lower = ext.lower()
    out_ext = ext_lower if ext_lower in (".jpg", ".jpeg", ".png", ".webp") else ".jpg"
    return f"{base}_thumb_{size}{out_ext}"


def _flat(im):
    """The picture without its alpha channel, over white: JPEG has none."""
    from PIL import Image

    if im.mode == "P":
        im = im.convert("RGBA")
    if im.mode not in ("RGBA", "LA"):
        return im.convert("RGB")
    ground = Image.new("RGB", im.size, (255, 255, 255))
    ground.paste(im, mask=im.split()[-1])
    return ground


def _save_thumb(src_path, thumb_path, size, jpeg_quality=82):
    """Write the thumbnail under a passing name, then move it into place:
    another request must never be sent a half-written file. Without a
    ``size`` it is as large as the source."""
    from PIL import Image, ImageOps

    base, ext = os.path.splitext(thumb_path)
    ext = ext.lower()
    how = {
        ".png": {"compress_level": 6},
        ".webp": {"quality": 82},
        ".jpg": {"quality": jpeg_quality, "progressive": True},
    }
    passing = f"{base}.{os.getpid()}.part{ext}"
    try:
        with Image.open(src_path) as im:
            # Honor EXIF rotation so portrait photos don't render sideways.
            im = ImageOps.exif_transpose(im)
            if size:
                im.thumbnail((size, size), Image.LANCZOS)
            if ext in (".jpg", ".jpeg"):
                im = _flat(im)
            im.save(passing, optimize=True, **how.get(ext, how[".jpg"]))
        os.replace(passing, thumb_path)
    finally:
        if os.path.isfile(passing):
            os.unlink(passing)


def ensure_thumb(filename, size, *, upload_dir=None):
    """Lazy-generate (if missing) and return the thumb filename. On
    failure (Pillow can't open, file missing, etc.) returns None so
    the caller can fall back to the source image."""
    thumb_name = thumb_filename_for(filename, size)
    if not thumb_name:
        return None
    upload_dir = upload_dir or current_app.config["UPLOAD_FOLDER"]
    # SVGs and GIFs: let the caller fall back to the source.
    if filename.lower().endswith((".svg", ".gif")):
        return None
    return _ensure(upload_dir, filename, thumb_name, size)


def _ensure(upload_dir, filename, made_name, size, **how):
    """``made_name``, made from the source ``filename`` unless it is there.
    None when it can't be."""
    made_path, src_path = (os.path.join(upload_dir, name) for name in (made_name, filename))
    if os.path.isfile(made_path):
        return made_name
    if not os.path.isfile(src_path):
        return None
    with _LOCK:
        # Another request may have just made it.
        if os.path.isfile(made_path):
            return made_name
        try:
            _save_thumb(src_path, made_path, size, **how)
        except Exception:  # noqa: BLE001 - a thumbnail is best-effort
            return None
    return made_name


# The "8" of a 0 to 10 scale.
JPEG_QUALITY = 80


def ensure_jpeg(filename, size=None):
    """The JPEG version of an uploaded picture, made if it is missing: whole,
    or as its thumbnail of ``size``. None when it can't be made. It goes by
    the source's name ending in .jpg, so ``cleanup_for`` that name clears the
    thumbnails."""
    whole = f"{os.path.splitext(filename)[0]}.jpg"
    name = thumb_filename_for(whole, size) if size else whole
    if not name:
        return None
    folder = current_app.config["UPLOAD_FOLDER"]
    return _ensure(folder, filename, name, size, jpeg_quality=JPEG_QUALITY)


# Pixel dimensions keyed by (filename, mtime, byte-size) so a replaced
# upload reusing the same name never serves stale numbers. Bounded — a
# portal with thousands of images would otherwise grow this map without
# limit; when the cap is hit the map is simply dropped and refilled.
_DIM_CACHE = {}
_DIM_CACHE_MAX = 512


def image_dimensions(filename, *, upload_dir=None):
    """Return ``(width, height)`` in pixels for an uploaded image, or
    ``None`` when the file is missing / not a Pillow-decodable raster
    (SVG, corrupt file, Pillow absent).

    Cheap enough to call during a render: Pillow reads only the image
    header here — the pixel data is never decoded. EXIF orientation is
    honored (a phone photo tagged 90°-rotated reports the dimensions
    the browser will actually paint), matching what
    ``ensure_thumb``'s ``exif_transpose`` produces.
    """
    if not filename:
        return None
    upload_dir = upload_dir or current_app.config["UPLOAD_FOLDER"]
    path = os.path.join(upload_dir, filename)
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (filename, st.st_mtime_ns, st.st_size)
    if key in _DIM_CACHE:
        return _DIM_CACHE[key]
    dims = None
    if os.path.splitext(filename)[1].lower() != ".svg":
        try:
            from PIL import Image

            with Image.open(path) as im:
                w, h = im.size
                # 5–8 are the transposed orientations: the stored
                # raster is rotated relative to how it's displayed, so
                # the on-screen box is the swapped pair.
                try:
                    orientation = im.getexif().get(0x0112)
                except Exception:  # noqa: BLE001 — broken EXIF is not fatal
                    orientation = None
                if orientation in (5, 6, 7, 8):
                    w, h = h, w
                dims = (w, h) if w and h else None
        except Exception:  # noqa: BLE001 — dimensions are best-effort
            dims = None
    if len(_DIM_CACHE) >= _DIM_CACHE_MAX:
        _DIM_CACHE.clear()
    _DIM_CACHE[key] = dims
    return dims


def cleanup_for(filename, *, upload_dir=None):
    """Delete every cached thumb for a given source filename. Called
    from the upload-cleanup helpers when the source image is replaced
    or the row referencing it is deleted, so stale thumbs don't pile
    up in the uploads folder."""
    if not filename:
        return
    upload_dir = upload_dir or current_app.config["UPLOAD_FOLDER"]
    for size in ALLOWED_SIZES:
        thumb_name = thumb_filename_for(filename, size)
        if not thumb_name:
            continue
        thumb_path = os.path.join(upload_dir, thumb_name)
        try:
            if os.path.isfile(thumb_path):
                os.unlink(thumb_path)
        except OSError:
            pass
