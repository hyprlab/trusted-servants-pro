# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lookups templates call while rendering: backup targets, slug history,
image shapes, locations, intergroup officers, and the libraries and blog
posts that page blocks show."""

from ..models import db


def _backup_targets_for_template():
    try:
        from ..models import BackupTarget

        return BackupTarget.query.order_by(BackupTarget.created_at.desc()).all()
    except Exception:  # noqa: BLE001
        return []


def _is_offsite(url):
    """True when a link leaves this site: an http(s) address on
    another host. Lists of files mark those with a link-out icon."""
    from urllib.parse import urlsplit

    from flask import request

    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    try:
        here = request.host.lower()
    except RuntimeError:
        here = ""
    return parts.netloc.lower() != here


# Slug-change history rows for a given (kind, entity_id) pair, ordered
# newest-first. Used by the URL-history timeline rendered on the
# meeting and post edit screens.
def _slug_history_rows(kind, entity_id):
    from ..models import EntitySlugHistory

    if not entity_id:
        return []
    return (
        EntitySlugHistory.query.filter_by(entity_type=kind, entity_id=entity_id)
        .order_by(EntitySlugHistory.changed_at.desc())
        .all()
    )


# Natural pixel dimensions of an uploaded image, as
# ``{'w', 'h', 'ratio', 'portrait'}`` — or None when the file is
# missing / not a decodable raster. Detail templates use this to
# tell a poster-shaped (taller-than-wide) featured image from a
# landscape one so the former can be shown whole instead of being
# cropped into the landscape frame. `portrait` carries a small
# tolerance so a near-square image still takes the fixed frame.
def _image_shape(filename, portrait_ratio=0.95):
    from ..thumbnails import image_dimensions

    dims = image_dimensions(filename)
    if not dims:
        return None
    w, h = dims
    return {"w": w, "h": h, "ratio": w / h, "portrait": (w / h) < portrait_ratio}


# `lookup_locations_by_ids(ids)` — bulk fetch Location rows for the
# meeting_locations footer block's `predefined_ids`. Returned in
# arbitrary order (the partial re-orders to the admin's checklist
# order). Returns [] when given an empty/falsy iterable so the
# partial's `{% if %}` guard works without surprises.
def _lookup_locations_by_ids(ids):
    if not ids:
        return []
    from ..models import Location

    return Location.query.filter(Location.id.in_(ids)).all()


# `now_year()` — small convenience for the footer copyright `{year}`
# placeholder substitution. Computed at render time so a long-running
# process doesn't get stuck on last year's value.
def _now_year():
    from datetime import datetime

    return datetime.utcnow().year


# Intergroup officers — repeatable contact roster managed under
# Settings → Global. Two helpers:
#   • `intergroup_officers()` returns the full ordered list (used
#     by the page editor to populate the `intergroup_member` block's
#     dropdown of all officers).
#   • `intergroup_officer(id)` resolves a single row by id (used by
#     the public block renderer to look up the chosen officer at
#     request time).
def _intergroup_officers():
    from ..models import IntergroupOfficer

    return IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id).all()


def _intergroup_officer(oid):
    from ..models import IntergroupOfficer

    try:
        oid = int(oid)
    except (TypeError, ValueError):
        return None
    if not oid:
        return None
    return db.session.get(IntergroupOfficer, oid)


# Library lookups for the page-block renderer:
#   • `library_block_data(library_id, mode, item_ids)` resolves to
#     `(library, items)` at request time, applying the granular
#     filter when mode='granular'. Returns (None, []) if the library
#     doesn't exist so the renderer can short-circuit cleanly.
#   • `all_libraries()` returns every library (sorted) for the
#     editor's picker dropdown — surfaced via window.tspLibraries
#     in frontend_page_edit.html so the Library block's settings
#     panel can populate without an extra round-trip.
def _library_block_data(library_id, mode="all", item_ids=None, sort="manual"):
    """Resolve a Library + the items the block should render.

    ``sort`` is applied AFTER the granular filter so hand-picked
    subsets honour the requested order. Recognised values:
      - ``manual``     → library position then id (default)
      - ``name-asc``   → A → Z by title (case-insensitive)
      - ``name-desc``  → Z → A
      - ``date-desc``  → newest first by created_at
      - ``date-asc``   → oldest first
    Any unrecognised value falls back to manual."""
    from ..models import Library, LibraryItem

    try:
        lid = int(library_id or 0)
    except (TypeError, ValueError):
        lid = 0
    if not lid:
        return (None, [])
    lib = db.session.get(Library, lid)
    if lib is None:
        return (None, [])
    items = (
        LibraryItem.query.filter_by(library_id=lib.id).order_by(LibraryItem.position, LibraryItem.id).all()
    )
    if (mode or "all") == "granular":
        wanted = set()
        for i in item_ids or []:
            try:
                wanted.add(int(i))
            except (TypeError, ValueError):
                pass
        items = [it for it in items if it.id in wanted]
    s = (sort or "manual").lower()
    if s == "name-asc":
        items = sorted(items, key=lambda it: (it.title or "").lower())
    elif s == "name-desc":
        items = sorted(items, key=lambda it: (it.title or "").lower(), reverse=True)
    elif s == "date-desc":
        from datetime import datetime

        items = sorted(items, key=lambda it: it.created_at or datetime.min, reverse=True)
    elif s == "date-asc":
        from datetime import datetime

        items = sorted(items, key=lambda it: it.created_at or datetime.min)
    return (lib, items)


def _all_libraries():
    from ..models import Library

    return Library.query.order_by(Library.name).all()


# Blog block data — resolves the post list a page-embedded blog
# block should render, plus the matching category/tag for the
# block's header. Filters apply per-block: a single Blog table
# can power many distinct frontend "blogs" by scoping each
# embed to a different category or tag.
def _blog_block_data(
    category_id=0, tag_id=0, *, sort="newest", max_items=0, only_featured=False, only_pinned=False
):
    """Return ``(category, tag, posts)`` for a blog block. The
    posts query filters out drafts + archives (so the public
    view never sees them), then narrows by category / tag and
    applies the requested sort. ``max_items`` of 0 = show every
    match; a positive int caps the list."""

    from ..models import BlogCategory, BlogPost, BlogTag

    try:
        cid = int(category_id or 0)
    except (TypeError, ValueError):
        cid = 0
    try:
        tid = int(tag_id or 0)
    except (TypeError, ValueError):
        tid = 0
    category = db.session.get(BlogCategory, cid) if cid else None
    tag = db.session.get(BlogTag, tid) if tid else None

    q = BlogPost.query.filter(BlogPost.is_archived.is_(False), BlogPost.is_draft.is_(False))
    if category:
        q = q.filter(BlogPost.categories.any(BlogCategory.id == category.id))
    if tag:
        q = q.filter(BlogPost.tags.any(BlogTag.id == tag.id))
    if only_featured:
        q = q.filter(BlogPost.is_featured.is_(True))
    if only_pinned:
        q = q.filter(BlogPost.is_pinned.is_(True))
    s = (sort or "newest").lower()
    if s == "oldest":
        q = q.order_by(
            BlogPost.is_pinned.desc(), BlogPost.published_at.asc().nulls_last(), BlogPost.created_at.asc()
        )
    elif s == "title":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.title.asc())
    elif s == "random":
        from sqlalchemy import func as _func

        q = q.order_by(BlogPost.is_pinned.desc(), _func.random())
    else:  # newest
        q = q.order_by(
            BlogPost.is_pinned.desc(),
            BlogPost.published_at.desc().nulls_last(),
            BlogPost.created_at.desc(),
        )
    try:
        limit = int(max_items or 0)
    except (TypeError, ValueError):
        limit = 0
    if limit > 0:
        q = q.limit(limit)
    posts = q.all()
    return (category, tag, posts)


def _all_blog_categories():
    from ..models import BlogCategory

    return BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()


def _all_blog_tags():
    from ..models import BlogTag

    return BlogTag.query.order_by(BlogTag.name).all()
