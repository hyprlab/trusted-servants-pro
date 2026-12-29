# SPDX-License-Identifier: AGPL-3.0-or-later
"""The last part of a marathon's or a group's address. It can change, and the
old one keeps leading to the page."""

from ..models import EntitySlugHistory, db
from ..models.marathons import Marathon, MarathonAccount
from .accounts import unique_slug

KINDS = {Marathon: "marathon", MarathonAccount: "marathon_group"}


def _changes(model, **where):
    return EntitySlugHistory.query.filter_by(entity_type=KINDS[model], **where)


def change(thing, text):
    """Give it a new address, unless that is the one it has."""
    model = type(thing)
    new = unique_slug(model, text, own_id=thing.id)
    if new == thing.slug:
        return
    _changes(model, old_slug=new).delete(synchronize_session=False)
    log = EntitySlugHistory(entity_type=KINDS[model], entity_id=thing.id, old_slug=thing.slug, new_slug=new)
    db.session.add(log)
    thing.slug = new


def moved_from(model, slug):
    """What used to have this address, or None."""
    row = _changes(model, old_slug=slug).order_by(EntitySlugHistory.changed_at.desc()).first()
    return db.session.get(model, row.entity_id) if row else None


def forget(thing):
    """Drop the old addresses of one that is about to be deleted."""
    _changes(type(thing), entity_id=thing.id).delete(synchronize_session=False)
