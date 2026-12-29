# SPDX-License-Identifier: AGPL-3.0-or-later
"""Claiming a marathon. The admins post for groups that have no account, and
the people of such a group sign up with its marathon (joining.py) or ask for
it from the account they have (claim_views.py). An admin answers, and what is
handed over is theirs to change from then on. The answer is also the one for
an account that still waits for approval. With ``claim_auto`` in the settings,
an approved account has the marathon at once."""

from datetime import timedelta

from sqlalchemy.orm import joinedload

from .. import activity
from ..models import db
from ..models.marathons import STAND_IN, Marathon, MarathonAccount, MarathonClaim
from . import addresses, artwork, mail, places, queries, settings, times
from .profile import MEETS

NOTE = 1200  # characters
MOST = 10  # how many of one group's can wait at once
# What a group's profile takes over from the one the admins kept for it.
KNOWN = ("group_name", "program_id", "website", "timezone", "country", "city", "postal_code")
PROFILE = ("logo_filename", "website", "about", "program_id")


def can_be_claimed(marathon):
    """Whether it is of a group nobody signs in for."""
    return bool(marathon is not None and marathon.is_public and not marathon.account.reach)


def find(slug):
    """The marathon at an address, when it can be claimed."""
    marathon = Marathon.query.filter_by(slug=slug).first() if slug else None
    return marathon if can_be_claimed(marathon) else None


def known_of(group):
    """What the admins know of a group, to start its sign-up form with."""
    known = {name: getattr(group, name) or "" for name in KNOWN}
    known["country"] = known["country"] or places.country_of(group.timezone)
    known.update({name: "1" if getattr(group, name) else "" for name in MEETS})
    return {name: value for name, value in known.items() if value}


def waiting():
    """The claims to answer, oldest first."""
    return (
        MarathonClaim.query.filter_by(status="pending")
        .options(joinedload(MarathonClaim.marathon), joinedload(MarathonClaim.account))
        .order_by(MarathonClaim.created_at, MarathonClaim.id)
    )


def unclaimed():
    """The marathons of groups nobody signs in for that no claim waits for,
    drafts and hidden ones too: what is coming up first, then the latest."""
    now, asked = times.utcnow(), Marathon.claims.any(MarathonClaim.status == "pending")
    over = Marathon.ends_at <= now
    rows = Marathon.query.join(MarathonAccount).filter(MarathonAccount.email.endswith(STAND_IN), ~asked)
    latest = db.case((over, Marathon.starts_at)).desc()
    return rows.order_by(over, latest, *queries.soonest(now))


def answered(status):
    """The claims that were accepted or declined, latest first."""
    rows = MarathonClaim.query.filter_by(status=status).options(
        joinedload(MarathonClaim.marathon).joinedload(Marathon.account), joinedload(MarathonClaim.account)
    )
    return rows.order_by(MarathonClaim.answered_at.desc(), MarathonClaim.id.desc())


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
    group, note = marathon.account.group_name, note.strip()[:NOTE] or None
    claim = MarathonClaim(account=account, marathon=marathon, note=note, listed_for=group)
    db.session.add(claim)
    db.session.commit()
    return claim


def ask(site, account, marathon, note):
    """Take a group's claim and tell the admins: they answer it, or it is
    accepted here. None when the group has too many waiting."""
    claim = make(account, marathon, note)
    if claim is None:
        return None
    if not (settings.get(site)["claim_auto"] and account.is_approved):
        mail.claimed(site, claim)
        return claim
    _marathons, lost = hand_over(claim, automatic=True)
    said = f"{marathon.title} went to {account.group_name}, which claimed it"
    activity.log("marathon_claim.automatic", entity_type="marathon", entity_id=marathon.id, summary=said)
    mail.claimed(site, claim)
    for other in lost:
        mail.claim_declined(site, other)
    return claim


def said(claim):
    """What the group that made it reads right after."""
    if claim.status == "approved":
        return f"{claim.marathon.title} is yours now."
    return f"We'll look at your claim for {claim.marathon.title} and get back to you."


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


def _turn_down(claim, answer):
    """Say no, also to an account that waits for approval, once none of its
    claims is left to answer."""
    _close(claim, "declined", answer)
    account = claim.account
    if account.status == "pending" and not any(c.status == "pending" for c in account.claims):
        account.status, account.reviewed_at = "declined", claim.answered_at
        account.status_note = claim.answer


def decline(claim, answer):
    _turn_down(claim, answer)
    db.session.commit()


def drop(account):
    """Close what a group asked for when its account is declined."""
    for claim in account.claims:
        if claim.status == "pending":
            _close(claim, "declined", account.status_note or "")


def hand_over(claim, *, everything=False, answer="", automatic=False):
    """Give the marathon to the group that asked, and with ``everything`` the
    others of the group it was listed under. A new account is approved with it,
    and the group the admins kept goes once it has none left: for good, or on
    hold when nobody checked the claim. Returns ``(marathons, claims that lost out)``."""
    old, new = claim.marathon.account, claim.account
    claim.is_automatic = automatic
    given = [claim.marathon, *(others(claim) if everything else [])]
    if new.status == "pending":
        new.status, new.reviewed_at = "approved", times.utcnow()
    lost = []
    for marathon in given:
        marathon.account = new
        for other in marathon.claims:
            if other.status == "pending" and other.account_id == new.id:
                _close(other, "approved", answer)
            elif other.status == "pending":
                _turn_down(other, "Another group's claim was accepted.")
                lost.append(other)
    db.session.commit()
    if not old.reach and not Marathon.query.filter_by(account_id=old.id).first():
        (_set_aside if automatic else _take_the_place)(old, new)
    return given, lost


def _fill_in(old, new):
    """Give the new group what its own profile has nothing for."""
    for name in PROFILE:
        if not getattr(new, name):
            setattr(new, name, getattr(old, name))


def _set_aside(old, new):
    """Keep the admins' group out of sight, so the marathon can go back."""
    _fill_in(old, new)
    old.status, old.reviewed_at = "suspended", times.utcnow()
    db.session.commit()


def _take_the_place(old, new):
    """Remove the group the admins kept. The new one fills in its profile, and
    takes the address of a group with the same name."""
    db.session.refresh(old)
    logo, slug = old.logo_filename, old.slug
    _fill_in(old, new)
    same = old.group_name.strip().lower() == new.group_name.strip().lower()
    addresses.forget(old)
    db.session.delete(old)
    db.session.flush()
    if same and not MarathonAccount.query.filter_by(slug=slug).first():
        new.slug = slug
    db.session.commit()
    artwork.discard(logo)
