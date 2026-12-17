# SPDX-License-Identifier: AGPL-3.0-or-later
"""Meetings: the list, the editor and its form, detail pages, archive and
delete, libraries attached to a meeting, logos and meeting files."""

import time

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

from ..crypto import decrypt
from ..models import (
    FILE_CATEGORIES,
    Library,
    LibraryItem,
    Location,
    Meeting,
    MeetingFile,
    MeetingLibrary,
    MeetingSchedule,
    ZoomAccount,
    ZoomOtpEmail,
    db,
)
from ..safeurl import sanitize_url
from .core import _get_site_setting, admin_required, bp, editor_required, meeting_admin_required
from .editor_save import _editor_save_failed, _editor_save_payload, _parse_post_dt, _post_save_wants_json
from .meeting_schedule import _apply_meeting_schedule_changes, _expire_meeting_alerts, _parse_schedule_form
from .slugs import _normalize_slug, _record_slug_change
from .uploads import _apply_file_upload, _delete_upload, _save_upload

MEETING_TYPES = ("in_person", "online", "hybrid")


# --- Meetings ---


def _schedule_runs(schedules, today=None):
    """A meeting's times for a list, with days that share a time merged:
    [{"days": "Mon–Fri", "start": "08:00", "end": "09:00", "today": bool}],
    in the order of each time's first day. Three or more days in a row
    become a range; anything else is a comma list."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    groups = {}
    for s in sorted(schedules, key=lambda s: (s.day_of_week, s.start_time)):
        groups.setdefault((s.start_time, s.end_time), []).append(s.day_of_week)
    out = []
    for (start, end), days in groups.items():
        days = sorted(set(days))
        runs, run = [], [days[0]]
        for d in days[1:]:
            if d == run[-1] + 1:
                run.append(d)
            else:
                runs.append(run)
                run = [d]
        runs.append(run)
        parts = []
        for r in runs:
            if len(r) >= 3:
                parts.append(f"{names[r[0]]}–{names[r[-1]]}")
            else:
                parts.extend(names[d] for d in r)
        out.append(
            {"days": ", ".join(parts), "start": start, "end": end, "today": today in days, "first": days[0]}
        )
    out.sort(key=lambda g: (g["first"], g["start"]))
    return out


@bp.route("/meetings")
@login_required
def meetings():
    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    # Sort, direction and view stick (cookies); the filters don't, so a
    # return visit starts on the whole list. A click on the current sort
    # reverses it; a new one starts A to Z (most first for counts).
    sort = request.args.get("sort") or request.cookies.get("view-meetings-sort") or "name"
    if sort not in ("name", "type", "day", "libraries", "files"):
        sort = "name"
    direction = request.args.get("dir") or request.cookies.get("view-meetings-dir") or "asc"
    if direction not in ("asc", "desc"):
        direction = "asc"
    # "cards" / "table" are the names older cookies carry.
    view = request.args.get("view") or request.cookies.get("view-meetings") or "list"
    view = "grid" if view in ("grid", "cards") else "list"
    show = "archived" if request.args.get("show") == "archived" else "active"
    mtype = request.args.get("type") or ""
    if mtype not in ("in_person", "online", "hybrid"):
        mtype = ""
    day = request.args.get("day", type=int)
    if day is not None and not 0 <= day <= 6:
        day = None
    q = (request.args.get("q") or "").strip()

    active_count = Meeting.query.filter(Meeting.archived_at.is_(None)).count()
    archived_count = Meeting.query.filter(Meeting.archived_at.isnot(None)).count()
    pool = Meeting.query.filter(
        Meeting.archived_at.isnot(None) if show == "archived" else Meeting.archived_at.is_(None)
    ).all()
    if q:
        needle = q.lower()
        pool = [m for m in pool if needle in m.name.lower() or needle in (m.location or "").lower()]

    def on_day(m, d):
        return any(s.day_of_week == d for s in m.schedules)

    # Each filter's counts take the other filters as they stand, so a
    # number says what a click would show.
    type_counts = {"": 0, "in_person": 0, "online": 0, "hybrid": 0}
    for m in pool:
        if day is None or on_day(m, day):
            type_counts[""] += 1
            type_counts[m.meeting_type] = type_counts.get(m.meeting_type, 0) + 1
    day_counts = {
        d: sum(1 for m in pool if (not mtype or m.meeting_type == mtype) and on_day(m, d)) for d in range(7)
    }
    items = [m for m in pool if (not mtype or m.meeting_type == mtype) and (day is None or on_day(m, day))]

    files = {
        mid: n
        for mid, n in db.session.query(MeetingFile.meeting_id, db.func.count(MeetingFile.id))
        .group_by(MeetingFile.meeting_id)
        .all()
    }

    def first_slot(m):
        slots = [(s.day_of_week, s.start_time) for s in m.schedules if day is None or s.day_of_week == day]
        return min(slots) if slots else (99, "")

    name_key = lambda m: m.name.lower()
    if sort == "day":
        items.sort(key=lambda m: (first_slot(m), name_key(m)))
    elif sort == "type":
        items.sort(key=lambda m: (m.meeting_type or "", name_key(m)))
    elif sort == "libraries":
        items.sort(key=lambda m: (len(m.libraries), name_key(m)))
    elif sort == "files":
        items.sort(key=lambda m: (files.get(m.id, 0), name_key(m)))
    else:
        items.sort(key=name_key)
    if direction == "desc":
        items.reverse()
    from ..timezone import now_local_naive

    today_dow = now_local_naive(_get_site_setting()).weekday()
    resp = current_app.make_response(
        render_template(
            "meetings.html",
            meetings=items,
            sort=sort,
            direction=direction,
            view=view,
            show=show,
            mtype=mtype,
            day=day,
            q=q,
            active_count=active_count,
            archived_count=archived_count,
            type_counts=type_counts,
            day_counts=day_counts,
            file_counts=files,
            today_dow=today_dow,
            runs={m.id: _schedule_runs(m.schedules, today_dow) for m in items},
        )
    )
    resp.set_cookie("view-meetings", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-meetings-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-meetings-dir", direction, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


def _apply_library_selections(m, form):
    ids = set(form.getlist("library_ids", type=int))
    # rebuild association rows
    m.library_assocs = []
    db.session.flush()
    selected_library_items = []
    public_library_items = []
    for lid in ids:
        lib = db.session.get(Library, lid)
        if not lib:
            continue
        mode = form.get(f"library_mode_{lid}", "all")
        if mode not in ("all", "granular"):
            mode = "all"
        # Whole-library Public toggle — only meaningful when mode='all',
        # but we capture it regardless so the value survives mode flips
        # without the admin having to re-tick the box.
        whole_public = form.get(f"library_public_{lid}") == "1"
        m.library_assocs.append(MeetingLibrary(library=lib, mode=mode, public_visible=whole_public))
        if mode == "granular":
            rids = form.getlist(f"library_readings_{lid}", type=int)
            if rids:
                selected_library_items.extend(
                    LibraryItem.query.filter(LibraryItem.id.in_(rids), LibraryItem.library_id == lid).all()
                )
        # Per-reading public-frontend visibility — only honoured when the
        # library is in granular mode. In 'all' mode the whole-library
        # flag above is the source of truth.
        if mode == "granular":
            prids = form.getlist(f"library_public_library_items_{lid}", type=int)
            if prids:
                public_library_items.extend(
                    LibraryItem.query.filter(LibraryItem.id.in_(prids), LibraryItem.library_id == lid).all()
                )
    m.selected_library_items = selected_library_items
    m.public_library_items = public_library_items


def _apply_meeting_form(m, form, schedules, files=None):
    # Capture the previous effective slug *before* mutating name/slug so
    # the history row can record the URL the public site used to serve.
    _prev_public_slug = m.public_slug if m.id else None

    m.name = form["name"].strip()
    m.description = form.get("description", "").strip()
    m.alert_message = form.get("alert_message", "").strip() or None
    m.public_alert_message = form.get("public_alert_message", "").strip() or None
    # Public-alert expiration. Only honored when the admin checks the
    # "Expires" toggle AND types a datetime; otherwise the column is
    # cleared so the alert sticks until manually edited. Blank message
    # + an expiry doesn't make sense, so wipe the expiry when the
    # message itself is gone.
    if not m.public_alert_message:
        m.public_alert_expires_at = None
    elif form.get("public_alert_expires_enabled") == "1":
        m.public_alert_expires_at = _parse_post_dt(form.get("public_alert_expires_at"))
    else:
        m.public_alert_expires_at = None

    # Slug edits are gated to admins + frontend editors. Non-editors'
    # form submissions can't change the slug, even by hand-crafting a
    # POST — we silently ignore the field for them.
    if current_user.is_authenticated and current_user.can_edit_frontend():
        m.slug = _normalize_slug(form.get("slug"))
    mtype = form.get("meeting_type", "in_person")
    if mtype not in MEETING_TYPES:
        mtype = "in_person"
    m.meeting_type = mtype
    m.show_otp = form.get("show_otp") == "1"
    loc_choice = form.get("location_choice", "").strip()
    custom = form.get("location_custom", "").strip()
    if loc_choice == "__custom__":
        m.location = custom
    elif loc_choice:
        m.location = loc_choice
    else:
        m.location = custom  # fallback
    m.location_notes = form.get("location_notes", "").strip() or None
    # Extended-content blocks — toggle + per-block title/body fields.
    # Walk `ext_block_present` markers in submission order so the JS-
    # added cards persist in the order the admin arranged them.
    m.extended_content_enabled = form.get("extended_content_enabled") == "1"
    ext_blocks = []
    for raw_idx in form.getlist("ext_block_present"):
        try:
            i = int(raw_idx)
        except (TypeError, ValueError):
            continue
        title = (form.get(f"ext_block_{i}_title") or "").strip()
        body = (form.get(f"ext_block_{i}_body") or "").strip()
        if not (title or body):
            continue
        ext_blocks.append({"title": title[:200], "body": body[:20000]})
    if ext_blocks:
        import json as _json_ext

        m.extended_blocks_json = _json_ext.dumps(ext_blocks)
    else:
        m.extended_blocks_json = None
    if mtype == "in_person":
        m.zoom_enabled = False
        m.zoom_meeting_id = ""
        m.zoom_passcode = ""
        m.zoom_opens_time = ""
        m.zoom_link = ""
        m.zoom_account_id = None
        m.gmeet_enabled = False
        m.gmeet_link = ""
        m.gmeet_meeting_id = ""
        m.gmeet_passcode = ""
        m.teams_enabled = False
        m.teams_link = ""
        m.teams_meeting_id = ""
        m.teams_passcode = ""
    else:
        # Field values are always read/stored regardless of the per-platform
        # enable toggle, so disabling a platform keeps its details for an
        # easy re-enable. Display is gated by the *_enabled flags everywhere.
        m.zoom_enabled = form.get("zoom_enabled") == "1"
        m.zoom_meeting_id = form.get("zoom_meeting_id", "").strip()
        m.zoom_passcode = form.get("zoom_passcode", "").strip()
        m.zoom_opens_time = form.get("zoom_opens_time", "").strip()
        m.zoom_link = sanitize_url(form.get("zoom_link")) or ""
        acct_raw = form.get("zoom_account_id", "")
        m.zoom_account_id = int(acct_raw) if acct_raw else None
        m.gmeet_enabled = form.get("gmeet_enabled") == "1"
        m.gmeet_link = sanitize_url(form.get("gmeet_link")) or ""
        m.gmeet_meeting_id = form.get("gmeet_meeting_id", "").strip()
        m.gmeet_passcode = form.get("gmeet_passcode", "").strip()
        m.teams_enabled = form.get("teams_enabled") == "1"
        m.teams_link = sanitize_url(form.get("teams_link")) or ""
        m.teams_meeting_id = form.get("teams_meeting_id", "").strip()
        m.teams_passcode = form.get("teams_passcode", "").strip()
    if files is not None:
        uploaded = files.get("logo")
        if uploaded and uploaded.filename:
            if m.logo_filename:
                _delete_upload(m.logo_filename)
            m.logo_filename, _ = _save_upload(uploaded)
    if form.get("remove_logo") == "1" and m.logo_filename:
        _delete_upload(m.logo_filename)
        m.logo_filename = None
    # Replace schedules
    for s in list(m.schedules):
        db.session.delete(s)
    for e in schedules:
        db.session.add(
            MeetingSchedule(
                meeting=m,
                day_of_week=e["day"],
                start_time=e["start_time"],
                duration_minutes=e["duration"],
                opens_time=e.get("opens_time"),
                zoom_account_id=e["zoom_account_id"],
            )
        )

    # Slug-change history. Only meaningful for existing meetings — new
    # ones have no "previous URL" to redirect from. Captures any change
    # to the effective public slug, whether it came from the explicit
    # ``slug`` field flipping or from the meeting being renamed (which
    # changes the auto-derived slug).
    if _prev_public_slug and _prev_public_slug != m.public_slug:
        _record_slug_change("meeting", m.id, _prev_public_slug, m.public_slug)


def _meeting_file_return(m, category):
    """Where a meeting file's add / edit / delete goes back to: the
    meeting editor's Files tab when it came from there (its forms send
    return_to=editor), otherwise the meeting's page at that category."""
    if request.form.get("return_to") == "editor":
        return url_for("main.meeting_edit", slug=m.public_slug) + "#files"
    return url_for("main.meeting_detail", slug=m.public_slug) + f"#{category}"


