# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's accounts and renewals, each a list with a side pane to
edit an entry. People have a page of their own (runbook_people.py)."""

from flask import abort, flash, redirect, request, url_for

from .. import activity
from ..models import RunbookAccount, RunbookPerson, RunbookRenewal, db
from ..runbook import due, forms
from .core import _get_site_setting, bp
from .runbook import NOT_HERE, matching, render, runbook_required

# How the Accounts list can be narrowed down: key, icon, label, test.
FILTERS = (
    ("nobody", "user", "Nobody can sign in", lambda a, now: not due.reach(a)),
    ("left", "log-out", "Known to someone who left", lambda a, now: bool(due.left(a))),
    ("old", "clock", "Password over a year old", due.is_old),
    ("nowhere", "help-circle", "Password not found", lambda a, now: not a.kept_in and not a.kept_url),
)


# ———— The lists ————


def by_name(model):
    return model.query.order_by(db.func.lower(model.name)).all()


@bp.route("/runbook/accounts")
@runbook_required
def runbook_accounts():
    q, show, now = (
        request.args.get("q", "").strip(),
        request.args.get("show", ""),
        due.today(_get_site_setting()),
    )
    every = by_name(RunbookAccount)
    tests = {key: test for key, _icon, _label, test in FILTERS}
    rows = matching(every, q, "name", "purpose", "login", "kept_in", "support", "notes", "who")
    return render(
        "accounts",
        "accounts",
        rows=[a for a in rows if show not in tests or tests[show](a, now)],
        filters=[(key, icon, label, sum(test(a, now) for a in every)) for key, icon, label, test in FILTERS],
        show=show if show in tests else "",
        q=q,
        people=by_name(RunbookPerson),
    )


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


@bp.route("/runbook/<any(accounts, renewals):kind>/save", methods=["POST"])
@bp.route("/runbook/<any(accounts, renewals):kind>/<int:row_id>/save", methods=["POST"])
@runbook_required
def runbook_save(kind, row_id=None):
    model, read, _noun = forms.KINDS[kind]
    row = db.session.get(model, row_id) or abort(404) if row_id else model()
    try:
        if forms.slips(request.form, row):
            raise forms.Refused(NOT_HERE)
        with db.session.no_autoflush:
            read(row, request.form)
    except forms.Refused as refused:
        db.session.rollback()
        flash(str(refused), "danger")
        return _back(kind)
    db.session.add(row)
    db.session.commit()
    flash(f"{row.name} saved", "success")
    return _back(kind)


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
