# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving a frontend page, its revisions, drafts, status, deletion and the
homepage choice."""

import json
import os
from datetime import datetime
from uuid import uuid4

from flask import abort, current_app, flash, jsonify, redirect, request, url_for
from werkzeug.utils import secure_filename

from .. import imgcache, page_look
from ..models import Page, PageRevision, UrlRedirect, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .page_blocks import _slugify_page
from .pages import (
    _PAGE_REVISION_LIMIT,
    PAGE_BG_EXTS,
    _page_snapshot_from_row,
    _record_page_revision,
    _unique_page_slug,
)
from .uploads import _cleanup_retired_asset, _picked_image_filename, _save_upload


# Where a save that can't go ahead returns to.
def _back(message):
    flash(message, "danger")
    return redirect(_safe_referrer() or url_for("main.frontend_pages"))


class _Refused(Exception):
    """A posted value the save can't take; its text is the message."""


def _posted_status(page_id):
    """Who sees the page, as ``(is_published, is_private)``. ``status``
    posts draft, published or private; older callers post the two flags."""
    # The homepage renders at / whatever its status, so it is always
    # public; the editor locks the control and this keeps it so.
    if page_id.isdigit() and (_get_site_setting().current_homepage_id or 0) == int(page_id):
        return True, False
    status = (request.form.get("status") or "").strip().lower()
    if status in ("draft", "published", "private"):
        return status in ("published", "private"), status == "private"
    return request.form.get("is_published") == "1", request.form.get("is_private") == "1"


def _posted_blocks():
    """``{"blocks_json": ...}``, or an empty dict when the form carries no
    content: an editor that didn't serialize must not wipe the page."""
    raw = request.form.get("blocks_json")
    if raw is None or not raw.strip():
        return {}
    try:
        json.loads(raw)
    except (ValueError, TypeError):
        raise _Refused("Invalid blocks JSON") from None
    return {"blocks_json": raw}


def _posted_headings():
    """The page-wide heading styles of older versions, only when posted
    (the edit screen's "Remove them" posts them blank), so a page that
    still has them keeps them otherwise."""
    from ..fonts import font_by_key

    out = {}
    for name in ("heading_color", "subheading_color"):
        if name in request.form:
            out[name] = page_look.clean_color(request.form.get(name))
    for name in ("heading_font", "subheading_font"):
        if name in request.form:
            key = (request.form.get(name) or "").strip()
            out[name] = key if key and font_by_key(key) else None
    if "heading_align" in request.form:
        align = (request.form.get("heading_align") or "").strip().lower()
        out["heading_align"] = align if align in ("left", "center", "right") else "auto"
    return out


def _posted_sharing():
    """The search and link-preview texts; blank falls back to the site's.
    ``og_present`` marks a form that has them."""
    if request.form.get("og_present") != "1":
        return {}
    return {
        "og_title": (request.form.get("og_title") or "").strip()[:200] or None,
        "og_description": (request.form.get("og_description") or "").strip() or None,
    }


