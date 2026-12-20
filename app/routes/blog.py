# SPDX-License-Identifier: AGPL-3.0-or-later
"""The blog admin: the list, editor, save, Markdown conversion, publish,
archive, duplicates, delete and bulk actions."""

import json
from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import BlogCategory, BlogPost, BlogTag, IntergroupOfficer, db
from .blog_blocks import (
    _blog_blocks_to_plain_text,
    _estimate_reading_minutes,
    _resolve_blog_category_ids,
    _resolve_blog_tag_assignments,
    _sanitize_blog_body_blocks,
)
from .core import _require_blog_enabled, _safe_referrer, bp
from .editor_save import _editor_save_failed, _editor_save_payload, _parse_post_dt, _post_save_wants_json
from .post_save import _apply_featured_image
from .slugs import _normalize_slug, _record_slug_change, _unique_blog_slug
from .uploads import _cleanup_retired_asset, _collect_body_inline_stored


def _blog_status_filter(q, show):
    """Narrow a BlogPost query to one of the list's status sections."""
    if show == "archived":
        return q.filter(BlogPost.is_archived.is_(True))
    if show == "drafts":
        return q.filter(BlogPost.is_draft.is_(True), BlogPost.is_archived.is_(False))
    if show == "featured":
        return q.filter(
            BlogPost.is_featured.is_(True), BlogPost.is_archived.is_(False), BlogPost.is_draft.is_(False)
        )
    return q.filter(BlogPost.is_archived.is_(False), BlogPost.is_draft.is_(False))


