# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's people: the list, and a page for each to edit them and to
hand over what they can sign in to when they leave."""

from flask import abort, flash, redirect, request, url_for

from .. import activity
from ..models import RunbookAccount, RunbookPasswordChange, RunbookPerson, User, db
from ..runbook import forms, handover, known
from .core import bp
from .runbook import in_order, matching, render, runbook_required
from .runbook_records import add_page, by_name, mark_changed, mark_given, mark_undone, read_form, save_page

COLUMNS = {
    "name": lambda p: p.name.lower(),
    "phone": lambda p: p.phone,
    "email": lambda p: p.email.lower(),
}


@bp.route("/runbook/people")
@runbook_required
def runbook_people():
    q = request.args.get("q", "").strip()
    rows = matching(by_name(RunbookPerson), q, "name", "role", "phone", "email", "notes")
    rows, sort = in_order(rows, COLUMNS, "name")
    return render("people", "people", rows=rows, q=q, sort=sort, users=known.user_emails())


# ———— One person ————


def _user_of(person):
    """The TS Pro account with their email address, if they have one."""
    if not person.email:
        return None
    return User.query.filter(db.func.lower(User.email) == person.email.lower()).first()


@bp.route("/runbook/people/new")
@bp.route("/runbook/people/<int:person_id>")
@runbook_required
def runbook_person(person_id=None):
    person = db.session.get(RunbookPerson, person_id) or abort(404) if person_id else None
    rows = handover.items(person) if person else []
    listed = {account for account, _change in rows}
    rows += [(account, None) for account in by_name(RunbookAccount) if account not in listed]
    return render(
        "person",
        "people",
        person=person,
        items=[(a, c, c is not None and handover.can_undo(c)) for a, c in rows],
        news=[a for a in person.accounts if person in handover.waiting(a)] if person else [],
        user=_user_of(person) if person else None,
        users=known.user_emails(),
        people={} if person else known.grouped(known.others()),
    )


def _back_to(person):
    return redirect(url_for("main.runbook_person", person_id=person.id))


def _read(person):
    """Keep what is on the page. Every button on it sends all of it, so
    nothing typed is lost."""
    return read_form(person, forms.person)


@bp.route("/runbook/people/new", methods=["POST"])
@runbook_required
def runbook_person_add():
    back = url_for("main.runbook_person")
    return add_page(RunbookPerson(), "people", back, forms.person)


@bp.route("/runbook/people/<int:person_id>", methods=["POST"])
@runbook_required
def runbook_person_save(person_id):
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    back = url_for("main.runbook_person", person_id=person.id)
    return save_page(person, back, forms.person)


# ———— Handing over ————


@bp.route("/runbook/people/<int:person_id>/left", methods=["POST"])
@runbook_required
def runbook_left(person_id):
    """Someone has left, or hasn't after all. Until each password they know is
    changed, it needs attention."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    if not _read(person):
        return _back_to(person)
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


def _person_and_account(person_id, account_id):
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    return person, db.session.get(RunbookAccount, account_id) or abort(404)


@bp.route("/runbook/people/<int:person_id>/changed/<int:account_id>", methods=["POST"])
@runbook_required
def runbook_handed_over(person_id, account_id):
    """The password was changed: this person, who has left, no longer knows it."""
    person, account = _person_and_account(person_id, account_id)
    if not _read(person):
        return _back_to(person)
    if person not in account.people or not person.has_left:
        abort(404)
    mark_changed(account)
    return _back_to(person)


@bp.route("/runbook/people/<int:person_id>/given/<int:account_id>", methods=["POST"])
@runbook_required
def runbook_person_given(person_id, account_id):
    person, account = _person_and_account(person_id, account_id)
    if _read(person):
        mark_given(account, person)
    return _back_to(person)


@bp.route("/runbook/people/<int:person_id>/undo/<int:change_id>", methods=["POST"])
@runbook_required
def runbook_handover_undo(person_id, change_id):
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    change = db.session.get(RunbookPasswordChange, change_id)
    # Undone in another tab, or the password was changed again since.
    if not change or person not in change.people or not handover.can_undo(change):
        flash("This can't be undone any more.", "danger")
    elif _read(person):
        mark_undone(change)
    return _back_to(person)
