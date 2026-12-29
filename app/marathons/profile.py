# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a group says about itself, when it signs up and on its profile."""

from ..models import db
from ..models.marathons import MarathonProgram
from . import addresses, artwork, files, links, places, queries, times

TEXT = {
    "group_name": 160,
    "contact_name": 120,
    "phone": 60,
    "website": 500,
    "about": 1200,
    "signup_note": 1200,
}
MEETS = ("meets_online", "meets_in_person")


def _how_it_meets(form, by_admin):
    """Online, in person or both, and where: a group that meets online only
    may say where it's based. An admin may not know the place."""
    values = {name: form.get(name) == "1" for name in MEETS}
    if not any(values.values()):
        return values, {"meets": "Choose online, in person or both."}
    place, problems = places.check(form, needed=values["meets_in_person"] and not by_admin)
    return {**values, **place}, problems


def profile_values(form, by_admin=False):
    """The profile fields of a form, and what is wrong with them. An admin
    can leave out what isn't known of a group."""
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:n] for k, n in TEXT.items() if k in form}
    how, problems = _how_it_meets(form, by_admin)
    values.update(how)
    if not values.get("group_name"):
        problems["group_name"] = "Enter your group's name."
    if not values.get("contact_name") and not by_admin:
        problems["contact_name"] = "Enter the name of someone we can reach."
    website = links.tidy(values.get("website"))
    if website is None:
        problems["website"] = links.problem()
    else:
        values["website"] = website
    raw = form.get("program_id", "")
    program = db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None
    if program is None and queries.programs() and not by_admin:
        problems["program_id"] = "Choose the fellowship your group belongs to."
    values["program_id"] = program.id if program else None
    if times.is_zone(form.get("timezone", "")):
        values["timezone"] = form["timezone"]
    return values, problems


# ———— The profile's own page, in the account and in TS Pro admin ————


def form_values(account):
    """The account as its profile form shows it."""
    names = (*TEXT, *MEETS, *places.TYPED, "program_id", "timezone", "slug")
    values = {name: getattr(account, name) or "" for name in names}
    values["country"] = values["country"] or places.country_of(account.timezone)
    return values


def typed_values(values, form):
    """The same with what was typed, for a form that wasn't right."""
    return {**values, **{name: "" for name in MEETS}, **form.to_dict()}


def choices(account, by_admin=False):
    """The lists the form needs. An admin sees the types that are off too."""
    common, rest = times.zone_choices(account.timezone)
    return {
        "programs": queries.programs(active_only=not by_admin),
        "countries": places.countries(),
        "link_problem": links.problem,
        "zones": common,
        "more_zones": rest,
    }


def _change_logo(account, form, upload):
    """Returns the picture it had, to throw away once this is saved."""
    if upload and upload.filename:
        old, account.logo_filename = account.logo_filename, artwork.store_logo(upload)
    elif form.get("remove_logo") == "1":
        old, account.logo_filename = account.logo_filename, None
    else:
        return ""
    return old or ""


def save(account, form, upload, by_admin=False):
    """Save the form and the logo sent with it. Returns what is wrong, by
    field, and then nothing has changed."""
    changed, problems = profile_values(form, by_admin)
    old_logo = ""
    try:
        old_logo = _change_logo(account, form, upload) if not problems else ""
    except artwork.ArtworkError as e:
        problems["logo"] = str(e)
    if problems:
        db.session.rollback()
        return problems
    for name, value in changed.items():
        setattr(account, name, value)
    if by_admin and form.get("slug", "").strip():
        addresses.change(account, form["slug"])
    files.add_missing()
    db.session.commit()
    artwork.discard(old_logo)
    return {}
