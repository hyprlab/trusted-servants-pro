# SPDX-License-Identifier: AGPL-3.0-or-later
"""Zoom accounts and their weekly calendar, the OTP email inbox, and the
Zoom tech page."""

import json

from flask import abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..crypto import decrypt, encrypt
from ..models import Meeting, MeetingSchedule, ZoomAccount, ZoomOtpEmail, db
from .core import _get_site_setting, _require_module_role, _safe_referrer, admin_required, bp
from .editor_save import _editor_save_failed, _editor_save_payload, _post_save_wants_json


def _get_otp_email():
    otp = ZoomOtpEmail.query.first()
    if not otp:
        otp = ZoomOtpEmail()
        db.session.add(otp)
        db.session.commit()
    return otp


# --- Zoom Accounts ---


def _zoom_busy(s):
    """When a meeting time holds its Zoom account, in minutes from
    midnight: from when the room opens (``opens_time``, else the start)
    to the end, cut at midnight."""
    start = s.start_minutes()
    if s.opens_time:
        try:
            h, m = s.opens_time.split(":")
            start = min(start, int(h) * 60 + int(m))
        except ValueError:
            pass
    return start, min(s.end_minutes(), 24 * 60)


def _zoom_conflicts(schedules):
    """Ids of the meeting times that overlap another on the same account
    and day (counting from when the room opens), and the accounts that
    have any."""
    by = {}
    for s in schedules:
        if s.zoom_account_id:
            by.setdefault((s.zoom_account_id, s.day_of_week), []).append(s)
    ids, accts = set(), set()
    for (acct, _day), slots in by.items():
        for i in range(len(slots)):
            for j in range(i + 1, len(slots)):
                (a0, a1), (b0, b1) = _zoom_busy(slots[i]), _zoom_busy(slots[j])
                if a0 < b1 and b0 < a1:
                    ids.update((slots[i].id, slots[j].id))
                    accts.add(acct)
    return ids, accts


