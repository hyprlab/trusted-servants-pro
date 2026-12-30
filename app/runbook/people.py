# SPDX-License-Identifier: AGPL-3.0-or-later
"""The people who can sign in to the accounts. Each account has its own list,
so the same person is in several: here they are put together, by email address
or else by name."""

from dataclasses import dataclass, field

from ..models import RunbookPerson


@dataclass
class Known:
    """One person, and their entry under each account they can sign in to."""

    key: str  # what the handover calls them in its address
    name: str
    email: str = ""
    phone: str = ""
    entries: list = field(default_factory=list)

    @property
    def has_left(self):
        return any(entry.has_left for entry in self.entries)


def _emails(entries):
    """The addresses known for each name."""
    found = {}
    for entry in entries:
        if entry.email:
            found.setdefault(entry.name.lower(), {})[entry.email.lower()] = entry.email
    return found


def everyone():
    """``{key in lower case: Known}``, by name. An entry without an address is
    the person of that name, when only one address is known for it."""
    entries = RunbookPerson.query.order_by(RunbookPerson.id).all()
    emails, found = _emails(entries), {}
    for entry in entries:
        same_name = list(emails.get(entry.name.lower(), {}).values())
        email = entry.email or (same_name[0] if len(same_name) == 1 else "")
        key = email or entry.name
        known = found.setdefault(key.lower(), Known(key, entry.name, email))
        known.phone = known.phone or entry.phone
        known.entries.append(entry)
    return dict(sorted(found.items(), key=lambda item: item[1].name.lower()))


def find(known, who):
    """The person a handover's address is about: their address, or their name
    when it had none."""
    who = who.strip().lower()
    return known.get(who) or next(
        (p for p in known.values() if any(e.name.lower() == who for e in p.entries)) if who else iter(()),
        None,
    )
