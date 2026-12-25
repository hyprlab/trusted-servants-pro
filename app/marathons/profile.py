# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a group says about itself, when it signs up and on its profile."""

from ..models import MarathonProgram, db
from . import drafting, places, queries, times

TEXT = {
    "group_name": 160,
    "contact_name": 120,
    "phone": 60,
    "website": 500,
    "about": 1200,
    "signup_note": 1200,
}
MEETS = ("meets_online", "meets_in_person")


def _how_it_meets(form):
    """Online, in person or both, and where: a group that meets online only
    may say where it's based."""
    values = {name: form.get(name) == "1" for name in MEETS}
    if not any(values.values()):
        return values, {"meets": "Choose online, in person or both."}
    place, problems = places.check(form, needed=values["meets_in_person"])
    return {**values, **place}, problems


def profile_values(form):
    """The profile fields of a form, and what is wrong with them."""
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:n] for k, n in TEXT.items() if k in form}
    how, problems = _how_it_meets(form)
    values.update(how)
    if not values.get("group_name"):
        problems["group_name"] = "Enter your group's name."
    if not values.get("contact_name"):
        problems["contact_name"] = "Enter the name of someone we can reach."
    website = drafting.web_address(values.get("website"))
    if website is None:
        problems["website"] = "The website address should look like https://example.org."
    else:
        values["website"] = website
    raw = form.get("program_id", "")
    program = db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None
    if program is None and queries.programs():
        problems["program_id"] = "Choose the fellowship your group belongs to."
    values["program_id"] = program.id if program else None
    if times.is_zone(form.get("timezone", "")):
        values["timezone"] = form["timezone"]
    return values, problems
