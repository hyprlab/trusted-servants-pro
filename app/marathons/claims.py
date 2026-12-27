# SPDX-License-Identifier: AGPL-3.0-or-later
"""Claiming a marathon. The admins post for groups that have no account, and
the people of such a group can sign up later and ask for its marathons. An
admin answers, and what is handed over is theirs to change from then on."""

from datetime import timedelta

from sqlalchemy.orm import joinedload

from ..models import Marathon, MarathonAccount, MarathonClaim, db
from . import artwork, times

NOTE = 1200  # characters
MOST = 10  # how many of one group's can wait at once
# What a group's profile takes over from the one the admins kept for it.
PROFILE = ("logo_filename", "website", "about", "program_id")


def can_be_claimed(marathon):
    """Whether it is of a group nobody signs in for."""
    return bool(marathon is not None and marathon.is_public and not marathon.account.reach)


def waiting():
    """The claims to answer, oldest first."""
    return (
        MarathonClaim.query.filter_by(status="pending")
        .options(joinedload(MarathonClaim.marathon), joinedload(MarathonClaim.account))
        .order_by(MarathonClaim.created_at, MarathonClaim.id)
    )


def of(account, marathon):
    """The claim a group has waiting for a marathon, or None."""
    return MarathonClaim.query.filter_by(
        account_id=account.id, marathon_id=marathon.id, status="pending"
    ).first()


def shown_to(account):
    """What a group sees of its claims: those waiting, and a no it was given
    in the last month."""
    since = times.utcnow() - timedelta(days=30)
    rows = MarathonClaim.query.filter_by(account_id=account.id).filter(
        db.or_(
            MarathonClaim.status == "pending",
            db.and_(MarathonClaim.status == "declined", MarathonClaim.answered_at > since),
        )
    )
    return rows.order_by(MarathonClaim.created_at.desc()).all()


def make(account, marathon, note):
    """A new claim, or None when the group has too many waiting."""
    if MarathonClaim.query.filter_by(account_id=account.id, status="pending").count() >= MOST:
        return None
    claim = MarathonClaim(account=account, marathon=marathon, note=note.strip()[:NOTE] or None)
    db.session.add(claim)
    db.session.commit()
    return claim


# ———— Answering ————


def others(claim):
    """The other marathons of the group a claimed one is listed under."""
    return [m for m in claim.marathon.account.marathons if m is not claim.marathon]


def _close(claim, status, answer=""):
    claim.status, claim.answer = status, answer.strip()[:NOTE] or None
    claim.answered_at = times.utcnow()


def moved(marathon):
    """An admin gave it to a group by hand, which answers that group's claim."""
    for claim in marathon.claims:
        if claim.status == "pending" and claim.account is marathon.account:
            _close(claim, "approved")


def decline(claim, answer):
    _close(claim, "declined", answer)
    db.session.commit()


def hand_over(claim, *, everything=False, answer=""):
    """Give the marathon to the group that asked, and with ``everything`` the
    others of the group it was listed under. That group goes once it has none
    left. Returns ``(marathons, claims that lost out)``."""
    old, new = claim.marathon.account, claim.account
    given = [claim.marathon, *(others(claim) if everything else [])]
    lost = []
    for marathon in given:
        marathon.account = new
        for other in marathon.claims:
            if other.status == "pending" and other.account_id == new.id:
                _close(other, "approved", answer)
            elif other.status == "pending":
                _close(other, "declined", "Another group's claim was accepted.")
                lost.append(other)
    db.session.commit()
    if not old.reach and not Marathon.query.filter_by(account_id=old.id).first():
        _take_the_place(old, new)
    return given, lost


def _take_the_place(old, new):
    """Remove the group the admins kept. The new one gets what its own profile
    has nothing for, and the address of a group with the same name."""
    db.session.refresh(old)
    logo, slug = old.logo_filename, old.slug
    for name in PROFILE:
        if not getattr(new, name):
            setattr(new, name, getattr(old, name))
    same = old.group_name.strip().lower() == new.group_name.strip().lower()
    db.session.delete(old)
    db.session.flush()
    if same and not MarathonAccount.query.filter_by(slug=slug).first():
        new.slug = slug
    db.session.commit()
    artwork.discard(logo)
