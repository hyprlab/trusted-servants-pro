# SPDX-License-Identifier: AGPL-3.0-or-later
"""Announcements and events: the list, editor, publish, archive, delete,
bulk actions and duplicates."""

from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import Post, db
from .core import _get_site_setting, _require_posts_enabled, _safe_referrer, bp
from .post_save import _auto_archive_events
from .uploads import _cleanup_retired_asset, _collect_body_inline_stored


def _post_status_filter(q, show):
    """Narrow a Post query to one of the list's status sections."""
    if show == "archived":
        return q.filter(Post.is_archived.is_(True), Post.is_pending_review.is_(False))
    if show == "drafts":
        return q.filter(
            Post.is_draft.is_(True), Post.is_archived.is_(False), Post.is_pending_review.is_(False)
        )
    if show == "pending":
        # Holding tank for visitor submissions awaiting admin review.
        return q.filter(Post.is_pending_review.is_(True), Post.is_archived.is_(False))
    return q.filter(Post.is_archived.is_(False), Post.is_draft.is_(False), Post.is_pending_review.is_(False))


def _post_kind_filter(q, kind):
    if kind == "events":
        return q.filter(Post.is_event.is_(True))
    if kind == "announcements":
        return q.filter(Post.is_announcement.is_(True))
    return q