def _store_bg_upload():
    """Keep an uploaded background image and return its stored name, or
    None when the form carries no file."""
    upload = request.files.get("bg_image")
    if not upload or not upload.filename:
        return None
    ext = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
    if ext not in PAGE_BG_EXTS:
        raise _Refused(f"Unsupported background type .{ext}. Allowed: {', '.join(sorted(PAGE_BG_EXTS))}.")
    safe = secure_filename(upload.filename) or f"page-bg.{ext}"
    stored = f"{uuid4().hex}_{safe}"
    upload.save(os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
    return stored


def _drafted_image(page, column):
    """An image a pending draft (or a restored revision) changed: kept by
    the next draft and put live by Publish. One whose file has since been
    deleted is left out."""
    draft = page_look.draft_values(page)
    if column not in draft:
        return {}
    stored = draft[column]
    if stored and not os.path.isfile(os.path.join(current_app.config["UPLOAD_FOLDER"], stored)):
        return {}
    return {column: stored}


def _posted_bg_image(page):
    """``{"bg_image_filename": ...}`` when this save or the pending draft
    changes the background image: an upload, then one chosen from the
    Media library, then taking it off."""
    column = "bg_image_filename"
    stored = _store_bg_upload() or _picked_image_filename("bg_image_media_id")
    if stored:
        return {column: stored}
    if request.form.get("clear_bg") == "1" or request.form.get("bg_image_media_id") == page_look.NO_IMAGE:
        return {column: None}
    return _drafted_image(page, column)


def _posted_og_image(page):
    """The same for the link-preview image."""
    column = "og_image_filename"
    if request.form.get("og_present") == "1":
        upload = request.files.get("og_image")
        if upload and upload.filename:
            return {column: _save_upload(upload)[0]}
        picked = _picked_image_filename("og_image_media_id")
        if picked:
            return {column: picked}
        if request.form.get("clear_og_image") == "1":
            return {column: None}
    return _drafted_image(page, column)


def _save_as_draft(page, values):
    """Keep the values in ``draft_json``; the live page doesn't change
    until they are published. The slug is made unique then, too."""
    page.draft_json = json.dumps(values)
    page.draft_saved_at = datetime.utcnow()
    # On the revision log too, so this draft can be restored after it is
    # published or replaced by a newer one.
    _record_page_revision(page, "draft", values)
    db.session.commit()
    flash(f"Draft saved for “{page.title}”", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


def _redirect_old_address(page, old_slug):
    """A new address for a page that was already public: send the old
    address to it (as Rename does), and drop a redirect that would hide
    the new one. The homepage lives at / and needs neither."""
    if not old_slug or old_slug == page.slug or not page.is_published:
        return
    if (_get_site_setting().current_homepage_id or 0) == page.id:
        return
    new_path, old_path = f"/{page.slug}", f"/{old_slug}"
    for row in UrlRedirect.query.filter(UrlRedirect.source_path.in_([new_path, new_path + "/"])).all():
        db.session.delete(row)
    existing = UrlRedirect.query.filter(UrlRedirect.source_path == old_path).first()
    if existing:
        existing.target_path = new_path
    else:
        db.session.add(UrlRedirect(source_path=old_path, target_path=new_path))


def _publish(page, values):
    """Write the values to the live page and drop its pending draft."""
    old_slug, old_bg, old_og = page.slug, page.bg_image_filename, page.og_image_filename
    # The slug is settled before the row joins the session: the lookup
    # would otherwise flush a page whose NOT NULL columns are still empty.
    values["slug"] = _unique_page_slug(values["slug"], exclude_id=page.id)
    if page.id is None:
        values.setdefault("blocks_json", "[]")
    for column, value in values.items():
        setattr(page, column, value)
    if page.id is None:
        db.session.add(page)
    else:
        _redirect_old_address(page, old_slug)
    # A file only the draft used is left on disk for the orphan cleanup.
    page.draft_json = None
    page.draft_saved_at = None
    if page.bg_image_filename != old_bg:
        imgcache.note_image_change()  # bust cached page-bg URL
    if old_og and old_og != page.og_image_filename:
        _cleanup_retired_asset(old_og)
    # The revision is read back from the row, so it holds what was really
    # saved. A brand-new page has no id yet; its first is the next save's.
    if page.id is not None:
        _record_page_revision(page, "publish", _page_snapshot_from_row(page))
    db.session.commit()
    flash(f"Page “{page.title}” saved", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/save", methods=["POST"])
@admin_required
def frontend_page_save():
    """Save the page edit screen: publish it, or keep a published page's
    changes as a draft (``save_action``). Both take the same values."""
    page_id = (request.form.get("page_id") or "").strip()
    title = (request.form.get("title") or "").strip()
    if not title:
        return _back("Title is required")
    page = (
        Page.query.get_or_404(int(page_id)) if page_id else Page(site_kind=_get_site_setting().website.kind)
    )
    is_published, is_private = _posted_status(page_id)
    try:
        values = {
            "title": title,
            "slug": _slugify_page(request.form.get("slug") or title),
            # Every page is "standard"; a wiki is a layout preset.
            "template": "standard",
            "is_published": is_published,
            "is_private": is_private,
            **page_look.from_form(request.form),
            **_posted_headings(),
            **_posted_sharing(),
            **_posted_blocks(),
            **_posted_bg_image(page),
            **_posted_og_image(page),
        }
    except _Refused as e:
        return _back(str(e))
    # A draft only makes sense for a page that is live; anything else is
    # saved as it is, so no work is lost.
    action = (request.form.get("save_action") or "publish").strip().lower()
    if action == "draft" and page.id is not None and page.is_published:
        return _save_as_draft(page, values)
    return _publish(page, values)


@bp.route("/frontend/pages/<int:page_id>/revisions", methods=["GET"])
@admin_required
def frontend_page_revisions(page_id):
    """Return the page's revision history as JSON for the editor's
    History modal. Newest-first, capped at `_PAGE_REVISION_LIMIT`.
    Each entry carries the id, action, ISO timestamp, and author
    username so the modal can render a scannable list without doing
    extra round-trips."""
    page = Page.query.get_or_404(page_id)
    revs = (
        PageRevision.query.filter_by(page_id=page.id)
        .order_by(PageRevision.created_at.desc())
        .limit(_PAGE_REVISION_LIMIT)
        .all()
    )
    out = []
    for r in revs:
        out.append(
            {
                "id": r.id,
                "action": r.action,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "created_by": (r.user.username if r.user else None),
            }
        )
    return jsonify({"revisions": out, "current_draft_active": bool(page.draft_json)})


@bp.route("/frontend/pages/<int:page_id>/revisions/<int:rev_id>/restore", methods=["POST"])
@admin_required
def frontend_page_revision_restore(page_id, rev_id):
    """Restore a past revision INTO the page's draft slot for review.
    Non-destructive — the live row is untouched until the admin clicks
    Publish on the editor. The restore itself counts as a save and is
    logged as its own revision (action='draft') so the move is part of
    the history trail too — admins can see exactly when and from which
    older revision a rollback was kicked off."""
    page = Page.query.get_or_404(page_id)
    rev = PageRevision.query.get_or_404(rev_id)
    if rev.page_id != page.id:
        abort(404)
    try:
        snapshot = json.loads(rev.snapshot_json)
    except (ValueError, TypeError):
        flash("That revision's snapshot is unreadable — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    if not isinstance(snapshot, dict):
        flash("That revision is malformed — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    page.draft_json = rev.snapshot_json
    page.draft_saved_at = datetime.utcnow()
    _record_page_revision(page, "draft", snapshot)
    db.session.commit()
    flash(
        f"Restored revision from "
        f"{rev.created_at.strftime('%b %d, %Y %I:%M %p')} UTC as a draft. "
        f"Review and Publish to apply.",
        "success",
    )
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/discard-draft", methods=["POST"])
@admin_required
def frontend_page_discard_draft(page_id):
    """Drop any pending draft on a published page, reverting the editor
    to the live values. The live row is untouched; this just clears the
    `draft_json` / `draft_saved_at` columns so the next edit-screen load
    populates from the published columns. Uploaded draft assets (bg /
    og images that only ever existed in the snapshot) are left on disk —
    the daily orphan-cleanup pass collects them."""
    page = Page.query.get_or_404(page_id)
    had_draft = page.draft_json is not None
    page.draft_json = None
    page.draft_saved_at = None
    db.session.commit()
    if had_draft:
        flash(f"Draft discarded for “{page.title}”", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/delete", methods=["POST"])
@admin_required
def frontend_page_delete(page_id):
    page = Page.query.get_or_404(page_id)
    s = _get_site_setting()
    if s.current_homepage_id == page.id:
        flash("The homepage can't be deleted. Make another page the homepage first.", "danger")
        return redirect(url_for("main.frontend_pages"))
    title = page.title
    if s.cookie_compliance_policy_page_id == page.id:
        s.cookie_compliance_policy_page_id = None
    db.session.delete(page)
    db.session.commit()
    flash(f"Page “{title}” deleted", "success")
    return redirect(url_for("main.frontend_pages"))


def _apply_page_status(page, status):
    """Resolve a 'draft' / 'published' / 'private' status string onto a
    Page row's ``is_published`` + ``is_private`` flags. Returns True when
    the status was recognised and applied; False for unknown values."""
    if status == "draft":
        page.is_published = False
        page.is_private = False
    elif status == "published":
        page.is_published = True
        page.is_private = False
    elif status == "private":
        page.is_published = True
        page.is_private = True
    else:
        return False
    return True


@bp.route("/frontend/pages/<int:page_id>/status", methods=["POST"])
@admin_required
def frontend_page_status(page_id):
    """Quick-action endpoint that flips a single page's visibility from
    the edit screen's status pills (Draft / Publish / Private) without
    requiring a full form round-trip through ``frontend_page_save``."""
    page = Page.query.get_or_404(page_id)
    status = (request.form.get("status") or "").strip().lower()
    if _get_site_setting().current_homepage_id == page.id and status != "published":
        flash("The homepage is always public.", "danger")
        return redirect(_safe_referrer() or url_for("main.frontend_page_edit", page_id=page.id))
    if not _apply_page_status(page, status):
        flash("Unknown status", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    db.session.commit()
    flash(f"Page “{page.title}” marked {status}", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/set-homepage", methods=["POST"])
@admin_required
def frontend_page_set_homepage(page_id):
    """Designate `page_id` as the Page that renders at the public `/`
    root (`SiteSetting.homepage_page_id`). Pages can be promoted /
    demoted freely — the public route reads the current value on every
    request, so there's no cache to invalidate. The previous homepage
    (if any) is left in place as a regular content page; nothing about
    its row changes other than no longer being the homepage."""
    page = Page.query.get_or_404(page_id)
    if not page.is_published:
        # Make the page publishable in one step — admins shouldn't have
        # to flip status separately just to designate a homepage. This
        # mirrors the "publish + make homepage" intent of the button.
        page.is_published = True
        page.is_private = False
    s = _get_site_setting()
    s.current_homepage_id = page.id
    db.session.commit()
    flash(f"“{page.title}” is now the homepage", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_page_edit", page_id=page.id))
