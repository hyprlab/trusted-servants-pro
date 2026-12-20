# SPDX-License-Identifier: AGPL-3.0-or-later
"""Libraries: the list, creating and editing a library, its page,
categories, archive and delete."""

from datetime import datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import Library, LibraryCategory, LibraryItem, MeetingLibrary, db
from .core import _safe_referrer, admin_required, bp, library_admin_required
from .editor_save import _editor_save_failed, _editor_save_payload, _post_save_wants_json


def _require_can_edit_library(library):
    """Inline gate used by library/reading edit handlers. Routes that
    accept a library or reading-by-id call this after the lookup so the
    permission check can consult the library's name. Restricted
    Intergroup libraries are limited to admins + ``intergroup_member``;
    everything else uses the broad editor gate."""
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if not current_user.can_edit_library(library):
        flash("You don't have permission to edit this library", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    return None


# --- Libraries ---


@bp.route("/libraries")
@login_required
def libraries():
    # As on Meetings: sort, direction and view stick (cookies); search
    # and filters don't. "cards" / "table" are older cookies' names.
    view = request.args.get("view") or request.cookies.get("view-libraries") or "list"
    view = "grid" if view in ("grid", "cards") else "list"
    sort = request.args.get("sort") or request.cookies.get("view-libraries-sort") or "name"
    if sort not in ("name", "files", "meetings"):
        sort = "name"
    direction = request.args.get("dir") or request.cookies.get("view-libraries-dir") or "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"
    # Intergroup Documents and Intergroup Minutes are surfaced via the
    # Intergroup subsection in the sidebar (Email Accounts + Minutes +
    # Documents). They're managed through their dedicated entry points
    # rather than the generic libraries list, so we exclude them here
    # to keep the list focused on regular meeting / fellowship content.
    # Direct deep-link access (/libraries/<id>) still works for editors.
    # `show` is not persisted on purpose: Archived is somewhere you visit
    # deliberately, and a sticky one would strand an admin on an empty
    # list after they restore the last archived library.
    show = "archived" if (request.args.get("show") or "").lower() == "archived" else "active"
    public = request.args.get("public") or ""
    if public not in ("shown", "hidden"):
        public = ""
    q = (request.args.get("q") or "").strip()
    base = Library.query.filter(Library.is_intergroup == False)  # noqa: E712
    active_count = base.filter(Library.archived_at.is_(None)).count()
    archived_count = base.filter(Library.archived_at.isnot(None)).count()
    pool = base.filter(
        Library.archived_at.isnot(None) if show == "archived" else Library.archived_at.is_(None)
    ).all()
    if q:
        needle = q.lower()
        pool = [l for l in pool if needle in l.name.lower() or needle in (l.description or "").lower()]
    public_counts = {
        "": len(pool),
        "shown": sum(1 for l in pool if l.public_visible),
        "hidden": sum(1 for l in pool if not l.public_visible),
    }
    items = [l for l in pool if not public or l.public_visible == (public == "shown")]
    file_counts = {
        lid: n
        for lid, n in db.session.query(LibraryItem.library_id, db.func.count(LibraryItem.id))
        .group_by(LibraryItem.library_id)
        .all()
    }
    meeting_counts = {
        lid: n
        for lid, n in db.session.query(MeetingLibrary.library_id, db.func.count(MeetingLibrary.meeting_id))
        .group_by(MeetingLibrary.library_id)
        .all()
    }
    name_key = lambda l: l.name.lower()
    if sort == "files":
        items.sort(key=lambda l: (file_counts.get(l.id, 0), name_key(l)))
    elif sort == "meetings":
        items.sort(key=lambda l: (meeting_counts.get(l.id, 0), name_key(l)))
    else:
        items.sort(key=name_key)
    if direction == "desc":
        items.reverse()
    resp = current_app.make_response(
        render_template(
            "libraries.html",
            libraries=items,
            view=view,
            sort=sort,
            direction=direction,
            show=show,
            public=public,
            q=q,
            active_count=active_count,
            archived_count=archived_count,
            public_counts=public_counts,
            file_counts=file_counts,
            meeting_counts=meeting_counts,
        )
    )
    resp.set_cookie("view-libraries", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-libraries-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-libraries-dir", direction, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/libraries/new", methods=["GET", "POST"])
@library_admin_required
def library_new():
    """Regular library creation — never produces an Intergroup library.
    Promotion into the Intergroup subsection happens through the
    dedicated admin-only ``intergroup_library_new`` route below, or by
    flipping the ``is_intergroup`` toggle in the library-edit modal."""
    if request.method == "POST":
        lib = Library(
            name=request.form["name"].strip(),
            description=request.form.get("description", "").strip(),
            alert_message=request.form.get("alert_message", "").strip() or None,
        )
        db.session.add(lib)
        db.session.commit()
        from .. import activity

        activity.log(
            "library.create", entity_type="library", entity_id=lib.id, summary=f"Created library “{lib.name}”"
        )
        flash("Library created", "success")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    return render_template("library_form.html", library=None)


@bp.route("/intergroup/libraries/new", methods=["GET", "POST"])
@admin_required
def intergroup_library_new():
    """Admin-only entry point for creating an Intergroup library. The
    new row is force-flagged ``is_intergroup=True`` so it lands in the
    restricted Intergroup sidebar subsection straight away. Surfaced
    via the "+ Add Library" link under the Intergroup section."""
    if request.method == "POST":
        lib = Library(
            name=request.form["name"].strip(),
            description=request.form.get("description", "").strip(),
            alert_message=request.form.get("alert_message", "").strip() or None,
            is_intergroup=True,
        )
        db.session.add(lib)
        db.session.commit()
        from .. import activity

        activity.log(
            "library.create",
            entity_type="library",
            entity_id=lib.id,
            summary=f"Created intergroup library “{lib.name}”",
        )
        flash("Intergroup library created", "success")
        return redirect(url_for("main.library_detail", slug=lib.public_slug))
    return render_template("library_form.html", library=None, intergroup_create=True)


def _resolve_library_by_slug(slug):
    """Return the Library whose ``slugify(name)`` matches ``slug``,
    or ``None``. Case-insensitive on the URL side; the first match
    wins on the rare collision (admin can rename to disambiguate)."""
    from ..colors import slugify

    target = (slug or "").lower()
    if not target:
        return None
    libs = Library.query.all()
    return next((l for l in libs if slugify(l.name) == target), None)


@bp.route("/libraries/<slug>")
@login_required
def library_detail(slug):
    """Slug-based library detail. Intergroup libraries continue to
    redirect to their dedicated /tspro/intergroup/<slug> URL so the
    address bar reflects which sidebar section the library lives in."""
    lib = _resolve_library_by_slug(slug) or abort(404)
    if lib.is_intergroup:
        return redirect(
            url_for("main.intergroup_library_detail", slug=lib.public_slug, **request.args), code=301
        )
    return _library_page(lib)


# A library item's kind, for the Kind filter: what the file type key
# (the ``file_type`` filter) groups under.
_LIB_KINDS = [
    ("doc", "Documents", "file-text"),
    ("img", "Images", "image"),
    ("vid", "Video", "video"),
    ("aud", "Audio", "music"),
    ("link", "Links", "link"),
    ("text", "Text", "type"),
]


def _library_item_kind(r):
    if not r.stored_filename and not r.url and r.body:
        return "text"
    ft = current_app.jinja_env.filters["file_type"](r)
    if ft in ("img", "vid", "aud", "link"):
        return ft
    return "doc"


def _library_page(lib):
    """A library's files in the File Browser layout: search (title, file
    name, summary, link and categories, live), Category, Kind and Public
    filters with counts, sort (custom order, name, added, kind), List or
    Grid, and bulk actions. Custom order can be dragged when nothing is
    filtered, so the saved order is always the whole library's. Shared by
    regular and Intergroup libraries."""
    q_text = (request.args.get("q") or "").strip()
    cat = request.args.get("cat") or ""
    kinds = {k for k, _, _ in _LIB_KINDS}
    kind = request.args.get("kind") if request.args.get("kind") in kinds else ""
    public = request.args.get("public") if request.args.get("public") in ("shown", "hidden") else ""
    default_sort = "name_asc" if lib.is_intergroup else "custom_asc"
    sort = (request.args.get("sort") or default_sort).strip()
    if sort not in (
        "custom_asc",
        "name_asc",
        "name_desc",
        "added_desc",
        "added_asc",
        "kind_asc",
        "kind_desc",
    ):
        sort = default_sort
    view = request.args.get("view") or request.cookies.get("view-library") or "list"
    view = "grid" if view == "grid" else "list"
    cat_ids = {c.id for c in lib.categories}
    cat_id = int(cat) if cat.isdigit() and int(cat) in cat_ids else None

    items = lib.items.all()  # custom order (position)
    item_kind = {r.id: _library_item_kind(r) for r in items}
    if q_text:
        needle = q_text.lower()

        def hit(r):
            hay = " ".join(
                filter(
                    None, [r.title, r.original_filename, r.summary, r.url] + [c.name for c in r.categories]
                )
            ).lower()
            return needle in hay

        items = [r for r in items if hit(r)]

    def f_cat(r, c):
        return c is None or any(x.id == c for x in r.categories)

    def f_kind(r, k):
        return not k or item_kind[r.id] == k

    def f_pub(r, p):
        return not p or (p == "shown") == bool(r.public_visible)

    cat_counts = {"": sum(1 for r in items if f_kind(r, kind) and f_pub(r, public))}
    for c in lib.categories:
        cat_counts[c.id] = sum(1 for r in items if f_cat(r, c.id) and f_kind(r, kind) and f_pub(r, public))
    kind_counts = {
        k: sum(1 for r in items if f_cat(r, cat_id) and f_kind(r, k) and f_pub(r, public))
        for k in [""] + [k for k, _, _ in _LIB_KINDS]
    }
    public_counts = {
        p: sum(1 for r in items if f_cat(r, cat_id) and f_kind(r, kind) and f_pub(r, p))
        for p in ("", "shown", "hidden")
    }
    items = [r for r in items if f_cat(r, cat_id) and f_kind(r, kind) and f_pub(r, public)]

    key, direction = sort.rsplit("_", 1)
    if key == "name":
        items.sort(key=lambda r: (r.title or "").lower(), reverse=direction == "desc")
    elif key == "added":
        items.sort(key=lambda r: (r.created_at or datetime.min, r.id), reverse=direction == "desc")
    elif key == "kind":
        items.sort(key=lambda r: (item_kind[r.id], (r.title or "").lower()), reverse=direction == "desc")
    filtered = bool(q_text or cat_id or kind or public)
    can_reorder = current_user.can_edit_library(lib) and key == "custom" and not filtered
    resp = current_app.make_response(
        render_template(
            "library_detail.html",
            library=lib,
            items=items,
            item_kind=item_kind,
            kinds=_LIB_KINDS,
            q=q_text,
            cat=cat_id,
            kind=kind,
            public=public,
            sort=sort,
            default_sort=default_sort,
            view=view,
            cat_counts=cat_counts,
            kind_counts=kind_counts,
            public_counts=public_counts,
            can_reorder=can_reorder,
            total=lib.items.count(),
        )
    )
    resp.set_cookie("view-library", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/libraries/<int:lid>")
@login_required
def library_detail_legacy(lid):
    """Legacy id-based URL — 301 to the slug equivalent so external
    bookmarks survive the rename."""
    lib = db.session.get(Library, lid) or abort(404)
    if lib.is_intergroup:
        return redirect(url_for("main.intergroup_library_detail", slug=lib.public_slug), code=301)
    return redirect(url_for("main.library_detail", slug=lib.public_slug), code=301)


@bp.route("/intergroup/<slug>")
@login_required
def intergroup_library_detail(slug):
    """Slug-based detail URL for Intergroup libraries — the slug is
    derived live from ``Library.name`` so renaming a library
    automatically moves its canonical URL. Non-Intergroup libraries
    keep the id-based URL; only ``is_intergroup=True`` rows resolve
    here. Stale slugs after a rename 404 (no slug-history table for
    libraries today)."""
    from ..colors import slugify

    target = (slug or "").lower()
    libs = Library.query.filter(Library.is_intergroup == True).all()  # noqa: E712
    lib = next((l for l in libs if slugify(l.name) == target), None)
    if lib is None:
        abort(404)
    return _library_page(lib)


@bp.route("/libraries/<slug>/edit", methods=["GET", "POST"])
@login_required
def library_edit(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    deny = _require_can_edit_library(lib)
    if deny is not None:
        return deny
    # Library metadata changes (name, description, alert message,
    # Intergroup flag, category list) are gated to admins + Intergroup
    # Members. Editors retain their authority to
    # add / edit / delete files inside the library (via the per-row
    # gates) but can't rewrite the library's identity.
    if not current_user.can_manage_libraries():
        flash("Only admins and Intergroup Members can edit library settings", "danger")
        return redirect(_library_browse_url(lib))
    if request.method == "POST":
        # Renaming an Intergroup library is admin-only — non-admins
        # could otherwise rename the row to escape the gate it sits
        # behind. The is_intergroup flag itself is admin-only too.
        new_name = request.form["name"].strip()
        if lib.is_intergroup and new_name != lib.name and not current_user.is_admin():
            flash("Only admins can rename Intergroup libraries", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.library_edit", slug=lib.public_slug))
        if not new_name:
            flash("A library needs a name.", "danger")
            if _post_save_wants_json():
                return _editor_save_failed()
            return redirect(url_for("main.library_edit", slug=lib.public_slug))
        old_slug = lib.public_slug
        # New categories get their ids on the reload the save bar does
        # (below); saving their rows again without ids would duplicate.
        adds_categories = any(
            n.strip() and not i
            for i, n in zip(request.form.getlist("category_id"), request.form.getlist("category_name"))
        )
        lib.name = new_name
        lib.description = request.form.get("description", "").strip()
        lib.alert_message = request.form.get("alert_message", "").strip() or None
        # Admin-only: respect the checkbox when the form rendered it
        # (signalled by ``is_intergroup_present``). The hidden marker
        # lets us distinguish "admin unchecked the box" from "non-admin
        # form didn't render the field at all".
        if current_user.is_admin() and request.form.get("is_intergroup_present") == "1":
            lib.is_intergroup = request.form.get("is_intergroup") == "1"
        # Whole-library public-visibility toggle for the /library page.
        # Same hidden-marker pattern as is_intergroup so unchecking the
        # box is distinguishable from the form not rendering it. Admin-
        # only — non-admins can't surface a library to the public.
        if current_user.is_admin() and request.form.get("public_visible_present") == "1":
            lib.public_visible = request.form.get("public_visible") == "1"
        # Categories management is admin-only on every library — the
        # form renders the editor for admins, the re-check here keeps
        # a tampered POST from sneaking categories onto a library if
        # the role check happens to be bypassable client-side.
        if current_user.is_admin() and request.form.get("category_picker") == "1":
            _apply_library_categories(lib, request.form)
            lib.categories_required = request.form.get("categories_required") == "1"
        db.session.commit()
        from .. import activity

        activity.log(
            "library.update", entity_type="library", entity_id=lib.id, summary=f"Updated library “{lib.name}”"
        )
        flash("Library updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            # A rename moves the page; new categories need their ids.
            if lib.public_slug != old_slug or adds_categories:
                payload["redirect"] = url_for("main.library_edit", slug=lib.public_slug)
            return jsonify(payload)
        return redirect(url_for("main.library_edit", slug=lib.public_slug))
    return render_template("library_form.html", library=lib)


def _apply_library_categories(lib, form):
    """Replace ``lib``'s category list from index-aligned arrays in
    ``form``:

      ``category_id[]``   — existing row id, or empty for a new row
      ``category_name[]`` — display name; empty rows are dropped

    Order of submission becomes the new ``position``. Removed
    categories (existing ids absent from the submitted list) are
    deleted; the cascade unbinds their ``reading_categories`` rows so
    affected readings keep existing but lose that tag. Caller commits."""
    raw_ids = form.getlist("category_id")
    raw_names = form.getlist("category_name")
    existing = {c.id: c for c in lib.categories}
    submitted_ids = set()
    seen_names = set()
    for pos, (rid, raw_name) in enumerate(zip(raw_ids, raw_names)):
        name = (raw_name or "").strip()[:120]
        if not name:
            continue
        # De-duplicate within the submission itself; case-insensitive
        # compare so "General" and "general" don't both land.
        key = name.lower()
        if key in seen_names:
            continue
        seen_names.add(key)
        try:
            cat_id = int(rid) if rid else None
        except ValueError:
            cat_id = None
        cat = existing.get(cat_id) if cat_id is not None else None
        if cat is None:
            db.session.add(LibraryCategory(library_id=lib.id, name=name, position=pos))
        else:
            cat.name = name
            cat.position = pos
            submitted_ids.add(cat_id)
    for cat_id, cat in existing.items():
        if cat_id not in submitted_ids:
            db.session.delete(cat)


@bp.route("/libraries/<slug>/archive", methods=["POST"])
@admin_required
def library_archive(slug):
    """Archive a library — hides it from the main list and the public
    Literature Library page without touching its items or its meeting
    associations. Mirrors ``meeting_archive``."""
    from datetime import datetime as _dt

    lib = _resolve_library_by_slug(slug) or abort(404)
    lib.archived_at = _dt.utcnow()
    from .. import activity

    activity.log(
        "library.archive",
        entity_type="library",
        entity_id=lib.id,
        summary=f"Archived library \u201c{lib.name}\u201d",
    )
    db.session.commit()
    flash(f"Archived \u201c{lib.name}\u201d", "success")
    return redirect(_safe_referrer() or url_for("main.libraries"))


@bp.route("/libraries/<slug>/unarchive", methods=["POST"])
@admin_required
def library_unarchive(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    lib.archived_at = None
    from .. import activity

    activity.log(
        "library.unarchive",
        entity_type="library",
        entity_id=lib.id,
        summary=f"Restored library \u201c{lib.name}\u201d",
    )
    db.session.commit()
    flash(f"Restored \u201c{lib.name}\u201d", "success")
    return redirect(_safe_referrer() or url_for("main.libraries"))


@bp.route("/libraries/<slug>/delete", methods=["POST"])
@admin_required
def library_delete(slug):
    lib = _resolve_library_by_slug(slug) or abort(404)
    from .. import activity

    activity.log(
        "library.delete", entity_type="library", entity_id=lib.id, summary=f"Deleted library “{lib.name}”"
    )
    db.session.delete(lib)
    db.session.commit()
    flash("Library deleted", "success")
    return redirect(url_for("main.libraries"))


def _library_browse_url(lib):
    """Canonical detail URL for a library — slug-based for Intergroup
    rows so the redirect lands at the human-readable URL, id-based for
    everything else. Used by routes that flash + redirect after a
    write operation."""
    if lib.is_intergroup:
        from ..colors import slugify

        return url_for("main.intergroup_library_detail", slug=slugify(lib.name))
    return url_for("main.library_detail", slug=lib.public_slug)