@bp.route("/announcementsevents")
@login_required
def posts():
    _require_posts_enabled()
    _auto_archive_events()
    show = (request.args.get("show") or "active").strip()
    if show not in ("active", "drafts", "pending", "archived"):
        show = "active"
    kind = (request.args.get("kind") or "all").strip()
    if kind not in ("all", "announcements", "events"):
        kind = "all"
    q_text = (request.args.get("q") or "").strip()
    view = request.args.get("view") or request.cookies.get("view-posts") or "list"
    view = "grid" if view == "grid" else "list"
    # Sort resolution order: explicit ?sort= wins, then the user's
    # remembered cookie, then the per-tab default: newest posted first,
    # or on the pending tab the freshest submission. A sort the route
    # doesn't recognise drops to the default.
    sort = (
        request.args.get("sort")
        or (None if show == "pending" else request.cookies.get("view-posts-sort"))
        or ""
    ).strip()
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1
    per_page = 100

    def searched(q):
        if not q_text:
            return q
        like = f"%{q_text}%"
        return q.filter(
            db.or_(Post.title.ilike(like), Post.summary.ilike(like), Post.location_name.ilike(like))
        )

    # Each filter's counts take the other filters as they stand.
    status_counts = {
        s: searched(_post_kind_filter(_post_status_filter(Post.query, s), kind)).count()
        for s in ("active", "drafts", "pending", "archived")
    }
    kind_counts = {
        k: searched(_post_kind_filter(_post_status_filter(Post.query, show), k)).count()
        for k in ("all", "announcements", "events")
    }
    q = searched(_post_kind_filter(_post_status_filter(Post.query, show), kind))

    default_sort = "submitted_desc" if show == "pending" else "posted_desc"
    if sort not in (
        "event_asc",
        "event_desc",
        "title_asc",
        "title_desc",
        "updated_asc",
        "updated_desc",
        "submitted_asc",
        "submitted_desc",
        "posted_asc",
        "posted_desc",
        "type_asc",
        "type_desc",
    ):
        sort = default_sort
    if sort.startswith("submitted") and show != "pending":
        sort = default_sort
    if sort == "event_asc":
        q = q.order_by(Post.event_starts_at.asc().nulls_last(), Post.updated_at.desc())
    elif sort == "event_desc":
        q = q.order_by(Post.event_starts_at.desc().nulls_last(), Post.updated_at.desc())
    elif sort == "title_asc":
        q = q.order_by(Post.title.asc())
    elif sort == "title_desc":
        q = q.order_by(Post.title.desc())
    elif sort == "updated_asc":
        q = q.order_by(Post.updated_at.asc())
    elif sort == "updated_desc":
        q = q.order_by(Post.updated_at.desc())
    elif sort == "submitted_asc":
        q = q.order_by(Post.submitted_at.asc().nulls_last(), Post.updated_at.asc())
    elif sort == "submitted_desc":
        q = q.order_by(Post.submitted_at.desc().nulls_last(), Post.updated_at.desc())
    elif sort == "posted_asc":
        # `published_at` falls back to `created_at` for legacy rows
        # via COALESCE so the order is sensible when most rows have
        # NULL in the new column.
        q = q.order_by(db.func.coalesce(Post.published_at, Post.created_at).asc())
    elif sort == "posted_desc":
        q = q.order_by(db.func.coalesce(Post.published_at, Post.created_at).desc())
    elif sort == "type_asc":
        q = q.order_by(
            Post.is_event.asc(), Post.is_announcement.asc(), Post.event_starts_at.desc().nulls_last()
        )
    elif sort == "type_desc":
        q = q.order_by(
            Post.is_event.desc(), Post.is_announcement.desc(), Post.event_starts_at.desc().nulls_last()
        )
    total = status_counts[show] if kind == "all" else kind_counts[kind]
    total_pages = max(1, (total + per_page - 1) // per_page)
    if page > total_pages:
        page = total_pages
    items = q.offset((page - 1) * per_page).limit(per_page).all()
    from ..timezone import now_local_naive as _now_local

    resp = current_app.make_response(
        render_template(
            "posts.html",
            posts=items,
            show=show,
            kind=kind,
            sort=sort,
            default_sort=default_sort,
            page=page,
            per_page=per_page,
            total=total,
            total_pages=total_pages,
            q=q_text,
            view=view,
            status_counts=status_counts,
            kind_counts=kind_counts,
            now_local=_now_local(_get_site_setting()),
        )
    )
    resp.set_cookie("view-posts", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    # Remember the user's chosen sort so the next visit lands on
    # the same order. Skip persistence on the pending tab — its
    # ``submitted_desc`` default is contextual to that view and
    # shouldn't bleed onto the regular tabs.
    if show != "pending":
        resp.set_cookie("view-posts-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/announcementsevents/new")
@login_required
def post_new():
    _require_posts_enabled()
    from ..event_tokens import catalog

    return render_template("post_edit.html", post=None, event_tag_groups=catalog())


@bp.route("/announcementsevents/<int:pid>")
@login_required
def post_edit(pid):
    _require_posts_enabled()
    from ..event_tokens import catalog

    post = db.session.get(Post, pid) or abort(404)
    # Visitor-submitted posts arrive with published_at NULL, so the
    # "Posted on" input would fall back to display_posted → created_at,
    # which is stamped UTC and reads hours in the future in site-local
    # terms. Saving that value back schedules the post into the future
    # and it silently stays hidden from the public site. Prefill the
    # field with site-local "now" (the moment the admin opened the
    # editor) instead, so approving + posting goes live immediately.
    # Drafts get the same: a duplicate has no published_at either, and
    # an older draft's stamp would publish it back-dated. A date the
    # admin set by hand is kept, as is a future one (a schedule set
    # before the manual flag existed).
    posted_prefill = None
    if post.is_pending_review or post.is_draft:
        from ..timezone import now_local_naive

        _now = now_local_naive(_get_site_setting())
        if not (post.published_at and (post.published_at_manual or post.published_at > _now)):
            posted_prefill = _now
    # A duplicated draft warns before it's saved / published with an
    # event date that's already passed (see the past-event modal in
    # post_edit.html). The page needs the source's title for the copy
    # and site-local "now" to compare against — the browser clock may
    # sit in a different timezone than the stored naive datetimes.
    duplicate_source = None
    site_now_local = None
    if post.is_draft and post.duplicated_from_id:
        from ..timezone import now_local_naive

        duplicate_source = db.session.get(Post, post.duplicated_from_id)
        site_now_local = now_local_naive(_get_site_setting())
    # Palette examples resolve against this post's own event window
    # when it has one, so the admin previews their real dates.
    return render_template(
        "post_edit.html",
        post=post,
        posted_prefill=posted_prefill,
        duplicate_source=duplicate_source,
        site_now_local=site_now_local,
        event_tag_groups=catalog(post.event_starts_at, post.event_ends_at),
    )


@bp.route("/announcementsevents/tag-preview")
@login_required
def post_event_tag_preview():
    """Live examples for the editor's event-tag palette.

    Takes the Starts / Ends values the admin currently has typed
    (``datetime-local`` strings) and returns the same catalog the page
    was rendered with, re-resolved. Keeps the formatting rules in
    ``app/event_tokens.py`` rather than duplicating them in JS."""
    _require_posts_enabled()
    from ..event_tokens import catalog

    def _parse(raw):
        raw = (raw or "").strip()
        if not raw:
            return None
        for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
            try:
                return datetime.strptime(raw, fmt)
            except ValueError:
                continue
        return None

    start = _parse(request.args.get("start"))
    end = _parse(request.args.get("end"))
    examples = {t["tag"]: t["example"] for g in catalog(start, end) for t in g["tags"]}
    return jsonify({"ok": True, "sample": start is None, "examples": examples})


@bp.route("/announcementsevents/<int:pid>/publish", methods=["POST"])
@login_required
def post_publish(pid):
    """Transition a draft to active. Stamps `published_at` with the
    current site-local datetime whenever the post was actually a draft
    on the way in — that's when "Published on …" should reset to "now",
    unless the admin set the date by hand in the editor (a back-date or
    a schedule), which is kept. No-op (no timestamp bump) if the post
    was already published."""
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    if post.is_draft and not (post.published_at and post.published_at_manual):
        from ..timezone import now_local_naive as _now_local

        post.published_at = _now_local(_get_site_setting())
    post.is_draft = False
    db.session.commit()
    flash("Published", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/unpublish", methods=["POST"])
@login_required
def post_unpublish(pid):
    """Move a published post back to drafts. No-op if already a draft."""
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_draft = True
    db.session.commit()
    flash("Moved to drafts", "success")
    return redirect(_safe_referrer() or url_for("main.posts", show="drafts"))


@bp.route("/announcementsevents/<int:pid>/archive", methods=["POST"])
@login_required
def post_archive(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_archived = True
    db.session.commit()
    flash("Archived", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/unarchive", methods=["POST"])
@login_required
def post_unarchive(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    post.is_archived = False
    db.session.commit()
    flash("Restored", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/delete", methods=["POST"])
@login_required
def post_delete(pid):
    _require_posts_enabled()
    post = db.session.get(Post, pid) or abort(404)
    from .. import activity

    activity.log("post.delete", entity_type="post", entity_id=post.id, summary=f"Deleted post “{post.title}”")
    # Clear the featured-image reference BEFORE the cleanup check so the
    # post being deleted doesn't count itself as a referrer. If another
    # post (e.g. one created by Duplicate) still points at the same
    # stored filename, the helper sees it and keeps the file.
    old_image = post.featured_image_filename
    old_gallery = list(post.gallery_filenames)
    # Snapshot inline /pub/ image stored filenames BEFORE the delete so
    # we still have the body text to scan. The cleanup helper runs
    # AFTER commit so its reference-count scan doesn't still see this
    # row's body holding the same /pub/<filename>.
    body_inline_stored = _collect_body_inline_stored(post.body)
    post.featured_image_filename = None
    post.gallery_json = None
    if old_image:
        _cleanup_retired_asset(old_image)
    db.session.delete(post)
    db.session.commit()
    for s in body_inline_stored:
        _cleanup_retired_asset(s)
    # Retire each gallery image. Reference-counted so shared
    # images still in another post's gallery survive automatically.
    for g in old_gallery:
        _cleanup_retired_asset(g)
    flash("Post deleted", "success")
    return redirect(url_for("main.posts"))


@bp.route("/announcementsevents/bulk", methods=["POST"])
@login_required
def post_bulk():
    """Apply a single state change to many posts at once. Form fields:

      action  — one of archive | unarchive | draft | publish | delete
      ids     — repeated ``ids`` field, one per checked row

    Posts whose ids don't resolve are silently skipped so a stale form
    (e.g. someone deleted a post in another tab) doesn't error out the
    whole batch. Image cleanup runs once for delete actions, after the
    rows are removed, so a duplicate sharing the same stored file
    keeps the asset alive."""
    _require_posts_enabled()
    action = (request.form.get("action") or "").strip().lower()
    if action not in ("archive", "unarchive", "draft", "publish", "delete"):
        flash("Unknown bulk action", "danger")
        return redirect(_safe_referrer() or url_for("main.posts"))

    raw_ids = request.form.getlist("ids")
    pids = []
    for v in raw_ids:
        try:
            pids.append(int(v))
        except (TypeError, ValueError):
            continue
    if not pids:
        flash("No posts selected", "warning")
        return redirect(_safe_referrer() or url_for("main.posts"))

    rows = Post.query.filter(Post.id.in_(pids)).all()
    if not rows:
        flash("No posts matched the selection", "warning")
        return redirect(_safe_referrer() or url_for("main.posts"))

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
        # Delete: clear image refs first so the cleanup helper sees the
        # post is no longer pointing at the stored file before it
        # checks for residual referrers. Cleanup runs after commit so
        # one delete doesn't strand the asset on the filesystem when a
        # sibling row in the same batch shares the file.
        retired_assets = []
        retired_inline = []
        for p in rows:
            if p.featured_image_filename:
                retired_assets.append(p.featured_image_filename)
                p.featured_image_filename = None
            # Inline /pub/ images in the post body. Snapshot before
            # delete so the post-commit cleanup pass sees the same
            # files; per-batch dedupe happens inside the helper via
            # the body LIKE-scan on sibling rows still in flight.
            retired_inline.extend(_collect_body_inline_stored(p.body))
        for p in rows:
            db.session.delete(p)
        db.session.commit()
        for asset in retired_assets:
            _cleanup_retired_asset(asset)
        for asset in retired_inline:
            _cleanup_retired_asset(asset)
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
                p.is_pending_review = False
        db.session.commit()

    activity.log(
        f"post.bulk_{action}", entity_type="post", summary=f"Bulk {label} {n} post{'s' if n != 1 else ''}"
    )
    flash(f"{n} post{'s' if n != 1 else ''} {label}", "success")
    return redirect(_safe_referrer() or url_for("main.posts"))


@bp.route("/announcementsevents/<int:pid>/duplicate", methods=["POST"])
@login_required
def post_duplicate(pid):
    """Clone a post into a Draft. Title gets a "(copy)" suffix; the
    duplicate is always un-archived AND a draft so the admin can re-
    tune dates and click Publish when ready, without the copy showing
    up on the public site or in the active list. The featured-image
    filename is shared (uploads are content-addressed, so two rows
    pointing at the same stored file is fine and the cleanup helper
    sees the reference)."""
    _require_posts_enabled()
    src = db.session.get(Post, pid) or abort(404)
    copy = Post(
        title=(src.title or "Untitled")[:240] + " (copy)",
        # Raw text so any {event_date} tags stay live on the copy
        # instead of freezing at the source post's dates.
        summary=src.summary_raw,
        body=src.body_raw,
        featured_image_filename=src.featured_image_filename,
        is_announcement=src.is_announcement,
        is_event=src.is_event,
        event_starts_at=src.event_starts_at,
        event_ends_at=src.event_ends_at,
        is_online=src.is_online,
        location_name=src.location_name,
        location_address=src.location_address,
        google_maps_url=src.google_maps_url,
        website_url=src.website_url,
        website_label=src.website_label,
        zoom_meeting_id=src.zoom_meeting_id,
        zoom_passcode=src.zoom_passcode,
        zoom_url=src.zoom_url,
        contact_name=src.contact_name,
        contact_phone=src.contact_phone,
        contact_email=src.contact_email,
        is_draft=True,
        is_archived=False,
        # Deliberately NOT copied: a source post forced public would
        # otherwise drag its copy onto the public site the moment it's
        # created, defeating the "duplicate lands in Drafts" contract.
        public_visibility="auto",
        created_by=getattr(current_user, "id", None),
        duplicated_from_id=src.id,
    )
    db.session.add(copy)
    db.session.commit()
    flash(f"Draft created: {copy.title}", "success")
    return redirect(url_for("main.posts", show="drafts"))


# Back-compat redirects: existing bookmarks / external links to
# /tspro/posts and /tspro/posts/<rest> 301 to the new
# /tspro/announcementsevents location. Query string is preserved.
@bp.route("/posts", defaults={"rest": ""})
@bp.route("/posts/<path:rest>")
def posts_legacy_redirect(rest):
    qs = ("?" + request.query_string.decode("utf-8")) if request.query_string else ""
    target = url_for("main.posts") + (("/" + rest) if rest else "") + qs
    return redirect(target, code=301)
