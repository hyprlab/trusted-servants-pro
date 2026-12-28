# SPDX-License-Identifier: AGPL-3.0-or-later
"""Signing up for a fellowship account. The form is an element of the page
builder (``mx_join``), so it is sent to the page that holds it; without such a
page it has one of its own at /account/join.

A sent form makes no account yet. A code goes to the email address, and the
account is made once it is typed (join_code.py). Then the group chooses its
password, at once or when an admin has approved the account (``signup_mode``
in settings.py).

Someone without an account claims a marathon (claims.py) with the same form,
at an address of the marathon's own (claim_views.py). Such an account waits,
and an admin's answer to the claim is the answer to the account as well. Where
sign-up is open and claims are automatic, it has both at once."""

from flask import abort, flash, g, make_response, redirect, request, url_for
from sqlalchemy.exc import IntegrityError

from ..models import SiteSetting, db
from ..models.marathons import MarathonAccount
from . import accounts, claims, join_code, links, mail, places, queries, settings, times
from .blueprint import bp
from .context import account_page as page
from .context import join_url
from .profile import profile_values


def form_vars(claiming=None):
    """What the form is drawn with: the lists to choose from and, after a try
    that didn't go through, what was typed and what is wrong with it. For a
    marathon someone is ``claiming``, it starts with the group it is under."""
    common, rest = times.zone_choices()
    values, problems, _status = _tried()
    zone, sent = times.visitor_zone(SiteSetting.query.first()), join_code.current()
    if values is None and sent is not None:  # back from the code, to correct something
        typed = join_code.form_of(sent)
        same = typed.get(join_code.CLAIM) == (claiming.slug if claiming else None)
        values = typed if same else None
    if values is None:
        values = {"timezone": zone, "country": places.country_of(zone)}
        values.update(claims.known_of(claiming.account) if claiming else {})
    return {
        "values": values,
        "claiming": claiming,
        "problems": problems,
        "programs": queries.programs(),
        "countries": places.countries(),
        "link_problem": links.problem,
        "zones": common,
        "more_zones": rest,
    }


def _tried():
    return g.get("mx_join") or (None, {}, 200)


def form_status():
    return _tried()[2]


def _again(form, problems, status):
    g.mx_join = (form, problems, status)


