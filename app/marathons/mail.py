# SPDX-License-Identifier: AGPL-3.0-or-later
"""The emails of the Marathon website. Each returns whether it was sent; a
site with no mail set up sends none, and the admin passes the news on."""

from .. import alerts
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


def _tell_admin(site, alert, account, subject, intro, label, *, link="", message=None):
    """Email whoever gets this ``alert`` (alerts.py) about a group."""
    rows = [
        {"label": "Fellowship", "value": account.group_name},
        {"label": "Type", "value": account.program.name if account.program else ""},
        {"label": "Contact", "value": account.contact_name},
        {"label": "Email", "value": account.reach, "type": "email"},
        {"label": "Phone", "value": account.phone, "type": "phone"},
        {"label": "Website", "value": account.website, "type": "url"},
        {"label": "Message", "value": account.signup_note if message is None else message},
    ]
    return _send(
        site,
        alerts.recipients(site, alert),
        subject,
        intro,
        link=link or _public_url_for("main.marathon_group", slug=account.slug),
        label=label,
        rows=[r for r in rows if r["value"]],
    )


def new_account(site, account):
    """Tells the admin there is an account to approve."""
    said = f"{account.group_name} asked for an account to post marathons."
    return _tell_admin(
        site, "groups", account, "New fellowship account to approve", said, "Review the account"
    )


def joined(site, account):
    """Tells the admin that a group made itself an account."""
    said = (
        f"{account.group_name} confirmed its email address and can post marathons. There is nothing to approve. "
        "If it doesn't belong here, put the account on hold: that hides its marathons too."
    )
    return _tell_admin(site, "joined", account, "New fellowship account", said, "See the account")


def claimed(site, claim):
    """Tells the admin that a group says a marathon is its own, or that it has
    it already where claims are automatic."""
    group, title, label = claim.account.group_name, claim.marathon.title, "Answer the claim"
    said, link = f"{group} says that {title} is its marathon.", _public_url_for("main.marathon_claims")
    if claim.is_automatic:
        said = (
            f"{group} claimed {title} and can edit it now. There is nothing to answer. If it isn't theirs, "
            "choose Change group next to it."
        )
        label, link = "See the claim", _public_url_for("main.marathon_claims", show="approved")
    return _tell_admin(
        site,
        "claims",
        claim.account,
        "A marathon was claimed",
        said,
        label,
        link=link,
        message=claim.note or "",
    )


def handed(site, account, moved, answer="", token=""):
    """Tells a group which marathons are its own now. With a ``token`` for one
    that has yet to choose its password."""
    names = ", ".join(m.title for m in moved)
    return _send(
        site,
        account.reach,
        "Your marathon is yours to manage" if len(moved) == 1 else "Your marathons are yours to manage",
        f"{names} {'is' if len(moved) == 1 else 'are'} now in the account of {account.group_name}. "
        f"{'Choose a password' if token else 'Sign in'} to change the details, the schedule or the artwork.",
        link=_public_url_for("marathons.reset_password", token=token)
        if token
        else _public_url_for("marathons.account_home"),
        label="Choose a password" if token else "Open your marathons",
        note=" ".join(filter(None, [answer, "The link works once, for seven days." if token else ""])),
    )


def claim_declined(site, claim):
    contact = settings.get(site)["contact_email"]
    return _send(
        site,
        claim.account.reach,
        "About the marathon you claimed",
        f"We couldn't hand {claim.marathon.title} over to you. {claim.answer or ''}".strip(),
        note=f"Questions? Write to {contact}." if contact else "",
    )


def signup_code(site, email, code):
    """The code that shows a sign-up form's address is its sender's."""
    return _send(
        site,
        email,
        "Your sign-up code",
        "Type this code on the sign-up page to confirm your email address.",
        rows=[{"label": "Code", "value": code, "type": "digits"}],
        note="It works for 15 minutes. If you didn't sign up, ignore this email and no account is made.",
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
