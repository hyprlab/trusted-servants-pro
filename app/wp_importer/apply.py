# SPDX-License-Identifier: AGPL-3.0-or-later
"""The plan and the commit: ``compile_plan`` resolves what each post
becomes, and ``apply_plan`` previews or creates the rows, the blog
categories and tags, and the images."""

import re
from datetime import datetime

from .acf import _acf_preview_value, _extract_target_fields
from .fields import TARGETS
from .images import _INLINE_SKIP_PREFIXES, rewrite_inline_images

# ---------------------------------------------------------------------------
# Plan compile + apply
# ---------------------------------------------------------------------------


def compile_plan(posts, mapping):
    """Walk every post and produce an action dict per post.

    Each action is ``{target, post, slug, conflict}`` — ``target`` is one
    of the TARGETS values, ``slug`` is the resolved unique-within-target
    slug, ``conflict`` is None when the slug doesn't clash with any
    existing row (or "slug-exists" when it does).

    Slug conflict resolution: rather than rejecting clashing posts, the
    apply phase auto-suffixes ``-2``, ``-3``, etc. via the same uniqueness
    helpers Stories/Posts already use. ``conflict`` is reported here so
    the dry-run preview can call out the rename to the admin.
    """
    from ..models import BlogPost, Post, Story

    actions = []
    by_slug = {
        "stories": {s.public_slug for s in Story.query.all()},
        "announcements": {p.public_slug for p in Post.query.filter(Post.is_announcement.is_(True)).all()},
        "events": {p.public_slug for p in Post.query.filter(Post.is_event.is_(True)).all()},
        "blog": {bp.public_slug for bp in BlogPost.query.all()},
    }
    for p in posts:
        target = (mapping.get(p["key"]) or "skip").strip()
        if target not in TARGETS or target == "skip":
            actions.append({"target": "skip", "post": p, "slug": None, "conflict": None})
            continue
        slug = _slugify((p.get("slug") or "") or (p.get("title") or ""))
        conflict = "slug-exists" if (slug and slug in by_slug.get(target, set())) else None
        actions.append({"target": target, "post": p, "slug": slug, "conflict": conflict})
    return actions


def _slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    return s[:200] or None


def _unique_slug(base, used):
    """Auto-suffix a slug with ``-2``, ``-3``, … until it doesn't appear
    in ``used`` (the in-process tracking of already-claimed slugs for the
    current target table). Mutates ``used`` to claim the resolved slug.
    """
    if not base:
        return None
    candidate = base
    n = 2
    while candidate in used:
        candidate = f"{base}-{n}"
        n += 1
    used.add(candidate)
    return candidate


