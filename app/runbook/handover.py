# SPDX-License-Identifier: AGPL-3.0-or-later
"""Handing over: each password someone knows is changed, and kept on their
list as changed so that it can be undone."""

from ..models import RunbookPasswordChange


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


def change(account, person, new, today):
    """The password is a new one: this person doesn't know it, nor does anyone
    else who left. ``new`` is who takes over, or None."""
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