def _problems(site, form, email, check, claiming):
    _values, problems = profile_values(form)
    if claiming and not form.get("signup_note", "").strip():
        problems["signup_note"] = "Tell us how you're part of it."
    if not accounts.valid_email(email):
        problems["email"] = "That email address doesn't look right."
    if check and not problems:
        from ..auth import _verify_turnstile

        ok, _err = _verify_turnstile(site, form.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            problems["check"] = "The security check failed. Please try again."
    return problems


# ———— The code ————


def _send_code(site, sent):
    """Email a new code. What went wrong, or "" once it is out."""
    email, ip = sent.email, request.remote_addr or ""
    if accounts.limited("mx_join", email) or accounts.limited("mx_send", ip):
        return "Too many codes were asked for. Wait 15 minutes, then try again."
    accounts.count_try(mx_join=email, mx_send=ip)
    if mail.signup_code(site, email, join_code.new_code(sent)):
        return ""
    return "We couldn't send an email to that address. Check it, then try again."


def _has_account(site, account, marathon, note):
    """Where someone goes who confirmed an address that has an account."""
    claim = None
    if marathon and account.status in ("pending", "approved"):
        claim = _claim(site, account, marathon, note)
    if account.status == "pending":
        return redirect(_waiting(marathon))
    if account.is_approved and not account.password_hash and account.password_reset_allowed:
        return _choose_password(account)
    got = f"{claims.said(claim)} " if claim and account.is_approved else ""
    flash(f"{got}You already have an account with that email address. Sign in here.", "success")
    return redirect(url_for("marathons.sign_in"))


def _choose_password(account):
    return redirect(url_for("marathons.reset_password", token=accounts.new_reset_token(account)))


def _claim(site, account, marathon, note):
    return claims.of(account, marathon) or claims.ask(site, account, marathon, note)


def _waiting(marathon):
    if marathon is None:
        return url_for("marathons.join_done")
    return url_for("marathons.claim_sent", slug=marathon.slug)


def _make(site, sent, marathon, note):
    """The account a confirmed form asked for."""
    s = settings.get(site)
    is_open = s["claim_at_once"] if marathon else s["signup_mode"] == "open"
    # Checked when the form came in, so there is nothing to say about it now.
    values, _problems_now = profile_values(join_code.form_of(sent))
    account = MarathonAccount(email=sent.email, **values)
    account.slug = accounts.unique_slug(MarathonAccount, account.group_name)
    account.status = "approved" if is_open else "pending"
    account.reviewed_at = times.utcnow() if is_open else None
    db.session.add(account)
    db.session.commit()
    if marathon is not None:
        _claim(site, account, marathon, note)
        return _choose_password(account) if is_open else redirect(_waiting(marathon))
    if not is_open:
        mail.new_account(site, account)
        return redirect(url_for("marathons.join_done"))
    if s["signup_tell"]:
        mail.joined(site, account)
    return _choose_password(account)


def _confirmed(site, sent):
    email, form = sent.email, join_code.form_of(sent)
    marathon, note = claims.find(form.get(join_code.CLAIM)), form.get("signup_note", "")
    account = accounts.by_email(email)
    if account is None:
        try:
            done = _make(site, sent, marathon, note)
        except IntegrityError:  # the same code, sent twice at once
            db.session.rollback()
            account = accounts.by_email(email)
            if account is None:
                raise
    if account is not None:
        done = _has_account(site, account, marathon, note)
    join_code.forget()
    return done


def _form_url(marathon):
    """Where the form of a sign-up is, for all or for one marathon."""
    return url_for("marathons.claim_marathon", slug=marathon.slug) if marathon else join_url()


def _code_page(sent, error="", again=False):
    marathon = claims.find(join_code.form_of(sent).get(join_code.CLAIM))
    return page(
        "join_code", email=sent.email, error=error, again=again, claiming=marathon, back=_form_url(marathon)
    )


@bp.route("/account/join/code", methods=["GET", "POST"])
def join_with_code():
    site, sent = SiteSetting.query.first(), join_code.current()
    if sent is None or not settings.get(site)["signup_open"]:
        return redirect(join_url())
    if request.method == "GET":
        return _code_page(sent)
    if request.form.get("action") == "again":
        error = _send_code(site, sent)
        return _code_page(sent, error, again=not error), 400 if error else 200
    error = join_code.problem(sent, request.form.get("code"))
    if error:
        return _code_page(sent, error), 400
    return _confirmed(site, sent)


# ———— The form ————


def take(site, claiming=None):
    """Take a sent form, for the marathon someone is claiming if any. A redirect once it is in; None when the form is to
    be shown again."""
    s = settings.get(site)
    if not s["signup_open"]:
        return None
    form, email = request.form, accounts.clean_email(request.form.get("email"))
    if form.get("company", "").strip():
        return redirect(_form_url(claiming))  # a bot filled the hidden field
    problems = _problems(site, form, email, bool(s["check_key"]), claiming)
    if problems:
        return _again(form, problems, 400)
    error = _send_code(site, join_code.keep(form, email, claiming.slug if claiming else None))
    if error:
        join_code.forget()
        return _again(form, {"check": error}, 400)
    return redirect(url_for("marathons.join_with_code"))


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
    return take(site) or make_response(page_detail(request.path.strip("/")), form_status())


@bp.route("/account/join", methods=["GET", "POST"])
def join():
    site, sent = SiteSetting.query.first(), None
    if request.method == "POST":
        sent = take(site)
    elif join_url() != request.path:
        sent = redirect(join_url())
    if sent is not None:
        return sent
    if not settings.get(site)["signup_open"]:
        return page("join_closed")
    return page("join", **form_vars()), form_status()


@bp.route("/account/join/done")
def join_done():
    return page("join_done")
