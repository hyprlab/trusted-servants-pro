# SPDX-License-Identifier: AGPL-3.0-or-later
"""Importing subscribers into the trusted servants email list from a
spreadsheet: upload, column mapping, preview and confirm."""

import json
import os
import re
import time

from flask import current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required

from ..models import TrustedServantSubscriber, db
from .core import _require_trusted_servants_admin, bp

_TS_IMPORT_MAX_ROWS = 5000
_TS_IMPORT_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _ts_import_stash_dir():
    """Per-install temp folder for half-finished CSV imports. Mirrors
    the wp_importer.stash pattern: a small JSON file per token, purged
    after 24h."""
    upload = current_app.config["UPLOAD_FOLDER"].rstrip("/")
    data_dir = os.path.dirname(upload)
    path = os.path.join(data_dir, "ts_import")
    os.makedirs(path, exist_ok=True)
    return path


def _ts_import_stash_save(token, payload):
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    with open(p, "w") as f:
        json.dump(payload, f)


def _ts_import_stash_load(token):
    if not token or not _TS_IMPORT_TOKEN_RE.match(token):
        return None
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p) as f:
            return json.load(f)
    except (ValueError, OSError):
        return None


def _ts_import_stash_delete(token):
    if not token or not _TS_IMPORT_TOKEN_RE.match(token):
        return
    p = os.path.join(_ts_import_stash_dir(), f"{token}.json")
    if os.path.isfile(p):
        try:
            os.unlink(p)
        except OSError:
            pass


def _ts_import_stash_purge_old(max_age_seconds=86400):
    """Drop stash files older than 24h. Called opportunistically when
    the import modal POSTs, so abandoned imports don't accumulate."""
    d = _ts_import_stash_dir()
    cutoff = time.time() - max_age_seconds
    try:
        for name in os.listdir(d):
            if not name.endswith(".json"):
                continue
            full = os.path.join(d, name)
            try:
                if os.path.getmtime(full) < cutoff:
                    os.unlink(full)
            except OSError:
                pass
    except OSError:
        pass


def _ts_norm_header(h):
    """Header → lowercase-no-punct slug for fuzzy matching."""
    return re.sub(r"[^a-z0-9]", "", (h or "").lower())


_TS_NAME_ALIASES = {"name", "fullname", "displayname", "contactname", "subscribername"}
_TS_FIRST_ALIASES = {"firstname", "givenname", "first"}
_TS_LAST_ALIASES = {"lastname", "surname", "familyname", "last"}
_TS_EMAIL_ALIASES = {"email", "emailaddress", "mail", "mailaddress", "contactemail", "emailid"}
_TS_PHONE_ALIASES = {
    "phone",
    "phonenumber",
    "mobile",
    "mobilenumber",
    "cell",
    "cellnumber",
    "tel",
    "telephone",
    "contactphone",
    "phonenum",
}


def _ts_auto_map(headers):
    """Build the auto-detected column mapping for a list of headers.

    Returns a dict with keys ``name``, ``first``, ``last``, ``email``,
    ``phone``; values are column indices (int) or None when no header
    in the CSV looks like that field. The admin can override any of
    these on the preview page before committing.
    """
    out = {"name": None, "first": None, "last": None, "email": None, "phone": None}
    for idx, h in enumerate(headers):
        key = _ts_norm_header(h)
        if out["name"] is None and key in _TS_NAME_ALIASES:
            out["name"] = idx
        elif out["first"] is None and key in _TS_FIRST_ALIASES:
            out["first"] = idx
        elif out["last"] is None and key in _TS_LAST_ALIASES:
            out["last"] = idx
        elif out["email"] is None and key in _TS_EMAIL_ALIASES:
            out["email"] = idx
        elif out["phone"] is None and key in _TS_PHONE_ALIASES:
            out["phone"] = idx
    return out


def _ts_apply_mapping(rows, mapping, existing_emails):
    """Walk the parsed CSV rows under ``mapping`` and split them into
    actionable buckets. Returns a dict with the same shape for both
    preview and confirm:

        {"valid": [(name, email, phone), …],
         "skipped_blank": int,
         "skipped_missing": int,
         "skipped_duplicate": int}

    Email duplicates are detected against ``existing_emails`` (set of
    lowercased addresses already in the DB) and against earlier rows
    in the same CSV.
    """
    valid = []
    skipped_blank = 0
    skipped_missing = 0
    skipped_duplicate = 0
    seen_in_csv = set()
    name_col = mapping.get("name")
    first_col = mapping.get("first")
    last_col = mapping.get("last")
    email_col = mapping.get("email")
    phone_col = mapping.get("phone")
    if email_col is None:
        return {"valid": [], "skipped_blank": 0, "skipped_missing": len(rows), "skipped_duplicate": 0}

    def cell(row, idx):
        return row[idx].strip() if idx is not None and 0 <= idx < len(row) else ""

    for row in rows:
        if not row or not any((c or "").strip() for c in row):
            skipped_blank += 1
            continue
        if name_col is not None:
            name = cell(row, name_col)
        else:
            parts = [p for p in (cell(row, first_col), cell(row, last_col)) if p]
            name = " ".join(parts)
        email = cell(row, email_col)
        phone = cell(row, phone_col)
        if not name or not email:
            skipped_missing += 1
            continue
        if "@" not in email or "." not in email.split("@", 1)[1]:
            skipped_missing += 1
            continue
        el = email.lower()
        if el in existing_emails or el in seen_in_csv:
            skipped_duplicate += 1
            continue
        seen_in_csv.add(el)
        valid.append((name[:120], email[:255], (phone[:64] or None)))
    return {
        "valid": valid,
        "skipped_blank": skipped_blank,
        "skipped_missing": skipped_missing,
        "skipped_duplicate": skipped_duplicate,
    }


