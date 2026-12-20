# SPDX-License-Identifier: AGPL-3.0-or-later
"""Form submissions: the inbox, detail, archive, delete, bulk actions and
CSV export, and the custom form list actions."""

import re
from datetime import UTC, datetime

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import CustomForm, FormSubmission, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .form_fields import _load_form_fields


def _summarise_form_submission(sub):
    """Build a per-row preview dict for the Form Submissions list.

    Walks the parent CustomForm's blocks_json to find the right fields
    by type + name heuristics (rather than guessing from the payload
    alone, which has snake_case field-names not labels). Returns:

      display_name — best guess at the submitter (name-type fields,
                     then email local-part, then "Anonymous"). Drives
                     the row's avatar initial + bold title.
      email        — the first email-field value, when present;
                     surfaces as a click-to-mail mailto link.
      phone        — first phone-field value, used as secondary contact.
      headline     — a short snippet from a subject / message / textarea
                     field. Long values are trimmed to ~140 chars.
      field_count  — how many fields the submitter actually answered
                     (non-empty values), used for the "N fields" badge.
      file_count   — number of file attachments (drives the paperclip
                     pill).
    """
    import json as _json

    try:
        payload = _json.loads(sub.payload_json or "{}")
    except (ValueError, TypeError):
        payload = {}
    fvals = payload.get("fields") or {}
    files = payload.get("files") or {}

    cf = sub.form
    blocks = []
    if cf and cf.blocks_json:
        try:
            blocks = _json.loads(cf.blocks_json)
        except (ValueError, TypeError):
            blocks = []
    if not isinstance(blocks, list):
        blocks = []

    # Heuristic match on the field NAME (which is auto-derived from
    # the operator's label via _name_from_label, so "Your Name" →
    # "your_name", "Full name" → "full_name", etc.). Compose a list of
    # name substrings to look for in priority order.
    NAME_HINTS = ("full_name", "your_name", "submitter_name", "name", "contact_name")
    PHONE_HINTS = ("phone", "tel", "mobile")
    SUBJECT_HINTS = ("subject", "title", "topic")
    BODY_HINTS = ("message", "comments", "body", "details", "description", "notes")

    def _first_by(types=None, name_hints=()):
        """First field in declared order whose type is in ``types`` (when set)
        and whose name CONTAINS one of ``name_hints`` (when set). Returns
        the (block, value) pair, or (None, None)."""
        for block in blocks:
            if not isinstance(block, dict):
                continue
            bn = (block.get("name") or "").lower()
            if not bn:
                continue
            if types and block.get("type") not in types:
                continue
            if name_hints and not any(h in bn for h in name_hints):
                continue
            val = fvals.get(bn)
            if val:
                return block, val
        return None, None

    # display_name resolution order:
    # 1. a composite "name" field (first+last, stored joined) — the most
    #    authoritative submitter name when the operator added one
    # 2. text field with "name" in the slug
    # 3. local part of any email field
    # 4. "Anonymous"
    _, name_val = _first_by(types={"name"})
    if not name_val:
        _, name_val = _first_by(types={"text"}, name_hints=NAME_HINTS)
    _, email_val = _first_by(types={"email"})
    _, phone_val = _first_by(types={"text", "phone"}, name_hints=PHONE_HINTS)

    if name_val:
        display_name = str(name_val).strip()
    elif email_val:
        display_name = str(email_val).split("@", 1)[0]
    else:
        display_name = "Anonymous"

    # headline: prefer subject-like field, then textarea body-like field,
    # then any textarea.
    _, headline = _first_by(types={"text", "textarea"}, name_hints=SUBJECT_HINTS)
    if not headline:
        _, headline = _first_by(types={"textarea"}, name_hints=BODY_HINTS)
    if not headline:
        _, headline = _first_by(types={"textarea"})
    if headline:
        headline = str(headline).strip().replace("\n", " ")
        if len(headline) > 140:
            headline = headline[:137].rstrip() + "…"

    # Field count: count non-empty payload values, including
    # checkbox arrays (one entry is "answered", empty arrays aren't).
    answered = 0
    for v in fvals.values():
        if v is None:
            continue
        if isinstance(v, (list, tuple)):
            if v:
                answered += 1
        elif str(v).strip():
            answered += 1

    return {
        "display_name": display_name,
        "email": str(email_val).strip() if email_val else None,
        "phone": str(phone_val).strip() if phone_val else None,
        "headline": headline,
        "field_count": answered,
        "file_count": len(files),
    }


