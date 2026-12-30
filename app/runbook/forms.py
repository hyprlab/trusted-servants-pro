# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads the run book's forms: what each field may hold, and who can sign
in to an account."""

from datetime import date

from ..models import RunbookAccount, RunbookPerson, RunbookRenewal, db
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


def forget_left(account):
    """The password is a new one: who left doesn't know it any more."""
    account.people = [p for p in account.people if not p.has_left]


def _same_person(name, email):
    """Someone in the run book already, so nobody is in it twice: by address,
    or by name when one of the two has no address."""
    if email:
        found = RunbookPerson.query.filter(db.func.lower(RunbookPerson.email) == email.lower()).first()
        if found:
            return found
    namesakes = RunbookPerson.query.filter(db.func.lower(RunbookPerson.name) == name.lower())
    return (namesakes.filter_by(email="") if email else namesakes).first()


def _new_people(form):
    """The people typed in on an account, each a row of fields. Rows left
    empty are dropped."""
    columns = (form.getlist(f"new_{name}") for name in ("name", "email", "phone"))
    for typed_in in zip(*columns, strict=False):
        name, email, phone = (" ".join(value.split()) for value in typed_in)
        if not (name or email or phone):
            continue
        name, email, phone = (name or email or phone)[:160], email[:255], phone[:64]
        person = _same_person(name, email) or RunbookPerson(name=name, email=email)
        person.email, person.phone = person.email or email, person.phone or phone
        yield person


def _ticked(model, form, name):
    """The records of ``model`` whose boxes are ticked."""
    ids = {int(i) for i in form.getlist(name) if i.isdigit()}
    return model.query.filter(model.id.in_(ids)).all() if ids else []


def _account(row, form):
    _named(row, form)
    sizes = {"purpose": 300, "login": 200, "kept_in": 300, "second_factor": 300, "support": 300}
    for name, size in sizes.items():
        setattr(row, name, text(form, name, size))
    row.url, row.kept_url = link(form, "url"), link(form, "kept_url")
    before, row.changed_on = row.changed_on, day(form, "changed_on", "Password last changed")
    row.notes = long_text(form, "notes")
    row.people = list(dict.fromkeys([*_ticked(RunbookPerson, form, "person"), *_new_people(form)]))
    if before and row.changed_on and row.changed_on > before:
        forget_left(row)


def _renewal(row, form):
    _named(row, form)
    row.due_on = day(form, "due_on", "Due on", required=True)
    row.every_months = number(form, "every_months", 12, 120)
    row.remind_days = number(form, "remind_days", 30, 365)
    row.cost, row.notes = text(form, "cost", 80), long_text(form, "notes")
    account = form.get("account_id", "")
    row.account_id = int(account) if account.isdigit() and RunbookAccount.query.get(int(account)) else None
    row.is_done = False


def _person(row, form):
    _named(row, form)
    if text(form, "email", 255) != row.email:
        row.keeps_user = False  # that was about another TS Pro account
    for name, size in (("role", 200), ("phone", 64), ("email", 255)):
        setattr(row, name, text(form, name, size))
    row.url, row.notes = link(form, "url"), long_text(form, "notes")
    row.accounts = _ticked(RunbookAccount, form, "account")


KINDS = {
    "accounts": (RunbookAccount, _account, "account"),
    "renewals": (RunbookRenewal, _renewal, "renewal"),
    "people": (RunbookPerson, _person, "person"),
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
    "support",
    "new_name",
)


def typed(form):
    return "\n".join(value for name in _FREE_TEXT for value in form.getlist(name))


def slips(form, row=None):
    """The lines that look like a password and weren't in ``row`` already."""
    if form.get("not_secret") == "1":
        return []
    before = "\n".join(str(getattr(row, name, "") or "") for name in _FREE_TEXT) if row else ""
    return secrets.find(typed(form), before)
