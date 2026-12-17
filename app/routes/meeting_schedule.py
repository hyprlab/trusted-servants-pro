# SPDX-License-Identifier: AGPL-3.0-or-later
"""Meeting schedules: parsing the schedule form, conflict checks, and the
dated schedule changes and alerts a meeting carries."""

from datetime import datetime

from flask import abort, jsonify, request
from flask_login import current_user

from ..models import DAYS_OF_WEEK, Meeting, MeetingSchedule, MeetingScheduleChange, ZoomAccount, db
from .core import _get_site_setting, bp, editor_required


def _parse_schedule_form(form, meeting_id=None):
    """Return (list[dict], error_str|None). Each dict: day, start_time, duration, opens_time, zoom_account_id."""
    mtype = form.get("meeting_type", "in_person")
    days = form.getlist("schedule_day", type=int)
    times = form.getlist("schedule_time")
    end_times = form.getlist("schedule_end")
    opens_times = form.getlist("schedule_opens")
    meeting_acct_raw = form.get("zoom_account_id", "")
    meeting_acct = int(meeting_acct_raw) if meeting_acct_raw else None
    if mtype == "in_person":
        meeting_acct = None
    out = []
    for i, day in enumerate(days):
        t = (times[i] if i < len(times) else "").strip()
        if not t:
            continue
        end_t = (end_times[i] if i < len(end_times) else "").strip()
        if end_t:
            sh, sm = t.split(":")
            eh, em = end_t.split(":")
            start_min = int(sh) * 60 + int(sm)
            end_min = int(eh) * 60 + int(em)
            if end_min <= start_min:
                end_min += 24 * 60
            dur = end_min - start_min
        else:
            dur = 60
        opens_t = (opens_times[i] if i < len(opens_times) else "").strip() or None
        if mtype == "in_person":
            opens_t = None
        out.append(
            {
                "day": int(day),
                "start_time": t,
                "duration": int(dur or 60),
                "opens_time": opens_t,
                "zoom_account_id": meeting_acct,
            }
        )
    # Validate conflicts on zoom account assignments
    err = _check_schedule_conflicts(out, exclude_meeting_id=meeting_id)
    return out, err


def _check_schedule_conflicts(entries, exclude_meeting_id=None):
    existing = MeetingSchedule.query.filter(MeetingSchedule.zoom_account_id.isnot(None))
    if exclude_meeting_id is not None:
        existing = existing.filter(MeetingSchedule.meeting_id != exclude_meeting_id)
    existing = existing.all()
    for e in entries:
        if not e["zoom_account_id"]:
            continue
        h, m = e["start_time"].split(":")
        start = int(h) * 60 + int(m)
        end = start + int(e["duration"])
        for s in existing:
            if s.zoom_account_id != e["zoom_account_id"]:
                continue
            if s.day_of_week != e["day"]:
                continue
            if s.start_minutes() < end and s.end_minutes() > start:
                acct = db.session.get(ZoomAccount, s.zoom_account_id)
                return (
                    f"Zoom account '{acct.name if acct else '?'}' is already booked on "
                    f"{DAYS_OF_WEEK[s.day_of_week]} {s.start_time} "
                    f"({s.meeting.name})."
                )
        # also check within the submitted batch
        for f in entries:
            if f is e:
                continue
            if f["zoom_account_id"] != e["zoom_account_id"]:
                continue
            if f["day"] != e["day"]:
                continue
            fh, fm = f["start_time"].split(":")
            fstart = int(fh) * 60 + int(fm)
            fend = fstart + int(f["duration"])
            if fstart < end and fend > start:
                return "Two schedule entries use the same Zoom account at overlapping times."
    return None


