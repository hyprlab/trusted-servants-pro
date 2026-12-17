# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving an announcement or event, with its featured image, and archiving
past events."""

from datetime import datetime

from flask import abort, flash, get_flashed_messages, jsonify, redirect, request, url_for
from flask_login import current_user, login_required

from ..models import MediaItem, Post, db
from .core import _get_site_setting, _require_posts_enabled, _safe_referrer, bp
from .editor_save import _parse_post_dt, _post_save_payload, _post_save_wants_json
from .slugs import _normalize_slug, _record_slug_change, _unique_post_slug
from .uploads import _cleanup_retired_asset, _save_upload, _to_webp_upload


def _apply_featured_image(row):
    """Featured image fields shared by the story and blog editors (the
    announcement / event editor does the same inline): remove, then a
    fresh upload (optionally converted to WebP), else a File Browser
    pick. A picked file is shared with the File Browser, so only the
    image it replaces is retired."""
    if request.form.get("clear_featured_image") == "1":
        old = row.featured_image_filename
        row.featured_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("featured_image")
    if uploaded and uploaded.filename:
        if request.form.get("convert_featured_to_webp") == "1":
            uploaded = _to_webp_upload(uploaded)
        old = row.featured_image_filename
        stored, _original = _save_upload(uploaded)
        row.featured_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
        return
    picked_raw = (request.form.get("featured_image_media_id") or "").strip()
    if picked_raw.isdigit():
        m = db.session.get(MediaItem, int(picked_raw))
        if m and m.stored_filename:
            old = row.featured_image_filename
            row.featured_image_filename = m.stored_filename
            if old and old != m.stored_filename:
                _cleanup_retired_asset(old)


def _auto_archive_events():
    """Archive any active event whose end (or start, if no end) is
    before today AND any active announcement whose admin-set
    ``announcement_auto_archive_at`` has passed. Drafts are skipped —
    admins can sit on a draft indefinitely without it disappearing
    into the archive. Idempotent — safe to call on every list view.

    Both cutoffs are computed in the site's configured timezone so
    "today" and "now" mean what the admin sees on their wall clock,
    not what the server happens to read in UTC. ``event_ends_at`` and
    ``announcement_auto_archive_at`` are both parsed naive from the
    HTML5 ``datetime-local`` input the admin types into, i.e. stored
    as naive-site-local; comparing them against a naive-site-local
    cutoff keeps the wall-clock semantics intact.

    Two separate cutoffs:
      • Events compare to *midnight today site-local* — events
        ending yesterday-or-earlier (in the fellowship's tz)
        disappear at the start of today.
      • Announcements compare to *now site-local* — admins set the
        auto-archive deadline as a wall-clock time, so the value
        goes live the moment that wall-clock arrives in the
        fellowship's timezone.
    """
    from ..timezone import now_local_naive

    site = _get_site_setting()
    now_local = now_local_naive(site)
    event_cutoff = datetime.combine(now_local.date(), datetime.min.time())
    announce_cutoff = now_local
    q = Post.query.filter(
        Post.is_archived.is_(False),
        Post.is_draft.is_(False),
    )
    changed = False
    for p in q.all():
        # Event arm — keep the legacy behaviour: an event whose end
        # was before midnight today (i.e. ended yesterday or earlier)
        # auto-archives. An event with no end falls back to start.
        if p.is_event:
            ref = p.event_ends_at or p.event_starts_at
            if ref and ref < event_cutoff:
                p.is_archived = True
                changed = True
                continue
        # Announcement arm — only applies when the admin opted in by
        # setting ``announcement_auto_archive_at``. Compared against
        # the site-local wall clock so the cutoff matches what the
        # admin typed into the form input.
        if p.is_announcement and p.announcement_auto_archive_at:
            if p.announcement_auto_archive_at <= announce_cutoff:
                p.is_archived = True
                changed = True
    if changed:
        db.session.commit()


@bp.route("/announcementsevents/save", methods=["POST"])
@login_required
def post_save():
    _require_posts_enabled()
    """Create or update a post. The ``post_id`` hidden field decides
    which path: empty/absent → create, set → update. The same form
    template renders both paths."""
    pid_raw = (request.form.get("post_id") or "").strip()
    if pid_raw:
        post = db.session.get(Post, int(pid_raw)) or abort(404)
        creating = False
    else:
        post = Post(created_by=getattr(current_user, "id", None))
        creating = True

    # Capture the previous public slug + title + public-status before
    # mutating any of them. The previous slug is needed to log a
    # redirect when it changes; the previous title gates whether we
    # re-derive the slug from scratch on this save (see comment
    # below); the previous public status gates whether we log a
    # redirect at all — drafts and pending submissions never had a
    # publicly-known URL, so renaming their slug shouldn't pollute the
    # `EntitySlugHistory` table.
    _prev_public_slug = post.public_slug if not creating else None
    _prev_title = post.title if not creating else None
    _was_public = (not creating) and (not post.is_draft) and (not post.is_pending_review)

    title = (request.form.get("title") or "").strip()[:255]
    if not title:
        flash("Title is required", "danger")
        if _post_save_wants_json():
            return jsonify(
                {
                    "ok": False,
                    "flashes": [
                        {"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)
                    ],
                }
            ), 400
        return redirect(_safe_referrer() or url_for("main.post_new"))
    from ..phone import PHONE_HINT, is_phone

    if not is_phone(request.form.get("contact_phone")):
        flash("Contact phone: " + PHONE_HINT, "danger")
        if _post_save_wants_json():
            return jsonify(
                {
                    "ok": False,
                    "flashes": [
                        {"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)
                    ],
                }
            ), 400
        return redirect(_safe_referrer() or url_for("main.post_new"))
    post.title = title

    # Slug edits are gated to admins + frontend editors; all other users'
    # slug field is silently ignored.
    explicit_slug = None
    if current_user.is_authenticated and current_user.can_edit_frontend():
        explicit_slug = _normalize_slug(request.form.get("slug"))

    # Slug resolution:
    #   • Editor gave an explicit slug AND the post has no public URL yet
    #     (draft, pending-review, or being created) — honor it verbatim
    #     (uniqueness-swept). The admin is crafting the final URL before it
    #     goes live, so it publishes with exactly that URL and never needs
    #     an after-the-fact rename/redirect. Also honored when the title
    #     didn't change on a public post (a deliberate URL rename).
    #   • Title CHANGED on an already-public post (no honored slug) — re-
    #     derive from the new title so the public URL tracks it (the input
    #     is pre-populated from the DB, so without this the stale slug would
    #     win). Renaming a live post logs a redirect further down.
    #   • Otherwise fall back to the title-derived slug.
    title_slug = _normalize_slug(post.title)
    title_changed = creating or (_prev_title != title)
    if explicit_slug and (not _was_public or not title_changed):
        unique = _unique_post_slug(explicit_slug, exclude_id=post.id if not creating else None)
        post.slug = unique
        if explicit_slug != unique:
            flash(f"URL already taken — saved as “{unique}”.", "info")
    elif title_changed:
        unique = _unique_post_slug(title_slug, exclude_id=post.id if not creating else None)
        post.slug = None if unique == title_slug else unique
        # Surface the suffix when the auto-derive had to disambiguate
        # so the editor isn't surprised the public URL gained a `-2`.
        if unique and unique != title_slug:
            flash(f"URL auto-derived to “{unique}” to avoid collision with another post.", "info")
    else:
        unique = _unique_post_slug(title_slug, exclude_id=post.id if not creating else None)
        post.slug = None if unique == title_slug else unique
    post.summary = (request.form.get("summary") or "").strip() or None
    post.body = (request.form.get("body") or "").strip() or None

    post.is_announcement = request.form.get("is_announcement") == "1"
    post.is_event = request.form.get("is_event") == "1"

    post.event_starts_at = _parse_post_dt(request.form.get("event_starts_at"))
    post.event_ends_at = _parse_post_dt(request.form.get("event_ends_at"))
    # Announcement-only auto-archive deadline. Only honored when the
    # post is tagged as an announcement AND the admin enabled the
    # toggle. Otherwise the column is wiped so a post that loses its
    # announcement tag doesn't keep ticking toward a stale deadline.
    if post.is_announcement and request.form.get("announcement_auto_archive_enabled") == "1":
        post.announcement_auto_archive_at = _parse_post_dt(request.form.get("announcement_auto_archive_at"))
    else:
        post.announcement_auto_archive_at = None
    # Posted-on timestamp — admin-controllable so a post can be back-
    # or forward-dated. Only overwrite when the form submitted a value;
    # blank input keeps whatever's already on the row (or NULL on a
    # fresh post, which the post-create branch defaults to "now").
    if "published_at" in request.form:
        parsed_pub = _parse_post_dt(request.form.get("published_at"))
        post.published_at = parsed_pub
        # The editor sends "1" when the admin set the date by hand and
        # "0" after Today; nothing else leaves the flag as it was.
        _pub_set = request.form.get("published_at_set")
        if _pub_set == "1":
            post.published_at_manual = parsed_pub is not None
        elif _pub_set == "0":
            post.published_at_manual = False
    # Public-visibility override — its own axis, independent of the
    # draft / archived lifecycle (see Post.public_visibility). Only
    # written when the form actually carried the field, so the flows
    # that POST a partial form (public submissions) leave it alone.
    if "public_visibility" in request.form:
        _vis = (request.form.get("public_visibility") or "").strip().lower()
        valid = {key for key, _label in Post.VISIBILITY_CHOICES}
        post.public_visibility = _vis if _vis in valid else "auto"

    post.is_online = request.form.get("is_online") == "1"
    post.location_name = (request.form.get("location_name") or "").strip()[:255] or None
    post.location_address = (request.form.get("location_address") or "").strip() or None
    from ..safeurl import sanitize_url

    post.google_maps_url = sanitize_url(request.form.get("google_maps_url"))

    # Multi-row Links section. Each row submits as parallel
    # ``link_url[]``, ``link_label[]``, plus an indexed
    # ``link_new_tab_<idx>`` checkbox (HTML checkboxes that aren't
    # ticked simply don't post — using indices lets the server keep
    # row-to-checkbox alignment even when some checkboxes are off).
    # Empty URL rows are dropped so a removed/blank entry doesn't
    # produce an orphan link.
    import json as _json

    _urls = request.form.getlist("link_url")
    _labels = request.form.getlist("link_label")
    _styles = request.form.getlist("link_style")
    _links = []
    for i, raw_url in enumerate(_urls):
        # Links render as raw href on the public event page — drop unsafe
        # schemes (javascript:/data:) rather than storing them.
        url = sanitize_url(raw_url)
        if not url:
            continue
        label = (_labels[i] if i < len(_labels) else "").strip()[:120] or None
        new_tab = request.form.get(f"link_new_tab_{i}") == "1"
        # Button style — defaults to primary so links typed without
        # touching the dropdown still render as a solid CTA.
        style = (_styles[i] if i < len(_styles) else "").strip().lower()
        if style not in ("primary", "secondary"):
            style = "primary"
        _links.append({"url": url, "label": label, "new_tab": new_tab, "style": style})
    post.links_json = _json.dumps(_links) if _links else None
    # Keep the legacy single-pair columns in sync with the first
    # link so import scripts + older code paths still surface
    # *something* sensible. Set to NULL when there are no links so
    # the legacy fallback inside ``event_links`` doesn't resurrect a
    # stale single link after the admin clears the list.
    if _links:
        post.website_url = _links[0]["url"]
        post.website_label = _links[0]["label"]
    else:
        post.website_url = None
        post.website_label = None

    post.zoom_meeting_id = (request.form.get("zoom_meeting_id") or "").strip()[:64] or None
    post.zoom_passcode = (request.form.get("zoom_passcode") or "").strip()[:128] or None
    post.zoom_url = sanitize_url(request.form.get("zoom_url"))

    post.contact_name = (request.form.get("contact_name") or "").strip()[:120] or None
    post.contact_phone = (request.form.get("contact_phone") or "").strip()[:64] or None
    post.contact_email = (request.form.get("contact_email") or "").strip()[:255] or None

    # Featured image — same upload/clear semantics as the OG image,
    # plus a File-Browser pick that resolves a posted ``MediaItem.id``
    # back to its stored filename. Priority order:
    #   1. Explicit "Remove current image" checkbox wins (clear intent).
    #   2. New upload — admin attached a fresh file.
    #   3. File Browser pick — admin selected an existing media row.
    if request.form.get("clear_featured_image") == "1":
        old = post.featured_image_filename
        post.featured_image_filename = None
        _cleanup_retired_asset(old)
    uploaded = request.files.get("featured_image")
    if uploaded and uploaded.filename:
        # Optional "Auto convert to WebP" — transcode the upload before
        # storing so the featured image lands as .webp regardless of the
        # source format. No-op for SVG / already-webp / decode failures.
        if request.form.get("convert_featured_to_webp") == "1":
            uploaded = _to_webp_upload(uploaded)
        old = post.featured_image_filename
        stored, _original = _save_upload(uploaded)
        post.featured_image_filename = stored
        if old and old != stored:
            _cleanup_retired_asset(old)
    else:
        picked_raw = (request.form.get("featured_image_media_id") or "").strip()
        if picked_raw.isdigit():
            m = db.session.get(MediaItem, int(picked_raw))
            if m and m.stored_filename:
                old = post.featured_image_filename
                post.featured_image_filename = m.stored_filename
                # The picked file lives in MediaItem and is shared with
                # other rows — never clean it up here. Only retire the
                # *previous* asset if it isn't the freshly-picked one.
                if old and old != m.stored_filename:
                    _cleanup_retired_asset(old)

    # Gallery — up to 6 images. The editor submits three parallel
    # streams:
    #   gallery_existing[] — stored filenames to keep, in the
    #                        admin's chosen order (drag-reordered).
    #   gallery_upload[]   — new file uploads to append.
    #   gallery_media_id[] — MediaItem ids picked from the File
    #                        Browser modal to append.
    # We rebuild the gallery list from scratch every save: the
    # admin's "existing" list represents the kept-after-edits state,
    # so anything removed from it goes through ``_cleanup_retired_
    # asset`` to retire orphaned files. Hard cap at 10 enforced both
    # server-side here and by the client UI.
    import json as _gjson

    prev_gallery = set(post.gallery_filenames)
    kept_existing = []
    for raw in request.form.getlist("gallery_existing"):
        name = (raw or "").strip()
        if not name:
            continue
        if name in prev_gallery and name not in kept_existing:
            kept_existing.append(name)
    new_files = []
    for upload in request.files.getlist("gallery_upload"):
        if not upload or not upload.filename:
            continue
        if len(kept_existing) + len(new_files) >= 6:
            break
        try:
            stored, _orig = _save_upload(upload)
        except Exception:  # noqa: BLE001
            continue
        new_files.append(stored)
    picked_files = []
    for raw in request.form.getlist("gallery_media_id"):
        token = (raw or "").strip()
        if not token.isdigit():
            continue
        if len(kept_existing) + len(new_files) + len(picked_files) >= 6:
            break
        m = db.session.get(MediaItem, int(token))
        if m and m.stored_filename:
            picked_files.append(m.stored_filename)
    new_gallery = kept_existing + new_files + picked_files
    new_gallery = new_gallery[:6]
    # Retire removed images — anything that was in the prior list
    # but isn't in the new list. ``_cleanup_retired_asset`` is
    # reference-counted so shared images survive automatically.
    for stale in prev_gallery - set(new_gallery):
        _cleanup_retired_asset(stale)
    post.gallery_json = _gjson.dumps(new_gallery) if new_gallery else None

    # Draft/publish state — submit-button name="action" carries the
    # admin's intent. Values: "draft" (force is_draft=True), "publish"
    # (force is_draft=False), or absent (preserve current state for
    # edits; default to active for new posts).
    _was_draft = (not creating) and post.is_draft
    action = (request.form.get("action") or "").strip()
    # Approve buttons on a pending submission save the edited fields
    # above and take the post out of review in the same request.
    approved = action in ("approve-draft", "approve-publish") and not creating and post.is_pending_review
    if approved:
        post.is_pending_review = False
        _was_draft = True
        action = "publish" if action == "approve-publish" else "draft"
    if action == "draft":
        post.is_draft = True
    elif action == "publish":
        post.is_draft = False
    elif creating:
        post.is_draft = False  # default: new posts are active

    # Draft → publish transition stamps `published_at` with the current
    # site-local datetime (naive — matches how form-entered values are
    # parsed by `_parse_post_dt` and how the display layer reads the
    # column), overriding whatever the admin had keyed into the form.
    # Matches the dedicated `post_publish` route's behaviour so the
    # "Published on …" line resets to "now" whether the admin clicked
    # the inline Publish button or the form's Publish submit. Stays
    # no-op when the post was already published or when the admin
    # saved without flipping draft status.
    from ..timezone import now_local_naive as _now_local

    _site = _get_site_setting()
    if _was_draft and action == "publish":
        # Normally publishing a draft resets "Published on" to now. But if the
        # admin set a *future* date they're scheduling the post — keep their
        # chosen moment; the public frontend hides it until then (see
        # frontend._post_live_clause), and it appears automatically. A past
        # date set by hand is a back-date and is kept too.
        _nowl = _now_local(_site)
        if post.published_at is None or (post.published_at <= _nowl and not post.published_at_manual):
            post.published_at = _nowl

    # Default published_at on first save when the admin didn't set
    # one — keeps every row sortable by posted date without forcing
    # the form to require it. Uses the same site-local-naive
    # convention so the auto-stamped value displays at the right
    # wall-clock time without a tz conversion at the display layer.
    if creating and post.published_at is None:
        post.published_at = _now_local(_site)

    if creating:
        db.session.add(post)
    else:
        # Log a redirect row whenever the public slug changed AND the
        # post was already publicly addressable on the way in. Drafts
        # and pending-review submissions have no public URL, so slug
        # edits inside those states don't need a redirect entry — the
        # admin can rename freely without polluting EntitySlugHistory.
        if _was_public and _prev_public_slug and _prev_public_slug != post.public_slug:
            _record_slug_change("post", post.id, _prev_public_slug, post.public_slug)
    db.session.commit()
    # Date tags with nothing to resolve against render as blank text on
    # the public site, which reads as a typo rather than a missing
    # date. Warn instead of failing the save — the admin may be
    # drafting the copy before the date is settled.
    from ..event_tokens import has_tokens

    if not post.event_starts_at and (has_tokens(post.summary_raw) or has_tokens(post.body_raw)):
        flash(
            "This post uses event date tags but has no event start date yet — "
            "they'll render as blank until you set Starts.",
            "warning",
        )
    from .. import activity

    activity.log(
        "post.create" if creating else "post.update",
        entity_type="post",
        entity_id=post.id,
        summary=(f"Created post “{post.title}”" if creating else f"Updated post “{post.title}”"),
    )
    if creating:
        flash(("Draft saved: " + post.title) if post.is_draft else ("Published: " + post.title), "success")
        target = url_for("main.posts", show=("drafts" if post.is_draft else "active"))
        if _post_save_wants_json():
            # The save bar only renders on existing posts, so this path is
            # defensive — hand the caller the redirect rather than leaving
            # a brand-new post stranded on a stale "new post" form.
            payload = _post_save_payload(post)
            payload["redirect"] = target
            return jsonify(payload)
        return redirect(target)
    if approved:
        flash(
            "Submission approved and published"
            if not post.is_draft
            else "Submission moved to drafts for further editing",
            "success",
        )
    else:
        flash("Post saved", "success")
    if _post_save_wants_json():
        return jsonify(_post_save_payload(post))
    return redirect(url_for("main.post_edit", pid=post.id))
