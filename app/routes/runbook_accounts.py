# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's accounts: the list, and a page for each with where its
password is kept and who can sign in."""

from flask import abort, request, url_for

from ..models import RunbookAccount, RunbookPerson, db
from ..runbook import due, forms
from .core import _get_site_setting, bp
from .runbook import matching, render, runbook_required
from .runbook_records import add_page, by_name, save_page

# How the Accounts list can be narrowed down: key, icon, label, test.
FILTERS = (
    ("nobody", "user", "Nobody can sign in", lambda a, now: not due.reach(a)),
    ("left", "log-out", "Known to someone who left", lambda a, now: bool(due.left(a))),
    ("old", "clock", "Password over a year old", due.is_old),
    ("nowhere", "help-circle", "Password not found", lambda a, now: not a.kept_in and not a.kept_url),
)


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
    )


# ———— One account ————


@bp.route("/runbook/accounts/new")
@bp.route("/runbook/accounts/<int:account_id>")
@runbook_required
def runbook_account(account_id=None):
    account = db.session.get(RunbookAccount, account_id) or abort(404) if account_id else None
    holders = account.people if account else []
    # Who left can only be taken off, not added.
    more = [p for p in by_name(RunbookPerson) if p not in holders and not p.has_left]
    renewals = sorted(account.renewals, key=lambda r: (r.is_done, r.due_on)) if account else []
    return render(
        "account", "accounts", account=account, people=[*holders, *more], holders=holders, renewals=renewals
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
