# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where a group asks for a marathon the admins posted for it (claims.py).
Someone who isn't signed in does that first, or signs up, and comes back."""

from flask import abort, flash, redirect, request, url_for

from ..models import Marathon, SiteSetting
from . import accounts, claims, mail
from .accounts import approved
from .blueprint import bp
from .context import account_page as page
from .context import card


@bp.route("/account/claim/<slug>", methods=["GET", "POST"])
@approved
def claim_marathon(slug):
    marathon, account = Marathon.query.filter_by(slug=slug).first(), accounts.current()
    if marathon is not None and marathon.account_id == account.id:
        return redirect(url_for("marathons.edit_marathon", marathon_id=marathon.id))
    if not claims.can_be_claimed(marathon):
        abort(404)
    asked = claims.of(account, marathon)
    if request.method == "POST" and asked is None:
        claim = claims.make(account, marathon, request.form.get("note", ""))
        if claim is None:
            flash(f"You have {claims.MOST} claims waiting. We'll answer those first.", "danger")
        else:
            mail.claimed(SiteSetting.query.first(), claim)
            flash(f"We'll look at your claim for {marathon.title} and get back to you.", "success")
        return redirect(url_for("marathons.account_home"))
    return page("claim", account=account, marathon=marathon, c=card(marathon, account.timezone), asked=asked)
