# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people TS Pro knows already, to choose from in the run book: the
Intergroup officers, the Public Information Chair among them, and the TS Pro
users. Whoever is more than one of these is listed once."""

from dataclasses import dataclass

from ..models import IntergroupOfficer, RunbookPerson, SiteSetting, User


@dataclass(eq=False)
class Known:
    field: str  # the name of their box in the form of an account
    id: int
    name: str
    role: str = ""
    email: str = ""
    phone: str = ""
    intergroup: bool = False
    username: str = ""  # of their TS Pro account, if they have one
    user_id: int = 0

    def is_ticked(self, form):
        return str(self.id) in form.getlist(self.field) or str(self.user_id) in form.getlist("user")


def _officers():
    """In the order of Settings, without the positions nobody holds. The chair
    is on a card of their own there until the officers are first opened."""
    rows = IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id).all()
    found = [(o.id, o.name, o.role, o.email, o.phone) for o in rows]
    site = SiteSetting.query.first()
    if site and not any(o.is_pic for o in rows):
        found.insert(0, (0, site.pic_name, site.pic_role_label, site.pic_email, site.pic_phone))
    for id, *values in found:
        name, role, email, phone = (" ".join((value or "").split()) for value in values)
        if name and "vacant" not in name.lower():
            yield Known("officer", id, name[:160], role, email, phone, True)


def everyone():
    """The officers, then the TS Pro users who can sign in, by name."""
    known = {}  # by address and name: an address can be shared
    for officer in _officers():
        same = known.setdefault((officer.email.lower(), officer.name.lower()), officer)
        if same is not officer:  # one person in two positions
            same.role = f"{same.role}, {officer.role}"
            same.phone = same.phone or officer.phone
    users = User.query.filter_by(disabled=False)
    for user in sorted(users, key=lambda u: (u.name or u.username).lower()):
        name, email = user.name or user.username, user.email.lower()
        same = [k for k in known.values() if k.email.lower() == email]
        if not same:
            same = [Known("user", user.id, name, email=user.email)]
            known[email, name.lower()] = same[0]
        for person in same:
            person.username, person.user_id = user.username, user.id
            person.intergroup |= user.role == "intergroup_member"
            person.phone = person.phone or user.phone or ""
    return list(known.values())


def others():
    """Everyone who isn't in the run book yet, by the rule of
    ``forms._same_person``."""
    people = RunbookPerson.query.all()
    emails = {p.email.lower() for p in people if p.email}
    names = {p.name.lower() for p in people}
    without_email = {p.name.lower() for p in people if not p.email}
    return [
        k
        for k in everyone()
        if k.email.lower() not in emails and k.name.lower() not in (without_email if k.email else names)
    ]


def by_name(rows):
    return sorted(rows, key=lambda row: row.name.lower())


def marks():
    """Whose address belongs to a TS Pro user, and whose to an Intergroup
    member: the labels beside a name."""
    users = {email.lower() for (email,) in User.query.with_entities(User.email) if email}
    return {"users": users, "intergroup": {k.email.lower() for k in everyone() if k.email and k.intergroup}}
