# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Intergroup email page: default accounts, the page, its editor and
its switches."""

from flask import abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import INTERGROUP_LIBRARY_NAMES, IntergroupAccount, Library, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .editor_save import _editor_save_payload, _post_save_wants_json

INTERGROUP_DEFAULT_ACCOUNTS = [
    ("Chair", "chair@dccma.com"),
    ("Secretary", "secretary@dccma.com"),
    ("Treasurer", "treasurer@dccma.com"),
    ("Activities Chair", "activities@dccma.com"),
    ("H&I Chair", "hni@dccma.com"),
    ("Literature Chair", "literature@dccma.com"),
    ("Public Information Chair", "public@dccma.com"),
    ("General Inbox", "info@dccma.com"),
]


def _seed_intergroup_defaults(s):
    changed = False
    if IntergroupAccount.query.count() == 0:
        for i, (role, email) in enumerate(INTERGROUP_DEFAULT_ACCOUNTS):
            db.session.add(IntergroupAccount(role=role, email=email, position=i))
        changed = True
    if not s.ig_webmail_url:
        s.ig_webmail_url = "https://webmail.dccma.com"
        changed = True
    if not s.ig_incoming_host:
        s.ig_incoming_host = "imap.dreamhost.com"
        changed = True
    if not s.ig_incoming_port:
        s.ig_incoming_port = "IMAP Port 993"
        changed = True
    if not s.ig_outgoing_host:
        s.ig_outgoing_host = "smtp.dreamhost.com"
        changed = True
    if not s.ig_outgoing_port:
        s.ig_outgoing_port = "SMTP Port 465"
        changed = True
    if not s.ig_setup_notes:
        s.ig_setup_notes = (
            "Use your entire email address for User Name, e.g. username@example.com\n"
            "Security settings: select SSL/TLS as 'Security Type' and use Normal Password for 'Authentication'."
        )
        changed = True
    if changed:
        db.session.commit()


@bp.route("/intergroupemail")
@login_required
def intergroup():
    s = _get_site_setting()
    if not s.intergroup_enabled:
        abort(404)
    # The Email Accounts page is hard-gated to admins + intergroup_members
    # regardless of the per-module role setting on the Modules tab.
    # Surfacing 404 (rather than redirecting) keeps the page's existence
    # opaque to other roles, matching the abort-404 pattern used by
    # `_require_module_role` for module-disabled state.
    if not current_user.can_edit_intergroup_libraries():
        abort(404)
    _seed_intergroup_defaults(s)
    accounts = IntergroupAccount.query.order_by(IntergroupAccount.position, IntergroupAccount.id).all()
    return render_template("intergroup.html", site=s, accounts=accounts)


@bp.route("/intergroupemail/edit", methods=["GET", "POST"])
@admin_required
def intergroup_edit():
    s = _get_site_setting()
    _seed_intergroup_defaults(s)
    if request.method == "POST":
        s.ig_intro = request.form.get("ig_intro", "").strip() or None
        s.ig_webmail_url = request.form.get("ig_webmail_url", "").strip() or None
        s.ig_incoming_host = request.form.get("ig_incoming_host", "").strip() or None
        s.ig_incoming_port = request.form.get("ig_incoming_port", "").strip() or None
        s.ig_outgoing_host = request.form.get("ig_outgoing_host", "").strip() or None
        s.ig_outgoing_port = request.form.get("ig_outgoing_port", "").strip() or None
        s.ig_setup_notes = request.form.get("ig_setup_notes", "").strip() or None
        s.ig_learn_more_url = request.form.get("ig_learn_more_url", "").strip() or None
        s.ig_page_title = request.form.get("ig_page_title", "").strip() or None

        ids = request.form.getlist("account_id")
        roles = request.form.getlist("account_role")
        emails = request.form.getlist("account_email")
        # New rows get their ids on the reload the save bar does (below).
        adds_rows = any(
            (r or "").strip() or (e or "").strip() for i, r, e in zip(ids, roles, emails) if not i
        )
        existing = {a.id: a for a in IntergroupAccount.query.all()}
        seen = set()
        for pos, (aid, role, email) in enumerate(zip(ids, roles, emails)):
            role = (role or "").strip()
            email = (email or "").strip()
            if not role and not email:
                continue
            if aid and aid.isdigit() and int(aid) in existing:
                a = existing[int(aid)]
                a.role = role
                a.email = email
                a.position = pos
                seen.add(a.id)
            else:
                db.session.add(IntergroupAccount(role=role, email=email, position=pos))
        for aid, a in existing.items():
            if aid not in seen:
                db.session.delete(a)
        db.session.commit()
        flash("Intergroup page updated", "success")
        if _post_save_wants_json():
            payload = _editor_save_payload(None, None)
            if adds_rows:
                payload["redirect"] = url_for("main.intergroup_edit")
            return jsonify(payload)
        return redirect(url_for("main.intergroup_edit"))

    accounts = IntergroupAccount.query.order_by(IntergroupAccount.position, IntergroupAccount.id).all()
    return render_template("intergroup_edit.html", site=s, accounts=accounts)


@bp.route("/settings/intergroup-toggle", methods=["POST"])
@admin_required
def intergroup_toggle():
    s = _get_site_setting()
    s.intergroup_enabled = request.form.get("intergroup_enabled") == "1"
    db.session.commit()
    flash("Intergroup page " + ("enabled" if s.intergroup_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/intergroup-module-toggle", methods=["POST"])
@admin_required
def intergroup_module_toggle():
    """Flip the umbrella Intergroup module on/off. Independent of
    ``intergroup_enabled`` (the page-level toggle for the Email page);
    this controls whether the Intergroup *subsection* of the sidebar
    appears at all.

    Side effect on enable: ensure the two libraries the section links to
    (``Intergroup Minutes`` and ``Intergroup Documents``) exist, so the
    sidebar's sub-entries show up immediately. Existing libraries with
    those names are left alone."""
    s = _get_site_setting()
    enabling = request.form.get("intergroup_module_enabled") == "1"
    s.intergroup_module_enabled = enabling
    if enabling:
        # Seed the two default Intergroup libraries flagged so the
        # permission gate (now keyed on ``is_intergroup``) and the
        # sidebar discovery query both pick them up immediately.
        for name in INTERGROUP_LIBRARY_NAMES:
            existing = Library.query.filter_by(name=name).first()
            if existing is None:
                db.session.add(Library(name=name, is_intergroup=True))
            elif not existing.is_intergroup:
                # Pre-existing rows that pre-date the column should
                # still resolve as Intergroup — backfill them here too.
                existing.is_intergroup = True
    db.session.commit()
    flash("Intergroup module " + ("enabled" if s.intergroup_module_enabled else "disabled"), "success")
    return redirect(_safe_referrer() or url_for("main.index"))
