# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stories: the list, editor, save, publish, archive, delete, approvals,
attachments and bulk actions."""

from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user, login_required

from ..models import Story, db
from .core import _get_site_setting, _require_stories_enabled, _safe_referrer, bp
from .editor_save import _editor_save_failed, _editor_save_payload, _parse_post_dt, _post_save_wants_json
from .post_save import _apply_featured_image
from .slugs import _normalize_slug, _parse_date_only, _record_slug_change, _unique_story_slug
from .uploads import _cleanup_retired_asset, _collect_body_inline_stored


# ---------------------------------------------------------------------------
# Stories — recovery story long-form posts.
# ---------------------------------------------------------------------------
def _story_status_filter(q, show):
    """Narrow a Story query to one of the list's status sections."""
    if show == "archived":
        return q.filter(Story.is_archived.is_(True), Story.is_pending_review.is_(False))
    if show == "drafts":
        return q.filter(
            Story.is_draft.is_(True), Story.is_archived.is_(False), Story.is_pending_review.is_(False)
        )
    if show == "pending":
        # Holding tank for visitor submissions awaiting admin review.
        return q.filter(Story.is_pending_review.is_(True), Story.is_archived.is_(False))
    return q.filter(
        Story.is_archived.is_(False), Story.is_draft.is_(False), Story.is_pending_review.is_(False)
    )


