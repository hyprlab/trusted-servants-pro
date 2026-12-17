# SPDX-License-Identifier: AGPL-3.0-or-later
"""Blog categories and tags."""

import re

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required

from ..models import BlogCategory, BlogPost, BlogTag, db
from .core import _require_blog_enabled, bp
from .slugs import _normalize_slug, _unique_blog_taxonomy_slug


# ─── Categories ──────────────────────────────────────────────────────
@bp.route("/blog/categories")
@login_required
def blog_categories():
    _require_blog_enabled()
    categories = BlogCategory.query.order_by(BlogCategory.position, BlogCategory.name).all()
    # Posts-per-category (active + drafts, excluding archived) so the
    # admin can see at a glance which categories are in use.
    counts = {}
    for c in categories:
        counts[c.id] = (
            BlogPost.query.filter(BlogPost.is_archived.is_(False))
            .filter(BlogPost.categories.any(BlogCategory.id == c.id))
            .count()
        )
    return render_template("blog_categories.html", categories=categories, counts=counts)


@bp.route("/blog/categories/save", methods=["POST"])
@login_required
def blog_category_save():
    _require_blog_enabled()
    cid_raw = (request.form.get("category_id") or "").strip()
    if cid_raw:
        cat = db.session.get(BlogCategory, int(cid_raw)) or abort(404)
        creating = False
    else:
        cat = BlogCategory()
        creating = True
    name = (request.form.get("name") or "").strip()[:120]
    if not name:
        flash("Category name is required", "danger")
        return redirect(url_for("main.blog_categories"))
    cat.name = name
    explicit_slug = _normalize_slug(request.form.get("slug"))
    base = explicit_slug or _normalize_slug(name)
    cat.slug = _unique_blog_taxonomy_slug(BlogCategory, base, exclude_id=cat.id if not creating else None)
    cat.description = (request.form.get("description") or "").strip() or None
    # The color lands in inline style attributes — accept only #rgb/#rrggbb
    # so a crafted value can't smuggle CSS into public pages.
    _color = (request.form.get("color") or "").strip()
    cat.color = _color if re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", _color) else None
    pos_raw = (request.form.get("position") or "").strip()
    if pos_raw.lstrip("-").isdigit():
        cat.position = int(pos_raw)
    if creating:
        db.session.add(cat)
    db.session.commit()
    flash("Category saved", "success")
    return redirect(url_for("main.blog_categories"))


@bp.route("/blog/tags/quick-add", methods=["POST"])
@login_required
def blog_tag_quick_add():
    """JSON endpoint that mints a fresh `BlogTag` from a single name
    and returns the new row's id/name/slug. Powers the inline
    "Add new tag" affordance on the blog-post edit sidebar so writers
    can tag a post under a brand-new label without leaving the
    editor. Idempotent by name — calling twice with the same name
    just returns the existing row instead of creating a duplicate."""
    _require_blog_enabled()
    name = (request.form.get("name") or "").strip()[:80]
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400
    existing = BlogTag.query.filter(db.func.lower(BlogTag.name) == name.lower()).first()
    if existing:
        return jsonify(
            {
                "ok": True,
                "tag": {
                    "id": existing.id,
                    "name": existing.name,
                    "slug": existing.slug,
                },
                "deduped": True,
            }
        )
    slug = _unique_blog_taxonomy_slug(BlogTag, _normalize_slug(name) or name.lower())
    tag = BlogTag(name=name, slug=slug)
    db.session.add(tag)
    db.session.commit()
    return jsonify(
        {
            "ok": True,
            "tag": {
                "id": tag.id,
                "name": tag.name,
                "slug": tag.slug,
            },
            "deduped": False,
        }
    )


@bp.route("/blog/categories/quick-add", methods=["POST"])
@login_required
def blog_category_quick_add():
    """JSON endpoint that creates a fresh `BlogCategory` from just a
    name and returns the new row's id/name/slug/color. Powers the
    inline "Add new category" affordance on the blog-post edit
    sidebar so writers can file a post under a brand-new category
    without leaving the editor. Idempotent by name — if a category
    with the same casefold name already exists, we return that
    row instead of creating a duplicate."""
    _require_blog_enabled()
    name = (request.form.get("name") or "").strip()[:120]
    if not name:
        return jsonify({"ok": False, "error": "name required"}), 400
    existing = BlogCategory.query.filter(db.func.lower(BlogCategory.name) == name.lower()).first()
    if existing:
        return jsonify(
            {
                "ok": True,
                "category": {
                    "id": existing.id,
                    "name": existing.name,
                    "slug": existing.slug,
                    "color": existing.color or "",
                },
                "deduped": True,
            }
        )
    slug = _unique_blog_taxonomy_slug(BlogCategory, _normalize_slug(name) or name.lower())
    cat = BlogCategory(name=name, slug=slug)
    db.session.add(cat)
    db.session.commit()
    return jsonify(
        {
            "ok": True,
            "category": {
                "id": cat.id,
                "name": cat.name,
                "slug": cat.slug,
                "color": cat.color or "",
            },
            "deduped": False,
        }
    )


@bp.route("/blog/categories/<int:cid>/delete", methods=["POST"])
@login_required
def blog_category_delete(cid):
    _require_blog_enabled()
    cat = db.session.get(BlogCategory, cid) or abort(404)
    db.session.delete(cat)
    db.session.commit()
    flash("Category deleted", "success")
    return redirect(url_for("main.blog_categories"))


# ─── Tags ────────────────────────────────────────────────────────────
@bp.route("/blog/tags")
@login_required
def blog_tags():
    _require_blog_enabled()
    tags = BlogTag.query.order_by(BlogTag.name).all()
    counts = {}
    for t in tags:
        counts[t.id] = (
            BlogPost.query.filter(BlogPost.is_archived.is_(False))
            .filter(BlogPost.tags.any(BlogTag.id == t.id))
            .count()
        )
    return render_template("blog_tags.html", tags=tags, counts=counts)


@bp.route("/blog/tags/save", methods=["POST"])
@login_required
def blog_tag_save():
    _require_blog_enabled()
    tid_raw = (request.form.get("tag_id") or "").strip()
    if tid_raw:
        tag = db.session.get(BlogTag, int(tid_raw)) or abort(404)
        creating = False
    else:
        tag = BlogTag()
        creating = True
    name = (request.form.get("name") or "").strip()[:80]
    if not name:
        flash("Tag name is required", "danger")
        return redirect(url_for("main.blog_tags"))
    tag.name = name
    explicit_slug = _normalize_slug(request.form.get("slug"))
    base = explicit_slug or _normalize_slug(name)
    tag.slug = _unique_blog_taxonomy_slug(BlogTag, base, exclude_id=tag.id if not creating else None)
    if creating:
        db.session.add(tag)
    db.session.commit()
    flash("Tag saved", "success")
    return redirect(url_for("main.blog_tags"))


@bp.route("/blog/tags/<int:tid>/delete", methods=["POST"])
@login_required
def blog_tag_delete(tid):
    _require_blog_enabled()
    tag = db.session.get(BlogTag, tid) or abort(404)
    db.session.delete(tag)
    db.session.commit()
    flash("Tag deleted", "success")
    return redirect(url_for("main.blog_tags"))