def _short_range(a, b):
    """A compact time range for a calendar block: "7–9 AM", "8:45–10 AM",
    "11:30 AM–1 PM"."""

    def part(m):
        h, mm = (m // 60) % 24, m % 60
        return (str(h % 12 or 12) + (f":{mm:02d}" if mm else "")), ("AM" if h < 12 else "PM")

    (t0, p0), (t1, p1) = part(a), part(b)
    return f"{t0}–{t1} {p1}" if p0 == p1 else f"{t0} {p0}–{t1} {p1}"


# Account colors in the calendar, by the account's place in name order
# (so a color stays with its account whatever is filtered).
ZOOM_COLORS = 6


def _zoom_week(accounts, schedules, all_accounts):
    """The week grid: for each day (Sunday first) the blocks to place,
    each with its account's lane and color and its spot in time; plus
    the hours shown. Each account is a lane across every day; times
    that overlap on one account split that lane."""
    shown = [a.id for a in accounts]
    lane_of = {aid: i for i, aid in enumerate(shown)}
    color_of = {
        a.id: i % ZOOM_COLORS for i, a in enumerate(sorted(all_accounts, key=lambda a: a.name.lower()))
    }
    mine = [s for s in schedules if s.zoom_account_id in lane_of]
    if mine:
        lo = min(_zoom_busy(s)[0] for s in mine)
        hi = max(_zoom_busy(s)[1] for s in mine)
    else:
        lo, hi = 8 * 60, 20 * 60
    start = min(6 * 60, (lo // 60) * 60)
    end = min(24 * 60, max(22 * 60, -(-hi // 60) * 60))
    span = end - start
    days = []
    for d in (6, 0, 1, 2, 3, 4, 5):
        blocks = []
        for aid in shown:
            slots = sorted(
                (s for s in mine if s.zoom_account_id == aid and s.day_of_week == d),
                key=lambda s: _zoom_busy(s),
            )
            # Overlapping times share the lane side by side: each takes
            # the first free column of its cluster.
            cluster, cols_end = [], []

            def flush():
                for blk in cluster:
                    blk["cols"] = len(cols_end)
                blocks.extend(cluster)

            for s in slots:
                b0, b1 = _zoom_busy(s)
                if cluster and b0 >= max(c for c in cols_end):
                    flush()
                    cluster, cols_end = [], []
                col = next((i for i, e in enumerate(cols_end) if e <= b0), None)
                if col is None:
                    col = len(cols_end)
                    cols_end.append(b1)
                else:
                    cols_end[col] = b1
                cluster.append(
                    {
                        "s": s,
                        "lane": lane_of[aid],
                        "color": color_of.get(aid, 0),
                        "col": col,
                        "start": b0,
                        "end": b1,
                        "label": _short_range(b0, b1),
                        "top": (b0 - start) / span * 100,
                        "height": max(b1 - b0, 15) / span * 100,
                    }
                )
            if cluster:
                flush()
        days.append({"day": d, "blocks": blocks})
    return {
        "days": days,
        "start": start,
        "end": end,
        "hours": list(range(start // 60, end // 60)),
        "lanes": max(len(shown), 1),
        "color_of": color_of,
    }


@bp.route("/zoom-accounts")
@login_required
def zoom_accounts():
    """Zoom accounts in the File Browser layout: search (name, sign-in or
    notes, live), an Overlaps filter, sort, List or Grid, and the
    one-time passcode tools in the sidebar. ``tab=calendar`` shows the
    weekly assignment calendar for the accounts found."""
    Z = ZoomAccount
    tab = "calendar" if request.args.get("tab") == "calendar" else "accounts"
    only = "overlaps" if request.args.get("only") == "overlaps" else ""
    sort = (request.args.get("sort") or request.cookies.get("view-zoom-sort") or "name_asc").strip()
    view = request.args.get("view") or request.cookies.get("view-zoom") or "list"
    view = "grid" if view == "grid" else "list"
    q_text = (request.args.get("q") or "").strip()

    schedules = MeetingSchedule.query.filter(MeetingSchedule.zoom_account_id.isnot(None)).all()
    conflict_ids, conflict_accts = _zoom_conflicts(schedules)
    base = Z.query
    if q_text:
        like = f"%{q_text}%"
        base = base.filter(db.or_(Z.name.ilike(like), Z.username.ilike(like), Z.notes.ilike(like)))
    found = base.all()
    only_counts = {"": len(found), "overlaps": sum(1 for a in found if a.id in conflict_accts)}
    accounts = [a for a in found if not only or a.id in conflict_accts]
    acct = request.args.get("acct", type=int)
    if acct and any(a.id == acct for a in accounts):
        accounts = [a for a in accounts if a.id == acct]
    else:
        acct = None
    uses = {}
    for s in schedules:
        uses[s.zoom_account_id] = uses.get(s.zoom_account_id, 0) + 1
    key, direction = sort.rsplit("_", 1) if "_" in sort else ("name", "asc")
    if key == "uses":
        accounts.sort(key=lambda a: (uses.get(a.id, 0), a.name.lower()), reverse=direction == "desc")
    else:
        sort = "name_desc" if sort == "name_desc" else "name_asc"
        accounts.sort(key=lambda a: a.name.lower(), reverse=sort == "name_desc")

    all_accounts = Z.query.all()
    week = _zoom_week(accounts, schedules, all_accounts) if tab == "calendar" else None
    from ..timezone import now_local_naive

    now = now_local_naive(_get_site_setting())
    otp = _get_otp_email()
    resp = current_app.make_response(
        render_template(
            "zoom_accounts.html",
            accounts=accounts,
            uses=uses,
            week=week,
            acct=acct,
            all_accounts=sorted(all_accounts, key=lambda a: a.name.lower()),
            conflict_ids=conflict_ids,
            conflict_accts=conflict_accts,
            today_dow=now.weekday(),
            now_min=now.hour * 60 + now.minute,
            otp=otp,
            tab=tab,
            only=only,
            sort=sort,
            view=view,
            q=q_text,
            only_counts=only_counts,
            total=Z.query.count(),
        )
    )
    resp.set_cookie("view-zoom", view, max_age=60 * 60 * 24 * 365, samesite="Lax")
    resp.set_cookie("view-zoom-sort", sort, max_age=60 * 60 * 24 * 365, samesite="Lax")
    return resp


def _zoom_account_page(acct):
    """The editor page for a new (``acct`` None) or existing account,
    with the meetings using it and which of their times overlap."""
    slots, conflict_ids = [], set()
    if acct:
        slots = MeetingSchedule.query.filter_by(zoom_account_id=acct.id).all()
        slots.sort(key=lambda s: ((s.day_of_week + 1) % 7, s.start_time or ""))
        conflict_ids, _ = _zoom_conflicts(slots)
    return render_template("zoom_account_edit.html", acct=acct, slots=slots, conflict_ids=conflict_ids)


@bp.route("/zoom-accounts/new", methods=["GET", "POST"])
@admin_required
def zoom_account_new():
    if request.method == "GET":
        return _zoom_account_page(None)
    name = (request.form.get("name") or "").strip()[:128]
    username = (request.form.get("username") or "").strip()[:255]
    if not name or not username:
        flash("A name and a sign-in are required.", "danger")
        return redirect(url_for("main.zoom_account_new"))
    if ZoomAccount.query.filter_by(name=name).first():
        flash("A Zoom account with that name already exists", "danger")
        return redirect(url_for("main.zoom_account_new"))
    acct = ZoomAccount(
        name=name,
        username=username,
        password_enc=encrypt(request.form.get("password", "")),
        notes=(request.form.get("notes") or "").strip(),
    )
    db.session.add(acct)
    db.session.commit()
    flash("Zoom account created", "success")
    return redirect(url_for("main.zoom_account_edit", aid=acct.id))


@bp.route("/zoom-accounts/<int:aid>/edit", methods=["GET", "POST"])
@admin_required
def zoom_account_edit(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    if request.method == "GET":
        return _zoom_account_page(acct)
    name = (request.form.get("name") or "").strip()[:128]
    username = (request.form.get("username") or "").strip()[:255]
    problem = None
    if not name or not username:
        problem = "A name and a sign-in are required."
    elif ZoomAccount.query.filter(ZoomAccount.name == name, ZoomAccount.id != acct.id).first():
        problem = "Another Zoom account already has that name."
    if problem:
        flash(problem, "danger")
        if _post_save_wants_json():
            return _editor_save_failed()
        return redirect(url_for("main.zoom_account_edit", aid=aid))
    acct.name = name
    acct.username = username
    pw = request.form.get("password", "")
    if pw:
        acct.password_enc = encrypt(pw)
    acct.notes = (request.form.get("notes") or "").strip()
    db.session.commit()
    flash("Zoom account updated", "success")
    if _post_save_wants_json():
        payload = _editor_save_payload(None, None)
        # A new password is stored; the page clears the box on reload.
        if pw:
            payload["redirect"] = url_for("main.zoom_account_edit", aid=aid)
        return jsonify(payload)
    return redirect(url_for("main.zoom_account_edit", aid=aid))


@bp.route("/zoom-accounts/<int:aid>/delete", methods=["POST"])
@admin_required
def zoom_account_delete(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    # SQLite here doesn't enforce the ON DELETE SET NULL, so clear the
    # meetings and times that used the account by hand.
    MeetingSchedule.query.filter_by(zoom_account_id=aid).update({"zoom_account_id": None})
    Meeting.query.filter_by(zoom_account_id=aid).update({"zoom_account_id": None})
    db.session.delete(acct)
    db.session.commit()
    flash("Zoom account deleted", "success")
    ref = _safe_referrer()
    if ref and "/zoom-accounts/%d/" % aid not in ref:
        return redirect(ref)
    return redirect(url_for("main.zoom_accounts"))


@bp.route("/zoom-accounts/<int:aid>/reveal")
@login_required
def zoom_account_reveal(aid):
    acct = db.session.get(ZoomAccount, aid) or abort(404)
    return jsonify({"username": acct.username, "password": decrypt(acct.password_enc)})


@bp.route("/otp-email")
@login_required
def otp_email_view():
    if not current_user.is_admin():
        flash("Admins only", "danger")
        return redirect(url_for("main.index"))
    otp = _get_otp_email()
    return render_template("otp_email.html", otp=otp)


@bp.route("/otp-email", methods=["POST"])
@admin_required
def otp_email_save():
    otp = _get_otp_email()
    otp.email = request.form.get("email", "").strip() or None
    otp.login_url = request.form.get("login_url", "").strip() or None
    pw = request.form.get("password", "")
    if pw:
        otp.password_enc = encrypt(pw)
    if request.form.get("clear_password") == "1":
        otp.password_enc = None
    # IMAP mailbox settings — let the guided launcher pull codes directly.
    # Guarded by a sentinel so a POST from a form that doesn't carry the
    # IMAP inputs (e.g. the legacy standalone /otp-email page) leaves the
    # stored IMAP config untouched instead of silently wiping it.
    if request.form.get("has_imap_fields") == "1":
        otp.imap_host = request.form.get("imap_host", "").strip() or None
        port_raw = request.form.get("imap_port", "").strip()
        otp.imap_port = int(port_raw) if port_raw.isdigit() else None
        otp.imap_ssl = request.form.get("imap_ssl") == "1"
        otp.imap_username = request.form.get("imap_username", "").strip() or None
        otp.imap_mailbox = request.form.get("imap_mailbox", "").strip() or None
        imap_pw = request.form.get("imap_password", "")
        if imap_pw:
            otp.imap_password_enc = encrypt(imap_pw)
        if request.form.get("clear_imap_password") == "1":
            otp.imap_password_enc = None
    db.session.commit()
    flash("OTP email settings updated", "success")
    return redirect(
        url_for("main.zoom_accounts", **({"embed": "1"} if request.values.get("embed") == "1" else {}))
    )


@bp.route("/otp-email/fetch-code")
@login_required
def otp_email_fetch_code():
    """Log into the OTP inbox over IMAP and return the freshest Zoom code.

    Backs the guided Zoom launcher's Step 2 "Retrieve code" button. Any
    authenticated user who can view a meeting may pull a code — site
    policy is that viewer-role members host meetings too, and the same
    audience already sees the inbox credentials on the detail page. Codes
    older than 10 minutes are never returned (see otp_fetch)."""
    from ..otp_fetch import fetch_latest_code

    otp = ZoomOtpEmail.query.first()
    result = fetch_latest_code(otp, max_age_minutes=10)
    if not result.get("ok"):
        return jsonify(
            {
                "ok": False,
                "retryable": bool(result.get("retryable")),
                "error": result.get("error", "Could not retrieve a code."),
            }
        )
    sent_at = result["sent_at"]  # aware UTC
    site = _get_site_setting()
    try:
        from ..timezone import site_timezone

        local = sent_at.astimezone(site_timezone(site))
    except Exception:
        local = sent_at
    age = result["age_seconds"]
    if age < 60:
        age_label = f"{age}s ago"
    else:
        age_label = f"{age // 60} min ago"
    # Zoom sign-in codes expire 10 minutes after the email is sent. Hand the
    # client the seconds remaining at fetch time so it can run a live
    # countdown to expiry alongside the code.
    ZOOM_OTP_TTL = 10 * 60
    expires_in = max(0, ZOOM_OTP_TTL - age)
    return jsonify(
        {
            "ok": True,
            "code": result["code"],
            "sent_at": local.strftime("%-I:%M:%S %p"),
            "sent_date": local.strftime("%b %-d"),
            "age_label": age_label,
            "age_seconds": age,
            "expires_in_seconds": expires_in,
        }
    )


@bp.route("/otp-email/reveal")
@login_required
def otp_email_reveal():
    otp = _get_otp_email()
    if not otp.password_enc:
        return jsonify({"password": ""})
    return jsonify({"password": decrypt(otp.password_enc)})


@bp.route("/zoom-tech")
@login_required
def zoom_tech():
    from ..zoom_tech_doc import load_design, page_format, render, stored_sections

    s = _get_site_setting()
    if not s.zoom_tech_enabled:
        abort(404)
    _require_module_role("zoom_tech_required_role")
    fmt = page_format(s)
    doc_html, toc, sections, legacy_html = "", [], [], None
    if fmt == "blocks":
        sections = stored_sections(s)
    elif (s.zoom_tech_body or "").strip():
        doc_html, toc = render(s.zoom_tech_body)
    elif s.zoom_tech_body is None:
        # The page's first form, plain HTML, shows only while nothing
        # newer was ever written: an emptied page stays empty.
        legacy_html = s.zoom_tech_content
    return render_template(
        "zoom_tech.html",
        site=s,
        fmt=fmt,
        doc_html=doc_html,
        toc=toc,
        sections=sections,
        legacy_html=legacy_html,
        design=load_design(s),
    )


@bp.route("/zoom-tech/edit")
@admin_required
def zoom_tech_edit():
    """The page's editor, laid out like the story and blog editors: the
    title and the text on the left, the format, sections and layout on
    the right. The text is the Markdown editor or the block editor,
    whichever version the page uses. Opens while the page is turned off
    too, so it can be written first."""
    from ..zoom_tech_doc import (
        BLOCK_TYPES,
        DESIGN_CHOICES,
        DESIGN_COLORS,
        DESIGN_FONTS,
        DESIGN_SWITCHES,
        design_switch,
        has_blocks,
        has_markdown,
        load_design,
        markdown_notes,
        page_format,
        stored_sections,
    )

    s = _get_site_setting()
    fmt = page_format(s)
    sections = stored_sections(s)
    return render_template(
        "zoom_tech_edit.html",
        site=s,
        fmt=fmt,
        body=s.zoom_tech_body or "",
        blocks_json=json.dumps(sections),
        block_types=BLOCK_TYPES,
        has_markdown=has_markdown(s),
        has_blocks=has_blocks(s),
        markdown_notes=markdown_notes(sections) if fmt == "blocks" else [],
        design=load_design(s),
        design_colors=DESIGN_COLORS,
        design_choices=DESIGN_CHOICES,
        design_switches=DESIGN_SWITCHES,
        design_fonts=DESIGN_FONTS,
        design_switch=design_switch,
    )


@bp.route("/zoom-tech/save", methods=["POST"])
@admin_required
def zoom_tech_save():
    """Saves the title, layout and the version in use. ``then`` follows
    the save: ``convert`` writes the page out as the other format,
    replacing that kept version, and switches to it; ``switch`` goes
    back to the kept version as it is. Either way the version left is
    kept, to go back to."""
    from ..zoom_tech_doc import (
        design_form,
        has_blocks,
        has_markdown,
        markdown_to_sections,
        page_format,
        sections_to_markdown,
        stored_sections,
    )

    s = _get_site_setting()
    s.zoom_tech_title = (request.form.get("zoom_tech_title") or "").strip()[:120] or None
    tmpl = (request.form.get("zoom_tech_template") or "standard").strip()
    s.zoom_tech_template = tmpl if tmpl in ("standard", "wiki") else "standard"
    if request.form.get("ztd_present"):
        s.zoom_tech_design_json = json.dumps(design_form(request.form)) or None
    fmt = page_format(s)
    if fmt == "markdown":
        # Kept even when blank, so an emptied page stays empty.
        s.zoom_tech_body = (request.form.get("zoom_tech_body") or "").replace("\r\n", "\n")
    else:
        raw = request.form.get("blocks_json")
        if raw is not None:
            try:
                parsed = json.loads(raw)
                if not isinstance(parsed, list):
                    raise ValueError
            except (ValueError, TypeError):
                flash("The blocks couldn't be read, so nothing was saved.", "danger")
                if _post_save_wants_json():
                    return _editor_save_failed()
                return redirect(url_for("main.zoom_tech_edit"))
            s.zoom_tech_blocks_json = json.dumps(parsed)
    s.zoom_tech_format = fmt

    then = request.form.get("then")
    other = "blocks" if fmt == "markdown" else "markdown"
    if then == "convert":
        if fmt == "markdown":
            s.zoom_tech_blocks_json = json.dumps(markdown_to_sections(s.zoom_tech_body))
        else:
            s.zoom_tech_body = sections_to_markdown(stored_sections(s))
        s.zoom_tech_format = other
        flash(
            "Saved, and converted to "
            + ("blocks" if other == "blocks" else "Markdown")
            + ". The "
            + ("Markdown" if fmt == "markdown" else "block")
            + " version is kept.",
            "success",
        )
    elif then == "switch" and (has_blocks(s) if other == "blocks" else has_markdown(s)):
        s.zoom_tech_format = other
        flash(
            "Saved, and back to the " + ("block" if other == "blocks" else "Markdown") + " version.",
            "success",
        )
    else:
        flash("Zoom Tech page saved", "success")
    db.session.commit()
    if _post_save_wants_json() and not then:
        return jsonify(_editor_save_payload(None, None))
    return redirect(url_for("main.zoom_tech_edit"))


@bp.route("/settings/zoom-tech-toggle", methods=["POST"])
@admin_required
def zoom_tech_toggle():
    s = _get_site_setting()
    s.zoom_tech_enabled = request.form.get("zoom_tech_enabled") == "1"
    db.session.commit()
    flash("Zoom Tech page " + ("enabled" if s.zoom_tech_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))