@bp.route("/stories")
@login_required
def stories():
    _require_stories_enabled()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "drafts", "pending", "archived"):
        show = "active"
    sort = (request.args.get("sort") or request.cookies.get("view-stories-sort") or "posted_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-stories") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()
    featured = request.args.get("featured") == "1"

    def searched(q):
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(
            db.or_(Story.title.ilike(like), Story.summary.ilike(like), Story.author_name.ilike(like))
        )

    def featured_only(q, on):
        return q.filter(Story.is_featured.is_(True)) if on else q

    # Each filter's counts take the other filters as they stand.
    status_counts = {
        s: featured_only(searched(_story_status_filter(Story.query, s)), featured).count()
        for s in ("active", "drafts", "pending", "archived")
    }
    base = searched(_story_status_filter(Story.query, show))
    featured_counts = {"": base.count(), "1": featured_only(base, True).count()}
    q = featured_only(base, featured)
    if sort == "posted_asc":
        q = q.order_by(db.func.coalesce(Story.published_at, Story.created_at).asc())
    elif sort == "title_asc":
        q = q.order_by(Story.title.asc())
    elif sort == "title_desc":
        q = q.order_by(Story.title.desc())
    elif sort == "author_asc":
        q = q.order_by(Story.author_name.asc().nulls_last(), Story.title.asc())
    elif sort == "author_desc":
        q = q.order_by(Story.author_name.desc().nulls_last(), Story.title.asc())
    elif sort == "story_date_asc":
        q = q.order_by(Story.story_date.asc().nulls_last(), Story.updated_at.desc())
    elif sort == "story_date_desc":
        q = q.order_by(Story.story_date.desc().nulls_last(), Story.updated_at.desc())
    elif sort == "updated_desc":
        q = q.order_by(Story.updated_at.desc())
    elif sort == "updated_asc":
        q = q.order_by(Story.updated_at.asc())
    else:
        sort = "posted_desc"
        q = q.order_by(db.func.coalesce(Story.published_at, Story.created_at).desc())
    items = q.all()
    resp = current_app.make_response(
        render_template(
            "stories.html",
            stories=items,
            show=show,
            sort=sort,
            view=view,
            q=q_text,
            featured=featured,
            status_counts=status_counts,
            featured_counts=featured_counts,
        )
    )
    resp.set_cookie("view-stories", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-stories-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/stories/new")
@login_required
def story_new():
    _require_stories_enabled()
    return render_template("story_edit.html", story=None)


@bp.route("/stories/<int:sid>")
@login_required
def story_edit(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    return render_template("story_edit.html", story=story)


@bp.route("/stories/save", methods=["POST"])
@login_required
def story_save():
    """Create or update a story. Mirrors ``post_save`` shape — empty
    ``story_id`` → create, set → update."""
    _require_stories_enabled()
    sid_raw = (request.form.get("story_id") or "").strip()
    if sid_raw:
        story = db.session.get(Story, int(sid_raw)) or abort(404)
        creating = False
    else:
        story = Story(created_by=getattr(current_user, "id", None))
        creating = True

    _prev_public_slug = story.public_slug if not creating else None

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(_safe_referrer() or url_for("main.story_new"))
    story.title = title

    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    title_slug = _normalize_slug(story.title)
    base = explicit_slug or title_slug
    unique = _unique_story_slug(base, exclude_id=story.id if not creating else None)
    if explicit_slug:
        story.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    else:
        story.slug = None if unique == title_slug else unique

    story.summary = (request.form.get("summary") or "").strip() or None
    story.body = (request.form.get("body") or "").strip() or None
    story.author_name = (request.form.get("author_name") or "").strip()[:120] or None
    story.author_bio = (request.form.get("author_bio") or "").strip() or None
    story.sobriety_date = _parse_date_only(request.form.get("sobriety_date"))
    story.story_date = _parse_date_only(request.form.get("story_date"))
    story.is_featured = request.form.get("is_featured") == "1"
    if "published_at" in request.form:
        story.published_at = _parse_post_dt(request.form.get("published_at"))

    _apply_featured_image(story)

    action = (request.form.get("action") or "").strip()
    if action == "draft":
        story.is_draft = True
    elif action == "publish" or creating:
        story.is_draft = False

    # Saving a pending-review submission always clears that flag —
    # the admin is taking action on it (draft or publish). The
    # ``submission_*`` fields are preserved so the audit trail of who
    # submitted it survives the approval.
    if story.is_pending_review:
        story.is_pending_review = False

    if creating and story.published_at is None:
        # Site-local naive — same convention as Post.published_at and
        # the form's `_parse_post_dt`, so the auto-stamp shows at the
        # right wall-clock time without a tz conversion at display.
        from ..timezone import now_local_naive as _now_local

        story.published_at = _now_local(_get_site_setting())

    if creating:
        db.session.add(story)
    else:
        if _prev_public_slug and _prev_public_slug != story.public_slug:
            _record_slug_change("story", story.id, _prev_public_slug, story.public_slug)
    db.session.commit()
    from .. import activity

    activity.log(
        "story.create" if creating else "story.update",
        entity_type="story",
        entity_id=story.id,
        summary=(f"Created story “{story.title}”" if creating else f"Updated story “{story.title}”"),
    )
    if creating:
        flash(("Draft saved: " + story.title) if story.is_draft else ("Published: " + story.title), "success")
        return redirect(url_for("main.stories", show=("drafts" if story.is_draft else "active")))
    flash("Story saved", "success")
    if _post_save_wants_json():
        return jsonify(
            _editor_save_payload(
                story.public_slug,
                story.slug,
                "public.story_featured_image" if story.featured_image_filename else None,
                sid=story.id,
            )
        )
    return redirect(url_for("main.story_edit", sid=story.id))


@bp.route("/stories/<int:sid>/publish", methods=["POST"])
@login_required
def story_publish(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_draft = False
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/unpublish", methods=["POST"])
@login_required
def story_unpublish(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.stories", show="drafts"))


@bp.route("/stories/<int:sid>/archive", methods=["POST"])
@login_required
def story_archive(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/unarchive", methods=["POST"])
@login_required
def story_unarchive(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    story.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))


@bp.route("/stories/<int:sid>/delete", methods=["POST"])
@login_required
def story_delete(sid):
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    from .. import activity

    activity.log(
        "story.delete", entity_type="story", entity_id=story.id, summary=f"Deleted story “{story.title}”"
    )
    old_image = story.featured_image_filename
    old_attachment = story.submission_attachment_filename
    body_inline_stored = _collect_body_inline_stored(story.body)
    story.featured_image_filename = None
    story.submission_attachment_filename = None
    if old_image:
        _cleanup_retired_asset(old_image)
    if old_attachment:
        # Submission attachments are admin-only artifacts — they
        # never get referenced elsewhere, so a straight unlink is
        # enough. _cleanup_retired_asset's reference check would also
        # work, but the path isn't indexed in MediaItem, so we skip
        # the round-trip.
        try:
            import os

            target = os.path.join(current_app.config["UPLOAD_FOLDER"], old_attachment)
            if os.path.isfile(target):
                os.remove(target)
        except OSError:
            pass
    db.session.delete(story)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    flash("Story deleted", "success")
    return redirect(url_for("main.stories"))


@bp.route("/stories/<int:sid>/approve-pending", methods=["POST"])
@login_required
def story_approve_pending(sid):
    """Flip a pending-review story into a regular draft so the admin
    can edit it normally. Same pattern Post uses for its own holding
    tank — the submission's ``submitter_*`` fields are preserved on
    the row as the audit trail. The admin lands on the story-edit
    page so they can pick up where the submitter left off."""
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    if not story.is_pending_review:
        return redirect(_safe_referrer() or url_for("main.stories"))
    story.is_pending_review = False
    story.is_draft = True
    db.session.commit()
    from .. import activity

    activity.log(
        "story.approve_pending",
        entity_type="story",
        entity_id=story.id,
        summary=f"Approved submission “{story.title}” to draft",
    )
    flash("Submission moved to drafts. Edit the story below before publishing.", "success")
    return redirect(url_for("main.story_edit", sid=story.id))


@bp.route("/stories/<int:sid>/attachment")
@login_required
def story_submission_attachment(sid):
    """Stream the submitter's uploaded attachment back to the admin.
    Lives under the gated ``/stories/...`` namespace so only signed-in
    users with the stories module can pull these files — the public
    ``/pub/...`` route doesn't index them. Filename in the
    Content-Disposition header is the submitter's original filename
    (sanitised on save) so the download arrives with a recognisable
    name even though the on-disk file is UUID-prefixed."""
    _require_stories_enabled()
    story = db.session.get(Story, sid) or abort(404)
    stored = story.submission_attachment_filename
    if not stored:
        abort(404)
    import os

    target = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
    if not os.path.isfile(target):
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        stored,
        as_attachment=True,
        download_name=story.submission_attachment_original or stored,
    )


@bp.route("/stories/bulk", methods=["POST"])
@login_required
def story_bulk():
    """Apply a single state change to many stories at once. Form fields:

      action  — one of archive | unarchive | draft | publish | delete
      ids     — repeated ``ids`` field, one per checked row

    Stories whose ids don't resolve are silently skipped so a stale
    form (e.g. someone deleted a story in another tab) doesn't error
    out the whole batch. Image cleanup runs once for delete actions,
    after the rows are removed."""
    _require_stories_enabled()
    action = (request.form.get("action") or "").strip().lower()
    if action not in ("archive", "unarchive", "draft", "publish", "delete"):
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.stories"))

    raw_ids = request.form.getlist("ids")
    sids = []
    for v in raw_ids:
        try:
            sids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not sids:
        flash("No stories selected", "warning")
        return redirect(_safe_referrer() or url_for("main.stories"))

    rows = Story.query.filter(Story.id.in_(sids)).all()
    if not rows:
        flash("No stories matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.stories"))

    from .. import activity

    n = len(rows)
    label = {
        "archive": "archived",
        "unarchive": "restored",
        "draft": "moved to drafts",
        "publish": "published",
        "delete": "deleted",
    }[action]

    if action == "delete":
        # Snapshot every asset path BEFORE the rows are removed so the
        # post-commit cleanup pass has the full set to walk. Image
        # references are cleared first so `_cleanup_retired_asset`'s
        # residual-reference check sees the row no longer points at
        # the file.
        retired_assets = []
        retired_inline = []
        for s in rows:
            if s.featured_image_filename:
                retired_assets.append(s.featured_image_filename)
                s.featured_image_filename = None
            retired_inline.extend(_collect_body_inline_stored(s.body))
        for s in rows:
            db.session.delete(s)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
    else:
        for s in rows:
            if action == "archive":
                s.is_archived = True
            elif action == "unarchive":
                s.is_archived = False
            elif action == "draft":
                s.is_draft = True
            elif action == "publish":
                s.is_draft = False
                s.is_archived = False
        db.session.commit()

    activity.log(
        f"story.bulk_{action}",
        entity_type="story",
        summary=f"Bulk {label} {n} stor{'ies' if n != 1 else 'y'}",
    )
    flash(f"{n} stor{'ies' if n != 1 else 'y'} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.stories"))