@bp.route("/blog")
@login_required
def blog_index():
    _require_blog_enabled()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "featured", "drafts", "archived"):
        show = "active"
    sort = (request.args.get("sort") or request.cookies.get("view-blog-sort") or "published_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-blog") or "list"
    view = "grid" if view == "grid" else "list"
    cat_id = (request.args.get("category") or "").strip()
    cat_id = cat_id if cat_id.isdigit() else ""
    tag_id = (request.args.get("tag") or "").strip()
    tag_id = tag_id if tag_id.isdigit() else ""
    q_text = (request.args.get("q") or "").strip()

    def searched(q):
        # Title / summary / author search: a small dataset, so ILIKE is enough.
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(
            db.or_(BlogPost.title.ilike(like), BlogPost.summary.ilike(like), BlogPost.author_name.ilike(like))
        )

    def in_cat(q, cid):
        return q.filter(BlogPost.categories.any(BlogCategory.id == int(cid))) if cid else q

    def in_tag(q, tid):
        return q.filter(BlogPost.tags.any(BlogTag.id == int(tid))) if tid else q

    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    # Each filter's counts take the other filters as they stand.
    counts = {
        s: in_tag(in_cat(searched(_blog_status_filter(BlogPost.query, s)), cat_id), tag_id).count()
        for s in ("active", "featured", "drafts", "archived")
    }
    status_q = searched(_blog_status_filter(BlogPost.query, show))
    cat_counts = {"": in_tag(status_q, tag_id).count()}
    for c in categories:
        cat_counts[str(c.id)] = in_tag(in_cat(status_q, str(c.id)), tag_id).count()
    tag_counts = {"": in_cat(status_q, cat_id).count()}
    for t in tags:
        tag_counts[str(t.id)] = in_tag(in_cat(status_q, cat_id), str(t.id)).count()
    q = in_tag(in_cat(status_q, cat_id), tag_id)
    # Sort modes; pinned posts stay on top in each.
    if sort == "published_asc":
        q = q.order_by(
            BlogPost.is_pinned.desc(), BlogPost.published_at.asc().nulls_last(), BlogPost.created_at.asc()
        )
    elif sort == "title_asc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.title.asc())
    elif sort == "title_desc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.title.desc())
    elif sort == "updated_desc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.updated_at.desc())
    elif sort == "updated_asc":
        q = q.order_by(BlogPost.is_pinned.desc(), BlogPost.updated_at.asc())
    elif sort == "author_asc":
        q = q.order_by(
            BlogPost.is_pinned.desc(),
            BlogPost.author_name.asc().nulls_last(),
            BlogPost.published_at.desc().nulls_last(),
        )
    elif sort == "author_desc":
        q = q.order_by(
            BlogPost.is_pinned.desc(),
            BlogPost.author_name.desc().nulls_last(),
            BlogPost.published_at.desc().nulls_last(),
        )
    else:  # published_desc
        sort = "published_desc"
        q = q.order_by(
            BlogPost.is_pinned.desc(), BlogPost.published_at.desc().nulls_last(), BlogPost.created_at.desc()
        )
    items = q.all()
    resp = current_app.make_response(
        render_template(
            "blog_list.html",
            posts=items,
            show=show,
            sort=sort,
            view=view,
            categories=categories,
            tags=tags,
            selected_cat=cat_id,
            selected_tag=tag_id,
            q=q_text,
            counts=counts,
            cat_counts=cat_counts,
            tag_counts=tag_counts,
        )
    )
    resp.set_cookie("view-blog", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-blog-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


def _blog_author_choices():
    """Intergroup officers — the public-facing roster managed from
    Settings → Global — surfaced as the author picker on the blog
    edit page. We pull `name` (falling back to `role` when the
    officer row hasn't been given a name yet) and ignore empty
    entries so the dropdown doesn't carry blank options.

    The picker stores the resolved name string in `BlogPost.author_name`
    so the public templates keep rendering the byline as text —
    decoupled from the officer row's id, which means renaming the
    officer later won't retroactively change historical posts'
    bylines."""
    seen = set()
    out = []
    rows = IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.role).all()
    for o in rows:
        name = (o.name or o.role or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append({"name": name, "role": o.role or ""})
    return out


@bp.route("/blog/new")
@login_required
def blog_new():
    _require_blog_enabled()
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    return render_template(
        "blog_edit.html", post=None, categories=categories, tags=tags, author_choices=_blog_author_choices()
    )


@bp.route("/blog/<int:bid>")
@login_required
def blog_edit(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    return render_template(
        "blog_edit.html", post=post, categories=categories, tags=tags, author_choices=_blog_author_choices()
    )


@bp.route("/blog/save", methods=["POST"])
@login_required
def blog_save():
    """Create or update a blog post. ``post_id`` empty → create, set →
    update. Mirrors ``story_save`` shape."""
    _require_blog_enabled()
    pid_raw = (request.form.get("post_id") or "").strip()
    if pid_raw:
        post = db.session.get(BlogPost, int(pid_raw)) or abort(404)
        creating = False
    else:
        post = BlogPost(created_by=getattr(current_user, "id", None))
        creating = True

    _prev_public_slug = post.public_slug if not creating else None

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(_safe_referrer() or url_for("main.blog_new"))
    post.title = title

    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    title_slug = _normalize_slug(post.title)
    base = explicit_slug or title_slug
    unique = _unique_blog_slug(base, exclude_id=post.id if not creating else None)
    if explicit_slug:
        post.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    else:
        post.slug = None if unique == title_slug else unique

    post.summary = (request.form.get("summary") or "").strip() or None
    post.body = (request.form.get("body") or "").strip() or None
    # Drag-and-drop block editor payload — saved verbatim when the form
    # carries a JSON-list value. The JS editor always submits a JSON
    # array (possibly empty); `_sanitize_blog_body_blocks` strips
    # unknown block types, coerces fields, and re-serialises so a
    # malicious form post can't smuggle arbitrary HTML into storage.
    blocks_raw = (request.form.get("body_blocks_json") or "").strip()
    if blocks_raw:
        post.body_blocks_json = _sanitize_blog_body_blocks(blocks_raw)
    else:
        post.body_blocks_json = None
    # "Convert to Markdown" saves the form with this flag: the blocks as
    # they stand become the Markdown body, and are kept so the
    # conversion can be undone.
    converted = False
    if request.form.get("convert_to_markdown") == "1" and post.body_blocks:
        _convert_blog_post_to_markdown(post)
        converted = True
    post.author_name = (request.form.get("author_name") or "").strip()[:120] or None
    # author_bio is no longer surfaced in the editor — legacy values
    # on existing posts are preserved (the column stays on the
    # model) but the form never overwrites them.
    post.published_at = _parse_post_dt(request.form.get("published_at"))
    post.is_featured = request.form.get("is_featured") == "1"
    post.is_pinned = request.form.get("is_pinned") == "1"

    rm_raw = (request.form.get("reading_minutes") or "").strip()
    if rm_raw.isdigit():
        post.reading_minutes = max(1, min(999, int(rm_raw)))
    else:
        # Estimate from blocks first (they're the source of truth for
        # newly-edited posts); fall back to the legacy markdown body
        # for posts that haven't been converted yet.
        est_source = _blog_blocks_to_plain_text(post.body_blocks) or (post.body or "")
        post.reading_minutes = _estimate_reading_minutes(est_source)

    _apply_featured_image(post)

    # Category + tag relations — must flush the post first when creating
    # so the M2M tables have a real id to reference.
    if creating:
        db.session.add(post)
        db.session.flush()
    cat_ids = _resolve_blog_category_ids(request.form)
    post.categories = BlogCategory.query.filter(BlogCategory.id.in_(cat_ids)).all() if cat_ids else []
    post.tags = _resolve_blog_tag_assignments(request.form)

    action = (request.form.get("action") or "").strip()
    if action == "draft":
        post.is_draft = True
    elif action == "publish" or creating:
        post.is_draft = False
        if post.published_at is None:
            post.published_at = datetime.utcnow()

    if not creating:
        if _prev_public_slug and _prev_public_slug != post.public_slug:
            _record_slug_change("blog", post.id, _prev_public_slug, post.public_slug)
    db.session.commit()
    from .. import activity

    activity.log(
        "blog.create" if creating else "blog.update",
        entity_type="blog",
        entity_id=post.id,
        summary=(f"Created blog post “{post.title}”" if creating else f"Updated blog post “{post.title}”"),
    )
    if creating:
        flash(("Draft saved: " + post.title) if post.is_draft else ("Published: " + post.title), "success")
        return redirect(url_for("main.blog_index", show=("drafts" if post.is_draft else "active")))
    flash("Converted to Markdown" if converted else "Post saved", "success")
    if _post_save_wants_json():
        return jsonify(
            _editor_save_payload(
                post.public_slug,
                post.slug,
                "public.blog_post_featured_image" if post.featured_image_filename else None,
                bid=post.id,
            )
        )
    return redirect(url_for("main.blog_edit", bid=post.id))


def _convert_blog_post_to_markdown(post):
    """Swap a block-builder post's body for Markdown (blog_convert),
    keeping the blocks in ``body_blocks_backup_json``. Returns the note
    counts. The caller commits."""
    from ..blog_convert import blocks_to_markdown

    md, counts = blocks_to_markdown(post.body_blocks)
    post.body_blocks_backup_json = post.body_blocks_json
    post.body = md
    post.body_blocks_json = None
    return counts


@bp.route("/blog/convert-preview", methods=["POST"])
@login_required
def blog_convert_preview():
    """What "Convert to Markdown" would make of the blocks in the editor
    right now: the Markdown, how it reads on the public page, and what
    Markdown can't carry over. Changes nothing."""
    _require_blog_enabled()
    from flask import render_template_string

    from ..blog_convert import blocks_to_markdown, describe_notes

    raw = (request.form.get("body_blocks_json") or "").strip()
    try:
        blocks = json.loads(_sanitize_blog_body_blocks(raw)) if raw else []
    except (TypeError, ValueError):
        blocks = []
    md, counts = blocks_to_markdown(blocks)
    return jsonify(
        {
            "ok": True,
            "markdown": md,
            "html": render_template_string("{{ md|markdown }}", md=md),
            "notes": describe_notes(counts),
        }
    )


@bp.route("/blog/<int:bid>/restore-blocks", methods=["POST"])
@login_required
def blog_restore_blocks(bid):
    """Undo a conversion: the post goes back to the block version kept
    when it was converted. Markdown edits made since are dropped."""
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    if not post.body_blocks_backup_json:
        flash("This post has no block version to go back to.", "warning")
        return redirect(url_for("main.blog_edit", bid=bid))
    post.body_blocks_json = post.body_blocks_backup_json
    post.body_blocks_backup_json = None
    post.body = None
    db.session.commit()
    from .. import activity

    activity.log(
        "blog.restore_blocks",
        entity_type="blog",
        entity_id=post.id,
        summary=f"Restored the block version of “{post.title}”",
    )
    flash("Back to the block version", "success")
    return redirect(url_for("main.blog_edit", bid=bid))


@bp.route("/blog/<int:bid>/publish", methods=["POST"])
@login_required
def blog_publish(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_draft = False
    if post.published_at is None:
        post.published_at = datetime.utcnow()
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/unpublish", methods=["POST"])
@login_required
def blog_unpublish(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index", show="drafts"))


@bp.route("/blog/<int:bid>/archive", methods=["POST"])
@login_required
def blog_archive(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/unarchive", methods=["POST"])
@login_required
def blog_unarchive(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    post.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))


@bp.route("/blog/<int:bid>/duplicate", methods=["POST"])
@login_required
def blog_duplicate(bid):
    """Clone a blog post into a Draft. Title gets a "(copy)" suffix; the
    duplicate is a draft so the admin can re-tune it before publishing.
    Categories + tags carry over."""
    _require_blog_enabled()
    src = db.session.get(BlogPost, bid) or abort(404)
    copy = BlogPost(
        title=(src.title or "Untitled")[:240] + " (copy)",
        summary=src.summary,
        body=src.body,
        featured_image_filename=src.featured_image_filename,
        author_name=src.author_name,
        author_bio=src.author_bio,
        is_featured=False,
        is_pinned=False,
        is_draft=True,
        is_archived=False,
        reading_minutes=src.reading_minutes,
        created_by=getattr(current_user, "id", None),
    )
    db.session.add(copy)
    db.session.flush()
    copy.categories = list(src.categories)
    copy.tags = list(src.tags)
    db.session.commit()
    flash("Duplicated as draft", "success")
    return redirect(url_for("main.blog_edit", bid=copy.id))


@bp.route("/blog/<int:bid>/delete", methods=["POST"])
@login_required
def blog_delete(bid):
    _require_blog_enabled()
    post = db.session.get(BlogPost, bid) or abort(404)
    from .. import activity

    activity.log(
        "blog.delete", entity_type="blog", entity_id=post.id, summary=f"Deleted blog post “{post.title}”"
    )
    old_image = post.featured_image_filename
    body_inline_stored = _collect_body_inline_stored(post.body)
    post.featured_image_filename = None
    if old_image:
        _cleanup_retired_asset(old_image)
    db.session.delete(post)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    flash("Post deleted", "success")
    return redirect(url_for("main.blog_index"))


@bp.route("/blog/bulk", methods=["POST"])
@login_required
def blog_bulk():
    """Apply a single state change to many blog posts at once. Form
    fields:

      action    — archive | unarchive | draft | publish | delete
                | feature | unfeature | pin | unpin | markdown
                | add_category | remove_category | replace_categories
                | add_tag | remove_tag
      ids       — repeated ``ids`` field, one per checked row
      category_id — int (required for *_category actions)
      tag_id      — int (required for *_tag actions)

    Posts whose ids don't resolve are silently skipped so a stale
    form (e.g. someone deleted a post in another tab) doesn't error
    out the whole batch."""
    _require_blog_enabled()
    action = (request.form.get("action") or "").strip().lower()
    valid = {
        "archive",
        "unarchive",
        "draft",
        "publish",
        "delete",
        "feature",
        "unfeature",
        "pin",
        "unpin",
        "markdown",
        "add_category",
        "remove_category",
        "replace_categories",
        "add_tag",
        "remove_tag",
    }
    if action not in valid:
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    raw_ids = request.form.getlist("ids")
    pids = []
    for v in raw_ids:
        try:
            pids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not pids:
        flash("No posts selected", "warning")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    rows = BlogPost.query.filter(BlogPost.id.in_(pids)).all()
    if not rows:
        flash("No posts matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.blog_index"))

    n = len(rows)
    label = ""

    if action == "delete":
        retired_assets = []
        retired_inline = []
        for p in rows:
            if p.featured_image_filename:
                retired_assets.append(p.featured_image_filename)
                p.featured_image_filename = None
            retired_inline.extend(_collect_body_inline_stored(p.body))
        for p in rows:
            db.session.delete(p)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
        label = "deleted"
    elif action == "markdown":
        # Posts already in Markdown are left as they are.
        done = 0
        for p in rows:
            if p.body_blocks:
                _convert_blog_post_to_markdown(p)
                done += 1
        db.session.commit()
        skipped = n - done
        n = done
        label = "converted to Markdown" + (f" ({skipped} already Markdown)" if skipped else "")
    elif action in ("add_category", "remove_category", "replace_categories"):
        try:
            cid = int(request.form.get("category_id") or 0)
        except (TypeError, ValueError):
            cid = 0
        cat = db.session.get(BlogCategory, cid) if cid else None
        if cat is None:
            flash("Pick a category to apply.", "warning")
            return redirect(_safe_referrer() or url_for("main.blog_index"))
        for p in rows:
            if action == "add_category":
                if cat not in p.categories:
                    p.categories.append(cat)
            elif action == "remove_category":
                if cat in p.categories:
                    p.categories.remove(cat)
            else:  # replace_categories
                p.categories = [cat]
        db.session.commit()
        label = {
            "add_category": f"tagged with “{cat.name}”",
            "remove_category": f"untagged from “{cat.name}”",
            "replace_categories": f"category set to “{cat.name}”",
        }[action]
    elif action in ("add_tag", "remove_tag"):
        try:
            tid = int(request.form.get("tag_id") or 0)
        except (TypeError, ValueError):
            tid = 0
        tag = db.session.get(BlogTag, tid) if tid else None
        if tag is None:
            flash("Pick a tag to apply.", "warning")
            return redirect(_safe_referrer() or url_for("main.blog_index"))
        for p in rows:
            if action == "add_tag":
                if tag not in p.tags:
                    p.tags.append(tag)
            else:
                if tag in p.tags:
                    p.tags.remove(tag)
        db.session.commit()
        label = f"tagged #{tag.name}" if action == "add_tag" else f"untagged from #{tag.name}"
    else:
        for p in rows:
            if action == "archive":
                p.is_archived = True
            elif action == "unarchive":
                p.is_archived = False
            elif action == "draft":
                p.is_draft = True
            elif action == "publish":
                p.is_draft = False
                p.is_archived = False
                if p.published_at is None:
                    p.published_at = datetime.utcnow()
            elif action == "feature":
                p.is_featured = True
            elif action == "unfeature":
                p.is_featured = False
            elif action == "pin":
                p.is_pinned = True
            elif action == "unpin":
                p.is_pinned = False
        db.session.commit()
        label = {
            "archive": "archived",
            "unarchive": "restored",
            "draft": "moved to drafts",
            "publish": "published",
            "feature": "marked featured",
            "unfeature": "unfeatured",
            "pin": "pinned",
            "unpin": "unpinned",
        }[action]

    from .. import activity

    activity.log(
        f"blog.bulk_{action}",
        entity_type="blog",
        summary=f"Bulk {action}: {n} post{'s' if n != 1 else ''} {label}",
    )
    flash(f"{n} post{'s' if n != 1 else ''} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.blog_index"))
