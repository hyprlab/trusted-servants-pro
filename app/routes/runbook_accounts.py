# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's accounts: the list, and a page for each with where its
password is kept and who can sign in."""

from flask import abort, flash, redirect, request, url_for

from ..models import RunbookAccount, RunbookPasswordChange, RunbookPerson, RunbookRenewal, db
from ..runbook import due, forms, handover
from .core import _get_site_setting, bp
from .runbook import in_order, matching, render, runbook_required
from .runbook_records import (
    add_page,
    by_name,
    mark_changed,
    mark_given,
    mark_renewed,
    mark_undone,
    read_form,
    save_page,
)

COLUMNS = {
    "name": lambda a: a.name.lower(),
    "kept": lambda a: a.kept_in.lower(),
    "who": lambda a: a.who.lower(),
    "changed": lambda a: a.changed_on,
}


@bp.route("/runbook/accounts")
@runbook_required
def runbook_accounts():
    q = request.args.get("q", "").strip()
    rows = matching(
        by_name(RunbookAccount), q, "name", "purpose", "login", "kept_in", "support", "notes", "who"
    )
    rows, sort = in_order(rows, COLUMNS, "name")
    return render("accounts", "accounts", rows=rows, q=q, sort=sort)


# ———— One account ————


def _others(holders):
    """Whom to choose from besides ``holders``: the people in the run book who
    haven't left, and the TS Pro users who aren't in it. Each with the name of
    their box in the form, by name."""
    people = [p for p in RunbookPerson.query if p not in holders and not p.has_left]
    rows = [*(("person", p) for p in people), *(("user", u) for u in forms.other_users())]
    return sorted(rows, key=lambda row: row[1].name.lower())


@bp.route("/runbook/accounts/new")
@bp.route("/runbook/accounts/<int:account_id>")
@runbook_required
def runbook_account(account_id=None):
    account = db.session.get(RunbookAccount, account_id) or abort(404) if account_id else None
    holders = account.people if account else []
    others = _others(holders)
    renewals = sorted(account.renewals, key=lambda r: (r.is_done, r.due_on)) if account else []
    change = handover.latest(account) if account else None
    today = due.today(_get_site_setting())
    return render(
        "account",
        "accounts",
        account=account,
        people=[*(("person", p) for p in holders), *others],
        holders=holders,
        others=others,
        news=handover.waiting(account) if account else [],
        change=change if change and change.changed_on == today and handover.can_undo(change) else None,
        renewals=renewals,
    )


@bp.route("/runbook/accounts/new", methods=["POST"])
@runbook_required
def runbook_account_add():
    return add_page(RunbookAccount(), "accounts", url_for("main.runbook_account"), forms.account)


@bp.route("/runbook/accounts/<int:account_id>", methods=["POST"])
@runbook_required
def runbook_account_save(account_id):
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    return save_page(account, url_for("main.runbook_account", account_id=account.id), forms.account)


# ———— Its password was changed, or something renewed ————


def _back_to(account):
    return redirect(url_for("main.runbook_account", account_id=account.id))


@bp.route("/runbook/accounts/<int:account_id>/changed", methods=["POST"])
@runbook_required
def runbook_account_changed(account_id):
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    if read_form(account, forms.account):
        mark_changed(account)
    return _back_to(account)


@bp.route("/runbook/accounts/<int:account_id>/given/<int:person_id>", methods=["POST"])
@runbook_required
def runbook_account_given(account_id, person_id):
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    if read_form(account, forms.account):
        mark_given(account, person)
    return _back_to(account)


@bp.route("/runbook/accounts/<int:account_id>/undo/<int:change_id>", methods=["POST"])
@runbook_required
def runbook_account_undo(account_id, change_id):
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    change = db.session.get(RunbookPasswordChange, change_id)
    if not change or change.account is not account or not handover.can_undo(change):
        flash("This can't be undone any more.", "danger")
    elif read_form(account, forms.account):
        mark_undone(change)
    return _back_to(account)


@bp.route("/runbook/accounts/<int:account_id>/renewed/<int:row_id>", methods=["POST"])
@runbook_required
def runbook_account_renewed(account_id, row_id):
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    row = db.session.get(RunbookRenewal, row_id)
    if not row or row.account is not account:
        abort(404)
    if read_form(account, forms.account):
        mark_renewed(row)
    return _back_to(account)
