# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's accounts, renewals and contacts, each a list with a side
pane to edit an entry, and the handover of someone who leaves."""

from flask import abort, flash, redirect, request, url_for

from .. import activity
from ..models import RunbookAccount, RunbookContact, RunbookHolder, RunbookRenewal, User, db
from ..runbook import due, forms
from .core import _get_site_setting, bp
from .runbook import NOT_HERE, matching, render, runbook_required

# How the Accounts list can be narrowed down: key, icon, label, test.
FILTERS = (
    ("alone", "user", "One person or none", lambda a, now: due.reach(a) < 2),
    ("left", "log-out", "Known to someone who left", lambda a, now: bool(due.left(a))),
    ("old", "clock", "Password over a year old", due.is_old),
    ("nowhere", "help-circle", "Password not found", lambda a, now: not a.kept_in and not a.kept_url),
)


def _people():
    users = User.query.filter_by(disabled=False).all()
    return sorted(users, key=lambda u: (u.name or u.username).lower())


# ———— The lists ————


@bp.route("/runbook/accounts")
@runbook_required
def runbook_accounts():
    q, show, now = (
        request.args.get("q", "").strip(),
        request.args.get("show", ""),
        due.today(_get_site_setting()),
    )
    every = RunbookAccount.query.order_by(db.func.lower(RunbookAccount.name)).all()
    tests = {key: test for key, _icon, _label, test in FILTERS}
    rows = matching(every, q, "name", "purpose", "login", "kept_in", "notes")
    return render(
        "accounts",
        "accounts",
        rows=[a for a in rows if show not in tests or tests[show](a, now)],
        filters=[(key, icon, label, sum(test(a, now) for a in every)) for key, icon, label, test in FILTERS],
        show=show if show in tests else "",
        q=q,
        people=_people(),
    )


@bp.route("/runbook/renewals")
@runbook_required
def runbook_renewals():
    q = request.args.get("q", "").strip()
    rows = RunbookRenewal.query.order_by(RunbookRenewal.is_done, RunbookRenewal.due_on).all()
    accounts = RunbookAccount.query.order_by(db.func.lower(RunbookAccount.name)).all()
    return render(
        "renewals", "renewals", rows=matching(rows, q, "name", "cost", "notes"), q=q, accounts=accounts
    )


@bp.route("/runbook/contacts")
@runbook_required
def runbook_contacts():
    q = request.args.get("q", "").strip()
    rows = RunbookContact.query.order_by(db.func.lower(RunbookContact.name)).all()
    return render(
        "contacts", "contacts", rows=matching(rows, q, "name", "role", "phone", "email", "notes"), q=q
    )


# ———— Saving an entry ————


def _back(kind):
    return redirect(url_for(f"main.runbook_{kind}"))


@bp.route("/runbook/<any(accounts, renewals, contacts):kind>/save", methods=["POST"])
@bp.route("/runbook/<any(accounts, renewals, contacts):kind>/<int:row_id>/save", methods=["POST"])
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


@bp.route("/runbook/<any(accounts, renewals, contacts):kind>/<int:row_id>/delete", methods=["POST"])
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


# ———— Handover ————


def _holders():
    """Everyone who can sign in to something, with how much: ``{person: (name, holdings)}``."""
    found = {}
    for h in RunbookHolder.query.all():
        found.setdefault(h.person, (h.label, []))[1].append(h)
    return dict(sorted(found.items(), key=lambda entry: entry[1][0].lower()))


@bp.route("/runbook/handover")
@runbook_required
def runbook_handover():
    holders, who = _holders(), request.args.get("who", "")
    name, held = holders.get(who, ("", []))
    user = db.session.get(User, int(who[1:])) if who[:1] == "u" and who[1:].isdigit() else None
    return render(
        "handover",
        "handover",
        holders=holders,
        who=who,
        name=name or (user and (user.name or user.username)) or who[1:],
        held=sorted(held, key=lambda h: h.account.name.lower()),
        user=user,
        people=_people(),
    )


@bp.route("/runbook/handover/<int:holder_id>/changed", methods=["POST"])
@runbook_required
def runbook_handed_over(holder_id):
    """The password was changed: this person doesn't know it, nor does anyone
    else who left. Someone new may take their place."""
    holder = db.session.get(RunbookHolder, holder_id) or abort(404)
    account, who = holder.account, holder.person
    account.holders.remove(holder)
    forms.forget_gone(account)
    new = request.form.get("to", "")
    user = db.session.get(User, int(new)) if new.isdigit() else None
    if user and user.id not in {h.user_id for h in account.holders}:
        account.holders.append(RunbookHolder(user=user, name=user.name or user.username, was_user=True))
    account.changed_on = due.today(_get_site_setting())
    activity.log("runbook.handover", summary=f"Password of {account.name} changed", commit=False)
    db.session.commit()
    flash(f"{account.name}: password changed today", "success")
    return redirect(url_for("main.runbook_handover", who=who))
