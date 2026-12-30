# SPDX-License-Identifier: AGPL-3.0-or-later
"""The emails about an account's password. They carry a link, never a
password. Each returns ``(ok, error)`` like ``mail.send_mail``."""

from ..models import SiteSetting
from .password_links import valid_for
from .policy import ROLE_LABELS, ROLE_PERMISSIONS

IGNORE = "If you did not expect this email, please ignore it or let an administrator know."


def _site_name(site):
    return ((site.smtp_from_name if site else None) or "").strip() or "Trusted Servants Pro"


def _send(user, subject, intro, *, buttons, note, fields=()):
    """``subject`` may name the site as ``{site}``, and ``intro`` too."""
    from ..frontend import _branded_field, _render_branded_email
    from ..mail import send_mail

    site = SiteSetting.query.first()
    if not site or not site.mail_ready():
        return False, "email isn't set up (Settings, Domain / Email)"
    if not user.email:
        return False, "the account has no email address"
    subject, intro = (words.replace("{site}", _site_name(site)) for words in (subject, intro))
    lines = [intro, ""]
    lines += [f"{label}: {value}" for label, value in fields]
    lines += [f"{b['label']}: {b['url']}" for b in buttons]
    html = _render_branded_email(
        site,
        title=subject,
        intro=intro,
        fields=[_branded_field(label, value) for label, value in fields],
        buttons=buttons,
        meta_text=note,
    )
    return send_mail(site, user.email, subject, "\n".join([*lines, "", note]), body_html=html)


def _once(kind):
    return f"The link works once, for {valid_for(kind)}."


def send_link(user, kind, url):
    """The email that goes with a link of one of password_links.HOURS."""
    return {"forgot": _send_forgot, "admin": _send_from_admin, "invite": _send_invite}[kind](user, url)


def _send_forgot(user, url):
    return _send(
        user,
        "Reset your {site} password",
        f"Hello {user.username}, someone requested a password reset for your {{site}} account. If that was "
        f"you, use the button below to get a new password. {_once('forgot')}",
        buttons=[{"url": url, "label": "Get a new password"}],
        note="If you didn't request this, you can safely ignore this email. Your password stays the same.",
    )


def _send_from_admin(user, url):
    return _send(
        user,
        "Get a new {site} password",
        f"Hello {user.username}, an administrator sent you this link to get a new password for {{site}}. "
        f"{_once('admin')}",
        buttons=[{"url": url, "label": "Get a new password"}],
        note=IGNORE,
    )


def _send_invite(user, url):
    role = ROLE_LABELS.get(user.role, user.role)
    can = "\n".join(f"• {p}" for p in ROLE_PERMISSIONS.get(user.role, []))
    return _send(
        user,
        "Your {site} account",
        f"Hello {user.name or user.username}, an account has been created for you on {{site}}. Use the button "
        f"below to get your password and sign in. {_once('invite')}",
        fields=[("Username", user.username), ("Role", role), (f"What your {role} role can do", can)],
        buttons=[{"url": url, "label": "Get your password"}],
        note=f'If the link no longer works, choose "Forgot password?" on the sign-in page. {IGNORE}',
    )


def send_existing_account(user, url):
    """For someone who asked for access with the address of an account.
    ``url`` is a link for a new password, or None where they may not reset
    their own."""
    from ..routes import _public_url_for

    how = (
        f"Sign in below, or get a new password if you've forgotten it. {_once('forgot')}"
        if url
        else "Sign in below. If you've forgotten your password, ask an administrator to reset it."
    )
    buttons = [{"url": _public_url_for("auth.login"), "label": "Sign in", "style": "primary"}]
    if url:
        buttons.append({"url": url, "label": "Get a new password", "style": "secondary"})
    return _send(
        user,
        "You already have a {site} account",
        f"Hello {user.name or user.username}, someone asked for access to {{site}} with this email address, "
        f"which already has an account. Your username is {user.username}. {how}",
        buttons=buttons,
        note="If you need different access, an administrator has your request. If you didn't ask for access, "
        "you can ignore this email; nothing on your account has changed.",
    )