def apply_plan(
    actions,
    *,
    dry_run=True,
    image_cb=None,
    created_by=None,
    category_meta=None,
    tag_meta=None,
    archive_keys=None,
    field_mapping=None,
    count_inline=True,
):
    """Walk a compiled plan and either render a preview (dry_run=True)
    or commit it (dry_run=False).

    ``category_meta`` and ``tag_meta`` are optional ``{name → {slug,
    description?}}`` dicts harvested from the source (WP REST or CSV).
    They drive how blog-targeted rows wire into ``BlogCategory`` /
    ``BlogTag``: matching by slug first, then case-insensitive name;
    net-new rows are created when neither matches.

    Returns ``{counts, rows, warnings}``:
      counts.{stories,announcements,events,blog,skipped,renamed,
              image_failed,blog_categories_created,blog_tags_created,
              blog_categories_matched,blog_tags_matched}
      rows  — list of {target, id (None on dry-run), title, slug,
                       image_status, was_renamed,
                       categories (blog-only list of names),
                       tags (blog-only list of names)}
      warnings — list of "post X: …" strings the UI surfaces in red.
    """
    from ..models import BlogCategory, BlogPost, BlogTag, Post, Story, db

    counts = {
        "stories": 0,
        "announcements": 0,
        "events": 0,
        "blog": 0,
        "skipped": 0,
        "renamed": 0,
        "image_failed": 0,
        "archived": 0,
        "drafts": 0,
        "inline_images_downloaded": 0,
        "inline_images_failed": 0,
        "blog_categories_created": 0,
        "blog_tags_created": 0,
        "blog_categories_matched": 0,
        "blog_tags_matched": 0,
        "acf_fields_applied": 0,
        "acf_rows_enriched": 0,
    }
    rows = []
    warnings = []

    used_slugs = {
        "stories": {s.public_slug for s in Story.query.all()},
        "announcements": {p.public_slug for p in Post.query.filter(Post.is_announcement.is_(True)).all()},
        "events": {p.public_slug for p in Post.query.filter(Post.is_event.is_(True)).all()},
        "blog": {bp.public_slug for bp in BlogPost.query.all()},
    }

    # Pre-load existing blog taxonomy rows so the resolver can match by
    # slug or name without an N+1 query per post. Slug index wins; name
    # index is the case-insensitive fallback. Same indexes get mutated
    # when the resolver creates new rows so the next post in the loop
    # picks up the row we just added.
    cat_meta = category_meta or {}
    tag_meta = tag_meta or {}
    if not dry_run:
        cat_by_slug = {c.slug: c for c in BlogCategory.query.all() if c.slug}
        cat_by_lname = {(c.name or "").lower(): c for c in BlogCategory.query.all()}
        tag_by_slug = {t.slug: t for t in BlogTag.query.all() if t.slug}
        tag_by_lname = {(t.name or "").lower(): t for t in BlogTag.query.all()}
    else:
        # Dry-run: read-only previews — track which slugs / names exist
        # so the count of "would create" is accurate without committing.
        cat_by_slug = {c.slug: True for c in BlogCategory.query.all() if c.slug}
        cat_by_lname = {(c.name or "").lower(): True for c in BlogCategory.query.all()}
        tag_by_slug = {t.slug: True for t in BlogTag.query.all() if t.slug}
        tag_by_lname = {(t.name or "").lower(): True for t in BlogTag.query.all()}

    # Track names already attributed to a "would create" outcome during
    # this dry-run so two posts that share a never-before-seen tag
    # don't both show up as +1 created.
    dry_seen_cats = set()
    dry_seen_tags = set()

    for a in actions:
        t = a["target"]
        p = a["post"]
        if t == "skip":
            counts["skipped"] += 1
            rows.append(
                {
                    "target": "skip",
                    "id": None,
                    "title": p["title"],
                    "slug": None,
                    "image_status": None,
                    "was_renamed": False,
                    "categories": [],
                    "tags": [],
                    "acf_applied": [],
                }
            )
            continue

        # Resolve final slug (auto-suffix on conflict).
        base = a.get("slug") or _slugify(p["title"])
        final_slug = _unique_slug(base, used_slugs.setdefault(t, set()))
        was_renamed = bool(base and final_slug and final_slug != base)
        if was_renamed:
            counts["renamed"] += 1

        # Featured image — image_cb may return either a single
        # stored-filename string (legacy shape) or a (stored, original)
        # tuple (new richer shape so the inline rewriter can build
        # public URLs). Featured image only needs the stored value.
        img_filename = None
        img_status = None
        url = p.get("featured_image_url") or None
        if url:
            if dry_run:
                img_status = "would-download"
            elif image_cb:
                try:
                    cb_result = image_cb(url)
                    if isinstance(cb_result, tuple) and cb_result:
                        img_filename = cb_result[0]
                    else:
                        img_filename = cb_result
                    img_status = "downloaded" if img_filename else "skipped"
                except Exception as e:  # noqa: BLE001
                    counts["image_failed"] += 1
                    warnings.append(f"{p['title'][:60]} — image download failed: {e}")
                    img_status = "failed"

        # Inline images in the post body — walk every <img src/srcset>
        # and rewrite to a freshly-downloaded /pub/<filename> copy so
        # the imported post no longer depends on the source WP site.
        # On dry-run we just count (skip the actual download); on
        # commit the rewriter mutates the body HTML in place.
        body_html = p.get("body_html") or ""
        if body_html and "<img" in body_html.lower():
            if dry_run and count_inline:
                # Heuristic count of <img src=…>/srcset URLs that
                # would be downloaded — exercise the same skip-prefix
                # rules and srcset-splitting logic the real rewriter
                # uses so the preview total matches commit reality.
                try:
                    from bs4 import BeautifulSoup

                    soup_preview = BeautifulSoup(body_html, "html.parser")
                    seen_urls = set()

                    def _maybe_add(u):
                        u = (u or "").strip()
                        if not u:
                            return
                        if any(u.lower().startswith(pfx) for pfx in _INLINE_SKIP_PREFIXES):
                            return
                        seen_urls.add(u)

                    for img in soup_preview.find_all("img"):
                        _maybe_add(img.get("src"))
                        srcset = img.get("srcset") or ""
                        for part in srcset.split(","):
                            bits = part.strip().split()
                            if bits:
                                _maybe_add(bits[0])
                    counts["inline_images_downloaded"] += len(seen_urls)
                except ImportError:
                    pass
            elif image_cb:
                body_html = rewrite_inline_images(body_html, image_cb, counts, warnings, p.get("title", ""))

        # Build the row
        try:
            d = datetime.strptime(p["date"], "%Y-%m-%d").date() if p.get("date") else None
        except (ValueError, TypeError):
            d = None

        row_categories = []
        row_tags = []
        acf_applied = []

        is_archived = bool(archive_keys and p.get("key") in archive_keys)
        is_draft = bool(p.get("is_draft"))
        # Resolve the original WP publish timestamp from the `datetime`
        # field (full ISO) when available, falling back to `date`
        # (YYYY-MM-DD → midnight). NULL when neither parses so the
        # save handler can default to "now" upstream.
        published_at = None
        for raw in (p.get("datetime"), p.get("date")):
            if not raw:
                continue
            for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
                try:
                    published_at = datetime.strptime(raw[:19], fmt)
                    break
                except (ValueError, TypeError):
                    continue
            if published_at:
                break
        # Resolve the user-defined (or legacy-auto) custom-field mapping
        # for this target up front so EVERY post type — not just events /
        # announcements — can pick up extra fields. ``mapped`` is
        # {dest_col: coerced_value}; ``mapped_cols`` is the applied list
        # for the preview. ``resolved_summary`` lets a dedicated summary
        # field override the WP excerpt.
        mapped, mapped_cols = _extract_target_fields(p.get("acf") or {}, t, field_mapping)
        acf_applied = [{"col": c, "value": _acf_preview_value(mapped.get(c))} for c in mapped_cols]
        resolved_summary = mapped.get("summary") or (
            (p.get("summary") or None) and p["summary"][:500] or None
        )

        if t == "stories":
            row = Story(
                title=p["title"][:255],
                # Only persist explicit slug when the slug differs from
                # the title-derived default — keeps Story.public_slug
                # tracking the title on subsequent renames.
                slug=(final_slug if final_slug != _slugify(p["title"]) else None),
                summary=resolved_summary,
                body=(body_html or None),
                author_name=p.get("author_name"),
                story_date=d,
                published_at=published_at,
                featured_image_filename=img_filename,
                is_draft=is_draft,
                is_archived=is_archived,
                created_by=created_by,
            )
        elif t == "blog":
            row = BlogPost(
                title=p["title"][:255],
                slug=(final_slug if final_slug != _slugify(p["title"]) else None),
                summary=resolved_summary,
                body=(body_html or None),
                author_name=p.get("author_name"),
                published_at=(published_at or (datetime.combine(d, datetime.min.time()) if d else None)),
                featured_image_filename=img_filename,
                is_draft=is_draft,
                is_archived=is_archived,
                created_by=created_by,
            )
        else:
            row = Post(
                title=p["title"][:255],
                slug=(final_slug if final_slug != _slugify(p["title"]) else None),
                summary=resolved_summary,
                body=(body_html or None),
                featured_image_filename=img_filename,
                is_announcement=(t == "announcements"),
                is_event=(t == "events"),
                event_starts_at=(
                    mapped.get("event_starts_at")
                    or (datetime.combine(d, datetime.min.time()) if (t == "events" and d) else None)
                ),
                published_at=published_at,
                is_draft=is_draft,
                is_archived=is_archived,
                created_by=created_by,
            )
        # Stamp every remaining mapped column onto the row. summary +
        # event_starts_at are already merged into the constructor above;
        # only touch columns that exist on the target model so a mapping
        # to an unknown column can't blow up with an AttributeError.
        for col, val in mapped.items():
            if col in ("event_starts_at", "summary"):
                continue
            if hasattr(row, col):
                setattr(row, col, val)
        if acf_applied:
            counts["acf_fields_applied"] += len(acf_applied)
            counts["acf_rows_enriched"] += 1

        if not dry_run:
            db.session.add(row)
            db.session.flush()
            row_id = row.id
        else:
            row_id = None

        # Resolve categories + tags for blog-targeted posts. We do this
        # AFTER the post row is flushed so the M2M tables have a real
        # parent id to FK against. On dry-run we just count would-create
        # rows; on commit we actually upsert the BlogCategory / BlogTag
        # rows and attach them. The row's `categories` / `tags` summary
        # always tracks the source names so the preview / done page can
        # surface what came along — even when the resolver was a no-op
        # because it was a dry-run.
        if t == "blog":
            for name in p.get("categories") or []:
                if not (name or "").strip():
                    continue
                resolved = _resolve_blog_category(
                    name,
                    cat_meta.get(name) or {},
                    cat_by_slug,
                    cat_by_lname,
                    dry_run=dry_run,
                    dry_seen=dry_seen_cats,
                    counts=counts,
                )
                if not dry_run and resolved is not None and resolved not in row.categories:
                    row.categories.append(resolved)
                row_categories.append(name)
            for name in p.get("tags") or []:
                if not (name or "").strip():
                    continue
                resolved = _resolve_blog_tag(
                    name,
                    tag_meta.get(name) or {},
                    tag_by_slug,
                    tag_by_lname,
                    dry_run=dry_run,
                    dry_seen=dry_seen_tags,
                    counts=counts,
                )
                if not dry_run and resolved is not None and resolved not in row.tags:
                    row.tags.append(resolved)
                row_tags.append(name)

        rows.append(
            {
                "target": t,
                "id": row_id,
                "key": p.get("key") or "",
                "title": row.title,
                "slug": final_slug,
                "image_status": img_status,
                "was_renamed": was_renamed,
                "categories": row_categories,
                "tags": row_tags,
                "is_archived": is_archived,
                "is_draft": is_draft,
                "wp_status": p.get("wp_status") or "",
                "acf_applied": list(acf_applied),
            }
        )
        counts[t] += 1
        if is_archived:
            counts["archived"] += 1
        elif is_draft:
            counts["drafts"] += 1

    if not dry_run:
        db.session.commit()
    return {"counts": counts, "rows": rows, "warnings": warnings}