def _meeting_editor_context(meeting):
    """What meeting_edit.html needs besides the meeting itself."""
    return {
        "meeting": meeting,
        "zoom_accounts": ZoomAccount.query.order_by(ZoomAccount.name).all(),
        "locations": Location.query.order_by(Location.name).all(),
        "all_libraries": Library.query.order_by(Library.name).all(),
    }


@bp.route("/meetings/new", methods=["GET", "POST"])
@meeting_admin_required
def meeting_new():
    """The meeting editor for a new meeting (meeting_edit.html). Creating
    it lands on its own editor, where files can then be added."""
    if request.method == "GET":
        return render_template("meeting_edit.html", **_meeting_editor_context(None))
    schedules, err = _parse_schedule_form(request.form)
    if err:
        flash(err, "danger")
        return redirect(url_for("main.meeting_new"))
    name = (request.form.get("name") or "").strip()
    if not name:
        flash("Name is required", "danger")
        return redirect(url_for("main.meeting_new"))
    m = Meeting(name=name)
    _apply_meeting_form(m, request.form, schedules, request.files)
    if "library_ids" in request.form:
        db.session.add(m)
        db.session.flush()
        _apply_library_selections(m, request.form)
    db.session.add(m)
    db.session.commit()
    from .. import activity

    activity.log(
        "meeting.create", entity_type="meeting", entity_id=m.id, summary=f"Created meeting “{m.name}”"
    )
    flash("Meeting created", "success")
    return redirect(url_for("main.meeting_edit", slug=m.public_slug))


