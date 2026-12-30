# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads the run book's forms: what each field may hold, and the holders of
an account."""

from datetime import date

from ..models import RunbookAccount, RunbookContact, RunbookHolder, RunbookRenewal, User
from . import secrets


class Refused(ValueError):
    """What is wrong with a form, written for the person who filled it in."""


def text(form, name, size):
    return " ".join(form.get(name, "").split())[:size]


def long_text(form, name):
    return form.get(name, "").replace("\r\n", "\n").strip()[:100_000]


def day(form, name, label, *, required=False):
    raw = form.get(name, "").strip()
    if not raw and not required:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise Refused(f"{label} needs a date.") from None


def number(form, name, default, highest):
    raw = form.get(name, "").strip()
    return min(int(raw), highest) if raw.isdigit() else default


def link(form, name, size=500):
    """An address, with https:// when it was left out. Anything else that has
    a scheme, such as javascript:, is refused."""
    raw = text(form, name, size)
    if raw and "://" not in raw:
        raw = "https://" + raw
    if raw and not raw.lower().startswith(("http://", "https://")):
        raise Refused("A link starts with https://")
    return raw


# ———— One reader for each kind of record ————


def _named(row, form):
    row.name = text(form, "name", 160)
    if not row.name:
        raise Refused("Give it a name.")


def forget_gone(account):
    """The password is a new one: who left doesn't know it any more."""
    account.holders = [h for h in account.holders if not h.is_gone]


def _holders(row, form):
    """Who can sign in: the users ticked, and the names typed one to a line.
    Someone who lost their TS Pro account stays until the password is changed."""
    ids = {int(i) for i in form.getlist("user") if i.isdigit()}
    names = {}
    for name in form.get("others", "").split("\n"):
        if name := " ".join(name.split())[:160]:
            names.setdefault(name.lower(), name)
    kept = [
        h
        for h in row.holders
        if h.is_gone or (h.user_id in ids if h.user_id else h.name.lower() in names and not h.was_user)
    ]
    ids -= {h.user_id for h in kept}
    for h in kept:
        names.pop(h.name.lower() if not h.was_user else None, None)
    users = User.query.filter(User.id.in_(ids)).order_by(User.id) if ids else ()
    row.holders = [
        *kept,
        *(RunbookHolder(user=u, name=u.name or u.username, was_user=True) for u in users),
        *(RunbookHolder(name=name) for name in names.values()),
    ]


def _account(row, form):
    _named(row, form)
    for name, size in (("purpose", 300), ("login", 200), ("kept_in", 300), ("second_factor", 300)):
        setattr(row, name, text(form, name, size))
    row.url, row.kept_url = link(form, "url"), link(form, "kept_url")
    before, row.changed_on = row.changed_on, day(form, "changed_on", "Password last changed")
    row.notes = long_text(form, "notes")
    if before and row.changed_on and row.changed_on > before:
        forget_gone(row)
    _holders(row, form)


def _renewal(row, form):
    _named(row, form)
    row.due_on = day(form, "due_on", "Due on", required=True)
    row.every_months = number(form, "every_months", 12, 120)
    row.remind_days = number(form, "remind_days", 30, 365)
    row.cost, row.notes = text(form, "cost", 80), long_text(form, "notes")
    account = form.get("account_id", "")
    row.account_id = int(account) if account.isdigit() and RunbookAccount.query.get(int(account)) else None
    row.is_done = False


def _contact(row, form):
    _named(row, form)
    for name, size in (("role", 200), ("phone", 64), ("email", 255)):
        setattr(row, name, text(form, name, size))
    row.url, row.notes = link(form, "url"), long_text(form, "notes")


KINDS = {
    "accounts": (RunbookAccount, _account, "account"),
    "renewals": (RunbookRenewal, _renewal, "renewal"),
    "contacts": (RunbookContact, _contact, "contact"),
}

# ———— Passwords typed in by mistake ————

# Dates, numbers and addresses can't hold one; everything typed freely can.
_FREE_TEXT = (
    "title",
    "body",
    "name",
    "purpose",
    "login",
    "kept_in",
    "second_factor",
    "notes",
    "role",
    "cost",
    "others",
)


def typed(form):
    return "\n".join(form.get(name, "") for name in _FREE_TEXT)


def slips(form, row=None):
    """The lines that look like a password and weren't in ``row`` already."""
    if form.get("not_secret") == "1":
        return []
    before = "\n".join(str(getattr(row, name, "") or "") for name in _FREE_TEXT) if row else ""
    return secrets.find(typed(form), before)