def _resolve_blog_category(name, meta, by_slug, by_lname, *, dry_run, dry_seen, counts):
    """Look up an existing ``BlogCategory`` by slug then case-insensitive
    name; create one when neither matches. Mutates the index dicts so
    subsequent calls in the same plan see freshly-created rows.

    Dry-run mode never touches the DB — it returns ``None`` for every
    resolution but still updates ``counts`` so the preview totals match
    what the commit phase would do."""
    from ..models import BlogCategory, db

    src_slug = (meta or {}).get("slug") or ""
    description = (meta or {}).get("description") or ""
    name = (name or "").strip()
    if not name and not src_slug:
        return None
    lname = name.lower()

    if dry_run:
        if src_slug and src_slug in by_slug:
            counts["blog_categories_matched"] += 1
            return None
        if lname and lname in by_lname:
            counts["blog_categories_matched"] += 1
            return None
        # Net-new — count once per name encountered in this plan.
        marker = src_slug or lname
        if marker not in dry_seen:
            dry_seen.add(marker)
            counts["blog_categories_created"] += 1
        return None

    # Commit path.
    existing = None
    if src_slug and src_slug in by_slug:
        existing = by_slug[src_slug]
    elif lname and lname in by_lname:
        existing = by_lname[lname]
    if existing is not None:
        counts["blog_categories_matched"] += 1
        return existing

    # Net-new — slugify the name when source didn't supply one. The
    # slug uniqueness sweep guards against a clash with a row already
    # in the DB whose slug just happens to match.
    base = src_slug or _slugify(name) or "category"
    used_slugs_set = set(by_slug.keys())
    final_slug = base
    n = 2
    while final_slug in used_slugs_set:
        final_slug = f"{base}-{n}"
        n += 1
    cat = BlogCategory(name=name[:120], slug=final_slug, description=description or None)
    db.session.add(cat)
    db.session.flush()
    by_slug[cat.slug] = cat
    if cat.name:
        by_lname[cat.name.lower()] = cat
    counts["blog_categories_created"] += 1
    return cat


