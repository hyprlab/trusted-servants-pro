# SPDX-License-Identifier: AGPL-3.0-or-later
"""The media library: browsing, upload, rename, delete, download, usage
and the JSON lists the pickers read."""

import hashlib
import os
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
from werkzeug.utils import secure_filename

from ..models import (
    BlogPost,
    LibraryItem,
    MediaItem,
    Meeting,
    MeetingFile,
    Page,
    Post,
    SiteSetting,
    Story,
    User,
    db,
)
from .core import _get_site_setting, admin_required, bp, editor_required
from .uploads import (
    ADMIN_ONLY_UPLOAD_EXTENSIONS,
    BLOCKED_UPLOAD_EXTENSIONS,
    MEDIA_KINDS,
    _file_uses,
    _interface_stored_filenames,
    _media_json,
    _media_type,
    _save_upload,
)

# --- Media browser ---

MEDIA_PER_PAGE = 100


def _media_browse(args):
    """The File Browser's files as the query string asks for them:
    searched, filtered by kind and uploader, and sorted. Shared by the
    list and a file's own view, whose Previous and Next step through
    the same files in the same order. Returns the ordered query and the
    settings it was built from."""
    from sqlalchemy import case, func, or_

    q = (args.get("q") or "").strip().lower()
    sort = args.get("sort") or request.cookies.get("view-media-sort") or "uploaded"
    direction = args.get("dir") or request.cookies.get("view-media-dir") or "desc"

    query = _media_visible_query()
    if q:
        query = query.filter(func.lower(MediaItem.original_filename).contains(q))
    # Who uploaded it: anyone, or only the signed-in user.
    mine = args.get("mine") == "1"
    if mine:
        query = query.filter(MediaItem.uploaded_by == current_user.id)

    # Each file's type, bucketed by extension as ``_media_type`` does,
    # in SQL so it can sort and filter. Files of any other extension
    # are "zzz", which sorts them last.
    name_col = func.lower(MediaItem.original_filename)

    def _ext_in(*exts):
        return or_(*[name_col.like("%." + e) for e in exts])

    type_case = case(
        (name_col.like("%.pdf"), "pdf"),
        (_ext_in("doc", "docx", "rtf", "odt", "txt", "md"), "doc"),
        (_ext_in("xls", "xlsx", "csv", "ods"), "xls"),
        (_ext_in("ppt", "pptx", "odp"), "ppt"),
        (_ext_in("jpg", "jpeg", "png", "gif", "webp", "svg", "bmp", "avif"), "img"),
        (_ext_in("mp4", "mov", "avi", "mkv", "webm"), "vid"),
        (_ext_in("mp3", "wav", "m4a", "ogg", "flac"), "aud"),
        # Lottie animations (the Lottie block's File Browser pick).
        (_ext_in("json", "lottie"), "lottie"),
        else_="zzz",
    )
    # The kind filter (the picker's sidebar): how many files of each
    # kind match the search, then just the chosen kind.
    kind = args.get("kind") or ""
    if kind not in MEDIA_KINDS:
        kind = ""
    kind_counts = {k: 0 for k in MEDIA_KINDS}
    for bucket, n in query.with_entities(type_case, func.count()).group_by(type_case).all():
        for k, buckets in MEDIA_KINDS.items():
            if bucket in buckets:
                kind_counts[k] += n
    kind_counts[""] = sum(kind_counts.values())
    if kind:
        query = query.filter(type_case.in_(MEDIA_KINDS[kind]))

    if sort == "name":
        order_cols = [name_col, MediaItem.id]
    elif sort == "size":
        order_cols = [MediaItem.size_bytes, MediaItem.id]
    elif sort == "type":
        order_cols = [type_case, name_col, MediaItem.id]
    elif sort == "by":
        # Who uploaded it; files with no recorded uploader go last
        # whichever way the list runs.
        query = query.outerjoin(User, MediaItem.uploaded_by == User.id)
        order_cols = [func.lower(User.display_name), name_col, MediaItem.id]
    else:  # uploaded (created_at)
        sort = "uploaded"
        order_cols = [MediaItem.created_at, MediaItem.id]

    if direction != "asc":
        direction = "desc"
        order_cols = [c.desc() for c in order_cols]
    if sort == "by":
        order_cols = [case((User.id.is_(None), 1), else_=0)] + order_cols
    return {
        "query": query.order_by(*order_cols),
        "q": q,
        "sort": sort,
        "direction": direction,
        "kind": kind,
        "kind_counts": kind_counts,
        "mine": mine,
    }


