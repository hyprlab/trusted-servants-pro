# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the admin editors return after a save: date parsing and the JSON
payloads the in-place save buttons read."""

import time
from datetime import datetime

from flask import get_flashed_messages, jsonify, request, url_for

# ============================================================================
# Posts (announcements + events)
# ============================================================================


def _parse_post_dt(value):
    """Parse the HTML5 ``datetime-local`` format the form submits.
    Returns None on empty / invalid input."""
    if not value:
        return None
    s = (value or "").strip()
    if not s:
        return None
    # datetime-local omits seconds: 2026-04-25T18:30
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _fmt_post_dt(dt):
    """Format a stored DateTime back into the value attribute the
    HTML5 ``datetime-local`` input expects."""
    if dt is None:
        return ""
    return dt.strftime("%Y-%m-%dT%H:%M")


def _post_save_wants_json():
    """The post editor's yellow save bar submits through fetch so the
    admin keeps their scroll position and their place in a long form.
    Anything else — a no-JS form post, the top-of-page Publish / Move to
    Drafts buttons — falls back to the flash + redirect path."""
    return request.headers.get("X-Requested-With") == "fetch"


def _post_save_payload(post):
    """What the save bar needs to reconcile the page with the row we just
    wrote, without reloading it. Everything here is something the server
    can change during a save: the slug gets normalised (and may gain a
    -2 suffix), the featured image may be replaced or cleared, and the
    gallery may gain uploads or lose removed tiles.

    Image URLs carry a ``v`` cache-buster because their paths are keyed
    on the post id alone — without it the browser would keep showing the
    image that was there before the save."""
    stamp = int(time.time())
    featured = None
    if post.featured_image_filename:
        featured = url_for("public.post_featured_image", pid=post.id, v=stamp)
    gallery = [
        {"name": fname, "url": url_for("public.post_gallery_image", pid=post.id, idx=i, thumb=240, v=stamp)}
        for i, fname in enumerate(post.gallery_filenames or [])
    ]
    return {
        "ok": True,
        "post_id": post.id,
        # ``slug`` is the effective public URL segment; ``slug_field`` is
        # what belongs back in the input (blank when it's title-derived,
        # which is how the form signals "keep deriving").
        "slug": post.public_slug,
        "slug_field": post.slug or "",
        "featured_image": featured,
        "gallery": gallery,
        "flashes": [{"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)],
    }


def _editor_save_payload(slug, slug_field, image_endpoint=None, **image_args):
    """The story and blog editors' save bar answer: the same keys as
    ``_post_save_payload`` minus the gallery. The featured image URL (from
    ``image_endpoint``, or None when there is no image) carries a ``v``
    cache-buster, since its path is keyed on the row id alone."""
    featured = None
    if image_endpoint:
        featured = url_for(image_endpoint, v=int(time.time()), **image_args)
    return {
        "ok": True,
        "slug": slug,
        "slug_field": slug_field or "",
        "featured_image": featured,
        "flashes": [{"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)],
    }


def _editor_save_failed():
    """The save bar's answer to a refused save: the flashes, no row."""
    return jsonify(
        {
            "ok": False,
            "flashes": [{"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)],
        }
    ), 400
