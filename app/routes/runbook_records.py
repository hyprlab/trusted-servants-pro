# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's accounts, renewals and people, each a list with a side
pane to edit an entry, and the handover of someone who leaves."""

from flask import abort, flash, redirect, request, url_for

from .. import activity
from ..models import RunbookAccount, RunbookPasswordChange, RunbookPerson, RunbookRenewal, User, db
from ..runbook import due, forms, handover
from .core import _get_site_setting, bp
from .editor_save import _post_save_wants_json
from .runbook import NOT_HERE, matching, render, runbook_required, saved_json

# How the Accounts list can be narrowed down: key, icon, label, test.
FILTERS = (
    ("nobody", "user", "Nobody can sign in", lambda a, now: not due.reach(a)),
    ("left", "log-out", "Known to someone who left", lambda a, now: bool(due.left(a))),
    ("old", "clock", "Password over a year old", due.is_old),
    ("nowhere", "help-circle", "Password not found", lambda a, now: not a.kept_in and not a.kept_url),
)


# ———— The lists ————


def _by_name(model):
    return model.query.order_by(db.func.lower(model.name)).all()


@bp.route("/runbook/accounts")
@runbook_required
def runbook_accounts():
    q, show, now = (
        request.args.get("q", "").strip(),
        request.args.get("show", ""),
        due.today(_get_site_setting()),
    )
    every = _by_name(RunbookAccount)
    tests = {key: test for key, _icon, _label, test in FILTERS}
    rows = matching(every, q, "name", "purpose", "login", "kept_in", "support", "notes", "who")
    return render(
        "accounts",
        "accounts",
        rows=[a for a in rows if show not in tests or tests[show](a, now)],
        filters=[(key, icon, label, sum(test(a, now) for a in every)) for key, icon, label, test in FILTERS],
        show=show if show in tests else "",
        q=q,
        people=_by_name(RunbookPerson),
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
        accounts=_by_name(RunbookAccount),
    )


@bp.route("/runbook/people")
@runbook_required
def runbook_people():
    q, show = request.args.get("q", "").strip(), request.args.get("show", "")
    tests = {"holders": lambda p: p.accounts, "left": lambda p: p.has_left}
    every = _by_name(RunbookPerson)
    rows = matching(every, q, "name", "role", "phone", "email", "notes")
    return render(
        "people",
        "people",
        rows=[p for p in rows if show not in tests or tests[show](p)],
        counts={key: sum(bool(test(p)) for p in every) for key, test in tests.items()},
        show=show if show in tests else "",
        q=q,
        accounts=_by_name(RunbookAccount),
    )


# ———— Saving an entry ————


def _back(kind):
    return redirect(url_for(f"main.runbook_{kind}"))


@bp.route("/runbook/<any(accounts, renewals, people):kind>/save", methods=["POST"])
@bp.route("/runbook/<any(accounts, renewals, people):kind>/<int:row_id>/save", methods=["POST"])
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


# ———— Handover ————


def _user_of(person):
    """The TS Pro account with their email address, if they have one."""
    if not person.email:
        return None
    return User.query.filter(db.func.lower(User.email) == person.email.lower()).first()


def _back_to(person):
    return redirect(url_for("main.runbook_handover", person_id=person.id))


@bp.route("/runbook/people/<int:person_id>/handover")
@runbook_required
def runbook_handover(person_id):
    """Someone leaves: each password they know, to change."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    others = [p for p in _by_name(RunbookPerson) if p is not person and not p.has_left]
    return render(
        "handover",
        "people",
        person=person,
        items=[(a, c, c is not None and handover.can_undo(c)) for a, c in handover.items(person)],
        others=others,
        successor=handover.successor,
        user=_user_of(person),
    )


@bp.route("/runbook/people/<int:person_id>/left", methods=["POST"])
@runbook_required
def runbook_left(person_id):
    """Someone has left, or hasn't after all. Until each password they know is
    changed, it needs attention."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    handover.choose(person, request.form)
    person.has_left = request.form.get("has_left") == "1"
    person.keeps_user = False
    said = "marked as left" if person.has_left else "no longer marked as left"
    activity.log("runbook.handover", summary=f"{person.name} {said}", commit=False)
    db.session.commit()
    flash(f"{person.name} is {said}", "success")
    return _back_to(person)


@bp.route("/runbook/people/<int:person_id>/keeps-user", methods=["POST"])
@runbook_required
def runbook_keeps_user(person_id):
    """Who has left goes on using TS Pro: no need to be reminded of it."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    person.keeps_user = True
    activity.log("runbook.handover", summary=f"{person.name} keeps their TS Pro account", commit=False)
    db.session.commit()
    flash(f"{person.name} keeps their TS Pro account", "success")
    return redirect(url_for("main.runbook_attention"))


@bp.route("/runbook/people/<int:person_id>/takeovers", methods=["POST"])
@runbook_required
def runbook_takeovers(person_id):
    """Who takes over each account, to be there when its password is changed."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    handover.choose(person, request.form)
    db.session.commit()
    flash("Who takes over is saved", "success")
    return saved_json() if _post_save_wants_json() else _back_to(person)


@bp.route("/runbook/people/<int:person_id>/changed/<int:account_id>", methods=["POST"])
@runbook_required
def runbook_handed_over(person_id, account_id):
    """The password was changed: whoever was chosen takes this person's place."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    if person not in account.people:
        abort(404)
    handover.choose(person, request.form)
    handover.change(account, person, due.today(_get_site_setting()))
    activity.log("runbook.handover", summary=f"Password of {account.name} changed", commit=False)
    db.session.commit()
    flash(f"{account.name}: password changed today", "success")
    return _back_to(person)


@bp.route("/runbook/people/<int:person_id>/undo/<int:change_id>", methods=["POST"])
@runbook_required
def runbook_handover_undo(person_id, change_id):
    """The password wasn't changed after all."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    change = db.session.get(RunbookPasswordChange, change_id)
    # Undone in another tab, or the password was changed again since.
    if not change or person not in change.people or not handover.can_undo(change):
        flash("This can't be undone any more.", "danger")
        return _back_to(person)
    name = change.account.name
    handover.choose(person, request.form)
    handover.undo(change)
    activity.log("runbook.handover", summary=f"Password of {name} not changed after all", commit=False)
    db.session.commit()
    flash(f"{name}: password still to change", "success")
    return _back_to(person)
