# SPDX-License-Identifier: AGPL-3.0-or-later
"""Library readings: the reading form, import, view, download, PDF,
thumbnails, edit, reorder, bulk actions and delete."""

import os
import re
from datetime import datetime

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

from ..models import LibraryCategory, LibraryItem, MediaItem, db
from .core import _safe_referrer, bp
from .editor_save import _editor_save_failed, _editor_save_payload, _post_save_wants_json
from .libraries import _library_browse_url, _require_can_edit_library, _resolve_library_by_slug
from .uploads import _save_upload


def _resolve_reading_categories(library, form):
    """Read ``category_ids`` from the form and return the matching
    ``LibraryCategory`` rows scoped to ``library``. Silently drops any
    id that doesn't belong to this library so a tampered POST can't
    cross-link a reading to another library's tags."""
    raw_ids = form.getlist("category_ids", type=int)
    if not raw_ids:
        return []
    return LibraryCategory.query.filter(
        LibraryCategory.library_id == library.id,
        LibraryCategory.id.in_(raw_ids),
    ).all()


def _apply_reading_form(r, form, files):
    r.title = form["title"].strip()
    r.summary = (form.get("summary") or "").strip() or None
    mode = (form.get("content_mode") or "").strip()
    # Three-mode authoring: each mode owns exactly one content field.
    # Empty / legacy submissions (no `content_mode` flag) fall through
    # to the old permissive shape so older form posts still work.
    if mode == "paste":
        r.body = form.get("body", "").strip()
        r.url = None
    elif mode == "link":
        r.url = (form.get("url") or "").strip() or None
        r.body = ""
    elif mode == "upload":
        r.body = ""
        r.url = None
    else:
        r.body = form.get("body", "").strip()
        r.url = (form.get("url") or "").strip() or None
    # File / media-picker write-back. Only honoured for `upload` mode
    # AND legacy submissions (no mode). Switching to paste or link
    # explicitly clears any prior file at the bottom of the block.
    uploaded = files.get("file")
    media_id = (form.get("media_id") or "").strip()
    if mode in ("upload", ""):
        if uploaded and uploaded.filename:
            r.stored_filename, r.original_filename = _save_upload(uploaded)
        elif media_id:
            m = db.session.get(MediaItem, int(media_id)) if media_id.isdigit() else None
            if m:
                r.stored_filename, r.original_filename = m.stored_filename, m.original_filename
    if form.get("remove_file") == "1" and r.stored_filename:
        r.stored_filename = None
        r.original_filename = None
    # Switching to paste or link mode implicitly clears any existing
    # file so a single library item never carries two competing
    # content sources simultaneously.
    if mode in ("paste", "link") and r.stored_filename:
        r.stored_filename = None
        r.original_filename = None
    thumb = files.get("thumbnail")
    if thumb and thumb.filename:
        r.thumbnail_filename, _ = _save_upload(thumb)
    if form.get("remove_thumbnail") == "1" and r.thumbnail_filename:
        r.thumbnail_filename = None


