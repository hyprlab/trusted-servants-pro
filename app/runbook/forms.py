# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads the run book's forms: what each field may hold, and who can sign
in to an account."""

import re
from datetime import date

from ..models import RunbookAccount, RunbookFactor, RunbookPayment, RunbookPerson, RunbookService, db
from . import due, icons, known, secrets
from .factors import kind_of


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
    """Who can sign in from now on and may not be in the run book yet: the
    ones TS Pro knows that were chosen, and the people typed in, each a row of
    fields. Rows left empty are dropped."""
    chosen = [(k.name, k.email, k.phone, k.role) for k in known.everyone() if k.is_ticked(form)]
    columns = (form.getlist(f"new_{name}") for name in ("name", "email", "phone"))
    added = {}
    for *typed_in, role in (*chosen, *((*row, "") for row in zip(*columns, strict=False))):
        name, email, phone = (" ".join(value.split()) for value in typed_in)
        if not (name or email or phone):
            continue
        name, email, phone = (name or email or phone)[:160], email[:255], phone[:64]
        key = (email or name).lower()  # the same one twice, before they are saved
        person = _same_person(name, email) or added.get(key) or RunbookPerson(name=name, email=email)
        person.email, person.phone = person.email or email, person.phone or phone
        person.role = person.role or role[:200]
        added[key] = person
        yield person


def _ticked(model, form, name):
    """The records of ``model`` whose boxes are ticked."""
    ids = {int(i) for i in form.getlist(name) if i.isdigit()}
    return model.query.filter(model.id.in_(ids)).all() if ids else []


def _factors(account, form):
    """The ways to get an account's two-factor codes, each a row with its kind
    and where the code is found. The rows it has are used again."""
    rows = zip(form.getlist("factor_kind"), form.getlist("factor_detail"), strict=False)
    typed_in = [(kind, " ".join(detail.split())[:300]) for kind, detail in rows if kind or detail.strip()]
    before = [*account.factors, *(RunbookFactor() for _ in typed_in)]
    kept = before[: len(typed_in)]
    for factor, (kind, detail) in zip(kept, typed_in, strict=True):
        factor.kind = kind if kind in RunbookFactor.KINDS else kind_of(detail)
        factor.detail = detail
    return kept


def account(row, form):
    _named(row, form)
    sizes = {"purpose": 300, "login": 200, "kept_in": 300, "support": 300}
    for name, size in sizes.items():
        setattr(row, name, text(form, name, size))
    row.has_two_factor = form.get("has_two_factor") == "1"
    row.factors = _factors(row, form) if row.has_two_factor else []
    row.url, row.icon = link(form, "url"), icons.chosen(form.get("icon", ""))
    before, row.changed_on = row.changed_on, day(form, "changed_on", "Password last changed")
    row.notes = long_text(form, "notes")
    row.people = list(dict.fromkeys([*_ticked(RunbookPerson, form, "person"), *_new_people(form)]))
    if before and row.changed_on and row.changed_on > before:
        forget_left(row)
    services(row, form)


_SERVICE = ("id", "icon", "name", "due_on", "every_months", "remind_days", "cost", "payment_id", "notes")


def _service(row, typed):
    row.name = text(typed, "name", 160)
    if not row.name:
        raise Refused("Give the service a name.")
    row.icon = icons.chosen(typed["icon"])
    before = row.due_on, row.every_months
    row.due_on = day(typed, "due_on", row.name, required=True)
    row.every_months = number(typed, "every_months", 12, 120)
    row.remind_days = number(typed, "remind_days", 30, 365)
    row.cost, row.notes = text(typed, "cost", 80), long_text(typed, "notes")
    paid_with = typed["payment_id"]
    row.payment = db.session.get(RunbookPayment, int(paid_with)) if paid_with.isdigit() else None
    if before != (row.due_on, row.every_months):
        row.is_done = False  # one that was done has a new date


def services(account, form):
    """The services of an account, each a row of ``service_`` fields. Only one
    in ``service_gone`` is deleted: another tab may have added more."""
    gone = form.getlist("service_gone")
    account.services = [r for r in account.services if str(r.id) not in gone]
    known = {str(r.id): r for r in account.services}
    for values in zip(*(form.getlist(f"service_{name}") for name in _SERVICE), strict=False):
        typed = dict(zip(_SERVICE, values, strict=True))
        row = known.get(typed["id"])
        if row is None:
            if typed["id"] or not any(typed[name].strip() for name in ("name", "due_on", "cost", "notes")):
                continue  # deleted in another tab, or left empty
            row = RunbookService()
            account.services.append(row)
        _service(row, typed)


def person(row, form):
    _named(row, form)
    if text(form, "email", 255) != row.email:
        row.keeps_user = False  # that was about another TS Pro account
    for name, size in (("role", 200), ("phone", 64), ("email", 255)):
        setattr(row, name, text(form, name, size))
    row.url, row.notes = link(form, "url"), long_text(form, "notes")
    row.accounts = _ticked(RunbookAccount, form, "account")


def _expires(form):
    """The month on a card, such as 09/28, as its last day."""
    raw = text(form, "expires", 10)
    found = re.fullmatch(r"(0?[1-9]|1[0-2]) ?[/-]? ?(?:20)?([0-9]{2})", raw)
    if raw and not found:
        raise Refused("Enter the expiration date as it is on the card, such as 09/28.")
    return due.month_end(2000 + int(found[2]), int(found[1])) if found else None


def payment(row, form):
    """What services are paid with. A card has its last four digits and a
    billing address, a payment app who to look for there."""
    row.kind = form.get("kind", "")
    if row.kind not in {**RunbookPayment.CARDS, **RunbookPayment.APPS}:
        raise Refused("Choose the type of payment method.")
    row.holder, row.notes = text(form, "holder", 160), long_text(form, "notes")
    row.last4 = text(form, "last4", 20) if row.is_card else ""
    if row.last4 and not re.fullmatch(r"[0-9]{4}", row.last4):
        raise Refused("Enter only the last four digits of the card.")
    for name, size in (("address", 500), ("city", 120), ("state", 80), ("zip", 20)):
        setattr(row, f"billing_{name}", text(form, f"billing_{name}", size) if row.is_card else "")
    row.due_on = _expires(form) if row.is_card else None
    row.remind_days = number(form, "remind_days", 30, 365)
    row.handle = "" if row.is_card else text(form, "handle", 255)
    row.services = _ticked(RunbookService, form, "service")


KINDS = {
    "accounts": (RunbookAccount, account, "account"),
    "services": (RunbookService, services, "service"),
    "payments": (RunbookPayment, payment, "payment method"),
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
    "factor_detail",
    "notes",
    "role",
    "cost",
    "support",
    "holder",
    "billing_address",
    "new_name",
    "service_name",
    "service_cost",
    "service_notes",
)


def typed(form):
    return "\n".join(value for name in _FREE_TEXT for value in form.getlist(name))


def slips(form, row=None):
    """The lines that look like a password and weren't in ``row`` already."""
    if form.get("not_secret") == "1":
        return []
    rows = [row, *getattr(row, "services", [])]
    before = [str(getattr(r, name, "") or "") for r in rows for name in _FREE_TEXT]
    before = "\n".join([*before, *(f.detail for f in getattr(row, "factors", []))])
    return secrets.find(typed(form), before)
