# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fill a development install's Marathon website with made-up groups and
marathons, or take them out again. Never run it on a public site.

It runs where the app runs, on the app's own database:

    docker cp scripts/marathon_demo.py tspro:/tmp/
    docker cp scripts/marathon_demo_data.py tspro:/tmp/
    docker exec -e PYTHONPATH=/srv tspro python /tmp/marathon_demo.py add [folder of posters]
    docker exec -e PYTHONPATH=/srv tspro python /tmp/marathon_demo.py remove

Every group it makes has an address that starts with "demo-" and can't get
mail; ``remove`` deletes those groups, their marathons and their pictures, and
nothing else."""

import os
import random
import sys
from datetime import datetime, timedelta

import marathon_demo_data as data

from app import create_app
from app.marathons import accounts, artwork, places, times
from app.models import db
from app.models.marathons import STAND_IN, Marathon, MarathonAccount, MarathonMeeting, MarathonProgram

MARK = "demo-"


def made_here():
    like = MarathonAccount.email.like(f"{MARK}%{STAND_IN}")
    return MarathonAccount.query.filter(like).all()


class Upload:
    """A picture on disk as the upload form would send it."""

    def __init__(self, path):
        self.stream = open(path, "rb")  # noqa: SIM115 - closed with the process


def picture(folder, name, side=artwork.MAX_SIDE):
    path = os.path.join(folder, f"{name}.png") if folder and name else ""
    return artwork.store(Upload(path), side) if os.path.isfile(path) else None


def account(name, code, region, zone, **more):
    slug = accounts.unique_slug(MarathonAccount, name)
    made = MarathonAccount(
        group_name=name,
        slug=slug,
        email=f"{MARK}{slug}{STAND_IN}",
        program=MarathonProgram.query.filter_by(code=code).first(),
        meets_in_person=bool(region),
        **places.fields(**places.from_text(region)),
        timezone=zone,
        **more,
    )
    db.session.add(made)
    db.session.flush()
    return made


def starts(entry):
    """When each meeting starts, on the marathon's own clock. With `daily`,
    the group goes home at night."""
    first, per = datetime.fromisoformat(entry["from"]), entry.get("per", 60)
    for i in range(int(entry["hours"] * 60 / per)):
        at = first + timedelta(minutes=per * i)
        since = (at - first).total_seconds() / 3600 % 24
        if since < entry.get("daily", 24):
            yield at


def subject(entry, at, i, dice):
    if i == 0:
        return "Opening meeting", "Opening"
    if entry["occasion"] == "new-year" and at.hour == 0 and at.minute == 0 and at.day == 1:
        return "Midnight countdown", "Countdown"
    if entry.get("language") == "Spanish":
        return data.IN_SPANISH[i % len(data.IN_SPANISH)]
    part = ("night", "morning", "afternoon", "evening")[at.hour // 6]
    return dice.choice(data.BY_DAY[part])


def meetings(entry, zone, dice):
    per, spoken = timedelta(minutes=entry.get("per", 60)), entry.get("languages")
    before = None
    for i, at in enumerate(starts(entry)):
        title, kind = subject(entry, at, i, dice)
        while title == before:
            title, kind = subject(entry, at, i + dice.randint(1, 5), dice)
        before, begin = title, times.to_utc(at, zone)
        yield MarathonMeeting(
            starts_at=begin,
            ends_at=begin + per,
            title=title,
            kind=kind,
            speaker=dice.choice(data.PEOPLE)
            if kind in ("Speaker", "Opening") or dice.random() < 0.3
            else None,
            host=dice.choice(data.HOSTS) if dice.random() < 0.35 else None,
            notes=dice.choice(data.NOTES) if dice.random() < 0.12 else None,
            language=spoken[i % len(spoken)] if spoken else None,
        )


def place(entry, group, dice):
    """Where it is held: the hall, online, or both."""
    out = {}
    if entry.get("format", "online") != "online":
        hall, address, notes = data.HALLS[entry["group"]]
        out.update(venue_name=hall, address=address, location_notes=notes)
        out.update({name: getattr(group, name) for name in places.KEPT})
    if entry.get("format", "online") != "in_person":
        number = f"{dice.randint(810, 899)} {dice.randint(1000, 9999)} {dice.randint(1000, 9999)}"
        # An example address, so nobody ends up in a stranger's meeting.
        url = f"https://zoom.example.org/j/{number.replace(' ', '')}"
        out.update(
            platform="zoom",
            online_url=url,
            online_id=number,
            online_passcode=dice.choice(["serenity", "oneday", "keepcoming"]),
        )
    return out


def marathon(entry, group, folder, dice):
    first = datetime.fromisoformat(entry["from"])
    starts_at = times.to_utc(first, group.timezone)
    made = Marathon(
        account=group,
        program=group.program,
        title=entry["title"],
        slug=accounts.unique_slug(Marathon, f"{entry['title']} {first.year}"),
        occasion=entry["occasion"],
        summary=entry.get("summary"),
        description=entry.get("text"),
        format=entry.get("format", "online"),
        timezone=group.timezone,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(hours=entry["hours"]),
        language=entry.get("language"),
        artwork_filename=picture(folder, entry.get("poster")),
        accent_color=entry.get("color"),
        contact_name=group.contact_name,
        contact_email=f"{entry['group']}@example.org",
        contact_phone=f"555 555 01{dice.randint(10, 99)}",
        website=group.website,
        status=entry.get("status", "published"),
        status_note=entry.get("note"),
        is_featured=entry.get("featured", False),
        published_at=times.utcnow(),
        **place(entry, group, dice),
    )
    if not entry.get("empty"):
        made.meetings = list(meetings(entry, group.timezone, dice))
        made.ends_at = max(m.ends_at for m in made.meetings)
    db.session.add(made)


def add(folder=""):
    if made_here():
        return "The sample groups are already there. Remove them first."
    dice, groups = random.Random(11), {}
    for key, name, code, region, zone, logo, about in data.GROUPS:
        groups[key] = account(
            name,
            code,
            region,
            zone,
            about=about,
            website=f"https://{key}.example.org",
            contact_name=dice.choice(data.PEOPLE),
            logo_filename=picture(folder, logo, 600),
            status="approved",
            reviewed_at=times.utcnow(),
        )
    for name, code, region, zone, contact, message in data.WAITING:
        account(name, code, region, zone, contact_name=contact, signup_note=message)
    for entry in data.MARATHONS:
        marathon(entry, groups[entry["group"]], folder, dice)
    db.session.commit()
    return f"Added {len(groups)} groups, {len(data.WAITING)} waiting, and {len(data.MARATHONS)} marathons."


def remove():
    found = made_here()
    pictures = [p for a in found for p in (a.logo_filename, *(m.artwork_filename for m in a.marathons)) if p]
    for group in found:
        db.session.delete(group)
    db.session.commit()
    for stored in pictures:
        artwork.discard(stored)
    return f"Removed {len(found)} groups and {len(pictures)} pictures."


if __name__ == "__main__":
    steps = {"add": add, "remove": remove}
    if len(sys.argv) < 2 or sys.argv[1] not in steps:
        sys.exit("Say add or remove.")
    with create_app().app_context():
        print(steps[sys.argv[1]](*sys.argv[2:3]))