def _resolve_blog_tag(name, meta, by_slug, by_lname, *, dry_run, dry_seen, counts):
    """Mirror of ``_resolve_blog_category`` for ``BlogTag``."""
    from ..models import BlogTag, db

    src_slug = (meta or {}).get("slug") or ""
    name = (name or "").strip()
    if not name and not src_slug:
        return None
    lname = name.lower()

    if dry_run:
        if src_slug and src_slug in by_slug:
            counts["blog_tags_matched"] += 1
            return None
        if lname and lname in by_lname:
            counts["blog_tags_matched"] += 1
            return None
        marker = src_slug or lname
        if marker not in dry_seen:
            dry_seen.add(marker)
            counts["blog_tags_created"] += 1
        return None

    existing = None
    if src_slug and src_slug in by_slug:
        existing = by_slug[src_slug]
    elif lname and lname in by_lname:
        existing = by_lname[lname]
    if existing is not None:
        counts["blog_tags_matched"] += 1
        return existing

    base = src_slug or _slugify(name) or "tag"
    used_slugs_set = set(by_slug.keys())
    final_slug = base
    n = 2
    while final_slug in used_slugs_set:
        final_slug = f"{base}-{n}"
        n += 1
    tag = BlogTag(name=name[:80], slug=final_slug)
    db.session.add(tag)
    db.session.flush()
    by_slug[tag.slug] = tag
    if tag.name:
        by_lname[tag.name.lower()] = tag
    counts["blog_tags_created"] += 1
    return tag
