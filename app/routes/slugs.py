# SPDX-License-Identifier: AGPL-3.0-or-later
"""Slugs for meetings, posts, stories and blog posts: normalizing, keeping
them unique and recording old slugs for redirects."""

from datetime import datetime

from flask_login import current_user

from ..models import BlogPost, Post, Story, db


def _normalize_slug(value):
    """Lowercase, replace any non-alphanumeric run with a single hyphen,
    strip leading/trailing hyphens, cap at 200 chars. Returns None for
    blank/empty input so callers can store NULL and let
    ``Meeting.public_slug`` / ``Post.public_slug`` fall back to the
    title-derived default."""
    import re as _re

    if not value:
        return None
    s = _re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return s[:200] or None


def _record_slug_change(entity_type, entity_id, old_slug, new_slug):
    """Append a row to ``EntitySlugHistory`` capturing the before/after
    public slugs for an entity. Caller is responsible for skipping when
    they're equal."""
    from ..models import EntitySlugHistory

    db.session.add(
        EntitySlugHistory(
            entity_type=entity_type,
            entity_id=entity_id,
            old_slug=old_slug,
            new_slug=new_slug,
            changed_by=getattr(current_user, "id", None) if hasattr(current_user, "id") else None,
        )
    )


def _unique_post_slug(base_slug, *, exclude_id=None):
    """Given a target slug, return one that's guaranteed not to collide
    with any other Post.public_slug. Appends ``-2``, ``-3``, ... until
    unique. Returns None when the input is blank.

    Two posts with the same ``public_slug`` would render the same URL
    (``/event/<slug>``, ``/announcement/<slug>``) — the route layer
    walks candidates in id order so the older one wins and the newer
    one becomes unreachable. Force uniqueness at save time so every
    post gets its own URL.
    """
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = Post.query
    if exclude_id is not None:
        q = q.filter(Post.id != exclude_id)
    used = {p.public_slug for p in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_story_slug(base_slug, *, exclude_id=None):
    """Same uniqueness sweep as ``_unique_post_slug``, scoped to Story
    so the public ``/stories/<slug>`` route can rely on each row owning
    its URL."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = Story.query
    if exclude_id is not None:
        q = q.filter(Story.id != exclude_id)
    used = {st.public_slug for st in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_blog_slug(base_slug, *, exclude_id=None):
    """Same uniqueness sweep as ``_unique_post_slug``, scoped to
    BlogPost so the public ``/blog/<slug>`` route can rely on each
    row owning its URL."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = BlogPost.query
    if exclude_id is not None:
        q = q.filter(BlogPost.id != exclude_id)
    used = {bp.public_slug for bp in q.all()}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _unique_blog_taxonomy_slug(model, base_slug, *, exclude_id=None):
    """Slug uniqueness sweep for BlogCategory / BlogTag. Each taxonomy
    has a unique ``slug`` column with its own URL surface, so we
    auto-disambiguate by appending ``-2``, ``-3``, ... until free."""
    base = _normalize_slug(base_slug)
    if not base:
        return None
    q = model.query
    if exclude_id is not None:
        q = q.filter(model.id != exclude_id)
    used = {row.slug for row in q.all() if row.slug}
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    return candidate


def _parse_date_only(value):
    """Parse a yyyy-mm-dd from the HTML5 date input. Returns None on
    empty / invalid input."""
    if not value:
        return None
    s = (value or "").strip()
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None