def _resolve_meeting_by_slug(slug):
    """Return the Meeting whose ``public_slug`` matches ``slug``, or
    ``None``. Mirrors ``_resolve_library_by_slug`` — case-insensitive
    on the URL side; first match wins on the rare collision."""
    target = (slug or "").lower()
    if not target:
        return None
    rows = Meeting.query.all()
    return next((m for m in rows if m.public_slug == target), None)


def _resolve_meeting_location(meeting, locations):
    """Match a meeting's free-text ``location`` string to a saved Location
    row and produce an "Open in Maps" URL.

    Tolerant of minor typos (e.g. "Triange Club" → "Triangle Club"): an
    exact normalized-name match wins; otherwise the closest name by
    difflib ratio above a high threshold (0.86) is accepted so a
    one-character slip still resolves while genuinely different names
    don't. Returns ``(location_record_or_None, maps_url_or_None)``."""
    import difflib
    from urllib.parse import quote_plus

    raw = (meeting.location or "").strip()
    if not raw:
        return None, None
    norm = raw.lower()
    record = next((l for l in locations if l.name and l.name.strip().lower() == norm), None)
    if record is None and locations:
        best, best_ratio = None, 0.0
        for l in locations:
            if not l.name:
                continue
            r = difflib.SequenceMatcher(None, norm, l.name.strip().lower()).ratio()
            if r > best_ratio:
                best, best_ratio = l, r
        if best_ratio >= 0.86:
            record = best
    # Maps URL: an explicit one on the record wins; otherwise build a
    # Google Maps search from the best address text available.
    if record and record.maps_url:
        maps_url = record.maps_url
    else:
        query = (" ".join([record.name or ""] + record.address_lines()) if record else raw).strip()
        maps_url = "https://www.google.com/maps/search/?api=1&query=" + quote_plus(query) if query else None
    return record, maps_url


