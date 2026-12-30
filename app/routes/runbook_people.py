# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's people: the list, and a page for each to edit them and to
hand over what they can sign in to when they leave."""

from flask import abort, flash, jsonify, redirect, request, url_for

from .. import activity
from ..models import RunbookAccount, RunbookPasswordChange, RunbookPerson, User, db
from ..runbook import due, forms, handover
from .core import _get_site_setting, bp
from .editor_save import _editor_save_failed, _post_save_wants_json
from .runbook import NOT_HERE, matching, render, runbook_required
from .runbook_records import by_name


@bp.route("/runbook/people")
@runbook_required
def runbook_people():
    q, show = request.args.get("q", "").strip(), request.args.get("show", "")
    tests = {"holders": lambda p: p.accounts, "left": lambda p: p.has_left}
    every = by_name(RunbookPerson)
    rows = matching(every, q, "name", "role", "phone", "email", "notes")
    return render(
        "people",
        "people",
        rows=[p for p in rows if show not in tests or tests[show](p)],
        counts={key: sum(bool(test(p)) for p in every) for key, test in tests.items()},
        show=show if show in tests else "",
        q=q,
    )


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
    return render(
        "person",
        "people",
        person=person,
        items=[(a, c, c is not None and handover.can_undo(c)) for a, c in rows],
        more=[a for a in by_name(RunbookAccount) if a not in listed],
        others=[p for p in by_name(RunbookPerson) if p is not person and not p.has_left],
        successor=handover.successor,
        user=_user_of(person) if person else None,
    )


def _back_to(person):
    return redirect(url_for("main.runbook_person", person_id=person.id))


def _read(person):
    """Take over what is on the page. Every button on it sends all of it, so
    nothing typed is lost. False, with nothing kept, when it can't be saved."""
    try:
        if forms.slips(request.form, person):
            raise forms.Refused(NOT_HERE)
        with db.session.no_autoflush:
            forms.person(person, request.form)
            handover.choose(person, request.form)
    except forms.Refused as refused:
        db.session.rollback()
        flash(str(refused), "danger")
        return False
    return True


@bp.route("/runbook/people/new", methods=["POST"])
@runbook_required
def runbook_person_add():
    person = RunbookPerson()
    if not _read(person):
        return redirect(url_for("main.runbook_person"))
    db.session.add(person)
    db.session.commit()
    flash(f"{person.name} added", "success")
    return redirect(url_for("main.runbook_people"))


@bp.route("/runbook/people/<int:person_id>", methods=["POST"])
@runbook_required
def runbook_person_save(person_id):
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    if not _read(person):
        return _editor_save_failed() if _post_save_wants_json() else _back_to(person)
    db.session.commit()
    flash(f"{person.name} saved", "success")
    if _post_save_wants_json():
        # Loaded again: an account just ticked has more to it now.
        return jsonify({"ok": True, "redirect": url_for("main.runbook_person", person_id=person.id)})
    return _back_to(person)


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


@bp.route("/runbook/people/<int:person_id>/changed/<int:account_id>", methods=["POST"])
@runbook_required
def runbook_handed_over(person_id, account_id):
    """The password was changed: whoever was chosen takes this person's place."""
    person = db.session.get(RunbookPerson, person_id) or abort(404)
    account = db.session.get(RunbookAccount, account_id) or abort(404)
    if person not in account.people:
        abort(404)
    if not _read(person):
        return _back_to(person)
    if person not in account.people:
        account.people.append(person)  # their box was cleared as well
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
    if not _read(person):
        return _back_to(person)
    name = change.account.name
    handover.undo(change)
    activity.log("runbook.handover", summary=f"Password of {name} not changed after all", commit=False)
    db.session.commit()
    flash(f"{name}: password still to change", "success")
    return _back_to(person)
