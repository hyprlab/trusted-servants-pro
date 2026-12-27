# SPDX-License-Identifier: AGPL-3.0-or-later
"""Where a group asks for a marathon the admins posted for it (claims.py).
Without an account that is a sign-up form with the marathon on it; joining.py
takes the form and makes the claim with the account. One that still waits for
approval can claim too, and gets both answers at once."""

from flask import abort, flash, redirect, request, url_for

from ..models import SiteSetting
from ..models.marathons import Marathon
from . import accounts, claims, joining, mail, settings, times
from .blueprint import bp
from .context import account_page as page
from .context import card


def _by_signing_up(marathon):
    site = SiteSetting.query.first()
    c = card(marathon, times.visitor_zone(site))
    if not settings.get(site)["signup_open"]:
        return page("claim_closed", marathon=marathon, c=c)
    sent = joining.take(site, marathon) if request.method == "POST" else None
    return sent or (page("claim_join", c=c, **joining.form_vars(marathon)), joining.form_status())


def _from_account(account, marathon):
    asked = claims.of(account, marathon)
    if request.method == "GET" or asked is not None:
        c = card(marathon, account.timezone)
        return page("claim", account=account, marathon=marathon, c=c, asked=asked)
    claim = claims.make(account, marathon, request.form.get("note", ""))
    if claim is None:
        flash(f"You have {claims.MOST} claims waiting. We'll answer those first.", "danger")
    else:
        mail.claimed(SiteSetting.query.first(), claim)
        if account.is_approved:  # the page of one that waits says so itself
            flash(f"We'll look at your claim for {marathon.title} and get back to you.", "success")
    return redirect(url_for("marathons.account_home"))


@bp.route("/account/claim/<slug>", methods=["GET", "POST"])
def claim_marathon(slug):
    marathon, account = Marathon.query.filter_by(slug=slug).first(), accounts.current()
    if marathon is None or not marathon.is_public:
        abort(404)
    if account is not None and marathon.account_id == account.id:
        return redirect(url_for("marathons.edit_marathon", marathon_id=marathon.id))
    if not claims.can_be_claimed(marathon):  # an old link: its group has it now
        return redirect(url_for("marathons.marathon_page", slug=slug))
    if account is None:
        return _by_signing_up(marathon)
    if account.status not in ("pending", "approved"):
        return redirect(url_for("marathons.account_home"))
    return _from_account(account, marathon)


@bp.route("/account/claim/<slug>/sent")
def claim_sent(slug):
    marathon = Marathon.query.filter_by(slug=slug).first()
    if marathon is None or not marathon.is_public:
        abort(404)
    return page("claim_sent", marathon=marathon)
