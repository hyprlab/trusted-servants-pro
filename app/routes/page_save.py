# SPDX-License-Identifier: AGPL-3.0-or-later
"""Saving a frontend page, its revisions, drafts, status, deletion and the
homepage choice."""

from flask import abort, current_app, flash, jsonify, redirect, request, url_for
from werkzeug.utils import secure_filename

from .. import imgcache
from ..models import UrlRedirect, db
from ..widths import WIDTH_MODES as _WIDTH_MODES
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .frontend_helpers import _dynbg_config_from_form
from .page_blocks import _slugify_page
from .pages import (
    _PAGE_REVISION_LIMIT,
    PAGE_BG_EXTS,
    _page_snapshot_from_row,
    _record_page_revision,
    _unique_page_slug,
)
from .uploads import _cleanup_retired_asset, _picked_image_filename, _save_upload


@bp.route("/frontend/pages/save", methods=["POST"])
@admin_required
def frontend_page_save():
    import json as _json
    import os as _os
    from uuid import uuid4 as _uuid4

    from ..models import Page

    page_id = (request.form.get("page_id") or "").strip()
    title = (request.form.get("title") or "").strip()
    if not title:
        flash("Title is required", "danger")
        return redirect(_safe_referrer() or url_for("main.frontend_pages"))
    slug = _slugify_page(request.form.get("slug") or title)
    # Layout style toggle was removed — every page is "standard". Wiki
    # behaviour is now achieved by selecting the wiki layout PRESET,
    # which stamps a 2-column layout with a `toc_sidebar` block in the
    # right column. The `template` column is kept for back-compat but
    # always written as 'standard' from this route.
    tmpl = "standard"
    # Three-way visibility — `status` posts as draft / published / private.
    # Falls back to the legacy single-checkbox `is_published` field when the
    # form doesn't carry the new radio (older flows / API calls).
    raw_status = (request.form.get("status") or "").strip().lower()
    if raw_status in ("draft", "published", "private"):
        is_published = raw_status in ("published", "private")
        is_private = raw_status == "private"
    else:
        is_published = request.form.get("is_published") == "1"
        is_private = request.form.get("is_private") == "1"
    # The homepage renders at / whatever its status, so it is always
    # public; the editor locks the control and this keeps it so.
    if page_id.isdigit() and (_get_site_setting().homepage_page_id or 0) == int(page_id):
        is_published, is_private = True, False
    # Only update blocks_json when the form carries an actual value.
    # An empty/missing value means the editor didn't serialise — usually
    # a JS hiccup or a partial form submit (e.g. uploading a background
    # without touching the editor). Defaulting to "[]" here would wipe
    # the page's content; preserving the existing column is the safe
    # default. Admins can still clear a page by deleting it outright.
    raw_blocks = request.form.get("blocks_json")
    blocks_json_to_save = None
    if raw_blocks is not None and raw_blocks.strip() != "":
        try:
            _json.loads(raw_blocks)
            blocks_json_to_save = raw_blocks
        except (ValueError, TypeError):
            flash("Invalid blocks JSON", "danger")
            return redirect(_safe_referrer() or url_for("main.frontend_pages"))

    bg_mode = (request.form.get("bg_mode") or "cover").strip().lower()
    if bg_mode not in ("cover", "tile"):
        bg_mode = "cover"
    try:
        bg_tile_scale = int(request.form.get("bg_tile_scale") or 100)
    except (TypeError, ValueError):
        bg_tile_scale = 100
    bg_tile_scale = max(25, min(bg_tile_scale, 400))

    # Page-wide width formatting.
    width_mode = (request.form.get("width_mode") or "boxed").strip().lower()
    if width_mode not in _WIDTH_MODES:
        width_mode = "boxed"
    try:
        max_width = int(request.form.get("max_width") or 1160)
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(max_width, 1600))
    try:
        full_padding_pct = int(request.form.get("full_padding_pct") or 4)
    except (TypeError, ValueError):
        full_padding_pct = 4
    full_padding_pct = max(0, min(full_padding_pct, 20))

    # Page-shell spacing knobs. All four are px integers with 0 as
    # the minimum (true flush) and a generous upper bound for over-
    # padded layouts. Missing form fields fall back to the legacy
    # defaults so a partial submit (older client / API call) doesn't
    # zero anything out unintentionally.
    def _clamp_px(name, lo, hi, default):
        try:
            v = int(request.form.get(name) or default)
        except (TypeError, ValueError):
            v = default
        return max(lo, min(hi, v))

    pad_top = _clamp_px("pad_top", 0, 400, 80)
    pad_bottom = _clamp_px("pad_bottom", 0, 400, 96)
    pad_x = _clamp_px("pad_x", 0, 200, 16)
    section_gap = _clamp_px("section_gap", 0, 200, 32)
    block_margin_y = _clamp_px("block_margin_y", 0, 80, 12)

    # Typography overrides — color hex (#rgb / #rrggbb), font key,
    # alignment. Blank values clear the override and let the theme
    # take over.
    import re as _re_color

    _hex_re = _re_color.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

    def _norm_color(v):
        v = (v or "").strip()
        if not v:
            return None
        # Accept token:<key> for any color token defined under
        # Settings → Design → Colors. The render path translates these
        # to var(--fe-color-<key>) via the css_color filter, so a
        # token edit propagates everywhere the value is consumed.
        if v.startswith("token:"):
            from ..design import DESIGN_FIELDS_BY_KEY as _DFK

            key = v[6:]
            f = _DFK.get(key)
            return ("token:" + key) if (f and f.get("kind") == "color") else None
        return v if _hex_re.match(v) else None

    def _norm_font(v):
        from ..fonts import font_by_key

        v = (v or "").strip()
        return v if v and font_by_key(v) else None

    # Typography controls were removed from the page edit UI; per-block
    # styling now lives on the heading / paragraph / container blocks
    # themselves. We only touch these page-level columns when the form
    # explicitly posts the field, so legacy values on existing pages
    # survive a save round-trip from the slimmed-down form.
    has_heading_color = "heading_color" in request.form
    has_subheading_color = "subheading_color" in request.form
    has_heading_font = "heading_font" in request.form
    has_subheading_font = "subheading_font" in request.form
    has_heading_align = "heading_align" in request.form
    heading_color = _norm_color(request.form.get("heading_color")) if has_heading_color else None
    subheading_color = _norm_color(request.form.get("subheading_color")) if has_subheading_color else None
    heading_font = _norm_font(request.form.get("heading_font")) if has_heading_font else None
    subheading_font = _norm_font(request.form.get("subheading_font")) if has_subheading_font else None
    heading_align = (
        (request.form.get("heading_align") or "auto").strip().lower() if has_heading_align else None
    )
    if has_heading_align and heading_align not in ("auto", "left", "center", "right"):
        heading_align = "auto"

    # `save_action` controls whether this submit goes live (writes to
    # the published columns) or stashes a pending draft for an already-
    # published page. Driven by a hidden field the editor's `Save as
    # draft` button flips before submit; defaults to publish so older
    # callers / API submits behave exactly as they did before the
    # feature shipped. Draft saves only make sense for an existing,
    # published page — new pages and unpublished pages always go to
    # the live columns.
    save_action = (request.form.get("save_action") or "publish").strip().lower()
    if save_action not in ("publish", "draft"):
        save_action = "publish"

    if page_id:
        page = Page.query.get_or_404(int(page_id))
    else:
        page = Page()
        save_action = "publish"
    if save_action == "draft" and (not page.is_published or page.id is None):
        # Draft only meaningful for published pages with an id; degrade
        # silently to a normal publish so the admin doesn't lose work.
        save_action = "publish"

    # ── Draft branch ─────────────────────────────────────────────────
    # Build a typed snapshot of every form-derived value and stash it
    # in `page.draft_json`. The live columns are NOT touched, so the
    # public site keeps rendering the published row. Slug uniqueness
    # is skipped here — it gets enforced when the draft is eventually
    # published. File uploads (bg_image / og_image) still land on disk
    # because the file is needed when the draft is published; only
    # the column references are deferred.
    if save_action == "draft":
        from .. import dynbg as _dynbg

        # Background image — write to disk if uploaded, capture filename.
        # `bg_image_filename` only enters the snapshot when the admin
        # actually changed it (clear or upload), so a draft that only
        # tweaks text doesn't have to mention bg_image and won't clobber
        # the live bg on publish.
        bg_filename_change = None  # (changed?, value)
        if request.form.get("clear_bg") == "1":
            bg_filename_change = (True, None)
        bg_upload = request.files.get("bg_image")
        if bg_upload and bg_upload.filename:
            ext = bg_upload.filename.rsplit(".", 1)[-1].lower() if "." in bg_upload.filename else ""
            if ext not in PAGE_BG_EXTS:
                flash(
                    f"Unsupported background type .{ext}. Allowed: {', '.join(sorted(PAGE_BG_EXTS))}.",
                    "danger",
                )
                return redirect(_safe_referrer() or url_for("main.frontend_pages"))
            safe = secure_filename(bg_upload.filename) or f"page-bg.{ext}"
            stored = f"{_uuid4().hex}_{safe}"
            bg_upload.save(_os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
            bg_filename_change = (True, stored)
        # OG image — same pattern.
        og_filename_change = None
        if request.form.get("og_present") == "1":
            if request.form.get("clear_og_image") == "1":
                og_filename_change = (True, None)
            og_upload = request.files.get("og_image")
            if og_upload and og_upload.filename:
                stored_og, _orig = _save_upload(og_upload)
                og_filename_change = (True, stored_og)
            else:
                picked_og = _picked_image_filename("og_image_media_id")
                if picked_og:
                    og_filename_change = (True, picked_og)
        # bg_color trio — only when the present-marker is set.
        bg_color_overrides = None
        if request.form.get("bg_color_present") == "1":
            import re as _bgc_re

            from ..design import DESIGN_FIELDS_BY_KEY as _DFK

            _hex = _bgc_re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$")
            _tok = _bgc_re.compile(r"^token:([a-z0-9_]+)$", _bgc_re.IGNORECASE)

            def _coerce_bg(v):
                v = (v or "").strip()
                if not v:
                    return None
                m = _tok.match(v)
                if m:
                    key = m.group(1)
                    f = _DFK.get(key)
                    if f and f.get("kind") == "color":
                        return "token:" + key
                    return None
                return v if _hex.match(v) else None

            dm = (request.form.get("bg_color_dark_mode") or "same").strip().lower()
            if dm not in ("same", "auto", "manual"):
                dm = "same"
            bg_color_overrides = {
                "bg_color": _coerce_bg(request.form.get("bg_color")),
                "bg_color_dark": _coerce_bg(request.form.get("bg_color_dark")),
                "bg_color_dark_mode": dm,
            }
        # Assemble the snapshot. Only fields the admin explicitly
        # interacted with land in the dict — the load path uses
        # `dict.get(key, page.<column>)` so absent keys fall through to
        # the published value.
        snapshot = {
            "title": title,
            "slug": slug,
            "template": tmpl,
            "is_published": is_published,
            "is_private": bool(is_private),
            "bg_mode": bg_mode,
            "bg_tile_scale": bg_tile_scale,
            "bg_dynamic_key": _dynbg.normalize(request.form.get("bg_dynamic_key")),
            "bg_dynbg_config_json": _dynbg_config_from_form(request.form, "bg_dynbg_config_json"),
            "width_mode": width_mode,
            "max_width": max_width,
            "full_padding_pct": full_padding_pct,
            "pad_top": pad_top,
            "pad_bottom": pad_bottom,
            "pad_x": pad_x,
            "section_gap": section_gap,
            "block_margin_y": block_margin_y,
        }
        if blocks_json_to_save is not None:
            snapshot["blocks_json"] = blocks_json_to_save
        if bg_filename_change is not None:
            snapshot["bg_image_filename"] = bg_filename_change[1]
        if bg_color_overrides is not None:
            snapshot.update(bg_color_overrides)
        if has_heading_color:
            snapshot["heading_color"] = heading_color
        if has_subheading_color:
            snapshot["subheading_color"] = subheading_color
        if has_heading_font:
            snapshot["heading_font"] = heading_font
        if has_subheading_font:
            snapshot["subheading_font"] = subheading_font
        if has_heading_align:
            snapshot["heading_align"] = heading_align
        if request.form.get("og_present") == "1":
            snapshot["og_title"] = (request.form.get("og_title") or "").strip()[:200] or None
            snapshot["og_description"] = (request.form.get("og_description") or "").strip() or None
            if og_filename_change is not None:
                snapshot["og_image_filename"] = og_filename_change[1]
        from datetime import datetime as _dt_now

        page.draft_json = _json.dumps(snapshot)
        page.draft_saved_at = _dt_now.utcnow()
        # The draft snapshot IS the saved state — record it on the
        # revision log so the admin can restore this exact draft later
        # even after Publishing or overwriting it with a newer draft.
        _record_page_revision(page, "draft", snapshot)
        db.session.commit()
        flash(f"Draft saved for “{page.title}”", "success")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))

    # ── Publish branch (the existing live-write flow) ─────────────────
    # Set the NOT NULL columns up front. Once the Page is added to
    # the session below, ANY subsequent query that triggers
    # SQLAlchemy's autoflush would try to insert the row with all the
    # NULL columns the model has marked nullable=False (slug, title,
    # template, blocks_json default, etc.) and crash with an
    # IntegrityError. Setting them here means the autoflush a few
    # lines down (the slug-uniqueness query) can write a valid row.
    page.title = title
    page.template = tmpl
    page.is_published = is_published
    page.is_private = bool(is_private)
    if blocks_json_to_save is not None:
        page.blocks_json = blocks_json_to_save
    elif page.id is None:
        # Brand-new page — initialise to an empty list so the column
        # isn't NULL when the row is inserted.
        page.blocks_json = "[]"

    # Resolve the slug BEFORE adding the new row to the session: the
    # uniqueness probe inside the helper would otherwise autoflush a
    # half-populated Page and crash on its NOT NULL columns.
    slug = _unique_page_slug(slug, exclude_id=page.id)
    _old_slug = page.slug if page.id else None
    page.slug = slug
    # A new address for a page that was already public: send the old
    # address to it (as Rename does), and drop a redirect that would hide
    # the new one. The homepage lives at / and needs neither.
    if (
        _old_slug
        and _old_slug != slug
        and page.is_published
        and (_get_site_setting().homepage_page_id or 0) != page.id
    ):
        for _row in UrlRedirect.query.filter(UrlRedirect.source_path.in_([f"/{slug}", f"/{slug}/"])).all():
            db.session.delete(_row)
        _old_path = f"/{_old_slug}"
        _existing = UrlRedirect.query.filter(UrlRedirect.source_path == _old_path).first()
        if _existing:
            _existing.target_path = f"/{slug}"
        else:
            db.session.add(UrlRedirect(source_path=_old_path, target_path=f"/{slug}"))

    if not page_id:
        db.session.add(page)

    # Background upload + remove handling. Removal wins over upload so an
    # admin can clear the image and pick a new one in the same submit.
    if request.form.get("clear_bg") == "1":
        page.bg_image_filename = None
    bg_upload = request.files.get("bg_image")
    if bg_upload and bg_upload.filename:
        ext = bg_upload.filename.rsplit(".", 1)[-1].lower() if "." in bg_upload.filename else ""
        if ext not in PAGE_BG_EXTS:
            flash(
                f"Unsupported background type .{ext}. Allowed: {', '.join(sorted(PAGE_BG_EXTS))}.", "danger"
            )
            return redirect(_safe_referrer() or url_for("main.frontend_pages"))
        safe = secure_filename(bg_upload.filename) or f"page-bg.{ext}"
        stored = f"{_uuid4().hex}_{safe}"
        bg_upload.save(_os.path.join(current_app.config["UPLOAD_FOLDER"], stored))
        page.bg_image_filename = stored
        imgcache.note_image_change()  # bust cached page-bg URL
    page.bg_mode = bg_mode
    page.bg_tile_scale = bg_tile_scale
    # Dynamic-background catalog key (None = no dynbg). Coerced through
    # the catalog so a tampered POST can only land on a known key.
    from .. import dynbg as _dynbg

    page.bg_dynamic_key = _dynbg.normalize(request.form.get("bg_dynamic_key"))
    page.bg_dynbg_config_json = _dynbg_config_from_form(request.form, "bg_dynbg_config_json")
    # Background colour — accepts either a hex literal or a design-
    # token reference of the form `token:<key>`. Tokens stay live: at
    # render time the public template emits `var(--fe-color-<key>)`
    # so a token edit in Settings → Design propagates immediately to
    # every page using it. Validation:
    #   • hex   → tight regex (#rgb / #rrggbb)
    #   • token → only accepted if the key matches a DESIGN_FIELDS
    #             entry whose kind == 'color' (rejects bogus keys)
    # Hidden marker `bg_color_present` gates assignment so a partial
    # POST can't wipe a previously-set value.
    if request.form.get("bg_color_present") == "1":
        import re as _bgc_re

        from ..design import DESIGN_FIELDS_BY_KEY as _DFK

        _hex = _bgc_re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?$")
        _tok = _bgc_re.compile(r"^token:([a-z0-9_]+)$", _bgc_re.IGNORECASE)

        def _coerce_bg(v):
            v = (v or "").strip()
            if not v:
                return None
            m = _tok.match(v)
            if m:
                key = m.group(1)
                f = _DFK.get(key)
                if f and f.get("kind") == "color":
                    return "token:" + key
                return None
            return v if _hex.match(v) else None

        bg_mode = (request.form.get("bg_color_dark_mode") or "same").strip().lower()
        if bg_mode not in ("same", "auto", "manual"):
            bg_mode = "same"
        page.bg_color = _coerce_bg(request.form.get("bg_color"))
        page.bg_color_dark = _coerce_bg(request.form.get("bg_color_dark"))
        page.bg_color_dark_mode = bg_mode
    page.width_mode = width_mode
    page.max_width = max_width
    page.full_padding_pct = full_padding_pct
    page.pad_top = pad_top
    page.pad_bottom = pad_bottom
    page.pad_x = pad_x
    page.section_gap = section_gap
    page.block_margin_y = block_margin_y
    if has_heading_color:
        page.heading_color = heading_color
    if has_subheading_color:
        page.subheading_color = subheading_color
    if has_heading_font:
        page.heading_font = heading_font
    if has_subheading_font:
        page.subheading_font = subheading_font
    if has_heading_align:
        page.heading_align = heading_align

    # Per-page Open Graph overrides. Blank values clear the column so
    # the public render falls back to the site-wide frontend_og_*
    # defaults set on Web Frontend → Branding. Hidden marker
    # `og_present` gates assignment so a partial POST (e.g. the
    # background-only sub-form) can't wipe previously-set OG values.
    if request.form.get("og_present") == "1":
        page.og_title = (request.form.get("og_title") or "").strip()[:200] or None
        page.og_description = (request.form.get("og_description") or "").strip() or None
        if request.form.get("clear_og_image") == "1":
            old_og = page.og_image_filename
            page.og_image_filename = None
            _cleanup_retired_asset(old_og)
        og_upload = request.files.get("og_image")
        stored_og = None
        if og_upload and og_upload.filename:
            stored_og, _orig = _save_upload(og_upload)
        else:
            stored_og = _picked_image_filename("og_image_media_id")
        if stored_og:
            old_og = page.og_image_filename
            page.og_image_filename = stored_og
            if old_og and old_og != stored_og:
                _cleanup_retired_asset(old_og)

    # Publish supersedes any stashed draft — clear the snapshot + its
    # timestamp so the editor opens against the freshly-published live
    # values on the next load. The orphaned upload (if the admin had
    # uploaded a draft bg / og image and is now publishing different
    # content) sits on disk; the daily cleanup pass picks it up via
    # the orphan scan, same as any other un-referenced upload.
    page.draft_json = None
    page.draft_saved_at = None
    # Record this publish state on the revision log so the admin can
    # roll back later. Captured from the page row's column values
    # after the writes above so the snapshot matches what was actually
    # persisted (including any sanitisation / clamping the route did
    # on the way in). Skipped for brand-new pages whose `page.id` is
    # None until the upcoming commit assigns it — we record the first
    # revision on the NEXT save instead.
    if page.id is not None:
        _record_page_revision(page, "publish", _page_snapshot_from_row(page))
    db.session.commit()
    flash(f"Page “{title}” saved", "success")
    return redirect(url_for("main.frontend_page_edit", page_id=page.id))


