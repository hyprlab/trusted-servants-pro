# SPDX-License-Identifier: AGPL-3.0-or-later
"""What waits for an admin of the Marathon website: accounts to approve and
claims to answer, as the counts of the number chips (app/attention.py) and as
notifications (app/notifications.py)."""

from datetime import timedelta

from flask import url_for

from ..models.marathons import MarathonAccount, MarathonClaim
from ..notifications import note
from . import times


def counts(user, site):
    accounts = MarathonAccount.to_approve().count()
    claims = MarathonClaim.query.filter_by(status="pending").count()
    return {
        "pending_marathon_accounts": accounts,
        "pending_marathon_claims": claims,
        "marathon_reviews": accounts + claims,
    }


def _accounts(user, site):
    waiting = MarathonAccount.to_approve().order_by(MarathonAccount.created_at.desc())
    for a in waiting:
        title, body = f"Account to approve: {a.group_name}", f"{a.contact_name} · {a.email}"
        url = url_for("main.marathon_account_view", account_id=a.id)
        yield note(
            f"marathon_account:{a.id}", "Marathon website", "user-plus", title, body, url, a.created_at
        )


def _claims(user, site):
    for c in MarathonClaim.query.filter_by(status="pending").order_by(MarathonClaim.created_at.desc()):
        title, url = f"Marathon claimed: {c.marathon.title}", url_for("main.marathon_claims")
        yield note(
            f"marathon_claim:{c.id}",
            "Marathon website",
            "users",
            title,
            c.account.group_name,
            url,
            c.created_at,
        )


def _claimed(user, site):
    """The marathons that changed hands without an answer, for two weeks."""
    since = times.utcnow() - timedelta(days=14)
    for c in MarathonClaim.query.filter_by(is_automatic=True).filter(MarathonClaim.answered_at > since):
        title, url = (
            f"Claimed automatically: {c.marathon.title}",
            url_for("main.marathon_claims", show="approved"),
        )
        yield note(
            f"marathon_claimed:{c.id}",
            "Marathon website",
            "users",
            title,
            c.account.group_name,
            url,
            c.answered_at,
        )


def notifications(user, site):
    yield from _accounts(user, site)
    yield from _claims(user, site)
    yield from _claimed(user, site)
