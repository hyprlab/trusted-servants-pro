# SPDX-License-Identifier: AGPL-3.0-or-later
"""A fellowship's own account: signing up and in, choosing a password, the
list of its marathons and its profile. The marathon editor is in
editor.py."""

from functools import wraps

from flask import flash, redirect, render_template, request, session, url_for

from ..models import MarathonAccount, MarathonProgram, SiteSetting, db
from . import accounts, artwork, drafting, mail, queries, settings, times
from .blueprint import bp
from .context import cards, site_context

TEXT = {
    "group_name": 160,
    "contact_name": 120,
    "phone": 60,
    "region": 160,
    "website": 500,
    "about": 1200,
    "signup_note": 1200,
}


def page(name, **more):
    return render_template(f"marathons/account/{name}.html", **more, **site_context())


def signed_in(view):
    """Only for a signed-in account; others sign in and come back."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        if accounts.current() is None:
            if request.method == "GET":
                session["mx_next"] = request.path
            return redirect(url_for("marathons.sign_in"))
        return view(*args, **kwargs)

    return wrapped


def approved(view):
    """Only for an approved account; one still waiting sees where it stands."""

    @wraps(view)
    @signed_in
    def wrapped(*args, **kwargs):
        if not accounts.current().is_approved:
            return redirect(url_for("marathons.account_home"))
        return view(*args, **kwargs)

    return wrapped


# ———— Signing in ————


def _after_sign_in():
    after = session.pop("mx_next", "")
    return after if after.startswith("/account") else url_for("marathons.account_home")


@bp.route("/account/sign-in", methods=["GET", "POST"])
def sign_in():
    if request.method == "GET":
        if accounts.current() is not None:
            return redirect(url_for("marathons.account_home"))
        return page("sign_in", email="", error="")
    email, ip = accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    if accounts.limited("mx_user", email) or accounts.limited("mx_ip", ip):
        return page("sign_in", email=email, error="Too many tries. Wait 15 minutes, then try again."), 429
    account = accounts.by_email(email)
    if not accounts.check_password(account, request.form.get("password")):
        accounts.count_try(mx_user=email, mx_ip=ip)
        return page("sign_in", email=email, error="That email and password don't match. Try again."), 401
    accounts.clear_tries(email)
    accounts.sign_in(account)
    return redirect(_after_sign_in())


@bp.route("/account/sign-out", methods=["POST"])
def sign_out():
    account, by_admin = accounts.current(), accounts.opened_by_admin()
    accounts.sign_out()
    if account is not None and by_admin:
        return redirect(url_for("main.marathon_account_view", account_id=account.id))
    return redirect("/")


# ———— Signing up ————


def _profile_values(form):
    """The profile fields of a form, and what is wrong with them."""
    values = {k: form.get(k, "").replace("\r\n", "\n").strip()[:n] for k, n in TEXT.items() if k in form}
    problems = {}
    if not values.get("group_name"):
        problems["group_name"] = "Enter your group's name."
    if not values.get("contact_name"):
        problems["contact_name"] = "Enter the name of someone we can reach."
    website = drafting.web_address(values.get("website"))
    if website is None:
        problems["website"] = "The website address should look like https://example.org."
    else:
        values["website"] = website
    raw = form.get("program_id", "")
    program = db.session.get(MarathonProgram, int(raw)) if raw.isdigit() else None
    if program is None and queries.programs():
        problems["program_id"] = "Choose the fellowship your group belongs to."
    values["program_id"] = program.id if program else None
    if times.is_zone(form.get("timezone", "")):
        values["timezone"] = form["timezone"]
    return values, problems


def _join_problems(form, email):
    values, problems = _profile_values(form)
    if not accounts.valid_email(email):
        problems["email"] = "That email address doesn't look right."
    weak = accounts.password_problem(form.get("password"), email)
    if weak:
        problems["password"] = weak
    site = SiteSetting.query.first()
    if site.turnstile_enabled and not problems:
        from ..auth import _verify_turnstile

        ok, _err = _verify_turnstile(site, form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            problems["check"] = "The security check failed. Please try again."
    return values, problems


def _join_form(form=None, problems=None, status=200):
    common, rest = times.zone_choices()
    lists = {"programs": queries.programs(), "zones": common, "more_zones": rest}
    zone = times.visitor_zone(SiteSetting.query.first())
    return page("join", values=form or {"timezone": zone}, problems=problems or {}, **lists), status


@bp.route("/account/join", methods=["GET", "POST"])
def join():
    site = SiteSetting.query.first()
    if not settings.get(site)["signup_open"]:
        return page("join_closed")
    if request.method == "GET":
        return _join_form()
    form, email, ip = request.form, accounts.clean_email(request.form.get("email")), request.remote_addr or ""
    if form.get("company", "").strip():
        return page("join_done")  # a bot filled the hidden field
    if accounts.limited("mx_join", ip):
        return _join_form(
            form, {"check": "Too many accounts were asked for from here. Try again later."}, 429
        )
    values, problems = _join_problems(form, email)
    if problems:
        return _join_form(form, problems, 400)
    accounts.count_try(mx_join=ip)
    # The same answer whether or not the address has an account already.
    if accounts.by_email(email) is None:
        account = MarathonAccount(email=email, status="pending", **values)
        account.slug = accounts.unique_slug(MarathonAccount, account.group_name)
        accounts.set_password(account, form["password"])
        db.session.add(account)
        db.session.commit()
        mail.new_account(site, account)
    return page("join_done")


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
        if account is not None:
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
            accounts.clear_tries(account.email)
            accounts.sign_in(account)
            return redirect(url_for("marathons.account_home"))
    return page("reset", account=account, error=error)


# ———— The account ————


def _grouped(marathons):
    """Coming up first, then drafts, then what is over."""
    now = times.utcnow()
    out = {"upcoming": [], "drafts": [], "past": []}
    for m in sorted(marathons, key=lambda m: m.starts_at):
        key = "drafts" if m.status == "draft" else "past" if m.ends_at <= now else "upcoming"
        out[key].append(m)
    out["past"].reverse()
    return {key: cards(rows, accounts.current().timezone) for key, rows in out.items()}


@bp.route("/account")
@signed_in
def account_home():
    account = accounts.current()
    if not account.is_approved:
        return page("waiting", account=account)
    return page("home", account=account, groups=_grouped(account.marathons))


def _save_logo(account):
    upload = request.files.get("logo")
    if upload and upload.filename:
        old, account.logo_filename = account.logo_filename, artwork.store(upload, max_side=artwork.LOGO_SIDE)
    elif request.form.get("remove_logo") == "1":
        old, account.logo_filename = account.logo_filename, None
    else:
        return ""
    return old or ""


@bp.route("/account/profile", methods=["GET", "POST"])
@approved
def account_profile():
    account, problems = accounts.current(), {}
    values = {k: getattr(account, k) or "" for k in (*TEXT, "program_id", "timezone", "email")}
    if request.method == "POST":
        changed, problems = _profile_values(request.form)
        old_logo = ""
        try:
            old_logo = _save_logo(account) if not problems else ""
        except artwork.ArtworkError as e:
            problems["logo"] = str(e)
        if not problems:
            for name, value in changed.items():
                setattr(account, name, value)
            db.session.commit()
            artwork.discard(old_logo)
            flash("Your group's profile is saved.", "success")
            return redirect(url_for("marathons.account_profile"))
        db.session.rollback()
        values.update(request.form.to_dict())
    common, rest = times.zone_choices(account.timezone)
    lists = {"programs": queries.programs(), "zones": common, "more_zones": rest}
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
