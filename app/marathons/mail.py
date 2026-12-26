# SPDX-License-Identifier: AGPL-3.0-or-later
"""The emails of the Marathon website. Each returns whether it was sent; a
site with no mail set up sends none, and the admin passes the news on."""

from ..frontend.branded_email import _render_branded_email
from ..mail import send_mail
from ..routes.site_settings import _public_url_for
from . import settings


def _send(site, to, subject, intro, *, link="", label="", note="", rows=None):
    if not to or not site or not site.mail_ready():
        return False
    name = settings.get(site)["name"]
    lines = [intro, *[f"{r['label']}: {r['value']}" for r in rows or []]]
    lines += [f"{label}: {link}"] if link else []
    lines += [note] if note else []
    html = _render_branded_email(
        site,
        title=subject,
        intro=intro,
        fields=rows,
        cta_url=link or None,
        cta_label=label or None,
        meta_text=note or None,
    )
    ok, _err = send_mail(site, to, f"{subject} | {name}", "\n\n".join(lines), body_html=html)
    return bool(ok)


def _tell_admin(site, account, subject, intro, label):
    to = settings.get(site)["notify"] or site.access_request_to or ""
    rows = [
        {"label": "Fellowship", "value": account.group_name},
        {"label": "Type", "value": account.program.name if account.program else ""},
        {"label": "Contact", "value": account.contact_name},
        {"label": "Email", "value": account.reach, "type": "email"},
        {"label": "Phone", "value": account.phone, "type": "phone"},
        {"label": "Website", "value": account.website, "type": "url"},
        {"label": "Message", "value": account.signup_note},
    ]
    return _send(
        site,
        to,
        subject,
        intro,
        link=_public_url_for("main.marathon_account_view", account_id=account.id),
        label=label,
        rows=[r for r in rows if r["value"]],
    )


def new_account(site, account):
    """Tells the admin there is an account to approve."""
    said = f"{account.group_name} asked for an account to post marathons."
    return _tell_admin(site, account, "New fellowship account to approve", said, "Review the account")


def joined(site, account):
    """Tells the admin that a group made itself an account."""
    said = (
        f"{account.group_name} confirmed its email address and can post marathons. There is nothing to approve. "
        "If it doesn't belong here, put the account on hold: that hides its marathons too."
    )
    return _tell_admin(site, account, "New fellowship account", said, "See the account")


def confirm(site, account, token):
    """The link that opens a new account, for the group that signed up."""
    return _send(
        site,
        account.reach,
        "Confirm your email address",
        f"One more step for {account.group_name}: choose a password. That confirms this address is yours, and "
        "then you can post your marathons.",
        link=_public_url_for("marathons.reset_password", token=token),
        label="Choose a password",
        note="The link works once, for seven days. If you didn't sign up, ignore this email and nothing happens.",
    )


def has_account(site, account):
    """For someone who signed up with an address that has an account."""
    return _send(
        site,
        account.reach,
        "You already have an account",
        f"Someone signed up with this address, but {account.group_name} already has an account here. Sign in to "
        "post your marathons. If you don't know the password, choose Forgot your password.",
        link=_public_url_for("marathons.sign_in"),
        label="Sign in",
        note="If it wasn't you, ignore this email. Your account is unchanged.",
    )


def approved(site, account, token=""):
    """With a ``token`` for an account that has yet to choose its password."""
    if token:
        return _send(
            site,
            account.reach,
            "Your account is approved",
            f"{account.group_name} can now post marathons. Choose a password to start. After that you sign in "
            f"with {account.reach}, and nothing you post needs our approval.",
            link=_public_url_for("marathons.reset_password", token=token),
            label="Choose a password",
            note="The link works once, for seven days.",
        )
    return _send(
        site,
        account.reach,
        "Your account is approved",
        f"{account.group_name} can now post marathons. Sign in to add your first one. "
        "You can change it whenever you like, and nothing needs our approval.",
        link=_public_url_for("marathons.sign_in"),
        label="Sign in",
    )


def new_password(site, account, password, *, created=False):
    """The password an admin chose for a group, with where to sign in."""
    said = "An account was made for" if created else "An admin set a new password for"
    return _send(
        site,
        account.reach,
        "Your sign-in details" if created else "Your password has been reset",
        f"{said} {account.group_name}. Sign in with the details below, then change the password on your profile.",
        rows=[
            {"label": "Email", "value": account.reach, "type": "email"},
            {"label": "Password", "value": password, "type": "code"},
        ],
        link=_public_url_for("marathons.sign_in"),
        label="Sign in",
    )


def declined(site, account):
    note = f"\n\n{account.status_note}" if account.status_note else ""
    contact = settings.get(site)["contact_email"]
    return _send(
        site,
        account.reach,
        "About your account request",
        f"We couldn't approve an account for {account.group_name}.{note}",
        note=f"Questions? Write to {contact}." if contact else "",
    )


def reset(site, account, token):
    return _send(
        site,
        account.reach,
        "Choose a new password",
        f"Someone asked for a new password for {account.group_name}. The link works once, for two hours.",
        link=_public_url_for("marathons.reset_password", token=token),
        label="Choose a password",
        note="If it wasn't you, ignore this email and your password stays the same.",
    )


def invited(site, account, token):
    return _send(
        site,
        account.reach,
        "Your account is ready",
        f"An account was made for {account.group_name} to post marathons. Choose a password to start. "
        "The link works once, for seven days.",
        link=_public_url_for("marathons.reset_password", token=token),
        label="Choose a password",
    )
