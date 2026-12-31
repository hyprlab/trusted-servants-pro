# SPDX-License-Identifier: AGPL-3.0-or-later
"""Two-factor sign-in for a fellowship's account: the code asked for after the
password, and setting it up, either because an admin requires it or from the
group's own profile. The state is on the account (models/second_factor.py)."""

from flask import flash, redirect, request, session, url_for

from .. import totp
from ..crypto import decrypt, encrypt
from ..models import SiteSetting, db
from ..models.marathons import MarathonAccount
from . import accounts, settings, times
from .blueprint import bp
from .context import account_page as page

# Between a right password and the second factor: {"id", "v", "at"}.
HALF_KEY = "mx_half"
SECRET_KEY = "mx_new_secret"
HALF_SECONDS = 600


def required_of_all():
    """Whether every account has to use it, whatever is set on its own."""
    return bool(settings.get(SiteSetting.query.first())["require_2fa"])


def _to_set_up(account):
    return account.mfa_setup_pending() or (required_of_all() and not account.mfa_active())


def carry_on(account):
    """Where someone goes who has shown they know the password: into the
    account, or on to the second step."""
    if not (account.mfa_active() or _to_set_up(account)):
        return _let_in(account)
    session.pop(SECRET_KEY, None)
    session[HALF_KEY] = {
        "id": account.id,
        "v": account.session_version,
        "at": times.utcnow().timestamp(),
    }
    return redirect(url_for("marathons.sign_in_code" if account.mfa_active() else "marathons.two_factor"))


def _after():
    after = session.pop("mx_next", "")
    return after if after.startswith("/account") else url_for("marathons.account_home")


def _let_in(account):
    session.pop(HALF_KEY, None)
    session.pop(SECRET_KEY, None)
    accounts.sign_in(account)
    return redirect(_after())


def _half():
    """The account whose password was right a moment ago, or None."""
    data = session.get(HALF_KEY)
    if not isinstance(data, dict):
        return None
    account = db.session.get(MarathonAccount, data.get("id") or 0)
    fresh = 0 <= times.utcnow().timestamp() - data.get("at", 0) <= HALF_SECONDS
    if account is None or not fresh or account.session_version != data.get("v"):
        session.pop(HALF_KEY, None)
        return None
    return account


def _start_over():
    session.pop(HALF_KEY, None)
    session.pop(SECRET_KEY, None)
    flash("That took a while. Sign in again.", "danger")
    return redirect(url_for("marathons.sign_in"))


# ———— The code at each sign-in ————


@bp.route("/account/code", methods=["GET", "POST"])
def sign_in_code():
    account = _half()
    if account is None or not account.mfa_active():
        return _start_over()
    if request.method == "GET":
        return page("code", error="")
    ip = request.remote_addr or ""
    if accounts.limited("mx_code", account.email) or accounts.limited("mx_ip", ip):
        return page("code", error="Too many tries. Wait 15 minutes, then try again."), 429
    found = account.check_second_factor(request.form.get("code", "").strip())
    if not found:
        accounts.count_try(mx_code=account.email, mx_ip=ip)
        return page("code", error="That code isn't right. Try the one your app shows now."), 401
    accounts.clear_tries(account.email)
    if found == "recovery":
        left = account.recovery_codes_left()
        flash(f"You used a recovery code. You have {left or 'none'} left.", "success")
    return _let_in(account)


# ———— Setting it up ————


def _to_profile():
    return redirect(url_for("marathons.account_profile") + "#two-factor")


def _new_secret():
    """A secret to set up. It waits in the session, encrypted: Flask signs its
    session cookie but doesn't hide what is in it."""
    secret = totp.generate_secret()
    session[SECRET_KEY] = encrypt(secret).decode("ascii")
    return secret


def _held_secret():
    """The one being set up, or an empty string."""
    return decrypt(session.get(SECRET_KEY))


def _setup_page(account, error="", signed_in=False):
    """The picture to scan. Its secret stays the same until it's used."""
    secret = _held_secret() or _new_secret()
    issuer = settings.get(SiteSetting.query.first())["name"]
    qr = totp.qr_data_uri(totp.provisioning_uri(secret, account.email, issuer))
    return page("two_factor", qr=qr, secret=secret, error=error, signed_in=signed_in)


@bp.route("/account/two-factor", methods=["GET", "POST"])
def two_factor():
    """Half signed in, when an admin requires it; or signed in, sent here from
    the profile with a new secret."""
    half, inside = _half(), None if accounts.opened_by_admin() else accounts.current()
    account = half or (inside if session.get(SECRET_KEY) else None)
    if account is None:
        return _to_profile() if inside else _start_over()
    if account.mfa_active():
        return _start_over() if half else _to_profile()
    skips = request.form.get("action") == "skip" and not required_of_all()
    if half and (skips or not _to_set_up(account)):
        return _let_in(account)
    code, secret = request.form.get("code", "").strip(), _held_secret()
    if request.method == "GET" or not secret:
        return _setup_page(account, signed_in=not half)
    if not totp.verify(secret, code):
        wrong = "That code didn't match. Try the one your app shows now."
        return _setup_page(account, error=wrong, signed_in=not half), 400
    codes = account.enroll_mfa(secret)
    session.pop(HALF_KEY, None)
    session.pop(SECRET_KEY, None)
    db.session.commit()
    if half:
        accounts.sign_in(account)
    after = _after() if half else url_for("marathons.account_profile") + "#two-factor"
    return page("recovery_codes", codes=codes, after=after, new=False)


# ———— The group's own switch, on its profile ————


def _allowed(account):
    """Whether the password given with a change is right; says why not."""
    if accounts.limited("mx_user", account.email):
        flash("Too many tries. Wait 15 minutes.", "danger")
        return False
    if not accounts.check_password(account, request.form.get("current")):
        accounts.count_try(mx_user=account.email)
        flash("Your current password isn't right.", "danger")
        return False
    return True


@bp.route("/account/two-factor/change", methods=["POST"])
def change_two_factor():
    account, action = accounts.current(), request.form.get("action")
    if account is None:
        return redirect(url_for("marathons.sign_in"))
    # An admin at work in the account has the switch in TS Pro admin.
    if accounts.opened_by_admin() or not account.is_approved or not _allowed(account):
        return _to_profile()
    if action == "on" and not account.mfa_active():
        session.pop(HALF_KEY, None)
        _new_secret()
        return redirect(url_for("marathons.two_factor"))
    if action == "codes" and account.mfa_active():
        codes = account.new_recovery_codes()
        db.session.commit()
        after = url_for("marathons.account_profile") + "#two-factor"
        return page("recovery_codes", codes=codes, after=after, new=True)
    if action == "off" and account.mfa_active() and not required_of_all():
        account.clear_mfa()
        db.session.commit()
        flash("Two-factor sign-in is off.", "success")
    return _to_profile()
