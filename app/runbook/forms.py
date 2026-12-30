# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads the run book's forms: what each field may hold, and who can sign
in to an account."""

from datetime import date
from types import SimpleNamespace

from ..models import RunbookAccount, RunbookPerson, RunbookRenewal, User, db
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


def _of_user(user):
    """What the run book takes over from a TS Pro user."""
    return SimpleNamespace(
        id=user.id,
        username=user.username,
        name=user.name or user.username,
        email=user.email,
        phone=user.phone or "",
    )


def other_users():
    """The TS Pro users who aren't in the run book, by the rule of
    ``_same_person``."""
    people = RunbookPerson.query.all()
    emails = {p.email.lower() for p in people if p.email}
    names = {p.name.lower() for p in people if not p.email}
    users = map(_of_user, User.query.filter_by(disabled=False))
    return [u for u in users if u.email.lower() not in emails and u.name.lower() not in names]


def _new_people(form):
    """Who can sign in from now on and may not be in the run book yet: the TS
    Pro users that were chosen, and the people typed in, each a row of fields.
    Rows left empty are dropped."""
    chosen = [(u.name, u.email, u.phone) for u in map(_of_user, _ticked(User, form, "user"))]
    columns = (form.getlist(f"new_{name}") for name in ("name", "email", "phone"))
    added = {}
    for typed_in in (*chosen, *zip(*columns, strict=False)):
        name, email, phone = (" ".join(value.split()) for value in typed_in)
        if not (name or email or phone):
            continue
        name, email, phone = (name or email or phone)[:160], email[:255], phone[:64]
        key = (email or name).lower()  # the same one twice, before they are saved
        person = _same_person(name, email) or added.get(key) or RunbookPerson(name=name, email=email)
        person.email, person.phone = person.email or email, person.phone or phone
        added[key] = person
        yield person


def _ticked(model, form, name):
    """The records of ``model`` whose boxes are ticked."""
    ids = {int(i) for i in form.getlist(name) if i.isdigit()}
    return model.query.filter(model.id.in_(ids)).all() if ids else []


def account(row, form):
    _named(row, form)
    sizes = {"purpose": 300, "login": 200, "kept_in": 300, "second_factor": 300, "support": 300}
    for name, size in sizes.items():
        setattr(row, name, text(form, name, size))
    row.url = link(form, "url")
    before, row.changed_on = row.changed_on, day(form, "changed_on", "Password last changed")
    row.notes = long_text(form, "notes")
    row.people = list(dict.fromkeys([*_ticked(RunbookPerson, form, "person"), *_new_people(form)]))
    if before and row.changed_on and row.changed_on > before:
        forget_left(row)
    renewals(row, form)


_RENEWAL = ("id", "name", "due_on", "every_months", "remind_days", "cost", "notes")


def _renewal(row, typed):
    row.name = text(typed, "name", 160)
    if not row.name:
        raise Refused("Give the renewal a name.")
    before = row.due_on, row.every_months
    row.due_on = day(typed, "due_on", row.name, required=True)
    row.every_months = number(typed, "every_months", 12, 120)
    row.remind_days = number(typed, "remind_days", 30, 365)
    row.cost, row.notes = text(typed, "cost", 80), long_text(typed, "notes")
    if before != (row.due_on, row.every_months):
        row.is_done = False  # one that was done has a new date


def renewals(account, form):
    """The renewals of an account, each a row of ``renewal_`` fields. Only one
    in ``renewal_gone`` is deleted: another tab may have added more."""
    gone = form.getlist("renewal_gone")
    account.renewals = [r for r in account.renewals if str(r.id) not in gone]
    known = {str(r.id): r for r in account.renewals}
    for values in zip(*(form.getlist(f"renewal_{name}") for name in _RENEWAL), strict=False):
        typed = dict(zip(_RENEWAL, values, strict=True))
        row = known.get(typed["id"])
        if row is None:
            if typed["id"] or not any(typed[name].strip() for name in ("name", "due_on", "cost", "notes")):
                continue  # deleted in another tab, or left empty
            row = RunbookRenewal()
            account.renewals.append(row)
        _renewal(row, typed)


def person(row, form):
    _named(row, form)
    if text(form, "email", 255) != row.email:
        row.keeps_user = False  # that was about another TS Pro account
    for name, size in (("role", 200), ("phone", 64), ("email", 255)):
        setattr(row, name, text(form, name, size))
    row.url, row.notes = link(form, "url"), long_text(form, "notes")
    row.accounts = _ticked(RunbookAccount, form, "account")


KINDS = {
    "accounts": (RunbookAccount, account, "account"),
    "renewals": (RunbookRenewal, renewals, "renewal"),
    "people": (RunbookPerson, person, "person"),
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
    "renewal_name",
    "renewal_cost",
    "renewal_notes",
)


def typed(form):
    return "\n".join(value for name in _FREE_TEXT for value in form.getlist(name))


def slips(form, row=None):
    """The lines that look like a password and weren't in ``row`` already."""
    if form.get("not_secret") == "1":
        return []
    rows = [row, *getattr(row, "renewals", [])]
    before = "\n".join(str(getattr(r, name, "") or "") for r in rows for name in _FREE_TEXT)
    return secrets.find(typed(form), before)
