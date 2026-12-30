# SPDX-License-Identifier: AGPL-3.0-or-later
"""The marathons and their groups in a bundle, so that a staging copy can show
what the live site has. They only go that way: a pull asks for them, and only
an install set up as the staging copy puts them in place. The live site, where
the groups sign in and post, never takes any.

What a group shows visitors travels. Its email address, contact, password and
second factor don't: it arrives as a group nobody can sign in for. A group
that has an account on the staging copy keeps that."""

import secrets
from datetime import datetime

from ..marathons import addresses, artwork, files
from ..models import EntitySlugHistory, FrontendSyncPeer, db
from ..models.marathons import STAND_IN, Marathon, MarathonAccount, MarathonMeeting
from . import library

# Named one by one: a new column stays home until it is added here.
GROUP = (
    "group_name",
    "slug",
    "website",
    "meets_online",
    "meets_in_person",
    "about",
    "logo_filename",
    "timezone",
    "status",
    "country",
    "city",
    "postal_code",
    "region",
    "place_terms",
    "created_at",
    "reviewed_at",
)
POSTING = ("approved", "suspended")  # a sign-up that waits or was declined stays home
MOVED = ("old_slug", "new_slug", "changed_at")


def _names(model, *left_out):
    return [c.name for c in model.__table__.columns if c.name not in ("id", *left_out)]


MARATHON = _names(Marathon, "account_id", "program_id")
MEETING = _names(MarathonMeeting, "marathon_id")


# ———— Into a bundle ————


def _entry(row, names):
    values = {name: getattr(row, name) for name in names}
    return {k: v.isoformat() if isinstance(v, datetime) else v for k, v in values.items()}


def _with_past(row, names):
    """A row with its fellowship type and the addresses it used to have."""
    past = EntitySlugHistory.query.filter_by(entity_type=addresses.KINDS[type(row)], entity_id=row.id)
    moves = [_entry(move, MOVED) for move in past.order_by(EntitySlugHistory.changed_at)]
    return {**_entry(row, names), "program": row.program_id, "moves": moves}


def add_to(data):
    """Put them in the data of a bundle, with the pictures they show."""
    groups = MarathonAccount.query.filter(MarathonAccount.status.in_(POSTING)).order_by(MarathonAccount.id)
    found = [m for group in groups for m in group.marathons]
    data["listings"] = {
        "groups": [_with_past(group, GROUP) for group in groups],
        "marathons": [
            {
                **_with_past(m, MARATHON),
                "group": m.account.slug,
                "meetings": [_entry(meeting, MEETING) for meeting in m.meetings],
            }
            for m in found
        ],
    }
    names = set(data["assets"]) | _pictures()
    data["assets"], data["media_items"] = sorted(names), library.media(names)


def _pictures():
    """The stored names of the artwork and the logos."""
    columns = (Marathon.artwork_filename, MarathonAccount.logo_filename)
    return {name for column in columns for (name,) in db.session.query(column) if name}


# ———— Out of a bundle ————


def may_store():
    """Whether this install is the staging copy of another."""
    peer = FrontendSyncPeer.query.order_by(FrontendSyncPeer.id).first()
    return peer is not None and peer.self_role == "staging"


def _fill(row, names, entry):
    """Set what the entry has: an older version may not know every column."""
    for name in names:
        if name in entry:
            value, kind = entry[name], type(row).__table__.columns[name].type
            is_time = value and isinstance(kind, db.DateTime)
            setattr(row, name, datetime.fromisoformat(value) if is_time else value)
    return row


def _placed(model, names, entry, programs, **own):
    """The row at the entry's address, a new one if there is none, as the
    entry has it. ``own`` is what a new one also needs."""
    row = model.query.filter_by(slug=entry["slug"]).first() or model(**own)
    _fill(row, names, entry)
    row.program_id = programs.get(entry.get("program"))
    return row


def _keep_moves(row, moves):
    addresses.forget(row)
    for move in moves or []:
        past = EntitySlugHistory(entity_type=addresses.KINDS[type(row)], entity_id=row.id)
        db.session.add(_fill(past, MOVED, move))


def _store_group(entry, programs):
    email = f"{secrets.token_hex(8)}{STAND_IN}"
    group = _placed(MarathonAccount, GROUP, entry, programs, email=email)
    db.session.add(group)
    db.session.flush()
    _keep_moves(group, entry.get("moves"))
    return group


def _store_marathon(entry, programs, group):
    marathon = _placed(Marathon, MARATHON, entry, programs)
    marathon.account = group
    marathon.meetings = [_fill(MarathonMeeting(), MEETING, m) for m in entry.get("meetings") or []]
    db.session.add(marathon)
    db.session.flush()
    _keep_moves(marathon, entry.get("moves"))


def _drop(rows):
    for row in rows:
        addresses.forget(row)
        db.session.delete(row)
    db.session.flush()
    db.session.expire_all()


def _drop_others(groups, marathons):
    """Delete what the bundle doesn't have, except a group with an account of
    its own here and the marathons it posted."""

    def is_own(group):
        return bool(group.reach) and group.slug not in groups

    _drop([m for m in Marathon.query if m.slug not in marathons and not is_own(m.account)])
    _drop([g for g in MarathonAccount.query if g.slug not in groups and not is_own(g)])


def store(given, programs):
    """Put them in place of the ones here. ``programs`` is the id of each
    fellowship type here by the one it came with. Returns how many there were,
    and the pictures nothing shows any more. The caller commits."""
    before = _pictures()
    groups = {entry["slug"]: _store_group(entry, programs) for entry in given["groups"]}
    for entry in given["marathons"]:
        _store_marathon(entry, programs, groups[entry["group"]])
    _drop_others(groups, {entry["slug"] for entry in given["marathons"]})
    files.add_missing()
    return {
        "groups": len(groups),
        "marathons": len(given["marathons"]),
        "old_pictures": sorted(before - _pictures()),
    }


def tidy(names):
    """Delete those pictures, once the rest is saved."""
    for name in names:
        artwork.discard(name)
