# SPDX-License-Identifier: AGPL-3.0-or-later
"""A password is changed: who left no longer knows it, and keeps it on their
list as changed so that it can be undone. Who stays is given the new one."""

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


def change(account, today, by=""):
    """The password is a new one, for everyone who signs in with it. Who left
    doesn't know it. The others are to be given it, but for whoever changed it
    (``by``, an email address)."""
    gone = [p for p in account.people if p.has_left]
    account.people = [p for p in account.people if p not in gone]
    news = [p for p in account.people if not by or p.email.lower() != by.lower()]
    account.changes.append(
        RunbookPasswordChange(changed_on=today, before=account.changed_on, people=gone, waiting=news)
    )
    account.changed_on = today


def waiting(account):
    """Who can sign in and still needs the new password."""
    change = latest(account)
    return [p for p in account.people if p in change.waiting and not p.has_left] if change else []


def given(account, person):
    """They have the new password now."""
    if person in waiting(account):
        latest(account).waiting.remove(person)


def undo(change):
    """It wasn't changed after all: everything as it was before."""
    account = change.account
    account.people.extend(p for p in change.people if p not in account.people)
    account.changed_on = change.before
    account.changes.remove(change)
