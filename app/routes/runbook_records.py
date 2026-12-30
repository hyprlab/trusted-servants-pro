# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's renewals, a list with a side pane to edit one, and what its
accounts and people share with them (runbook_accounts.py, runbook_people.py)."""

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from .. import activity
from ..models import RunbookAccount, RunbookRenewal, db
from ..runbook import due, forms, handover
from .core import _get_site_setting, bp
from .editor_save import _editor_save_failed, _post_save_wants_json
from .runbook import NOT_HERE, matching, render, runbook_required

# ———— The list ————


def by_name(model):
    return model.query.order_by(db.func.lower(model.name)).all()


@bp.route("/runbook/renewals")
@runbook_required
def runbook_renewals():
    q = request.args.get("q", "").strip()
    rows = RunbookRenewal.query.order_by(RunbookRenewal.is_done, RunbookRenewal.due_on).all()
    return render(
        "renewals",
        "renewals",
        rows=matching(rows, q, "name", "cost", "notes"),
        q=q,
        accounts=by_name(RunbookAccount),
    )


# ———— Saving an entry ————


def _back(kind):
    return redirect(url_for(f"main.runbook_{kind}"))


def read_form(row, *readers):
    """Fill an entry in from the form that was sent. False, with nothing kept
    and the reason flashed, when it can't be saved."""
    try:
        if forms.slips(request.form, row):
            raise forms.Refused(NOT_HERE)
        with db.session.no_autoflush:
            for read in readers:
                read(row, request.form)
    except forms.Refused as refused:
        db.session.rollback()
        flash(str(refused), "danger")
        return False
    return True


def save_page(row, back, *readers):
    """Save an entry that has a page of its own, at the address ``back``. The
    save bar loads that again: what was ticked or added has more to it now."""
    wants_json = _post_save_wants_json()
    if not read_form(row, *readers):
        return _editor_save_failed() if wants_json else redirect(back)
    db.session.commit()
    flash(f"{row.name} saved", "success")
    return jsonify({"ok": True, "redirect": back}) if wants_json else redirect(back)


def add_page(row, kind, back, *readers):
    """Add an entry from its empty page, and go to the list."""
    if not read_form(row, *readers):
        return redirect(back)
    db.session.add(row)
    db.session.commit()
    flash(f"{row.name} added", "success")
    return _back(kind)


# ———— A password that was changed ————


def _names(people):
    *most, last = [p.name for p in people]
    return f"{', '.join(most)} and {last}" if most else last


def mark_changed(account):
    handover.change(account, due.today(_get_site_setting()), current_user.email or "")
    activity.log("runbook.handover", summary=f"Password of {account.name} changed", commit=False)
    db.session.commit()
    news = handover.waiting(account)
    give = f". Give the new one to {_names(news)}." if news else ""
    flash(f"{account.name}: password changed today{give}", "success")


def mark_given(account, person):
    handover.given(account, person)
    db.session.commit()
    flash(f"{person.name} has the new password of {account.name}", "success")


def mark_undone(change):
    """The password wasn't changed after all."""
    name = change.account.name
    handover.undo(change)
    activity.log("runbook.handover", summary=f"Password of {name} not changed after all", commit=False)
    db.session.commit()
    flash(f"{name}: password still to change", "success")


# ———— Renewals ————


@bp.route("/runbook/renewals/save", methods=["POST"])
@bp.route("/runbook/renewals/<int:row_id>/save", methods=["POST"])
@runbook_required
def runbook_renewal_save(row_id=None):
    row = db.session.get(RunbookRenewal, row_id) or abort(404) if row_id else RunbookRenewal()
    if read_form(row, forms.renewal):
        db.session.add(row)
        db.session.commit()
        flash(f"{row.name} saved", "success")
    return _back("renewals")


@bp.route("/runbook/<any(accounts, renewals, people):kind>/<int:row_id>/delete", methods=["POST"])
@runbook_required
def runbook_delete(kind, row_id):
    model, _read, noun = forms.KINDS[kind]
    row = db.session.get(model, row_id) or abort(404)
    name = row.name
    activity.log("runbook.delete", summary=f"Deleted the {noun} {name}", commit=False)
    db.session.delete(row)
    db.session.commit()
    flash(f"{name} deleted", "success")
    return _back(kind)


@bp.route("/runbook/renewals/<int:row_id>/renewed", methods=["POST"])
@runbook_required
def runbook_renewed(row_id):
    row = db.session.get(RunbookRenewal, row_id) or abort(404)
    due.renew(row, due.today(_get_site_setting()))
    db.session.commit()
    day = row.due_on
    flash(f"{row.name} is done" if row.is_done else f"Next due {day:%B} {day.day}, {day.year}", "success")
    return _back("renewals")