def _media_visible_query():
    """The files the signed-in user may see in the File Browser."""
    query = MediaItem.query
    # Site-interface uploads (branding logos, OG images, favicon, etc.)
    # are hidden from the File Browser so administrative uploads don't
    # clutter the content library.
    hidden = _interface_stored_filenames()
    if hidden:
        query = query.filter(MediaItem.stored_filename.notin_(hidden))

    # Public-submission uploads are hidden from non-admin users while
    # the parent post is still in the holding tank — admins see them
    # so they can review before approving, but editors / viewers
    # shouldn't have a curated review surface polluted with raw
    # visitor uploads. Once the admin approves the submission, the
    # parent post leaves pending state and the file appears normally.
    if not current_user.is_admin():
        pending_uploads = {
            p.featured_image_filename
            for p in Post.query.filter(
                Post.is_pending_review.is_(True), Post.featured_image_filename.isnot(None)
            ).all()
            if p.featured_image_filename
        }
        if pending_uploads:
            query = query.filter(MediaItem.stored_filename.notin_(pending_uploads))
    return query


def _thumb_url(m, size):
    """A file's picture in the list: a small version where there is one."""
    small = _get_site_setting().website.file_thumb(m.stored_filename, size)
    return small or url_for("public.public_file", filename=m.original_filename)


def _media_view_args():
    """The list settings a File Browser link carries: the view, sort,
    search, filters and picker mode."""
    a = request.args
    out = {k: a.get(k) for k in ("view", "sort", "dir", "q", "kind")}
    out["mine"] = "1" if a.get("mine") == "1" else None
    if a.get("picker") == "1":
        out["picker"] = "1"
        out["embed"] = "1"
        out["multi"] = "1" if a.get("multi") == "1" else None
    elif a.get("embed") == "1":
        out["embed"] = "1"
    return {k: v for k, v in out.items() if v}