@bp.route("/meetings/<slug>")
@login_required
def meeting_detail(slug):
    _expire_meeting_alerts()
    _apply_meeting_schedule_changes()
    m = _resolve_meeting_by_slug(slug) or abort(404)
    locations = Location.query.order_by(Location.name).all()
    location_record, location_maps_url = _resolve_meeting_location(m, locations)
    # Site policy: every signed-in role may host — the host-account
    # password and OTP surfaces render for viewers too.
    zoom_password = decrypt(m.zoom_account.password_enc) if m.zoom_account else ""
    otp_email = ZoomOtpEmail.query.first()
    from ..timezone import now_local_naive

    today_dow = now_local_naive(_get_site_setting()).weekday()  # 0 = Monday, as schedules
    return render_template(
        "meeting_detail.html",
        meeting=m,
        today_dow=today_dow,
        locations=locations,
        zoom_account_password=zoom_password,
        location_record=location_record,
        location_maps_url=location_maps_url,
        otp_email=otp_email,
    )


@bp.route("/meetings/<int:mid>")
@login_required
def meeting_detail_legacy(mid):
    """Legacy id-based URL — 301 to the slug equivalent so external
    bookmarks survive the rename."""
    m = db.session.get(Meeting, mid) or abort(404)
    return redirect(url_for("main.meeting_detail", slug=m.public_slug), code=301)