def _accessible_forms(user):
    """CustomForms whose submissions ``user`` may manage, by title. Admins
    → every form; other roles → only forms whose ``submission_roles_csv``
    grants their role. Mirrors the sidebar "Forms" list."""
    forms = CustomForm.query.order_by(CustomForm.title).all()
    if user.is_admin():
        return forms
    return [f for f in forms if user.role in f.submission_role_set()]


def _form_access_or_403(form):
    """Abort 403 unless the current user may manage ``form``'s submissions."""
    if not form or not current_user.can_access_form_submissions(form):
        abort(403)


def _submission_payload(sub):
    import json as _json

    try:
        data = _json.loads(sub.payload_json or "{}")
    except (ValueError, TypeError):
        data = {}
    return {"fields": data.get("fields") or {}, "files": data.get("files") or {}}


def _submission_text(payload):
    """Every answer in a submission as one lowercase string, for search."""
    parts = []
    for v in (payload.get("fields") or {}).values():
        parts.extend(v if isinstance(v, list) else [v])
    return " ".join(str(p) for p in parts if p is not None).lower()


@bp.route("/frontend/forms/submissions")
@login_required
def frontend_form_submissions():
    """A form's submissions in the File Browser layout: search over the
    answers (live), Inbox / New / Archived with counts, sort, List or
    Grid, bulk actions, and the CSV download. Access is per form: admins
    see every form, other roles the forms whose ``submission_roles_csv``
    grants their role. Scoped to one form (``?form=<id>``); a missing or
    inaccessible id lands on the first form the user can reach. Each
    submission opens on its own page."""
    accessible = _accessible_forms(current_user)
    if not accessible:
        abort(403)
    show = (
        request.args.get("show") or ("archived" if request.args.get("archived") == "1" else "inbox")
    ).strip()
    if show not in ("inbox", "new", "archived"):
        show = "inbox"
    form_id_raw = (request.args.get("form") or "").strip()
    form_id = int(form_id_raw) if form_id_raw.isdigit() else None
    cf = next((f for f in accessible if f.id == form_id), None)
    if cf is None:
        return redirect(
            url_for(
                "main.frontend_form_submissions",
                form=accessible[0].id,
                show=show if show != "inbox" else None,
            )
        )
    sort = (request.args.get("sort") or request.cookies.get("view-subs-sort") or "received_desc").strip()
    view = request.args.get("view") or request.cookies.get("view-subs") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    rows = (
        FormSubmission.query.filter_by(form_id=cf.id)
        .order_by(FormSubmission.created_at.desc(), FormSubmission.id.desc())
        .all()
    )
    payloads = {sub.id: _submission_payload(sub) for sub in rows}
    if q_text:
        needle = q_text.lower()
        rows = [r for r in rows if needle in _submission_text(payloads[r.id]) or needle in (r.ip or "")]

    def in_show(r, k):
        if k == "archived":
            return r.is_archived
        if k == "new":
            return not r.is_archived and not r.is_seen
        return not r.is_archived

    show_counts = {k: sum(1 for r in rows if in_show(r, k)) for k in ("inbox", "new", "archived")}
    submissions = [r for r in rows if in_show(r, show)]
    previews = {sub.id: _summarise_form_submission(sub) for sub in submissions}
    if sort == "received_asc":
        submissions.reverse()
    elif sort in ("name_asc", "name_desc"):
        submissions.sort(
            key=lambda r: (previews[r.id].get("display_name") or "").lower(), reverse=sort == "name_desc"
        )
    else:
        sort = "received_desc"
    resp = current_app.make_response(
        render_template(
            "frontend_form_submissions.html",
            submissions=submissions,
            previews=previews,
            forms=accessible,
            selected_form=cf,
            selected_form_id=cf.id,
            show=show,
            sort=sort,
            view=view,
            q=q_text,
            show_counts=show_counts,
            can_edit_form=current_user.is_admin(),
        )
    )
    resp.set_cookie("view-subs", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-subs-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


@bp.route("/frontend/forms/submissions/<int:sub_id>")
@login_required
def frontend_form_submission_detail(sub_id):
    """One submission on its own page: each answer under the field label
    from the form's blocks_json (the labels are what the operator wrote;
    the submitter never saw the raw field names). Opening it marks it
    seen, which clears it from the form's "new" count."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    cf = sub.form
    _form_access_or_403(cf)
    if not sub.is_seen:
        sub.is_seen = True
        sub.seen_at = datetime.utcnow()
        db.session.commit()
    fields = _load_form_fields(cf) if cf else []
    label_for = {f["name"]: f["label"] for f in fields if isinstance(f, dict) and "name" in f}
    payload = _submission_payload(sub)
    summary = _summarise_form_submission(sub) if cf else None
    return render_template(
        "frontend_form_submission_detail.html",
        sub=sub,
        cf=cf,
        fields=fields,
        payload=payload,
        label_for=label_for,
        summary=summary,
    )


def _submission_back(sub_id, form_id, leave=False):
    """Where a submission action returns: the page it came from, except
    the submission's own page when the action means leaving it
    (``leave``: deleted, or marked unread, which opening would undo)."""
    ref = _safe_referrer()
    on_page = bool(ref and re.search(r"/frontend/forms/submissions/%d(?:[/?#]|$)" % sub_id, ref))
    if ref and not (leave and on_page):
        return redirect(ref)
    return redirect(url_for("main.frontend_form_submissions", form=form_id))


@bp.route("/frontend/forms/submissions/<int:sub_id>/delete", methods=["POST"])
@login_required
def frontend_form_submission_delete(sub_id):
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    form_id = sub.form_id
    db.session.delete(sub)
    db.session.commit()
    flash("Submission deleted.", "success")
    return _submission_back(sub_id, form_id, leave=True)


@bp.route("/frontend/forms/submissions/<int:sub_id>/archive", methods=["POST"])
@login_required
def frontend_form_submission_archive(sub_id):
    """Archive (or, with ``target=0``, restore) one submission."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    restore = request.form.get("target") == "0"
    sub.is_archived = not restore
    sub.archived_at = None if restore else datetime.utcnow()
    db.session.commit()
    flash("Submission restored." if restore else "Submission archived.", "success")
    return _submission_back(sub_id, sub.form_id)


@bp.route("/frontend/forms/submissions/<int:sub_id>/seen", methods=["POST"])
@login_required
def frontend_form_submission_seen(sub_id):
    """Mark one submission read (seen) or, with ``target=0``, unread."""
    sub = db.session.get(FormSubmission, sub_id) or abort(404)
    _form_access_or_403(sub.form)
    unread = request.form.get("target") == "0"
    sub.is_seen = not unread
    sub.seen_at = None if unread else datetime.utcnow()
    db.session.commit()
    return _submission_back(sub_id, sub.form_id, leave=unread)


@bp.route("/frontend/forms/submissions/bulk", methods=["POST"])
@login_required
def frontend_form_submissions_bulk():
    """Archive, restore, mark read or unread, or delete the ticked
    submissions. Rows on a form the user can't manage are skipped, so a
    crafted POST can't reach another form's submissions."""
    action = request.form.get("action")
    ids = [int(i) for i in request.form.getlist("ids") if str(i).isdigit()]
    subs = [
        s
        for s in (FormSubmission.query.filter(FormSubmission.id.in_(ids)).all() if ids else [])
        if current_user.can_access_form_submissions(s.form)
    ]
    now = datetime.utcnow()
    for sub in subs:
        if action == "archive":
            sub.is_archived, sub.archived_at = True, now
        elif action == "restore":
            sub.is_archived, sub.archived_at = False, None
        elif action == "read":
            sub.is_seen, sub.seen_at = True, now
        elif action == "unread":
            sub.is_seen, sub.seen_at = False, None
        elif action == "delete":
            db.session.delete(sub)
    db.session.commit()
    verb = {
        "archive": "Archived",
        "restore": "Restored",
        "read": "Marked read",
        "unread": "Marked unread",
        "delete": "Deleted",
    }.get(action)
    if verb and subs:
        flash(f"{verb}: {len(subs)} submission{'' if len(subs) == 1 else 's'}.", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_form_submissions"))


def _csv_cell(value):
    """Neutralise spreadsheet formula injection in CSV exports: a cell
    beginning with =, +, -, @ (or a stray tab/CR) executes as a formula
    when the file is opened in Excel/Sheets, so visitor-supplied text
    gets a leading apostrophe (rendered as literal text, formula dead)."""
    s = "" if value is None else str(value)
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@bp.route("/frontend/forms/submissions/export.csv")
@login_required
def frontend_form_submissions_csv():
    """Download one form's submissions as CSV. Columns are the form's
    fields (by label), in builder order, preceded by Submitted + IP.
    Respects the active/archived tab so the export matches the view.
    Available to any role that may manage the form's submissions."""
    import csv as _csv
    import json as _json
    from io import StringIO

    from flask import make_response

    from ..timezone import site_timezone

    form_id_raw = (request.args.get("form") or "").strip()
    if not form_id_raw.isdigit():
        flash("Pick a form from the dropdown before exporting to CSV.", "danger")
        return redirect(url_for("main.frontend_form_submissions"))
    cf = db.session.get(CustomForm, int(form_id_raw)) or abort(404)
    _form_access_or_403(cf)
    show_archived = request.args.get("archived") == "1"
    subs = (
        FormSubmission.query.filter_by(form_id=cf.id, is_archived=show_archived)
        .order_by(FormSubmission.created_at.desc())
        .all()
    )
    fields = _load_form_fields(cf)

    zone = site_timezone(_get_site_setting())

    def _local(dt):
        if not dt:
            return ""
        return dt.replace(tzinfo=UTC).astimezone(zone).strftime("%Y-%m-%d %H:%M %Z")

    buf = StringIO()
    w = _csv.writer(buf)
    w.writerow(["Submitted", "IP"] + [f.get("label") or f.get("name") for f in fields])
    for s in subs:
        try:
            payload = _json.loads(s.payload_json or "{}")
        except (ValueError, TypeError):
            payload = {}
        fvals = payload.get("fields") or {}
        files = payload.get("files") or {}
        row = [_local(s.created_at), s.ip or ""]
        for f in fields:
            name, ftype = f.get("name"), f.get("type")
            if ftype == "file":
                info = files.get(name) or {}
                row.append(_csv_cell(info.get("original") or ""))
            else:
                v = fvals.get(name)
                if isinstance(v, (list, tuple)):
                    v = "; ".join(str(x) for x in v)
                row.append(_csv_cell(v))
        w.writerow(row)

    resp = make_response(buf.getvalue())
    resp.headers["Content-Type"] = "text/csv; charset=utf-8"
    suffix = "-archived" if show_archived else ""
    filename = f"{cf.slug}-submissions{suffix}-{datetime.utcnow():%Y%m%d}.csv"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    resp.headers["Cache-Control"] = "no-store"
    return resp


@bp.route("/frontend/forms/custom/<int:form_id>/delete", methods=["POST"])
@admin_required
def frontend_custom_form_delete(form_id):
    cf = db.session.get(CustomForm, form_id) or abort(404)
    title = cf.title
    db.session.delete(cf)
    db.session.commit()
    flash(f"Form '{title}' deleted.", "success")
    return redirect(url_for("main.frontend_forms"))


@bp.route("/frontend/forms/custom/<int:form_id>/toggle", methods=["POST"])
@admin_required
def frontend_custom_form_toggle(form_id):
    """Inline enable/disable switch for a custom form on the Forms list.
    JSON in / JSON out so the per-row toggle can fire-and-forget — mirrors
    ``frontend_form_toggle`` for the registered built-in forms."""
    cf = db.session.get(CustomForm, form_id) or abort(404)
    payload = request.get_json(silent=True) or {}
    cf.enabled = bool(payload.get("enabled"))
    db.session.commit()
    return jsonify(id=cf.id, enabled=cf.enabled)


@bp.route("/frontend/forms/custom/bulk-delete", methods=["POST"])
@admin_required
def frontend_custom_forms_bulk_delete():
    """Delete several custom forms at once (the multi-select on the Forms
    page). Each form's submissions cascade away via the CustomForm →
    FormSubmission ``delete-orphan`` relationship, same as the single
    delete. Ids that no longer exist are simply skipped."""
    ids = set(request.form.getlist("form_ids", type=int))
    if not ids:
        flash("Pick at least one form to delete.", "danger")
        return redirect(url_for("main.frontend_forms"))
    forms = CustomForm.query.filter(CustomForm.id.in_(ids)).all()
    deleted = 0
    for cf in forms:
        db.session.delete(cf)
        deleted += 1
    db.session.commit()
    if deleted:
        flash(f"Deleted {deleted} form{'' if deleted == 1 else 's'}.", "success")
    else:
        flash("No matching forms found.", "warning")
    return redirect(url_for("main.frontend_forms"))


@bp.route("/frontend/forms/<key>/toggle", methods=["POST"])
@admin_required
def frontend_form_toggle(key):
    """Inline enable/disable toggle for a registered form. Posts JSON
    in / returns JSON out so the Forms admin's per-row switch can
    fire-and-forget. The form's registry entry must declare an
    ``enabled_setting`` column for this to be meaningful — without
    one we 404 since there's nothing to flip."""
    from ..forms_registry import form_by_key

    entry = form_by_key(key)
    if entry is None or not entry.get("enabled_setting"):
        abort(404)
    payload = request.get_json(silent=True) or {}
    s = _get_site_setting()
    enabled = bool(payload.get("enabled"))
    setattr(s, entry["enabled_setting"], enabled)
    db.session.commit()
    return jsonify(key=key, enabled=enabled)
