# SPDX-License-Identifier: AGPL-3.0-or-later
"""An admin's answer to a group that claims a marathon (marathons/claims.py).
The claims are listed on the Overview and above the marathons."""

from flask import flash, redirect, request, url_for

from .. import activity
from ..auth.login import _is_safe_url
from ..marathons import claims, mail
from ..models import MarathonClaim, db
from .core import _get_site_setting, admin_required, bp


def _back():
    asked = request.form.get("return_url", "")
    return redirect(asked if asked and _is_safe_url(asked) else url_for("main.marathon_list"))


def _hand_over(site, claim, answer):
    everything = request.form.get("everything") == "1"
    moved, lost = claims.hand_over(claim, everything=everything, answer=answer)
    sent = mail.claim_accepted(site, claim, moved)
    for other in lost:
        mail.claim_declined(site, other)
    what = claim.marathon.title if len(moved) == 1 else f"{len(moved)} marathons"
    return f"{what} handed over to {claim.account.group_name}", sent


@bp.route("/marathons/claims/<int:claim_id>/answer", methods=["POST"])
@admin_required
def marathon_claim_answer(claim_id):
    claim, site = db.get_or_404(MarathonClaim, claim_id), _get_site_setting()
    answer, status = request.form.get("answer", ""), request.form.get("status")
    if claim.status != "pending":
        flash("That claim was answered already", "info")
        return _back()
    if status == "approved":
        if not claim.account.is_approved:
            flash(f"Approve the account of {claim.account.group_name} first", "danger")
            return _back()
        said, sent = _hand_over(site, claim, answer)
    elif status == "declined":
        claims.decline(claim, answer)
        said, sent = f"The claim for {claim.marathon.title} is declined", mail.claim_declined(site, claim)
    else:
        return _back()
    activity.log("marathon_claim.answer", entity_type="marathon", entity_id=claim.marathon_id, summary=said)
    flash(f"{said}. An email went to {claim.account.email}" if sent else said, "success")
    if not sent:
        flash("No email went out. Let the group know yourself", "warning")
    return _back()