@bp.route("/frontend/pages/<int:page_id>/revisions", methods=["GET"])
@admin_required
def frontend_page_revisions(page_id):
    """Return the page's revision history as JSON for the editor's
    History modal. Newest-first, capped at `_PAGE_REVISION_LIMIT`.
    Each entry carries the id, action, ISO timestamp, and author
    username so the modal can render a scannable list without doing
    extra round-trips."""
    from ..models import Page, PageRevision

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
    import json as _json
    from datetime import datetime as _dt_now

    from ..models import Page, PageRevision

    page = Page.query.get_or_404(page_id)
    rev = PageRevision.query.get_or_404(rev_id)
    if rev.page_id != page.id:
        abort(404)
    try:
        snapshot = _json.loads(rev.snapshot_json)
    except (ValueError, TypeError):
        flash("That revision's snapshot is unreadable — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    if not isinstance(snapshot, dict):
        flash("That revision is malformed — cannot restore.", "danger")
        return redirect(url_for("main.frontend_page_edit", page_id=page.id))
    page.draft_json = rev.snapshot_json
    page.draft_saved_at = _dt_now.utcnow()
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
    from ..models import Page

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
    from ..models import Page

    page = Page.query.get_or_404(page_id)
    s = _get_site_setting()
    if s.homepage_page_id == page.id:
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
    from ..models import Page

    page = Page.query.get_or_404(page_id)
    status = (request.form.get("status") or "").strip().lower()
    if _get_site_setting().homepage_page_id == page.id and status != "published":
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
    from ..models import Page

    page = Page.query.get_or_404(page_id)
    if not page.is_published:
        # Make the page publishable in one step — admins shouldn't have
        # to flip status separately just to designate a homepage. This
        # mirrors the "publish + make homepage" intent of the button.
        page.is_published = True
        page.is_private = False
    s = _get_site_setting()
    s.homepage_page_id = page.id
    db.session.commit()
    flash(f"“{page.title}” is now the homepage", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_page_edit", page_id=page.id))
