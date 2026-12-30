# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's renewals, a list of those of every account, and what the
accounts and people share (runbook_accounts.py, runbook_people.py)."""

import re

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from .. import activity
from ..models import RunbookAccount, RunbookRenewal, db
from ..runbook import due, forms, handover
from .core import _get_site_setting, bp
from .editor_save import _editor_save_failed, _post_save_wants_json
from .runbook import NOT_HERE, in_order, matching, render, runbook_required

# ———— The list ————


def by_name(model):
    return model.query.order_by(db.func.lower(model.name)).all()


def _amount(cost):
    """The number in what something costs, such as "$1,200 a year"."""
    found = re.search(r"\d+(\.\d+)?", cost.replace(",", ""))
    return float(found[0]) if found else None


COLUMNS = {
    "name": lambda r: r.name.lower(),
    "due": lambda r: None if r.is_done else r.due_on,
    "repeats": lambda r: r.every_months or None,
    "cost": lambda r: _amount(r.cost),
}


@bp.route("/runbook/renewals")
@runbook_required
def runbook_renewals():
    q = request.args.get("q", "").strip()
    rows = matching(
        RunbookRenewal.query.order_by(RunbookRenewal.due_on).all(), q, "name", "cost", "notes", "under"
    )
    rows, sort = in_order(rows, COLUMNS, "due")
    return render("renewals", "renewals", rows=rows, q=q, sort=sort, accounts=by_name(RunbookAccount))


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


def mark_renewed(row):
    due.renew(row, due.today(_get_site_setting()))
    db.session.commit()
    day = row.due_on
    flash(f"{row.name} is done" if row.is_done else f"Next due {day:%B} {day.day}, {day.year}", "success")


@bp.route("/runbook/renewals/add", methods=["POST"])
@runbook_required
def runbook_renewal_add():
    """From the list, for the account that was chosen. They are edited on the
    account's page."""
    account = db.session.get(RunbookAccount, request.form.get("account_id", 0, type=int))
    if not account:
        flash("Choose the account it is for.", "danger")
    elif read_form(account, forms.renewals):
        db.session.commit()
        flash("Renewal added", "success")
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
    mark_renewed(db.session.get(RunbookRenewal, row_id) or abort(404))
    return _back("renewals")
