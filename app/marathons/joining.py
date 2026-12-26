# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing up for a fellowship account. The form is an element of the page
builder (``mx_join``), so it is sent to the page that holds it; without such a
page it has one of its own at /account/join. It asks for no password: the
group chooses one through a link in its email, which also shows that the
address is its own. The link goes out at once, or when an admin approves the
account (``signup_mode`` in settings.py)."""

from flask import abort, g, make_response, redirect, request, url_for
from sqlalchemy.exc import IntegrityError

from ..models import MarathonAccount, SiteSetting, db
from . import accounts, links, mail, places, queries, settings, times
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
        "link_problem": links.problem,
        "zones": common,
        "more_zones": rest,
    }


def _tried():
    return g.get("mx_join") or (None, {}, 200)


def _again(form, problems, status):
    g.mx_join = (form, problems, status)


def _problems(site, form, email, check):
    values, problems = profile_values(form)
    if not accounts.valid_email(email):
        problems["email"] = "That email address doesn't look right."
    if check and not problems:
        from ..auth import _verify_turnstile

        ok, _err = _verify_turnstile(site, form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            problems["check"] = "The security check failed. Please try again."
    return values, problems


def _ask(site, email, values, is_open):
    """Make the account, or bring one nobody confirmed up to date, and send
    the email that takes it further."""
    accounts.drop_unconfirmed()
    account = accounts.by_email(email)
    if account is not None and account.status != "unconfirmed":
        if is_open and account.is_approved:
            mail.has_account(site, account)
        return
    if account is None:
        account = MarathonAccount(email=email)
        db.session.add(account)
    for name, value in values.items():
        setattr(account, name, value)
    account.slug = accounts.unique_slug(MarathonAccount, account.group_name, own_id=account.id)
    account.status = "unconfirmed" if is_open else "pending"
    try:
        db.session.commit()
    except IntegrityError:  # the same form, sent twice at once
        db.session.rollback()
        return
    if is_open and (accounts.has_new_link(account) or send_link(site, account)):
        return
    account.status = "pending"  # no email went out, so an admin takes over
    db.session.commit()
    mail.new_account(site, account)


def send_link(site, account):
    """The link that confirms an address and chooses the first password."""
    return mail.confirm(site, account, accounts.new_reset_token(account, hours=accounts.INVITE_HOURS))


def confirm(account):
    """The link was followed, so the address is the group's. It can post now,
    unless accounts have come to need approval since."""
    if account.status != "unconfirmed":
        return
    site = SiteSetting.query.first()
    s = settings.get(site)
    is_open = s["signup_mode"] == "open"
    account.status = "approved" if is_open else "pending"
    account.reviewed_at = times.utcnow() if is_open else None
    db.session.commit()
    if not is_open:
        mail.new_account(site, account)
    elif s["signup_tell"]:
        mail.joined(site, account)


def _take(site):
    """Take a sent form. A redirect once it is in; None when the form is to
    be shown again."""
    s = settings.get(site)
    if not s["signup_open"]:
        return None
    form, email, ip = request.form, accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    done = redirect(url_for("marathons.join_done"))
    if form.get("company", "").strip():
        return done  # a bot filled the hidden field
    if accounts.limited("mx_join", ip):
        return _again(form, {"check": "Too many accounts were asked for from here. Try again later."}, 429)
    values, problems = _problems(site, form, email, bool(s["check_key"]))
    if problems:
        return _again(form, problems, 400)
    accounts.count_try(mx_join=ip)
    # The same answer whether or not the address has an account already, or
    # has had too many of these emails.
    if not accounts.limited("mx_join", email):
        accounts.count_try(mx_join=email)
        _ask(site, email, values, s["signup_mode"] == "open")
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
