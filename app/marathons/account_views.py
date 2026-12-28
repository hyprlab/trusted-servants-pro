# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fellowship's own account: signing in, choosing a password, the list of
its marathons and its profile. Signing up is in joining.py, the marathon
editor in editor.py."""

from flask import flash, redirect, request, session, url_for

from ..models import SiteSetting, db
from . import (
    accounts,
    artwork,
    claims,
    drafting,
    files,
    links,
    mail,
    places,
    queries,
    second_factor,
    times,
    timetable,
)
from .accounts import approved, signed_in
from .blueprint import bp
from .context import account_page as page
from .context import cards
from .profile import MEETS, TEXT, profile_values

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
        return redirect(url_for("main.marathon_account_view", account_id=account.id))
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
            mail.reset(site, account, accounts.new_reset_token(account))
    return page("forgot", sent=True, can_mail=site.mail_ready())


@bp.route("/account/password/<token>", methods=["GET", "POST"])
def reset_password(token):
    account = accounts.by_reset_token(token)
    if account is None:
        return page("reset", account=None, error=""), 404
    error = ""
    if request.method == "POST":
        error = accounts.password_problem(request.form.get("password"), account.email)
        if not error:
            accounts.set_password(account, request.form["password"])
            db.session.commit()
            accounts.clear_tries(account.email, "mx_user")
            return second_factor.carry_on(account)
    return page("reset", account=account, error=error)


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


def _save_logo(account):
    upload = request.files.get("logo")
    if upload and upload.filename:
        old, account.logo_filename = account.logo_filename, artwork.store_logo(upload)
    elif request.form.get("remove_logo") == "1":
        old, account.logo_filename = account.logo_filename, None
    else:
        return ""
    return old or ""


@bp.route("/account/profile", methods=["GET", "POST"])
@approved
def account_profile():
    account, problems = accounts.current(), {}
    values = {
        k: getattr(account, k) or ""
        for k in (*TEXT, *MEETS, *places.TYPED, "program_id", "timezone", "email")
    }
    values["country"] = values["country"] or places.country_of(account.timezone)
    if request.method == "POST":
        changed, problems = profile_values(request.form)
        old_logo = ""
        try:
            old_logo = _save_logo(account) if not problems else ""
        except artwork.ArtworkError as e:
            problems["logo"] = str(e)
        if not problems:
            for name, value in changed.items():
                setattr(account, name, value)
            files.add_missing()
            db.session.commit()
            artwork.discard(old_logo)
            flash("Your group's profile is saved.", "success")
            return redirect(url_for("marathons.account_profile"))
        db.session.rollback()
        values.update({name: "" for name in MEETS} | request.form.to_dict())
    common, rest = times.zone_choices(account.timezone)
    lists = {"programs": queries.programs(), "countries": places.countries(), "link_problem": links.problem}
    lists.update(zones=common, more_zones=rest)
    return page("profile", account=account, values=values, problems=problems, sign_in_problem="", **lists)


def _sign_in_change(account, form):
    """Change the email or password; returns what is wrong, or ""."""
    if not accounts.opened_by_admin() and not accounts.check_password(account, form.get("current")):
        return "Your current password isn't right."
    email = accounts.clean_email(form.get("email"))
    if not accounts.valid_email(email):
        return "That email address doesn't look right."
    other = accounts.by_email(email)
    if other is not None and other.id != account.id:
        return "Another account uses that email address."
    if form.get("password"):
        weak = accounts.password_problem(form["password"], email)
        if weak:
            return weak
        accounts.set_password(account, form["password"])
    account.email = email
    return ""


@bp.route("/account/sign-in-details", methods=["POST"])
@approved
def account_sign_in_details():
    account, by_admin = accounts.current(), accounts.opened_by_admin()
    problem = "" if not accounts.limited("mx_user", account.email) else "Too many tries. Wait 15 minutes."
    problem = problem or _sign_in_change(account, request.form)
    if problem:
        db.session.rollback()
        accounts.count_try(mx_user=account.email)
        flash(problem, "danger")
    else:
        db.session.commit()
        accounts.sign_in(account, by_admin=by_admin)  # the change signed this browser out too
        flash("Your sign-in details are changed.", "success")
    return redirect(url_for("marathons.account_profile") + "#sign-in")
