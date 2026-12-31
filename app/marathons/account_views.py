# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fellowship's own account: signing in, getting a password, the list of
its marathons and its profile. Signing up is in joining.py, the marathon
editor in editor.py."""

from flask import flash, make_response, redirect, request, session, url_for

from ..auth.password_links import valid_for
from ..models import SiteSetting, db
from . import (
    accounts,
    claims,
    drafting,
    mail,
    profile,
    second_factor,
    times,
    timetable,
)
from .accounts import approved, signed_in
from .blueprint import bp
from .context import account_page as page
from .context import cards
from .desk import SITE_LOOK

# ———— Signing in ————


CLAIM_PATH = "/account/claim/"


def _claiming():
    """The address of the marathon someone signs in to claim, or ""."""
    after = session.get("mx_next", "")
    return after.removeprefix(CLAIM_PATH) if after.startswith(CLAIM_PATH) else ""


def _come_back_for(slug):
    """Sign in and go on to claim a marathon, or to the account without."""
    if slug and claims.find(slug):
        session["mx_next"] = CLAIM_PATH + slug
    elif _claiming():
        session.pop("mx_next")


def _sign_in_page(email="", error=""):
    return page("sign_in", email=email, error=error, claiming=_claiming())


@bp.route("/account/sign-in", methods=["GET", "POST"])
def sign_in():
    if request.method == "GET":
        if accounts.current() is not None:
            return redirect(url_for("marathons.account_home"))
        _come_back_for(request.args.get("claim", ""))
        return _sign_in_page()
    email, ip = accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    if accounts.limited("mx_user", email) or accounts.limited("mx_ip", ip):
        return _sign_in_page(email, "Too many tries. Wait 15 minutes, then try again."), 429
    account = accounts.by_email(email)
    if not accounts.check_password(account, request.form.get("password")):
        accounts.count_try(mx_user=email, mx_ip=ip)
        return _sign_in_page(email, "That email and password don't match. Try again."), 401
    accounts.clear_tries(email, "mx_user")  # wrong codes count until a right one
    return second_factor.carry_on(account)


@bp.route("/account/sign-out", methods=["POST"])
def sign_out():
    account, by_admin = accounts.current(), accounts.opened_by_admin()
    accounts.sign_out()
    if account is not None and by_admin:
        return redirect(url_for("main.marathon_group", slug=account.slug))
    return redirect("/")


# ———— Passwords ————


@bp.route("/account/forgot", methods=["GET", "POST"])
def forgot_password():
    site = SiteSetting.query.first()
    if request.method == "GET":
        return page("forgot", sent=False, can_mail=site.mail_ready())
    email, ip = accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    if not (accounts.limited("mx_reset", ip) or accounts.limited("mx_reset", email)):
        accounts.count_try(mx_reset=ip)
        accounts.count_try(mx_reset=email)
        account = accounts.by_email(email)
        # One that waits for approval gets its first link with the answer.
        if account and account.password_reset_allowed and (account.password_hash or account.is_approved):
            mail.password_link(site, account, "forgot", accounts.new_link(account, "forgot"))
    return page("forgot", sent=True, can_mail=site.mail_ready(), valid_for=valid_for("forgot"))


def _password_page(account, status=200, **more):
    """It may hold a password: kept out of every cache, and its address,
    which is the link, out of requests to other sites."""
    response = make_response(page("reset", account=account, **more), status)
    response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "same-origin"})
    return response


@bp.route("/account/password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """What a password link opens: a word about it, then a generated password
    to save, which the group has once it is typed back. Opening it changes
    nothing, so mail scanners that follow links do no harm."""
    account = accounts.by_link(token)
    if account is None:
        return _password_page(None, 404)
    if request.method == "GET":
        return _password_page(account)
    typed, error = request.form.get("password"), ""
    if typed is not None:
        if accounts.take_password(account, typed):
            return second_factor.carry_on(account)
        error = "That wasn't the password shown. Here is a new one."
    return _password_page(account, password=accounts.offer_password(account), error=error)


# ———— The account ————


def _grouped(marathons):
    """What is on or up next by itself (``first``), then the rest of what is
    coming up, the drafts, and what is over."""
    now = times.utcnow()
    out = {"upcoming": [], "drafts": [], "past": []}
    for m in sorted(marathons, key=lambda m: m.starts_at):
        key = "drafts" if m.status == "draft" else "past" if m.ends_at <= now else "upcoming"
        out[key].append(m)
    out["past"].reverse()
    groups = {key: cards(rows, accounts.current().timezone) for key, rows in out.items()}
    groups["upcoming"].sort(key=lambda c: c["on"])
    first = next((c for c in groups["upcoming"] if c["marathon"].is_public and not c["canceled"]), None)
    groups["upcoming"] = [c for c in groups["upcoming"] if c is not first]
    return {"first": first, **groups}


def _in_words(marathons):
    """How many marathons are on, coming up and so on, in a line."""
    now, tables, counts = times.utcnow(), timetable.of(marathons), {}
    for m in marathons:
        key = (
            "draft"
            if m.status == "draft"
            else "past"
            if m.ends_at <= now
            else "on now"
            if tables[m.id].is_on(now)
            else "coming up"
        )
        counts[key] = counts.get(key, 0) + 1
    names = {"draft": "drafts"}
    found = [k for k in ("on now", "coming up", "draft", "past") if k in counts]
    said = [f"{counts[k]} {names.get(k, k) if counts[k] > 1 else k}" for k in found]
    return " and ".join(filter(None, [", ".join(said[:-1]), said[-1]])) + "." if said else ""


@bp.route("/account")
@signed_in
def account_home():
    account = accounts.current()
    if not account.is_approved:
        waiting = [claim.marathon.title for claim in claims.shown_to(account) if claim.status == "pending"]
        return page("waiting", account=account, claimed=waiting)
    mine = account.marathons
    steps = {m.id: drafting.parts(m) for m in mine if m.status == "draft"}
    asked = claims.shown_to(account)
    asked = list(zip(cards([a.marathon for a in asked], account.timezone), asked, strict=True))
    return page(
        "home", account=account, groups=_grouped(mine), steps=steps, says=_in_words(mine), claims=asked
    )


@bp.route("/account/profile", methods=["GET", "POST"])
@approved
def account_profile():
    account, problems = accounts.current(), {}
    values = {**profile.form_values(account), "email": account.email}
    if request.method == "POST":
        problems = profile.save(account, request.form, request.files.get("logo"))
        if not problems:
            flash("Your group's profile is saved.", "success")
            return redirect(url_for("marathons.account_profile"))
        values = profile.typed_values(values, request.form)
    lists = profile.choices(account)
    return page("profile", account=account, values=values, problems=problems, look=SITE_LOOK, **lists)


def _email_change(account, value):
    """Change the email it signs in with; returns what is wrong, or ""."""
    email = accounts.clean_email(value)
    if not accounts.valid_email(email):
        return "That email address doesn't look right."
    other = accounts.by_email(email)
    if other is not None and other.id != account.id:
        return "Another account uses that email address."
    if email != account.email:
        account.email = email
        accounts.cancel_link(account)  # it went to the old address
        db.session.commit()
    return ""


@bp.route("/account/sign-in-details", methods=["POST"])
@approved
def account_sign_in_details():
    """Another email address, or a new password. An admin working in the
    account needs no password, and makes a link for one in TS Pro admin."""
    account, by_admin = accounts.current(), accounts.opened_by_admin()
    to_profile, problem = url_for("marathons.account_profile"), ""
    if accounts.limited("mx_user", account.email):
        problem = "Too many tries. Wait 15 minutes."
    elif not by_admin and not accounts.check_password(account, request.form.get("current")):
        accounts.count_try(mx_user=account.email)
        problem = "Your current password isn't right."
    elif request.form.get("action") == "password" and not by_admin:
        session["mx_next"] = to_profile
        return redirect(url_for("marathons.reset_password", token=accounts.new_link(account, "forgot")))
    problem = problem or _email_change(account, request.form.get("email"))
    flash(problem or "Your email address is changed.", "danger" if problem else "success")
    return redirect(to_profile + "#sign-in")