def _apply_meeting_schedule_changes():
    """Idempotent sweep that activates any pending schedule swaps that
    have reached their ``effective_date``. For each matching
    ``MeetingScheduleChange`` row:

      1. Delete the parent meeting's existing ``MeetingSchedule``
         rows.
      2. Materialise new ``MeetingSchedule`` rows from
         ``schedules_json``.
      3. Delete the change row itself.

    The "effective" comparison uses the *site-local* date — same
    convention the admin types when scheduling the change — so a
    change set for "Aug 15" goes live at the start of Aug 15 in the
    fellowship's timezone regardless of where the server lives.

    Safe to call on every meeting-related request; the query is a
    cheap index lookup and exits without writes when nothing's due."""
    import json as _json

    from ..timezone import now_local_naive

    today = now_local_naive(_get_site_setting()).date()
    due = MeetingScheduleChange.query.filter(MeetingScheduleChange.effective_date <= today).all()
    if not due:
        return
    changed = False
    for chg in due:
        m = chg.meeting
        if m is None:
            # Orphaned (parent meeting was deleted before activation).
            db.session.delete(chg)
            changed = True
            continue
        try:
            entries = _json.loads(chg.schedules_json or "[]")
        except (ValueError, TypeError):
            entries = []
        # Wipe the current schedule set and rebuild from the stored
        # change payload. Loaded as MeetingSchedule rows (not raw SQL
        # delete) so SQLAlchemy's cascade + identity-map stays
        # consistent for any code still holding references.
        for s in list(m.schedules):
            db.session.delete(s)
        for e in entries:
            if not isinstance(e, dict):
                continue
            day = e.get("day")
            start_time = (e.get("start_time") or "").strip()
            if day is None or not start_time:
                continue
            duration = e.get("duration") or 60
            opens_time = e.get("opens_time") or None
            zacct = e.get("zoom_account_id")
            db.session.add(
                MeetingSchedule(
                    meeting_id=m.id,
                    day_of_week=int(day),
                    start_time=start_time,
                    duration_minutes=int(duration),
                    opens_time=opens_time,
                    zoom_account_id=zacct if zacct else None,
                )
            )
        db.session.delete(chg)
        changed = True
    if changed:
        try:
            db.session.commit()
        except Exception:  # noqa: BLE001
            db.session.rollback()


def _expire_meeting_alerts():
    """Idempotent sweep that clears any expired public alert messages
    on Meeting rows. When ``public_alert_expires_at`` is set and has
    passed in the site's local timezone, the message AND the expiry
    are both wiped so the alert disappears from public AND admin
    views without an admin having to clean it up. Safe to call on
    every request that surfaces meeting alerts."""
    from ..timezone import now_local_naive

    cutoff = now_local_naive(_get_site_setting())
    q = Meeting.query.filter(
        Meeting.public_alert_expires_at.isnot(None), Meeting.public_alert_expires_at <= cutoff
    )
    changed = False
    for m in q.all():
        m.public_alert_message = None
        m.public_alert_expires_at = None
        changed = True
    if changed:
        try:
            db.session.commit()
        except Exception:  # noqa: BLE001
            db.session.rollback()


@bp.app_template_filter("serialize_schedule_change")
def _serialize_schedule_change(chg):
    """JSON shape the meeting modal's Scheduled-changes editor renders
    from. Entries gain an ``end_time`` (derived from start + duration)
    so the editor can refill its Start / End inputs when the admin
    edits a queued change."""
    import json as _json

    try:
        raw = _json.loads(chg.schedules_json or "[]")
    except (TypeError, ValueError):
        raw = []
    entries = []
    for e in raw if isinstance(raw, list) else []:
        start = (e.get("start_time") or "").strip()
        end = ""
        try:
            h, m = start.split(":")
            total = (int(h) * 60 + int(m) + int(e.get("duration") or 60)) % (24 * 60)
            end = f"{total // 60:02d}:{total % 60:02d}"
        except (ValueError, TypeError):
            pass
        entries.append(
            {
                "day": e.get("day"),
                "start_time": start,
                "end_time": end,
                "duration": e.get("duration"),
                "opens_time": e.get("opens_time") or "",
            }
        )
    return {
        "id": chg.id,
        "effective_date": chg.effective_date.isoformat() if chg.effective_date else "",
        "note": chg.note or "",
        "entries": entries,
    }