def _ts_import_embed():
    """True when the import wizard is being rendered inside the modal
    iframe (?embed=1 or embed=1 in the POST body). Each wizard step
    threads this through every redirect / form-action / postMessage
    so the modal stays open from upload all the way through done."""
    return request.args.get("embed") == "1" or request.form.get("embed") == "1"


def _ts_import_embed_kwargs():
    """Spread into url_for(...) to preserve embed mode."""
    return {"embed": 1} if _ts_import_embed() else {}


@bp.route("/email-list/import", methods=["GET"])
@login_required
def trusted_servants_import_start():
    """Step 1 — render the upload form. Always rendered inside the
    iframe modal in embed mode; the non-embed path falls back to the
    plain list page in case someone hits the URL directly."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    if not embed:
        return redirect(url_for("main.trusted_servants_list"))
    return render_template("trusted_servants_import_start.html", embed=embed, active_step=1)


@bp.route("/email-list/import", methods=["POST"])
@login_required
def trusted_servants_import():
    """Step 1 POST — parse the upload, stash the rows, and redirect
    to the preview step where the admin reviews the auto-detected
    column mapping + a sample of what would be imported. Nothing is
    written to the subscriber table on this step."""
    import csv as _csv
    import io as _io
    import secrets as _secrets

    _require_trusted_servants_admin()
    _ts_import_stash_purge_old()
    embed = _ts_import_embed()

    def _bail(msg):
        flash(msg, "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    upload = request.files.get("csv")
    if not upload or not upload.filename:
        return _bail("Choose a CSV file to import.")

    raw = upload.read()
    if not raw:
        return _bail("The CSV file is empty.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = raw.decode("utf-8", errors="replace")
        except UnicodeDecodeError:
            text = raw.decode("latin-1", errors="replace")

    sample = text[:4096]
    try:
        dialect = _csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except _csv.Error:

        class _Default(_csv.excel):
            delimiter = ","

        dialect = _Default

    reader = _csv.reader(_io.StringIO(text), dialect=dialect)
    all_rows = list(reader)
    if not all_rows:
        return _bail("The CSV file is empty.")
    headers = [h.strip() for h in all_rows[0]]
    data_rows = all_rows[1 : _TS_IMPORT_MAX_ROWS + 1]
    truncated = len(all_rows[1:]) > _TS_IMPORT_MAX_ROWS

    token = _secrets.token_urlsafe(18)
    _ts_import_stash_save(
        token,
        {
            "filename": upload.filename,
            "headers": headers,
            "rows": data_rows,
            "truncated": truncated,
        },
    )
    return redirect(url_for("main.trusted_servants_import_preview", token=token, **_ts_import_embed_kwargs()))


@bp.route("/email-list/import/preview")
@login_required
def trusted_servants_import_preview():
    """Step 2 of the CSV import — render the dry-run preview. Shows
    the auto-detected (or admin-overridden) column mapping, the count
    of valid / skipped rows that mapping would produce, and the first
    handful of valid rows so the admin can sanity-check before
    committing.
    """
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.args.get("token") or "").strip()
    stash = _ts_import_stash_load(token)
    if stash is None:
        flash("Import session expired — re-upload the CSV.", "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    headers = stash.get("headers") or []
    rows = stash.get("rows") or []

    # Form-driven mapping overrides win over auto-detection. Treat
    # an empty / non-integer value as "(none)" so the admin can drop a
    # column the auto-detector picked.
    def _col_param(key):
        raw = request.args.get(key)
        if raw is None or raw == "" or raw == "-1":
            return None
        try:
            v = int(raw)
        except ValueError:
            return None
        if 0 <= v < len(headers):
            return v
        return None

    auto = _ts_auto_map(headers)
    has_override = any(
        request.args.get(k) is not None
        for k in ("name_col", "first_col", "last_col", "email_col", "phone_col")
    )
    if has_override:
        mapping = {
            "name": _col_param("name_col"),
            "first": _col_param("first_col"),
            "last": _col_param("last_col"),
            "email": _col_param("email_col"),
            "phone": _col_param("phone_col"),
        }
    else:
        mapping = auto

    existing = {(e or "").strip().lower() for (e,) in db.session.query(TrustedServantSubscriber.email).all()}
    result = _ts_apply_mapping(rows, mapping, existing)

    return render_template(
        "trusted_servants_import_preview.html",
        token=token,
        filename=stash.get("filename") or "uploaded.csv",
        headers=headers,
        mapping=mapping,
        auto=auto,
        total_rows=len(rows),
        valid=result["valid"],
        skipped_blank=result["skipped_blank"],
        skipped_missing=result["skipped_missing"],
        skipped_duplicate=result["skipped_duplicate"],
        truncated=stash.get("truncated", False),
        embed=embed,
        active_step=2,
    )


@bp.route("/email-list/import/confirm", methods=["POST"])
@login_required
def trusted_servants_import_confirm():
    """Step 3 — commit the rows the preview showed. The admin's chosen
    mapping comes back as form data; we re-apply it to the stashed
    rows server-side (never trust the preview's row list — recomputing
    is the only way to be sure the user's mapping change actually
    matches what we're about to write)."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.form.get("token") or "").strip()
    stash = _ts_import_stash_load(token)
    if stash is None:
        flash("Import session expired — re-upload the CSV.", "danger")
        if embed:
            return redirect(url_for("main.trusted_servants_import_start", embed=1))
        return redirect(url_for("main.trusted_servants_list"))

    def _col_form(key):
        raw = request.form.get(key)
        if raw is None or raw == "" or raw == "-1":
            return None
        try:
            v = int(raw)
        except ValueError:
            return None
        return v if 0 <= v < len(stash.get("headers") or []) else None

    mapping = {
        "name": _col_form("name_col"),
        "first": _col_form("first_col"),
        "last": _col_form("last_col"),
        "email": _col_form("email_col"),
        "phone": _col_form("phone_col"),
    }
    if mapping["email"] is None:
        flash("Pick an email column before importing.", "danger")
        return redirect(
            url_for("main.trusted_servants_import_preview", token=token, **_ts_import_embed_kwargs())
        )
    if mapping["name"] is None and mapping["first"] is None and mapping["last"] is None:
        flash("Pick a name column (or a First Name + Last Name pair) before importing.", "danger")
        return redirect(
            url_for("main.trusted_servants_import_preview", token=token, **_ts_import_embed_kwargs())
        )

    existing = {(e or "").strip().lower() for (e,) in db.session.query(TrustedServantSubscriber.email).all()}
    result = _ts_apply_mapping(stash.get("rows") or [], mapping, existing)

    for name, email, phone in result["valid"]:
        db.session.add(
            TrustedServantSubscriber(
                user_id=None,
                name=name,
                email=email,
                phone=phone,
            )
        )
    db.session.commit()
    _ts_import_stash_delete(token)

    added = len(result["valid"])
    if embed:
        # Wizard finale — render the done template inside the iframe so
        # the modal can show "X added" and postMessage the parent to
        # close + reload. No redirect: the parent (the list page) is
        # the one that reloads, not the iframe.
        return render_template(
            "trusted_servants_import_done.html",
            embed=True,
            active_step=3,
            outcome="ok",
            added=added,
            skipped_duplicate=result["skipped_duplicate"],
            skipped_missing=result["skipped_missing"],
            skipped_blank=result["skipped_blank"],
        )
    bits = [f"Imported {added}"]
    if result["skipped_duplicate"]:
        bits.append(
            f"skipped {result['skipped_duplicate']} duplicate{'s' if result['skipped_duplicate'] != 1 else ''}"
        )
    if result["skipped_missing"]:
        bits.append(
            f"skipped {result['skipped_missing']} row{'s' if result['skipped_missing'] != 1 else ''} missing name or email"
        )
    if result["skipped_blank"]:
        bits.append(
            f"skipped {result['skipped_blank']} blank row{'s' if result['skipped_blank'] != 1 else ''}"
        )
    flash(" — ".join(bits) + ".", "success" if added else "info")
    return redirect(url_for("main.trusted_servants_list"))


@bp.route("/email-list/import/cancel", methods=["POST"])
@login_required
def trusted_servants_import_cancel():
    """Bin a stashed import without committing anything. Reachable
    from the Cancel button on the preview page."""
    _require_trusted_servants_admin()
    embed = _ts_import_embed()
    token = (request.form.get("token") or "").strip()
    _ts_import_stash_delete(token)
    if embed:
        # Render the done template in cancel variant so the wizard's
        # parent closes the modal cleanly. No flash — the parent didn't
        # actually receive an action it needs surfaced.
        return render_template(
            "trusted_servants_import_done.html",
            embed=True,
            active_step=3,
            outcome="cancel",
            added=0,
            skipped_duplicate=0,
            skipped_missing=0,
            skipped_blank=0,
        )
    flash("Import cancelled — nothing was added.", "info")
    return redirect(url_for("main.trusted_servants_list"))
