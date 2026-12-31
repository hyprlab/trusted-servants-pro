# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whom people ask about TS Pro, shown in Need help?, and who is shown beside
the website's contact form. Each fellowship decides who that is: an officer,
an admin, or a person or committee typed in.

``SiteSetting.help_contact`` keeps the first choice: nothing for nobody,
``officer:3``, ``user:5``, or ``other`` for the ``help_*`` columns.
``contact_form_contact`` keeps the second: ``help`` for the same one, an
officer, or nobody. Officers and admins are looked up each time, so their
details are never out of date."""

from dataclasses import dataclass

from .models import IntergroupOfficer, User, db

NOBODY, OTHER = "", "other"
FIELDS = ("title", "name", "email", "phone")


@dataclass(frozen=True)
class Contact:
    token: str = NOBODY
    title: str = ""
    name: str = ""
    email: str = ""
    phone: str = ""

    @property
    def label(self):
        return ": ".join(filter(None, (self.title, self.name)))

    def __bool__(self):
        return bool(self.name or self.email or self.phone)


def _text(row, *columns):
    return [(getattr(row, column, None) or "").strip() for column in columns]


def typed_in(site):
    return Contact(OTHER, *_text(site, *(f"help_{field}" for field in FIELDS)))


def _officer(row):
    return Contact(f"officer:{row.id}", *_text(row, "role", "name", "email", "phone"))


def _admin(user):
    return Contact(f"user:{user.id}", "TS Pro admin", *_text(user, "display_name", "email", "phone"))


def officers():
    """Every officer there is a name, an email or a phone number for."""
    rows = IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
    return [contact for contact in map(_officer, rows) if contact]


def admins():
    rows = User.query.filter_by(role="admin", disabled=False)
    return [_admin(user) for user in rows.order_by(db.func.lower(User.display_name))]


def _find(site, token):
    kind, _, id = token.partition(":")
    if token == OTHER:
        return typed_in(site)
    if kind == "officer" and id.isdigit():
        row = db.session.get(IntergroupOfficer, int(id))
        return _officer(row) if row else None
    if kind == "user" and id.isdigit():
        user = db.session.get(User, int(id))
        return _admin(user) if user and user.is_admin() and not user.disabled else None
    return None


def of(site):
    """The contact in Need help?: empty while nobody is chosen, and once
    whoever was is gone from the officers or the admins."""
    return _find(site, getattr(site, "help_contact", None) or NOBODY) or Contact()


def on_website(site):
    """The contact beside the website's contact form."""
    token = getattr(site, "contact_form_contact", None) or NOBODY
    return of(site) if token == "help" else _find(site, token) or Contact()


def choose_on_website(site, token):
    """Take that choice. The caller commits."""
    known = token == "help" or (token.startswith("officer:") and _find(site, token) is not None)
    site.contact_form_contact = token if known else None


def choose(site, form):
    """Take the choice from a form. Typed-in details are kept while someone
    else is chosen. The caller commits."""
    token = form.get("help_contact", NOBODY)
    site.help_contact = token if _find(site, token) is not None else None
    for field in FIELDS:
        if f"help_{field}" in form:
            setattr(site, f"help_{field}", form[f"help_{field}"].strip()[:200] or None)