@bp.route("/files")
@login_required
def media_list():
    picker = request.args.get("picker") == "1"
    # Multi-select picker mode — surfaces a checkbox on every item +
    # a fixed bottom bar with the running count and a "Done — add N"
    # button that posts a batch ``media-selected-batch`` message back
    # to the parent. Only meaningful when ``picker=1``.
    picker_multi = picker and request.args.get("multi") == "1"
    view = request.args.get("view") or request.cookies.get("view-media") or "list"
    if view not in ("list", "grid"):
        view = "list"  # legacy "table" → "list"
    try:
        page = max(1, int(request.args.get("page") or 1))
    except (TypeError, ValueError):
        page = 1

    b = _media_browse(request.args)
    query = b["query"]

    # Server-side paginate so the route always returns at most
    # MEDIA_PER_PAGE rows, regardless of how many files exist.
    total = query.count()
    pages = max(1, (total + MEDIA_PER_PAGE - 1) // MEDIA_PER_PAGE)
    if page > pages:
        page = pages
    items = query.offset((page - 1) * MEDIA_PER_PAGE).limit(MEDIA_PER_PAGE).all()
    pagination = {
        "page": page,
        "pages": pages,
        "per_page": MEDIA_PER_PAGE,
        "total": total,
        "start": 0 if total == 0 else (page - 1) * MEDIA_PER_PAGE + 1,
        "end": min(page * MEDIA_PER_PAGE, total),
        "has_prev": page > 1,
        "has_next": page < pages,
    }

    resp = current_app.make_response(
        render_template(
            "media.html",
            items=items,
            q=b["q"],
            picker=picker,
            picker_multi=picker_multi,
            view=view,
            sort=b["sort"],
            direction=b["direction"],
            media_type=_media_type,
            thumb_url=_thumb_url,
            uses=_file_uses([m.stored_filename for m in items]),
            pagination=pagination,
            kind=b["kind"],
            kind_counts=b["kind_counts"],
            mine=b["mine"],
        )
    )
    if not picker:
        resp.set_cookie("view-media", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
        resp.set_cookie("view-media-sort", b["sort"], max_age=60 * 60 * 24 * 365, samesite="Lax")
        resp.set_cookie("view-media-dir", b["direction"], max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


# What each ``_media_type`` bucket is called on a file's own view.
MEDIA_TYPE_LABELS = {
    "pdf": "PDF document",
    "doc": "Document",
    "xls": "Spreadsheet",
    "ppt": "Presentation",
    "img": "Image",
    "vid": "Video",
    "aud": "Audio",
    "file": "File",
}


def _media_image_facts(path):
    """An image's size in pixels and, from its EXIF, when it was taken
    and on what camera. Read from the file's header only; anything
    unreadable is left out."""
    facts = {}
    try:
        from PIL import Image

        with Image.open(path) as im:
            facts["dimensions"] = im.size
            exif = im.getexif()
            if exif:
                # 0x8769 is the Exif sub-IFD, which holds DateTimeOriginal
                # (0x9003); Make (0x010F) and Model (0x0110) sit in IFD0.
                taken = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
                if taken:
                    try:
                        facts["taken"] = datetime.strptime(str(taken).strip("\x00 "), "%Y:%m:%d %H:%M:%S")
                    except ValueError:
                        pass
                make = str(exif.get(0x010F) or "").strip("\x00 ")
                model = str(exif.get(0x0110) or "").strip("\x00 ")
                if model and make and not model.lower().startswith(make.lower().split()[0]):
                    model = make + " " + model
                if model or make:
                    facts["camera"] = model or make
    except Exception:  # noqa: BLE001 — a file Pillow can't read just has no facts
        pass
    return facts


def _media_usages(m):
    """Where a file is used: the login screen, meeting files and logos, library
    items and their covers, and the posts, stories, blog posts and pages that show
    it. Each is (kind, title, url or None); a link is given only where
    the signed-in user can open it."""
    stored, can_edit = m.stored_filename, current_user.can_edit()
    out = list(_file_uses([stored]).get(stored, ()))
    if SiteSetting.query.filter_by(login_bg_image_filename=stored).first():
        out.append(("Login screen", "Background image", None))
    for f in MeetingFile.query.filter_by(stored_filename=stored).all():
        if f.meeting:
            out.append(
                (
                    "Meeting file",
                    f"{f.meeting.name}: {f.title}",
                    url_for("main.meeting_detail", slug=f.meeting.public_slug),
                )
            )
    for mt in Meeting.query.filter_by(logo_filename=stored).all():
        out.append(("Meeting logo", mt.name, url_for("main.meeting_detail", slug=mt.public_slug)))
    for r in LibraryItem.query.filter(
        db.or_(LibraryItem.stored_filename == stored, LibraryItem.thumbnail_filename == stored)
    ).all():
        kind = "Library item" if r.stored_filename == stored else "Library cover"
        lib = r.library
        out.append(
            (
                kind,
                f"{lib.name}: {r.title}" if lib else r.title,
                url_for("main.library_detail_legacy", lid=lib.id) if lib else None,
            )
        )
    token = '"' + stored.replace('"', '\\"') + '"'
    body = "/pub/" + m.original_filename if m.original_filename else None
    posts = Post.query.filter(
        db.or_(
            Post.featured_image_filename == stored,
            Post.gallery_json.contains(token),
            *([Post.body.contains(body)] if body else []),
        )
    ).all()
    for p in posts:
        out.append(("Post", p.title, url_for("main.post_edit", pid=p.id) if can_edit else None))
    for st in Story.query.filter(
        db.or_(Story.featured_image_filename == stored, *([Story.body.contains(body)] if body else []))
    ).all():
        out.append(("Story", st.title, url_for("main.story_edit", sid=st.id) if can_edit else None))
    blog_conds = [BlogPost.featured_image_filename == stored]
    if body:
        blog_conds += [BlogPost.body.contains(body), BlogPost.body_blocks_json.contains(body)]
    for bp_ in BlogPost.query.filter(db.or_(*blog_conds)).all():
        out.append(("Blog post", bp_.title, url_for("main.blog_edit", bid=bp_.id) if can_edit else None))
    page_conds = [Page.bg_image_filename == stored, Page.blocks_json.contains(token)]
    if body:
        page_conds.append(Page.blocks_json.contains(body))
    for pg in Page.query.filter(db.or_(*page_conds)).all():
        out.append(
            (
                "Page",
                pg.title,
                url_for("main.frontend_page_edit", page_id=pg.id)
                if current_user.can_edit_frontend()
                else None,
            )
        )
    return out


@bp.route("/files/media/<int:mid>")
@login_required
def media_file(mid):
    """A file's own view: the file itself beside its details, its path
    and where it's used. Previous and Next step through the File
    Browser's files as the list was searched, filtered and sorted."""
    import mimetypes

    m = _media_visible_query().filter(MediaItem.id == mid).first() or abort(404)
    picker = request.args.get("picker") == "1"
    args = _media_view_args()

    ids = [i for (i,) in _media_browse(request.args)["query"].with_entities(MediaItem.id).all()]
    pos = ids.index(m.id) if m.id in ids else -1
    prev_id = ids[pos - 1] if pos > 0 else None
    next_id = ids[pos + 1] if 0 <= pos < len(ids) - 1 else None
    # Back lands on the list's page that holds this file.
    back_page = pos // MEDIA_PER_PAGE + 1 if pos >= 0 else None

    path = os.path.join(current_app.config["UPLOAD_FOLDER"], m.stored_filename)
    on_disk = os.path.isfile(path)
    t = _media_type(m.original_filename)
    facts = _media_image_facts(path) if on_disk and t == "img" else {}
    ext = (
        m.original_filename.rsplit(".", 1)[-1].lower()
        if m.original_filename and "." in m.original_filename
        else ""
    )
    return render_template(
        "media_file.html",
        m=m,
        t=t,
        ext=ext,
        picker=picker,
        picker_multi=picker and request.args.get("multi") == "1",
        args=args,
        prev_id=prev_id,
        next_id=next_id,
        position=pos + 1 if pos >= 0 else None,
        count=len(ids),
        back_url=url_for(
            "main.media_list", **args, **({"page": back_page} if back_page and back_page > 1 else {})
        ),
        type_label=MEDIA_TYPE_LABELS.get(t, "File"),
        mime=m.mime_type or mimetypes.guess_type(m.original_filename or "")[0],
        on_disk=on_disk,
        facts=facts,
        usages=_media_usages(m),
        uses=_file_uses([m.stored_filename]),
    )


@bp.route("/files/upload", methods=["POST"])
@editor_required
def media_upload():
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "no file"}), 400
    # Single-source every upload guard: BLOCKED_UPLOAD_EXTENSIONS (no
    # .html/.xml/etc.), SVG restricted to admins and sanitized BEFORE
    # storage. Files saved here are retrievable by unauthenticated
    # visitors via /pub/<original_filename>, so an editor uploading
    # active content served inline would be a stored-XSS vector against
    # staff. Previously this route read the bytes straight to disk with
    # none of _save_upload's checks.
    from io import BytesIO

    from werkzeug.datastructures import FileStorage
    from werkzeug.exceptions import HTTPException

    raw = uploaded.read()
    h = hashlib.sha256(raw).hexdigest()
    existing = MediaItem.query.filter_by(content_hash=h).first()
    if existing:
        return jsonify({"item": _media_json(existing), "deduped": True})
    fs = FileStorage(stream=BytesIO(raw), filename=uploaded.filename, content_type=uploaded.mimetype)
    try:
        stored, original = _save_upload(fs)
    except HTTPException as e:
        return jsonify({"error": e.description}), e.code
    db.session.commit()
    m = MediaItem.query.filter_by(stored_filename=stored).first()
    if not m:
        return jsonify({"error": "upload failed"}), 500
    return jsonify({"item": _media_json(m), "deduped": False})


@bp.route("/files/<int:mid>/rename", methods=["POST"])
@editor_required
def media_rename(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    if not current_user.can_rename_media(m):
        # Editor-tier per-row gate: editors and frontend editors can
        # only rename files they (or another editor-tier user)
        # uploaded. Admin-uploaded and legacy (uploader-unknown) files
        # are protected.
        return jsonify(
            {"ok": False, "error": "You can only rename files uploaded by you or another editor-tier user."}
        ), 403
    new_name = (request.form.get("name") or "").strip()
    if new_name:
        # The public /pub/<filename> route serves by original_filename
        # INLINE with a guessed mimetype — a rename to ".html"/".xml"
        # (or to ".svg" by a non-admin, bypassing ADMIN_ONLY_UPLOAD_EXTENSIONS)
        # would turn any benign upload into same-origin stored XSS. Apply
        # the same filename/extension policy _save_upload enforces.
        safe_name = secure_filename(new_name)
        if not safe_name:
            return jsonify({"ok": False, "error": "Invalid filename."}), 400
        ext = os.path.splitext(safe_name)[1].lower()
        if ext in BLOCKED_UPLOAD_EXTENSIONS:
            return jsonify({"ok": False, "error": f"File type '{ext}' is not allowed."}), 400
        if ext in ADMIN_ONLY_UPLOAD_EXTENSIONS and not current_user.is_admin():
            return jsonify({"ok": False, "error": f"File type '{ext}' is only allowed for admins."}), 400
        m.original_filename = safe_name[:500]
        db.session.commit()
    return jsonify({"ok": True, "original_filename": m.original_filename})


# NOTE: distinct path segment ("media") — this rule previously collided
# with file_delete's identical "/files/<int>/delete", which registered
# first and shadowed this endpoint entirely. A File Browser delete would
# 404 (or hit the MeetingFile with the same numeric id).
@bp.route("/files/media/<int:mid>/delete", methods=["POST"])
@admin_required
def media_delete(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    refs = (
        MeetingFile.query.filter_by(stored_filename=m.stored_filename).count()
        + LibraryItem.query.filter_by(stored_filename=m.stored_filename).count()
        + LibraryItem.query.filter_by(thumbnail_filename=m.stored_filename).count()
    )
    if refs > 0:
        flash(f"Cannot delete — file is used by {refs} item(s)", "warning")
    elif _file_uses([m.stored_filename]) and request.form.get("in_use") != "1":
        # The delete was asked for without the warning that it is in use.
        flash("That file is in use now, so it wasn't deleted. Delete it again to see where.", "warning")
    else:
        from .. import activity, trash

        name = m.original_filename
        activity.log(
            "file.delete",
            entity_type="media_item",
            entity_id=m.id,
            summary=f"Deleted file “{name}” from File Browser (recoverable for {trash.RETENTION_DAYS} days)",
        )
        trash.soft_delete_media(m, current_user.id)
        flash("File moved to the Delete Log — restorable for 30 days.", "success")
    # A file's own view sends the list it came from (search, filters,
    # sort), so the delete lands back there; anything else is ignored.
    back = request.form.get("back") or ""
    if back.startswith(url_for("main.media_list") + "?") and "//" not in back:
        return redirect(back)
    return redirect(url_for("main.media_list"))


# Under "media" for the same reason as media_delete: "/files/<int>/download"
# is file_download's (a meeting file), which registered first and
# answered for this one, serving the meeting file with the same number.
@bp.route("/files/media/<int:mid>/download")
@login_required
def media_download(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        m.stored_filename,
        as_attachment=True,
        download_name=m.original_filename,
    )


@bp.route("/files/<int:mid>.json")
@login_required
def media_info(mid):
    m = db.session.get(MediaItem, mid) or abort(404)
    return jsonify(_media_json(m))


@bp.route("/dynbg/patterns.json")
@login_required
def dynbg_patterns_json():
    """The Pattern-tile motif catalogue (vendored from Pattern Monster,
    MIT) for the picker's live preview. ~1MB, so it's fetched lazily
    the first time the preset is selected rather than stamped into
    every admin page alongside the preset caps."""
    from flask import jsonify

    from .. import dynbg as _dynbg

    resp = jsonify(
        {
            "source": _dynbg.PATTERNS_SOURCE,
            "mode_attrs": _dynbg.PATTERN_MODE_ATTRS,
            "patterns": _dynbg.PATTERNS,
        }
    )
    resp.headers["Cache-Control"] = "private, max-age=3600"
    return resp


@bp.route("/files/images.json")
@login_required
def media_images_json():
    """List image-typed MediaItems for the block-editor's image picker.
    Paged with `limit` (default 200) + optional `q` substring filter
    against original filename. Filters by extension since not every
    upload populates `mime_type` reliably."""
    from sqlalchemy import or_

    q = (request.args.get("q") or "").strip().lower()
    try:
        limit = max(1, min(int(request.args.get("limit") or 200), 500))
    except (TypeError, ValueError):
        limit = 200
    EXT_PATTERNS = ("%.png", "%.jpg", "%.jpeg", "%.webp", "%.gif", "%.svg", "%.avif", "%.bmp")
    query = MediaItem.query.filter(or_(*[MediaItem.original_filename.ilike(p) for p in EXT_PATTERNS]))
    if q:
        query = query.filter(MediaItem.original_filename.ilike(f"%{q}%"))
    items = query.order_by(MediaItem.created_at.desc()).limit(limit).all()
    return jsonify(
        {
            "items": [
                {**_media_json(m), "url": url_for("public.public_file", filename=m.original_filename)}
                for m in items
            ]
        }
    )
