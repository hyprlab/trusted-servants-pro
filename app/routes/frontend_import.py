# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importing a web frontend zip bundle."""

import os

from flask import current_app, flash, redirect, request, url_for

from ..models import FrontendHeroButton, FrontendNavColumn, FrontendNavItem, FrontendNavLink, MediaItem, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .frontend_export import _frontend_setting_keys
from .icons_fonts import _NAV_LINK_SIZES, _sanitize_icon_color, _sanitize_icon_size


def _import_frontend_bundle_zip(zip_path):
    """Validate + apply a frontend bundle ``.zip`` already saved at
    ``zip_path``. Returns ``(ok, result)`` — ``result`` is a summary dict
    of what was applied on success, or a human-readable error string on
    failure. Shared by the admin import form (``data_frontend_import``)
    and the staging-sync push endpoint, so the apply logic lives in one
    place. Stories are only touched when the payload carries a ``stories``
    key — a presentation+pages sync omits it and leaves them alone.
    """
    import json
    import shutil
    import tempfile
    import zipfile

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    staging = tempfile.mkdtemp(prefix="tsp-fe-import-", dir=data_dir)
    try:
        try:
            with zipfile.ZipFile(zip_path) as z:
                names = z.namelist()
                for n in names:
                    if n.startswith("/") or ".." in n.split("/"):
                        return (False, f"Archive contains unsafe path: {n}")
                if "frontend.json" not in names or "manifest.json" not in names:
                    return (
                        False,
                        "Archive is missing frontend.json or manifest.json — not a valid frontend bundle",
                    )
                try:
                    manifest = json.loads(z.read("manifest.json").decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return (False, "Archive manifest.json is invalid")
                if manifest.get("app") not in ("trusted-servants-pro", "trusted-servants-portal"):
                    return (False, "Archive manifest does not identify a Trusted Servants Pro export")
                if manifest.get("kind") != "frontend":
                    return (False, "This looks like a full archive, not a frontend bundle.")
                try:
                    payload = json.loads(z.read("frontend.json").decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    return (False, "Archive frontend.json is invalid")
                extract_dir = os.path.join(staging, "extracted")
                os.makedirs(extract_dir, exist_ok=True)
                z.extractall(extract_dir)
        except zipfile.BadZipFile:
            return (False, "File is not a valid zip archive")

        # 1. Copy assets into uploads/ (preserve filenames — they're already
        #    UUID-prefixed on the source install and won't collide in practice).
        assets_copied = 0
        assets_src = os.path.join(extract_dir, "assets")
        os.makedirs(upload_dir, exist_ok=True)
        if os.path.isdir(assets_src):
            for entry in os.listdir(assets_src):
                src = os.path.join(assets_src, entry)
                if os.path.isfile(src):
                    shutil.copy2(src, os.path.join(upload_dir, entry))
                    assets_copied += 1

        # 2. Apply settings onto the singleton SiteSetting row.
        # Use the dynamic key list so a column added after the bundle
        # was exported doesn't trip an AttributeError; only assign keys
        # that the bundle actually carries AND the model still defines.
        s = _get_site_setting()
        incoming = payload.get("settings") or {}
        valid_keys = set(_frontend_setting_keys())
        settings_applied = 0
        for key in valid_keys:
            if key in incoming:
                setattr(s, key, incoming[key])
                settings_applied += 1

        # 3. Rebuild the nav tree. Cascade deletes columns + links.
        for it in FrontendNavItem.query.all():
            db.session.delete(it)
        db.session.flush()

        for ni in payload.get("nav_items") or []:
            item = FrontendNavItem(
                position=int(ni.get("position") or 0),
                style=(ni.get("style") or "text"),
                label=ni.get("label"),
                line1=ni.get("line1"),
                line2=ni.get("line2"),
                url=ni.get("url"),
                has_megamenu=bool(ni.get("has_megamenu")),
                open_in_new_tab=bool(ni.get("open_in_new_tab")),
                form_trigger=(ni.get("form_trigger") or None),
                megamenu_tree_json=(
                    json.dumps(ni["megamenu_tree"])
                    if isinstance(ni.get("megamenu_tree"), dict) and ni["megamenu_tree"].get("children")
                    else None
                ),
            )
            db.session.add(item)
            db.session.flush()
            for nc in ni.get("columns") or []:
                col = FrontendNavColumn(
                    nav_item_id=item.id,
                    position=int(nc.get("position") or 0),
                    heading=nc.get("heading"),
                )
                db.session.add(col)
                db.session.flush()
                for nl in nc.get("links") or []:
                    # link_size is the legacy small/large value (kept for
                    # round-trip JSON compat — no longer drives sizing).
                    # link_size_pct is the new per-link percent override
                    # (50–200, NULL = inherit global slider).
                    _lsz = (nl.get("link_size") or "").strip().lower() or None
                    _lpct_raw = nl.get("link_size_pct")
                    try:
                        _lpct = int(_lpct_raw) if _lpct_raw not in (None, "", "null") else None
                    except (TypeError, ValueError):
                        _lpct = None
                    if _lpct is not None:
                        _lpct = max(50, min(_lpct, 200))
                        if _lpct == 100:
                            _lpct = None
                    link = FrontendNavLink(
                        column_id=col.id,
                        position=int(nl.get("position") or 0),
                        kind=(nl.get("kind") or "link"),
                        label=(nl.get("label") or ""),
                        url=nl.get("url"),
                        icon_before=nl.get("icon_before"),
                        icon_after=nl.get("icon_after"),
                        icon_before_color=_sanitize_icon_color(nl.get("icon_before_color")),
                        icon_after_color=_sanitize_icon_color(nl.get("icon_after_color")),
                        icon_before_size=_sanitize_icon_size(nl.get("icon_before_size")),
                        icon_after_size=_sanitize_icon_size(nl.get("icon_after_size")),
                        link_size=_lsz if _lsz in _NAV_LINK_SIZES else None,
                        link_size_pct=_lpct,
                        override_color=bool(nl.get("override_color")),
                        custom_color=_sanitize_icon_color(nl.get("custom_color")),
                        button_style=(nl.get("button_style") or "pill"),
                        open_in_new_tab=bool(nl.get("open_in_new_tab")),
                        form_trigger=(nl.get("form_trigger") or None),
                    )
                    db.session.add(link)

        # 4. Hero buttons — replace wholesale.
        for b in FrontendHeroButton.query.all():
            db.session.delete(b)
        db.session.flush()
        for b in payload.get("hero_buttons") or []:
            db.session.add(
                FrontendHeroButton(
                    position=int(b.get("position") or 0),
                    label=(b.get("label") or "")[:200],
                    url=b.get("url"),
                    style=(b.get("style") or "primary"),
                    custom_bg_color=_sanitize_icon_color(b.get("custom_bg_color")),
                    custom_text_color=_sanitize_icon_color(b.get("custom_text_color")),
                    icon_before=b.get("icon_before"),
                    icon_after=b.get("icon_after"),
                    icon_before_color=_sanitize_icon_color(b.get("icon_before_color")),
                    icon_after_color=_sanitize_icon_color(b.get("icon_after_color")),
                    icon_before_size=_sanitize_icon_size(b.get("icon_before_size")),
                    icon_after_size=_sanitize_icon_size(b.get("icon_after_size")),
                    open_in_new_tab=bool(b.get("open_in_new_tab")),
                )
            )

        # 5. CustomLayout — drag-drop creations only. Prebuilts are
        # left alone (they're seeded fresh on every install). Replace
        # any existing non-prebuilt with the matching key, and create
        # rows for keys not present locally.
        from ..models import CustomFont, CustomIcon, CustomLayout

        for cl in CustomLayout.query.filter_by(is_prebuilt=False).all():
            db.session.delete(cl)
        db.session.flush()
        for cl in payload.get("custom_layouts") or []:
            key = (cl.get("key") or "").strip()
            if not key:
                continue
            # Don't collide with seeded prebuilts.
            existing_prebuilt = CustomLayout.query.filter_by(key=key, is_prebuilt=True).first()
            if existing_prebuilt:
                continue
            db.session.add(
                CustomLayout(
                    key=key[:64],
                    name=(cl.get("name") or key)[:120],
                    description=cl.get("description"),
                    kind=(cl.get("kind") or "homepage")[:16],
                    blocks_json=(cl.get("blocks_json") or "[]"),
                    is_prebuilt=False,
                )
            )

        # 6. CustomFont — replace by family name. Skip rows whose
        # asset files are missing on disk (the bundle either never
        # carried them or the paths got mangled in transit) so we
        # don't leave dangling references.
        for cf in CustomFont.query.all():
            db.session.delete(cf)
        db.session.flush()
        for cf in payload.get("custom_fonts") or []:
            stored = cf.get("stored_filename") or ""
            if stored and not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            db.session.add(
                CustomFont(
                    name=(cf.get("name") or "")[:120],
                    family=(cf.get("family") or "")[:120],
                    source=(cf.get("source") or "upload")[:16],
                    stored_filename=stored or None,
                    google_url=cf.get("google_url"),
                    asset_files_json=cf.get("asset_files_json"),
                    mime_type=cf.get("mime_type"),
                    size_bytes=int(cf.get("size_bytes") or 0),
                )
            )

        # 7. CustomIcon — replace wholesale.
        for ci in CustomIcon.query.all():
            db.session.delete(ci)
        db.session.flush()
        for ci in payload.get("custom_icons") or []:
            stored = ci.get("stored_filename") or ""
            if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            db.session.add(
                CustomIcon(
                    name=(ci.get("name") or "")[:120],
                    stored_filename=stored,
                    mime_type=(ci.get("mime_type") or "application/octet-stream"),
                    size_bytes=int(ci.get("size_bytes") or 0),
                )
            )

        # 8. MediaItem catalog — upsert by stored_filename so we don't
        # duplicate rows when the same file already exists locally.
        # This skips the boot-time backfill having to re-hash every
        # incoming asset; it just slots the rows in directly.
        for m in payload.get("media_items") or []:
            stored = m.get("stored_filename")
            if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
                continue
            existing = MediaItem.query.filter_by(stored_filename=stored).first()
            if existing:
                # Patch missing metadata; don't overwrite a fuller
                # local row with a leaner imported one.
                if not existing.original_filename and m.get("original_filename"):
                    existing.original_filename = m["original_filename"]
                if not existing.content_hash and m.get("content_hash"):
                    existing.content_hash = m["content_hash"]
                if not existing.size_bytes and m.get("size_bytes"):
                    existing.size_bytes = int(m.get("size_bytes") or 0)
                if not existing.mime_type and m.get("mime_type"):
                    existing.mime_type = m["mime_type"]
            else:
                db.session.add(
                    MediaItem(
                        stored_filename=stored,
                        original_filename=(m.get("original_filename") or stored),
                        content_hash=m.get("content_hash"),
                        size_bytes=int(m.get("size_bytes") or 0),
                        mime_type=m.get("mime_type"),
                    )
                )

        # 9. Pages (admin-authored content pages). Replace by slug —
        # the source's slug becomes the destination's. Existing rows
        # with the same slug are dropped first so the import is a
        # clean overlay rather than a partial merge.
        from ..models import EntitySlugHistory, IntergroupOfficer, Page, Post, Story

        page_payload = payload.get("pages") or []
        if page_payload:
            slugs_to_replace = {p.get("slug") for p in page_payload if p.get("slug")}
            if slugs_to_replace:
                Page.query.filter(Page.slug.in_(slugs_to_replace)).delete(synchronize_session=False)
                db.session.flush()
            for p in page_payload:
                slug = (p.get("slug") or "").strip()
                if not slug:
                    continue

                # `_opt_int` preserves explicit 0 values (the bare
                # `int(p.get(key) or default)` pattern silently rewrote
                # 0 → default because `0 or default` is `default` —
                # which broke full-bleed pages that explicitly set
                # `full_padding_pct: 0`, `pad_x: 0`, etc.). Falls back
                # to the Page model's default only when the key is
                # missing (v3 bundle) or non-numeric. Used for every
                # int column on Page so the round-trip is verbatim.
                def _opt_int(key, default):
                    v = p.get(key)
                    if v is None:
                        return default
                    try:
                        return int(v)
                    except (TypeError, ValueError):
                        return default

                db.session.add(
                    Page(
                        slug=slug[:120],
                        title=(p.get("title") or slug)[:200],
                        blocks_json=p.get("blocks_json"),
                        template=(p.get("template") or "standard")[:16],
                        is_published=bool(p.get("is_published", True)),
                        is_private=bool(p.get("is_private", False)),
                        layout_key=(p.get("layout_key") or "custom")[:64],
                        bg_image_filename=p.get("bg_image_filename"),
                        bg_mode=(p.get("bg_mode") or "cover")[:16],
                        bg_tile_scale=_opt_int("bg_tile_scale", 100),
                        bg_color=p.get("bg_color"),
                        bg_color_dark=p.get("bg_color_dark"),
                        bg_color_dark_mode=(p.get("bg_color_dark_mode") or "same")[:16],
                        bg_dynamic_key=(p.get("bg_dynamic_key") or None),
                        bg_dynbg_config_json=p.get("bg_dynbg_config_json"),
                        width_mode=(p.get("width_mode") or "boxed")[:16],
                        max_width=_opt_int("max_width", 1160),
                        full_padding_pct=_opt_int("full_padding_pct", 4),
                        heading_color=p.get("heading_color"),
                        heading_align=(p.get("heading_align") or "auto")[:16],
                        heading_font=p.get("heading_font"),
                        subheading_color=p.get("subheading_color"),
                        subheading_font=p.get("subheading_font"),
                        pad_top=_opt_int("pad_top", 80),
                        pad_bottom=_opt_int("pad_bottom", 96),
                        pad_x=_opt_int("pad_x", 16),
                        section_gap=_opt_int("section_gap", 32),
                        block_margin_y=_opt_int("block_margin_y", 12),
                        # Per-page Open Graph overrides (v5+ bundles). Absent
                        # in older bundles → None, which falls back to the
                        # site-wide frontend_og_* defaults at render time.
                        og_title=(p.get("og_title") or None),
                        og_description=(p.get("og_description") or None),
                        og_image_filename=(p.get("og_image_filename") or None),
                    )
                )
            # Flush so the freshly-inserted pages have ids before we
            # look them up by slug for the homepage assignment below.
            db.session.flush()

        # 9b. Homepage designation — the export stores the homepage's
        # SLUG (not its ID, which isn't portable across installs). Now
        # that pages are restored, resolve the slug → new id and pin
        # SiteSetting.homepage_page_id. When the slug is missing or
        # doesn't match any imported page, leave the column whatever
        # the auto-seed wrote on the destination — the public `/`
        # stays 200 either way.
        _hp_slug = (payload.get("settings") or {}).get("homepage_page_slug")
        if _hp_slug:
            _hp_page = Page.query.filter_by(slug=_hp_slug).first()
            if _hp_page is not None:
                s.homepage_page_id = _hp_page.id

        # 10. IntergroupOfficer roster — replace wholesale with the
        # source's ids preserved so block references survive (the
        # `intergroup_member` block stores officer_id verbatim, so
        # renumbering would silently break every reference).
        if "intergroup_officers" in payload:
            for o in IntergroupOfficer.query.all():
                db.session.delete(o)
            db.session.flush()
            for o in payload.get("intergroup_officers") or []:
                role = (o.get("role") or "").strip()
                if not role:
                    continue
                row = IntergroupOfficer(
                    role=role[:200],
                    name=(o.get("name") or None),
                    phone=(o.get("phone") or None),
                    email=(o.get("email") or None),
                    sort_order=int(o.get("sort_order") or 0),
                )
                src_id = o.get("id")
                if src_id is not None:
                    try:
                        row.id = int(src_id)
                    except (TypeError, ValueError):
                        pass
                db.session.add(row)

        # 11. Stories — replace by slug (preserving the source's
        # creator pointers is impossible cross-install, so created_by
        # is left null).
        from datetime import date as _date
        from datetime import datetime as _dt

        def _parse_date(v):
            if not v:
                return None
            try:
                return _date.fromisoformat(v)
            except (TypeError, ValueError):
                return None

        def _parse_dt(v):
            if not v:
                return None
            try:
                return _dt.fromisoformat(v)
            except (TypeError, ValueError):
                return None

        story_payload = payload.get("stories") or []
        if story_payload:
            slugs_to_replace = {st.get("slug") for st in story_payload if st.get("slug")}
            if slugs_to_replace:
                Story.query.filter(Story.slug.in_(slugs_to_replace)).delete(synchronize_session=False)
                db.session.flush()
            for st in story_payload:
                title = (st.get("title") or "").strip()
                if not title:
                    continue
                db.session.add(
                    Story(
                        slug=(st.get("slug") or None),
                        title=title[:255],
                        summary=st.get("summary"),
                        body=st.get("body"),
                        featured_image_filename=st.get("featured_image_filename"),
                        author_name=(st.get("author_name") or None),
                        author_bio=st.get("author_bio"),
                        sobriety_date=_parse_date(st.get("sobriety_date")),
                        story_date=_parse_date(st.get("story_date")),
                        is_featured=bool(st.get("is_featured")),
                        is_draft=bool(st.get("is_draft")),
                        is_archived=bool(st.get("is_archived")),
                        published_at=_parse_dt(st.get("published_at")),
                    )
                )

        # 12. Posts — preserve source ids so the slug_history entries
        # ride along with the right entity_id. Pending submissions
        # were already filtered out on the export side. (_parse_dt / _dt
        # are defined in the Stories section above.)
        post_payload = payload.get("posts") or []
        if post_payload:
            for po in Post.query.filter(Post.is_pending_review.is_(False)).all():
                db.session.delete(po)
            db.session.flush()
            for po in post_payload:
                title = (po.get("title") or "").strip()
                if not title:
                    continue
                row = Post(
                    slug=(po.get("slug") or None),
                    title=title[:255],
                    summary=po.get("summary"),
                    body=po.get("body"),
                    featured_image_filename=po.get("featured_image_filename"),
                    is_announcement=bool(po.get("is_announcement")),
                    is_event=bool(po.get("is_event")),
                    event_starts_at=_parse_dt(po.get("event_starts_at")),
                    event_ends_at=_parse_dt(po.get("event_ends_at")),
                    is_online=bool(po.get("is_online")),
                    location_name=po.get("location_name"),
                    location_address=po.get("location_address"),
                    google_maps_url=po.get("google_maps_url"),
                    website_url=po.get("website_url"),
                    website_label=po.get("website_label"),
                    zoom_meeting_id=po.get("zoom_meeting_id"),
                    zoom_passcode=po.get("zoom_passcode"),
                    zoom_url=po.get("zoom_url"),
                    contact_name=po.get("contact_name"),
                    contact_phone=po.get("contact_phone"),
                    contact_email=po.get("contact_email"),
                    is_draft=bool(po.get("is_draft")),
                    is_archived=bool(po.get("is_archived")),
                )
                src_id = po.get("id")
                if src_id is not None:
                    try:
                        row.id = int(src_id)
                    except (TypeError, ValueError):
                        pass
                db.session.add(row)

        # 13. Slug history — append-only redirect log. Filter to
        # entity types we ship so we don't drop in dangling references
        # to entities the bundle didn't carry.
        kept_types = {"post"}
        if payload.get("slug_history"):
            EntitySlugHistory.query.filter(EntitySlugHistory.entity_type.in_(kept_types)).delete(
                synchronize_session=False
            )
            db.session.flush()
            for h in payload["slug_history"]:
                etype = (h.get("entity_type") or "").strip()
                if etype not in kept_types:
                    continue
                old_slug = (h.get("old_slug") or "").strip()
                new_slug = (h.get("new_slug") or "").strip()
                if not old_slug or not new_slug:
                    continue
                try:
                    ent_id = int(h.get("entity_id"))
                except (TypeError, ValueError):
                    continue
                db.session.add(
                    EntitySlugHistory(
                        entity_type=etype[:16],
                        entity_id=ent_id,
                        old_slug=old_slug[:255],
                        new_slug=new_slug[:255],
                        changed_at=_parse_dt(h.get("changed_at")) or _dt.utcnow(),
                    )
                )

        db.session.commit()

        # Final pass: index any assets that weren't already in the
        # MediaItem catalog (e.g. files referenced but never paired
        # with a media row on the source install). Hashes get
        # recomputed here so the local catalog is consistent.
        from .. import _backfill_media

        _backfill_media(current_app)

        summary = {
            "sync_scope": manifest.get("sync_scope")
            or ("full" if "stories" in payload else "presentation_pages"),
            "settings": settings_applied,
            "nav_items": len(payload.get("nav_items") or []),
            "hero_buttons": len(payload.get("hero_buttons") or []),
            "custom_layouts": len(payload.get("custom_layouts") or []),
            "custom_fonts": len(payload.get("custom_fonts") or []),
            "custom_icons": len(payload.get("custom_icons") or []),
            "pages": len(payload.get("pages") or []),
            "stories": len(payload.get("stories") or []),
            "assets": assets_copied,
        }
        return (True, summary)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception("frontend bundle import failed")
        return (False, f"Import failed: {exc}")
    finally:
        shutil.rmtree(staging, ignore_errors=True)


@bp.route("/settings/frontend-import", methods=["POST"])
@admin_required
def data_frontend_import():
    import tempfile

    f = request.files.get("archive")
    if not f or not f.filename:
        flash("Choose a frontend bundle (.zip) to import", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    if request.form.get("confirm") != "REPLACE":
        flash("Type REPLACE in the confirmation box to overwrite frontend content", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    fd, zip_path = tempfile.mkstemp(prefix="tsp-fe-import-", suffix=".zip", dir=data_dir)
    os.close(fd)
    try:
        f.save(zip_path)
        ok, result = _import_frontend_bundle_zip(zip_path)
    finally:
        try:
            os.unlink(zip_path)
        except OSError:
            pass

    if not ok:
        flash(result, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    flash(
        "Frontend bundle imported — content, navigation, layouts, fonts, icons, and assets are in place.",
        "success",
    )
    return redirect(_safe_referrer() or url_for("main.frontend_dashboard"))