@bp.route("/libraries/<slug>/readings/new", methods=["GET", "POST"])
@login_required
def reading_new(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    if request.method == "POST":
        cats = _resolve_reading_categories(lib, request.form)
        picker_present = request.form.get("category_picker") == "1"
        # Intergroup libraries with the categories-required toggle on
        # must have at least one category per upload so the filter UI on
        # the detail page always has something to group on. When the
        # toggle is off, categories are still selectable but optional.
        if lib.is_intergroup and lib.categories_required and not cats:
            if not lib.categories:
                flash("Add at least one category to this Intergroup library before uploading.", "danger")
            else:
                flash("Pick at least one category for this upload.", "danger")
            return redirect(url_for("main.reading_new", slug=lib.public_slug))
        r = LibraryItem(library_id=lib.id, title=request.form["title"].strip(), created_by=current_user.id)
        _apply_reading_form(r, request.form, request.files)
        if picker_present:
            r.categories = cats
        db.session.add(r)
        db.session.commit()
        from .. import activity

        activity.log(
            "reading.create",
            entity_type="reading",
            entity_id=r.id,
            summary=f"Added reading “{r.title}” to library “{lib.name}”",
        )
        flash("Item added to library", "success")
        return redirect(_library_browse_url(lib))
    return render_template("reading_form.html", library=lib, reading=None)


def _derive_title_from_filename(filename):
    """Convert an uploaded filename into a readable default title.
    Mirrors the JS-side derivation in the import wizard so a row whose
    title input was left blank still ends up with the same value the
    user previewed."""
    import re

    name = os.path.splitext(os.path.basename(filename or ""))[0]
    name = re.sub(r"[_\-\.]+", " ", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    if not name:
        return "Untitled"
    return name.title()


@bp.route("/libraries/<slug>/readings/import", methods=["POST"])
@login_required
def library_import(slug):
    """Bulk-import endpoint backing the library-import wizard. Accepts
    a parallel ``files``/``titles`` pair plus an optional set of
    ``category_ids`` applied to every created item. Each file becomes
    its own ``LibraryItem``; dedup is handled by ``_save_upload`` so
    re-uploading an identical file simply reuses the existing
    ``MediaItem`` row. The category-required gate is re-checked here
    so a tampered POST can't bypass it."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    files = request.files.getlist("files")
    titles = request.form.getlist("titles")
    pairs = []
    for i, f in enumerate(files):
        if not f or not f.filename:
            continue
        title = (titles[i] if i < len(titles) else "").strip()
        if not title:
            title = _derive_title_from_filename(f.filename)
        pairs.append((f, title))
    if not pairs:
        flash("Pick at least one file to import.", "danger")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    cats = _resolve_reading_categories(lib, request.form)
    if lib.is_intergroup and lib.categories_required and not cats:
        if not lib.categories:
            flash("Add at least one category to this Intergroup library before importing.", "danger")
        else:
            flash("Pick at least one category for this import.", "danger")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    created = 0
    for uploaded, title in pairs:
        stored, original = _save_upload(uploaded)
        r = LibraryItem(
            library_id=lib.id,
            title=title,
            stored_filename=stored,
            original_filename=original,
            created_by=current_user.id,
        )
        if cats:
            r.categories = list(cats)
        db.session.add(r)
        created += 1
    db.session.commit()
    from .. import activity

    activity.log(
        "library.import",
        entity_type="library",
        entity_id=lib.id,
        summary=f"Imported {created} file(s) into library “{lib.name}”",
    )
    flash(f"Imported {created} file(s) into the library.", "success")
    return redirect(url_for("main.library_detail", slug=lib.public_slug))


@bp.route("/readings/<int:rid>")
@login_required
def reading_view(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if r.body:
        return render_template(
            "reading_view.html",
            reading=r,
            back_url=url_for("main.library_detail", slug=r.library.public_slug),
        )
    if r.url:
        # Same scheme guard as file_view — see comment there.
        from ..safeurl import sanitize_url

        dest = sanitize_url(r.url)
        if not dest or dest.startswith("#"):
            abort(404)
        return redirect(dest)
    if r.stored_filename:
        return redirect(url_for("main.reading_download", rid=rid))
    return render_template(
        "reading_view.html", reading=r, back_url=url_for("main.library_detail", slug=r.library.public_slug)
    )


@bp.route("/readings/<int:rid>/download")
@login_required
def reading_download(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.stored_filename:
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        r.stored_filename,
        as_attachment=False,
        download_name=r.original_filename or r.stored_filename,
    )


@bp.route("/readings/<int:rid>/content")
@login_required
def reading_content(rid):
    """Return the reading's body rendered to HTML (bleached)."""
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.body:
        abort(404)
    from flask import render_template_string

    html = render_template_string("{{ body|markdown }}", body=r.body)
    return jsonify(title=r.title, html=str(html))


@bp.route("/readings/<int:rid>/pdf")
@login_required
def reading_pdf(rid):
    """Generate a PDF from the reading's body on the fly."""
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.body:
        abort(404)

    from flask import render_template_string
    from weasyprint import HTML

    body_html = str(render_template_string("{{ body|markdown }}", body=r.body))
    page_html = _pdf_page_html(r.title, body_html)
    # base_url lets relative /pub/... image srcs resolve; the fetcher
    # then refuses everything that isn't a data: URI or one of our own
    # uploaded files, so a stored <img src> can't make WeasyPrint reach
    # out to internal or external hosts during rendering.
    from ..pdf_fetch import PdfUrlFetcher

    pdf_bytes = HTML(string=page_html, base_url=request.url_root, url_fetcher=PdfUrlFetcher()).write_pdf()
    safe_title = (
        "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in r.title).strip()
        or f"reading-{r.id}"
    )
    resp = current_app.make_response(pdf_bytes)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'attachment; filename="{safe_title}.pdf"'
    return resp


def _pdf_page_html(title, body_html):
    """Wrap rendered body HTML in a minimal letter-style PDF template.
    ``body_html`` has been through the markdown/bleach filter; the title
    is raw user text and gets escaped here."""
    from markupsafe import escape

    title = escape(title or "")
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
@page {{ size: Letter; margin: 0.9in 0.9in; }}
body {{ font-family: Georgia, 'Times New Roman', serif; color: #111; line-height: 1.55; font-size: 11pt; }}
h1.pdf-title {{ font-size: 20pt; font-weight: 700; margin: 0 0 .6em; text-align: center; }}
h1 {{ font-size: 17pt; margin: 1.4em 0 .4em; }}
h2 {{ font-size: 14pt; margin: 1.2em 0 .35em; }}
h3 {{ font-size: 12pt; margin: 1em 0 .25em; }}
p {{ margin: 0 0 .6em; }}
ul, ol {{ margin: 0 0 .6em 1.2em; padding: 0; }}
li {{ margin: .1em 0; }}
blockquote {{ margin: .5em 1em; padding: .3em .9em; border-left: 3px solid #999; color: #444; font-style: italic; }}
code {{ font-family: Consolas, monospace; background: #f0f0f0; padding: 0 .25em; border-radius: 3px; font-size: .95em; }}
pre {{ background: #f6f6f6; padding: .6em .8em; border-radius: 4px; overflow-wrap: break-word; font-size: .95em; }}
a {{ color: #0b5cff; text-decoration: underline; }}
hr {{ border: 0; border-top: 1px solid #bbb; margin: 1em 0; }}
table {{ border-collapse: collapse; margin: .4em 0; }}
th, td {{ border: 1px solid #bbb; padding: .3em .6em; }}
</style></head>
<body>
<h1 class="pdf-title">{title}</h1>
{body_html}
</body></html>"""


@bp.route("/markdown-preview", methods=["POST"])
@login_required
def markdown_preview():
    """Render a markdown snippet to bleached HTML for the editor preview.
    `mode=block` opts into the no-`nl2br` filter so lists render under a
    bare paragraph (matches what `markdown_block` does on the public site).
    Default mode keeps the legacy `markdown` filter behaviour so the
    library reading editor renders identically to its persisted output."""
    if not current_user.can_use_editor_tools():
        return jsonify(error="forbidden"), 403
    from flask import render_template_string

    body = request.form.get("body")
    mode = (request.form.get("mode") or "").strip().lower()
    if body is None:
        payload = request.get_json(silent=True, force=False) or {}
        if isinstance(payload, dict):
            body = payload.get("body", "")
            mode = mode or (payload.get("mode") or "").strip().lower()
    body = body or ""
    # Announcement / event bodies carry {event_*} tags; resolve them
    # against the editor's current Starts / Ends so the preview reads
    # like the public page rather than showing raw tags.
    if request.form.get("event_tokens") == "1":
        from ..event_tokens import expand

        def _dt(raw):
            raw = (raw or "").strip()
            for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"):
                try:
                    return datetime.strptime(raw, fmt)
                except ValueError:
                    continue
            return None

        body = expand(body, _dt(request.form.get("event_start")), _dt(request.form.get("event_end")))
    if mode == "doc":
        # The Zoom Tech page: block Markdown plus video players.
        from ..zoom_tech_doc import render as _render_doc

        return jsonify(html=str(_render_doc(body)[0]))
    filter_name = {"block": "markdown_block", "inline": "markdown_inline"}.get(mode, "markdown")
    html = str(render_template_string("{{ body|" + filter_name + " }}", body=body))
    return jsonify(html=html)


@bp.route("/readings/<int:rid>/thumbnail")
def reading_thumbnail(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not r.thumbnail_filename:
        abort(404)
    # Public visitors get the thumbnail only when the library + item are
    # both flagged public — matches the gate used by the Literature
    # Library page (frontend.literature_library) and public page blocks
    # that reference these thumbs. Authenticated portal users see every
    # thumb regardless of visibility.
    if not current_user.is_authenticated:
        if not (r.public_visible and r.library and r.library.public_visible):
            abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], r.thumbnail_filename)


@bp.route("/readings/<int:rid>/edit", methods=["GET", "POST"])
@login_required
def reading_edit(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    deny = _require_can_edit_library(r.library)
    if deny is not None:
        return deny
    if not current_user.can_edit_library_item(r):
        # Editor-tier per-row gate: editors can only modify readings
        # they (or another editor-tier user) uploaded. Admin-uploaded
        # and legacy (creator-unknown) rows are protected.
        flash("You can only edit files uploaded by you or another editor-tier user.", "danger")
        return redirect(_library_browse_url(r.library))
    if request.method == "POST":
        cats = _resolve_reading_categories(r.library, request.form)
        # Forms that render the category picker emit a hidden
        # ``category_picker=1`` marker so we can tell "user submitted
        # zero selected" (an error on Intergroup libraries) apart from
        # "form didn't include the picker at all" (legacy / partial
        # save paths — leave existing categories alone).
        picker_present = request.form.get("category_picker") == "1"
        if r.library.is_intergroup and r.library.categories_required and picker_present and not cats:
            flash("Pick at least one category for this upload.", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.reading_edit", rid=r.id))
        before = (r.stored_filename, r.thumbnail_filename, r.url, bool(r.body))
        _apply_reading_form(r, request.form, request.files)
        if picker_present:
            r.categories = cats
        db.session.commit()
        flash("Item updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            # A new or removed file or thumbnail, or a switch of what it
            # opens, changes what the page shows: reload it.
            if (r.stored_filename, r.thumbnail_filename, r.url, bool(r.body)) != before:
                payload["redirect"] = url_for("main.reading_edit", rid=r.id)
            return jsonify(payload)
        return redirect(url_for("main.reading_edit", rid=r.id))
    return render_template("reading_form.html", library=r.library, reading=r)


@bp.route("/libraries/<slug>/readings/reorder", methods=["POST"])
@login_required
def library_readings_reorder(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    if not current_user.can_edit_library(lib):
        return jsonify({"error": "forbidden"}), 403
    data = request.get_json(silent=True) or {}
    ids = data.get("order") or []
    if not isinstance(ids, list):
        return jsonify({"error": "invalid"}), 400
    readings = {r.id: r for r in lib.items.all()}
    for pos, rid in enumerate(ids):
        try:
            rid = int(rid)
        except (TypeError, ValueError):
            continue
        r = readings.get(rid)
        if r is not None:
            r.position = pos
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/libraries/<slug>/readings/bulk", methods=["POST"])
@login_required
def library_readings_bulk(slug):
    """The library list's bulk bar: add, remove or replace a category,
    show or hide on the public Literature Library, or delete. Each row
    keeps its own gate (``can_bulk_edit_categories`` for categories and
    visibility, ``can_delete_library_item`` for deleting); rows the user
    can't change are skipped and counted."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    action = request.form.get("action") or ""
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    rows = (
        LibraryItem.query.filter(LibraryItem.library_id == lib.id, LibraryItem.id.in_(ids)).all()
        if ids
        else []
    )
    cat = None
    if action in ("add_category", "remove_category", "replace_categories"):
        cid = request.form.get("cat") or ""
        cat = next((c for c in lib.categories if str(c.id) == cid), None)
        if cat is None:
            flash("Pick a category first.", "danger")
            return redirect(_safe_referrer() or _library_browse_url(lib))
    done = skipped = 0
    for r in rows:
        if action == "delete":
            if not current_user.can_delete_library_item(r):
                skipped += 1
                continue
            # Into the Delete Log, like a single delete: restorable.
            from .. import activity, trash

            activity.log(
                "reading.delete",
                entity_type="reading",
                entity_id=r.id,
                summary=f"Deleted reading “{r.title}” (recoverable for {trash.RETENTION_DAYS} days)",
            )
            trash.soft_delete_library_item(r, current_user.id)
        else:
            if not current_user.can_bulk_edit_categories(r):
                skipped += 1
                continue
            if action == "add_category" and cat not in r.categories:
                r.categories.append(cat)
            elif action == "remove_category":
                if (
                    lib.is_intergroup
                    and lib.categories_required
                    and [c for c in r.categories if c.id != cat.id] == []
                ):
                    skipped += 1
                    continue
                r.categories = [c for c in r.categories if c.id != cat.id]
            elif action == "replace_categories":
                r.categories = [cat]
            elif action in ("show", "hide"):
                r.public_visible = action == "show"
            else:
                continue
        done += 1
    db.session.commit()
    verb = {
        "delete": "Moved to the Delete Log:",
        "add_category": "Added the category to",
        "remove_category": "Removed the category from",
        "replace_categories": "Set the category on",
        "show": "Showing",
        "hide": "Hid",
    }.get(action, "Changed")
    if done:
        msg = f"{verb} {done} file{'' if done == 1 else 's'}."
        if skipped:
            msg += f" {skipped} skipped: not yours to change{', or it would leave a file with no category' if action == 'remove_category' else ''}."
        flash(msg, "success")
    elif skipped:
        flash(f"None of the {skipped} selected files are yours to change.", "warning")
    return redirect(_safe_referrer() or _library_browse_url(lib))


@bp.route("/readings/<int:rid>/public-visible", methods=["POST"])
@login_required
def library_item_public_toggle(rid):
    """Per-item public-visibility toggle for the Literature Library page.

    JSON-in, JSON-out so the per-row toggle in library_detail.html can
    fire-and-forget on every change without a page reload. Authority
    follows the same gate as editing the parent library — anyone who
    can edit the library can flip individual items.

    The flag is only meaningful when ``Library.public_visible`` is
    True; the public /library route consults both. We don't
    short-circuit the save here even when the parent is private — that
    way an admin can pre-stage which items will surface before flipping
    the parent on.
    """
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not current_user.can_edit_library(r.library):
        return jsonify(error="forbidden"), 403
    payload = request.get_json(silent=True) or {}
    visible = bool(payload.get("public_visible"))
    r.public_visible = visible
    db.session.commit()
    return jsonify(public_visible=r.public_visible)


@bp.route("/readings/<int:rid>/delete", methods=["POST"])
@login_required
def reading_delete(rid):
    r = db.session.get(LibraryItem, rid) or abort(404)
    if not current_user.can_delete_library_item(r):
        flash("You don't have permission to delete this file", "danger")
        return redirect(_safe_referrer() or url_for("main.library_detail", slug=r.library.public_slug))
    parent_slug = r.library.public_slug
    title = r.title
    from .. import activity, trash

    activity.log(
        "reading.delete",
        entity_type="reading",
        entity_id=r.id,
        summary=f"Deleted reading “{title}” (recoverable for {trash.RETENTION_DAYS} days)",
    )
    lib = r.library
    trash.soft_delete_library_item(r, current_user.id)
    flash("Item moved to the Delete Log — restorable for 30 days.", "success")
    # Back to the list it came from (its search and filters), not to the
    # deleted item's own page.
    ref = _safe_referrer()
    if ref and not re.search(r"/readings/%d(?:[/?#]|$)" % rid, ref):
        return redirect(ref)
    return redirect(_library_browse_url(lib) if lib else url_for("main.library_detail", slug=parent_slug))
