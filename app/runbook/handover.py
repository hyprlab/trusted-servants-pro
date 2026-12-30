# SPDX-License-Identifier: AGPL-3.0-or-later
"""Handing over: each password someone knows is changed, and kept on their
list as changed so that it can be undone."""

from ..models import RunbookPasswordChange, RunbookPerson, RunbookTakeover, db


def latest(account):
    """The last change of an account's password that was marked here."""
    return account.changes[-1] if account.changes else None


def can_undo(change):
    """Only the last one: undoing an earlier one would bring back a date and
    people that a later change has replaced."""
    account = change.account
    return change is latest(account) and account.changed_on == change.changed_on


def items(person):
    """Every account on someone's handover, by name, each with its change or
    None while the password is still to change."""
    done = {c.account: c for c in person.changes if c.account not in person.accounts}
    rows = [*((a, None) for a in person.accounts), *done.items()]
    return sorted(rows, key=lambda row: (row[0].name.lower(), row[0].id))


def successor(account, person):
    """Who was chosen to take over, if anyone."""
    return next((t.to for t in account.takeovers if t.person is person), None)


def choose(person, form):
    """Keep who takes over each account, from the fields ``to_<account id>``."""
    for account in person.accounts:
        to = form.get(f"to_{account.id}")
        if to is None:
            continue
        new = db.session.get(RunbookPerson, int(to)) if to.isdigit() else None
        row = next((t for t in account.takeovers if t.person is person), None)
        if new is None or new is person:
            if row:
                account.takeovers.remove(row)
        elif row:
            row.to = new
        else:
            account.takeovers.append(RunbookTakeover(person=person, to=new))


def change(account, person, today):
    """The password is a new one: this person doesn't know it, nor does anyone
    else who left. Whoever was chosen takes over."""
    new = successor(account, person)
    gone = [p for p in account.people if p is person or p.has_left]
    account.people = [p for p in account.people if p not in gone]
    added = new if new and new not in account.people else None
    if added:
        account.people.append(added)
    account.changes.append(
        RunbookPasswordChange(changed_on=today, before=account.changed_on, people=gone, added=added)
    )
    account.changed_on = today


def undo(change):
    """It wasn't changed after all: everything as it was before."""
    account = change.account
    if change.added in account.people:
        account.people.remove(change.added)
    account.people.extend(p for p in change.people if p not in account.people)
    account.changed_on = change.before
    account.changes.remove(change)
