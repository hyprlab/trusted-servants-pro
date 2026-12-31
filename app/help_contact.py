# SPDX-License-Identifier: AGPL-3.0-or-later
"""Whom people ask about TS Pro, shown in Need help?, and who is shown beside
the website's contact form. Each fellowship decides who that is: up to two of
the officers, the admins, or people or committees typed in.

``SiteSetting.help_contact`` keeps the choice: nothing for nobody,
``officer:3``, ``user:5``, or ``other`` for the ``help_*`` columns. The second
contact is in the same columns ending in ``_2``. ``contact_form_contact`` is
``help`` for the same people, an officer, or nobody. Officers and admins are looked up each time, so their
details are never out of date."""

from dataclasses import dataclass

from .models import IntergroupOfficer, User, db

NOBODY, OTHER = "", "other"
FIELDS = ("title", "name", "email", "phone")
SLOTS = ("", "_2")  # how the columns of each contact end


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


def _typed_in(site, slot):
    return Contact(OTHER, *_text(site, *(f"help_{field}{slot}" for field in FIELDS)))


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


def _find(token):
    kind, _, id = token.partition(":")
    if kind == "officer" and id.isdigit():
        row = db.session.get(IntergroupOfficer, int(id))
        return _officer(row) if row else None
    if kind == "user" and id.isdigit():
        user = db.session.get(User, int(id))
        return _admin(user) if user and user.is_admin() and not user.disabled else None
    return None


def chosen(site):
    """The contact in each slot: empty while nobody is chosen, and once
    whoever was is gone from the officers or the admins."""
    tokens = [(slot, getattr(site, f"help_contact{slot}", None) or NOBODY) for slot in SLOTS]
    return [_typed_in(site, slot) if t == OTHER else _find(t) or Contact() for slot, t in tokens]


def of(site):
    """The contacts in Need help?, each once."""
    return list(dict.fromkeys(filter(None, chosen(site))))


def on_website(site):
    """The contacts beside the website's contact form."""
    token = getattr(site, "contact_form_contact", None) or NOBODY
    return of(site) if token == "help" else list(filter(None, [_find(token)]))


def choose_on_website(site, token):
    """Take that choice. The caller commits."""
    known = token == "help" or (token.startswith("officer:") and _find(token) is not None)
    site.contact_form_contact = token if known else None


def choose(site, form):
    """Take the choices a form has. Typed-in details are kept while someone
    else is chosen. The caller commits."""
    for slot in SLOTS:
        token = form.get(f"help_contact{slot}")
        if token is not None:
            known = token == OTHER or _find(token) is not None
            setattr(site, f"help_contact{slot}", token if known else None)
        for column in (f"help_{field}{slot}" for field in FIELDS):
            if column in form:
                setattr(site, column, form[column].strip()[:200] or None)