@bp.route("/meetings/<int:mid>/schedule-changes/sync", methods=["POST"])
@editor_required
def meeting_schedule_changes_sync(mid):
    """Commit the meeting modal's staged Scheduled-changes edits in one
    go, alongside the modal's main Save.

    JSON body::

        {"meeting_type": "...", "zoom_account_id": "..." | "",
         "upserts": [{"id": int | null, "effective_date": "YYYY-MM-DD",
                      "note": str,
                      "entries": [{"day", "start_time", "end_time",
                                   "opens_time"}]}],
         "deletes": [int, ...]}

    ``meeting_type`` / ``zoom_account_id`` come from the modal as
    currently edited (not the stored row) so a change queued in the
    same Save as a type switch validates against the new type. Every
    upsert runs through ``_parse_schedule_form`` like the live
    schedule does. All-or-nothing: the first bad entry rolls the whole
    batch back and comes back as ``{"ok": false, "error": …}``. On
    success, returns the meeting's full pending list."""
    import json as _json

    from werkzeug.datastructures import MultiDict

    m = db.session.get(Meeting, mid) or abort(404)
    payload = request.get_json(silent=True) or {}
    upserts = payload.get("upserts") or []
    deletes = payload.get("deletes") or []
    if not isinstance(upserts, list) or not isinstance(deletes, list):
        return jsonify(ok=False, error="Malformed schedule-change payload."), 400
    mtype = payload.get("meeting_type") or m.meeting_type or "in_person"
    acct = payload.get("zoom_account_id")
    if acct is None:
        acct = str(m.zoom_account_id) if m.zoom_account_id else ""

    def _fail(msg):
        db.session.rollback()
        return jsonify(ok=False, error=msg), 400

    def _own(cid):
        try:
            chg = db.session.get(MeetingScheduleChange, int(cid))
        except (TypeError, ValueError):
            return None
        return chg if chg and chg.meeting_id == m.id else None

    created = updated = removed = 0
    for cid in deletes:
        chg = _own(cid)
        if chg:
            db.session.delete(chg)
            removed += 1
    for up in upserts:
        if not isinstance(up, dict):
            return _fail("Malformed schedule-change payload.")
        try:
            eff_date = datetime.strptime((up.get("effective_date") or "").strip(), "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return _fail("Pick a valid effective date for each scheduled change.")
        sub_form = MultiDict()
        sub_form["meeting_type"] = mtype
        sub_form["zoom_account_id"] = str(acct or "")
        for e in up.get("entries") or []:
            if not isinstance(e, dict):
                continue
            sub_form.add("schedule_day", str(e.get("day", "")))
            sub_form.add("schedule_time", (e.get("start_time") or "").strip())
            sub_form.add("schedule_end", (e.get("end_time") or "").strip())
            sub_form.add("schedule_opens", (e.get("opens_time") or "").strip())
        try:
            entries, err = _parse_schedule_form(sub_form, meeting_id=m.id)
        except (TypeError, ValueError):
            return _fail("One of the scheduled-change times isn't valid.")
        when = eff_date.strftime("%b %-d, %Y")
        if err:
            return _fail(f"Change effective {when}: {err}")
        if not entries:
            return _fail(f"Change effective {when}: add at least one day + start time.")
        note = (up.get("note") or "").strip()[:500] or None
        chg = _own(up["id"]) if up.get("id") else None
        if up.get("id") and not chg:
            return _fail("That scheduled change no longer exists — reopen the meeting and try again.")
        if chg is None:
            chg = MeetingScheduleChange(
                meeting_id=m.id,
                created_by=current_user.id if current_user.is_authenticated else None,
            )
            db.session.add(chg)
            created += 1
        else:
            updated += 1
        chg.effective_date = eff_date
        chg.note = note
        chg.schedules_json = _json.dumps(entries)
    db.session.commit()
    from .. import activity

    for verb, n in (("create", created), ("update", updated), ("delete", removed)):
        if n:
            label = {"create": "Queued", "update": "Updated", "delete": "Cancelled"}[verb]
            activity.log(
                f"meeting.schedule_change.{verb}",
                entity_type="meeting",
                entity_id=m.id,
                summary=f"{label} {n} scheduled change{'s' if n != 1 else ''} for “{m.name}”",
            )
    db.session.refresh(m)
    return jsonify(ok=True, changes=[_serialize_schedule_change(c) for c in m.schedule_changes])
