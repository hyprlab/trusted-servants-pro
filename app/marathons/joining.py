# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing up for a fellowship account. The form is an element of the page
builder (``mx_join``), so it is sent to the page that holds it; without such a
page it has one of its own at /account/join."""

from flask import abort, g, make_response, redirect, request, url_for

from ..models import MarathonAccount, SiteSetting, db
from . import accounts, mail, places, queries, settings, times
from .blueprint import bp
from .context import account_page as page
from .context import join_url
from .profile import profile_values


def form_vars():
    """What the form is drawn with: the lists to choose from and, after a try
    that didn't go through, what was typed and what is wrong with it."""
    common, rest = times.zone_choices()
    values, problems, _status = _tried()
    zone = times.visitor_zone(SiteSetting.query.first())
    return {
        "values": values or {"timezone": zone, "country": places.country_of(zone)},
        "problems": problems,
        "programs": queries.programs(),
        "countries": places.countries(),
        "zones": common,
        "more_zones": rest,
    }


def _tried():
    return g.get("mx_join") or (None, {}, 200)


def _again(form, problems, status):
    g.mx_join = (form, problems, status)


def _problems(site, form, email):
    values, problems = profile_values(form)
    if not accounts.valid_email(email):
        problems["email"] = "That email address doesn't look right."
    weak = accounts.password_problem(form.get("password"), email)
    if weak:
        problems["password"] = weak
    if site.turnstile_enabled and not problems:
        from ..auth import _verify_turnstile

        ok, _err = _verify_turnstile(site, form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            problems["check"] = "The security check failed. Please try again."
    return values, problems


def _take(site):
    """Take a sent form. A redirect once it is in; None when the form is to
    be shown again."""
    if not settings.get(site)["signup_open"]:
        return None
    form, email, ip = request.form, accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    done = redirect(url_for("marathons.join_done"))
    if form.get("company", "").strip():
        return done  # a bot filled the hidden field
    if accounts.limited("mx_join", ip):
        return _again(form, {"check": "Too many accounts were asked for from here. Try again later."}, 429)
    values, problems = _problems(site, form, email)
    if problems:
        return _again(form, problems, 400)
    accounts.count_try(mx_join=ip)
    # The same answer whether or not the address has an account already.
    if accounts.by_email(email) is None:
        account = MarathonAccount(email=email, status="pending", **values)
        account.slug = accounts.unique_slug(MarathonAccount, account.group_name)
        accounts.set_password(account, form["password"])
        db.session.add(account)
        db.session.commit()
        mail.new_account(site, account)
    return done


def sent_to_page():
    """The form as sent from a page (dispatch.py)."""
    from ..frontend.context import _frontend_gate
    from ..frontend.views_pages import page_detail

    site = SiteSetting.query.first()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if request.path != join_url():
        abort(404)
    return _take(site) or make_response(page_detail(request.path.strip("/")), _tried()[2])


@bp.route("/account/join", methods=["GET", "POST"])
def join():
    site, sent = SiteSetting.query.first(), None
    if request.method == "POST":
        sent = _take(site)
    elif join_url() != request.path:
        sent = redirect(join_url())
    if sent is not None:
        return sent
    if not settings.get(site)["signup_open"]:
        return page("join_closed")
    return page("join", **form_vars()), _tried()[2]


@bp.route("/account/join/done")
def join_done():
    return page("join_done")