@bp.route("/meetings/<slug>/edit", methods=["GET", "POST"])
@editor_required
def meeting_edit(slug):
    """The meeting editor (meeting_edit.html). Its save bar posts here
    through fetch and gets JSON back; a plain form post redirects."""
    m = _resolve_meeting_by_slug(slug) or abort(404)
    if request.method == "GET":
        return render_template("meeting_edit.html", **_meeting_editor_context(m))
    wants_json = _post_save_wants_json()
    if not (request.form.get("name") or "").strip():
        flash("Name is required", "danger")
        if wants_json:
            return _editor_save_failed()
        return redirect(url_for("main.meeting_edit", slug=m.public_slug))
    schedules, err = _parse_schedule_form(request.form, meeting_id=m.id)
    if err:
        flash(err, "danger")
        if wants_json:
            return _editor_save_failed()
        return redirect(url_for("main.meeting_edit", slug=m.public_slug))
    _apply_meeting_form(m, request.form, schedules, request.files)
    if "library_ids" in request.form:
        _apply_library_selections(m, request.form)
    db.session.commit()
    from .. import activity

    activity.log(
        "meeting.update", entity_type="meeting", entity_id=m.id, summary=f"Updated meeting “{m.name}”"
    )
    flash("Meeting saved", "success")
    if wants_json:
        payload = _editor_save_payload(m.public_slug, m.slug)
        # A new name or URL moves the editor: the next save posts to the
        # new address, and the address bar follows.
        payload["form_action"] = url_for("main.meeting_edit", slug=m.public_slug)
        payload["page_url"] = payload["form_action"]
        payload["logo"] = (
            url_for("main.meeting_logo", mid=m.id, v=int(time.time())) if m.logo_filename else None
        )
        return jsonify(payload)
    return redirect(url_for("main.meeting_edit", slug=m.public_slug))


