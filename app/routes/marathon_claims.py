# SPDX-License-Identifier: AGPL-3.0-or-later
"""Which group a marathon belongs to, in TS Pro admin: the claims groups make
(marathons/claims.py) with the answer an admin gives, whether they need one,
the marathons nobody claimed, and moving a marathon to another group."""

from flask import flash, redirect, request, url_for

from .. import activity
from ..auth.login import _is_safe_url
from ..marathons import accounts, claims, mail, search
from ..marathons import settings as marathon_settings
from ..marathons.context import cards
from ..models import db
from ..models.marathons import Marathon, MarathonAccount, MarathonClaim
from .core import _get_site_setting, admin_required, bp
from .marathon_admin import render

TABS = [
    ("pending", "To answer"),
    ("unclaimed", "Unclaimed"),
    ("approved", "Handed over"),
    ("declined", "Declined"),
]
MOST = 200  # how many the screen lists, those to answer aside


def _unclaimed():
    """What the Unclaimed tab shows, with its search."""
    text, found = request.args.get("q", "").strip()[:120], claims.unclaimed()
    if text:
        found = search.marathons(found, text)
    zone = marathon_settings.default_zone(_get_site_setting())
    return {"cards": cards(found.limit(MOST).all(), zone), "total": found.count(), "q": text}


@bp.route("/marathons/claims")
@admin_required
def marathon_claims():
    by_status = db.session.query(MarathonClaim.status, db.func.count(MarathonClaim.id))
    counts = dict(by_status.group_by(MarathonClaim.status))
    counts["unclaimed"] = claims.unclaimed().count()
    show = request.args.get("show", "")
    if show not in dict(TABS):
        show = next((key for key, _label in TABS if counts.get(key)), "pending")
    if show == "unclaimed":
        more = _unclaimed()
    else:
        more = {"rows": (claims.waiting() if show == "pending" else claims.answered(show).limit(MOST)).all()}
    return render("claims", counts=counts, show=show, tab_items=TABS, **more)


@bp.route("/marathons/claims/approval", methods=["POST"])
@admin_required
def marathon_claims_approval():
    """Whether an admin answers each claim, or a group has it at once."""
    site, automatic = _get_site_setting(), request.form.get("approval") != "1"
    marathon_settings.save(site, {"claim_auto": automatic})
    db.session.commit()
    said = "Claims are accepted automatically" if automatic else "Claims wait for your approval"
    activity.log("marathon_claim.approval", summary=said)
    flash(said, "success")
    return redirect(url_for("main.marathon_claims"))


# ———— Answering ————


def _back():
    asked = request.form.get("return_url", "")
    return redirect(asked if asked and _is_safe_url(asked) else url_for("main.marathon_claims"))


def _tell(site, account, moved, answer=""):
    """Email a group what it was given: ``(sent, token)``. A new account
    chooses its password with the link in it."""
    new = not account.password_hash
    token = accounts.new_reset_token(account, hours=accounts.INVITE_HOURS) if new else ""
    return mail.handed(site, account, moved, answer, token), token


def _report(account, said, sent, token):
    """Say what was done, and what to pass on when no email went out."""
    flash(f"{said}. An email went to {account.email}" if sent else said, "success")
    if token and not sent:
        flash("No email went out. Copy the link below and send it to the group", "warning")
        return redirect(url_for("main.marathon_account_view", account_id=account.id, link=token))
    if not sent:
        flash("No email went out. Let the group know yourself", "warning")
    return _back()


def _hand_over(site, claim, answer):
    everything = request.form.get("everything") == "1"
    moved, lost = claims.hand_over(claim, everything=everything, answer=answer)
    sent, token = _tell(site, claim.account, moved, claim.answer)
    for other in lost:
        mail.claim_declined(site, other)
    what = claim.marathon.title if len(moved) == 1 else f"{len(moved)} marathons"
    return f"{what} handed over to {claim.account.group_name}", sent, token


@bp.route("/marathons/claims/<int:claim_id>/answer", methods=["POST"])
@admin_required
def marathon_claim_answer(claim_id):
    claim, site = db.get_or_404(MarathonClaim, claim_id), _get_site_setting()
    answer, status = request.form.get("answer", ""), request.form.get("status")
    if claim.status != "pending":
        flash("That claim was answered already", "info")
        return _back()
    if status == "approved":
        if claim.account.status not in ("approved", "pending"):
            flash(f"Approve the account of {claim.account.group_name} first", "danger")
            return _back()
        said, sent, token = _hand_over(site, claim, answer)
    elif status == "declined":
        claims.decline(claim, answer)
        said, sent, token = (
            f"The claim for {claim.marathon.title} is declined",
            mail.claim_declined(site, claim),
            "",
        )
    else:
        return _back()
    activity.log("marathon_claim.answer", entity_type="marathon", entity_id=claim.marathon_id, summary=said)
    return _report(claim.account, said, sent, token)


# ———— Another group ————


def _picked(form, marathon):
    """The group chosen for a marathon, or a new one that only the admins post
    for: ``(account, problem)``. One claims.py set aside comes back."""
    raw = form.get("account_id", "")
    if raw == "new":
        name = form.get("group_name", "").strip()[:160]
        if not name:
            return None, "Enter the name of the new group"
        kept = {"program_id": marathon.program_id, "timezone": marathon.timezone}
        return accounts.made_by_admin(name, **kept), ""
    if raw not in {str(key) for key, _label in accounts.pick_list(kept=True)}:
        return None, "Choose a group first"
    account = db.session.get(MarathonAccount, int(raw))
    if account is marathon.account:
        return None, f"{marathon.title} is with {account.group_name} already"
    return account, ""


@bp.route("/marathons/<int:marathon_id>/group", methods=["POST"])
@admin_required
def marathon_change_group(marathon_id):
    marathon = db.get_or_404(Marathon, marathon_id)
    account, problem = _picked(request.form, marathon)
    if problem:
        flash(problem, "danger")
        return _back()
    before = marathon.account.group_name
    db.session.add(account)
    account.status = "approved"
    marathon.account = account
    claims.moved(marathon)
    db.session.commit()
    said = f"{marathon.title} moved to {account.group_name}"
    activity.log(
        "marathon.group", entity_type="marathon", entity_id=marathon.id, summary=f"{said} from {before}"
    )
    if account.reach and request.form.get("send_email") == "1":
        return _report(account, said, *_tell(_get_site_setting(), account, [marathon]))
    flash(said, "success")
    return _back()