@bp.route("/meetings/<int:mid>.json")
@editor_required
def meeting_json(mid):
    """Asset endpoint — kept on the int:mid form because callers are
    JS fetches that already have the meeting id in hand. Editor-gated:
    the payload carries the Zoom passcode and account assignments."""
    m = db.session.get(Meeting, mid) or abort(404)
    return jsonify(
        {
            "id": m.id,
            "name": m.name,
            "description": m.description or "",
            "location": m.location or "",
            "zoom_meeting_id": m.zoom_meeting_id or "",
            "zoom_passcode": m.zoom_passcode or "",
            "zoom_opens_time": m.zoom_opens_time or "",
            "schedules": [
                {
                    "day": s.day_of_week,
                    "start_time": s.start_time,
                    "duration": s.duration_minutes,
                    "zoom_account_id": s.zoom_account_id,
                }
                for s in m.schedules
            ],
        }
    )


@bp.route("/meetings/<slug>/delete", methods=["POST"])
@meeting_admin_required
def meeting_delete(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    from .. import activity

    activity.log(
        "meeting.delete", entity_type="meeting", entity_id=m.id, summary=f"Deleted meeting “{m.name}”"
    )
    db.session.delete(m)
    db.session.commit()
    flash("Meeting deleted", "success")
    return redirect(url_for("main.meetings"))


@bp.route("/meetings/<slug>/archive", methods=["POST"])
@admin_required
def meeting_archive(slug):
    from datetime import datetime

    m = _resolve_meeting_by_slug(slug) or abort(404)
    m.archived_at = datetime.utcnow()
    db.session.commit()
    flash(f"Archived “{m.name}”", "success")
    return redirect(url_for("main.meetings"))


@bp.route("/meetings/<slug>/unarchive", methods=["POST"])
@admin_required
def meeting_unarchive(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    m.archived_at = None
    db.session.commit()
    flash(f"Restored “{m.name}”", "success")
    return redirect(url_for("main.meetings", show="archived"))


@bp.route("/meetings/<slug>/libraries", methods=["POST"])
@editor_required
def meeting_libraries(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    ids = request.form.getlist("library_ids", type=int)
    m.libraries = Library.query.filter(Library.id.in_(ids)).all() if ids else []
    db.session.commit()
    flash("Libraries updated for meeting", "success")
    return redirect(url_for("main.meeting_detail", slug=m.public_slug))


@bp.route("/meetings/<int:mid>/logo")
@login_required
def meeting_logo(mid):
    m = db.session.get(Meeting, mid) or abort(404)
    if not m.logo_filename:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], m.logo_filename)


# --- Files ---


@bp.route("/meetings/<slug>/files/new", methods=["GET", "POST"])
@editor_required
def file_new(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    category = request.values.get("category", "documents")
    if category not in FILE_CATEGORIES:
        category = "documents"
    if request.method == "POST":
        # public_visible is gated to admins + frontend editors. For other
        # users we ignore whatever the form says and force False on create.
        _public = request.form.get("public_visible") == "1" and current_user.can_edit_frontend()
        f = MeetingFile(
            meeting_id=m.id,
            category=category,
            title=request.form["title"].strip(),
            description=request.form.get("description", "").strip(),
            public_visible=_public,
        )
        if category in ("external_links", "videos"):
            f.url = request.form.get("url", "").strip()
        elif category in ("readings", "scripts"):
            f.body = request.form.get("body", "").strip()
            link = request.form.get("url", "").strip()
            if link:
                f.url = link
            _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
        else:
            _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
            link = request.form.get("url", "").strip()
            if link:
                f.url = link
        db.session.add(f)
        db.session.commit()
        flash("File added", "success")
        return redirect(_meeting_file_return(m, category))
    return render_template("file_form.html", meeting=m, category=category, file=None)


@bp.route("/files/<int:fid>/edit", methods=["GET", "POST"])
@editor_required
def file_edit(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if request.method == "POST":
        f.title = request.form["title"].strip()
        f.description = request.form.get("description", "").strip()
        f.url = request.form.get("url", "").strip() or None
        # Only admins + frontend editors may flip the public_visible flag —
        # other users' toggle in the UI is disabled, but we also enforce
        # server-side so a hand-crafted POST can't sneak through.
        if current_user.can_edit_frontend():
            f.public_visible = request.form.get("public_visible") == "1"
        if f.category in ("readings", "scripts"):
            f.body = request.form.get("body", "").strip()
        _apply_file_upload(f, request.files.get("file"), request.form.get("media_id"))
        db.session.commit()
        flash("File updated", "success")
        return redirect(_meeting_file_return(f.meeting, f.category))
    return render_template("file_form.html", meeting=f.meeting, category=f.category, file=f)


@bp.route("/files/<int:fid>/public-toggle", methods=["POST"])
@editor_required
def file_public_toggle(fid):
    """Inline toggle for ``MeetingFile.public_visible`` from the meeting
    edit modal's file list. Reads ``public_visible=1|0`` from form data
    and returns JSON so the row can flip without closing the modal.

    Public visibility is gated to admins + frontend editors. Regular
    editors can land on this endpoint (the file list is shown to them)
    but can't actually flip the flag — return 403 instead of silently
    succeeding so the UI rolls back."""
    if not current_user.can_edit_frontend():
        abort(403)
    f = db.session.get(MeetingFile, fid) or abort(404)
    f.public_visible = request.form.get("public_visible") == "1"
    db.session.commit()
    return jsonify({"ok": True, "public_visible": f.public_visible})


@bp.route("/meetings/<slug>/files/reorder", methods=["POST"])
@editor_required
def meeting_files_reorder(slug):
    m = _resolve_meeting_by_slug(slug) or abort(404)
    data = request.get_json(silent=True) or {}
    category = (data.get("category") or "").strip()
    ids = data.get("order") or []
    if not category or not isinstance(ids, list):
        return jsonify({"error": "invalid"}), 400
    items = {f.id: f for f in m.files.filter_by(category=category).all()}
    for pos, fid in enumerate(ids):
        try:
            fid = int(fid)
        except (TypeError, ValueError):
            continue
        f = items.get(fid)
        if f is not None:
            f.position = pos
    db.session.commit()
    return jsonify({"ok": True})


@bp.route("/files/<int:fid>/delete", methods=["POST"])
@editor_required
def file_delete(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    parent_slug = f.meeting.public_slug
    cat = f.category
    title = f.title
    from .. import activity, trash

    trash.soft_delete_meeting_file(f, current_user.id)
    activity.log(
        "file.delete",
        entity_type="meeting_file",
        entity_id=fid,
        summary=f"Deleted meeting attachment “{title}” (recoverable for {trash.RETENTION_DAYS} days)",
    )
    flash("File moved to the Delete Log — restorable for 30 days.", "success")
    if request.form.get("return_to") == "editor":
        return redirect(url_for("main.meeting_edit", slug=parent_slug) + "#files")
    return redirect(url_for("main.meeting_detail", slug=parent_slug) + f"#{cat}")


@bp.route("/files/<int:fid>/view")
@login_required
def file_view(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if f.category in ("readings", "scripts") and f.body:
        return render_template(
            "reading_view.html",
            title=f.title,
            body=f.body,
            back_url=url_for("main.meeting_detail", slug=f.meeting.public_slug),
        )
    if f.url:
        # External-link rows redirect by design, but only to URL schemes
        # a link may legitimately carry — a stored javascript:/data: URI
        # must not become a live redirect.
        from ..safeurl import sanitize_url

        dest = sanitize_url(f.url)
        if not dest or dest.startswith("#"):
            abort(404)
        return redirect(dest)
    if f.stored_filename:
        return redirect(url_for("main.file_download", fid=fid))
    abort(404)


@bp.route("/files/<int:fid>/download")
@login_required
def file_download(fid):
    f = db.session.get(MeetingFile, fid) or abort(404)
    if not f.stored_filename:
        abort(404)
    return send_from_directory(
        current_app.config["UPLOAD_FOLDER"],
        f.stored_filename,
        as_attachment=False,
        download_name=f.original_filename or f.stored_filename,
    )
