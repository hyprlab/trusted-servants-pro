# SPDX-License-Identifier: AGPL-3.0-or-later
"""Roles, usernames and the password policy: the role labels and
permission lists, the email-username rule, password validation and the
password generator."""

import re

from werkzeug.security import generate_password_hash

# Friendly labels for the user-facing role <select> options. Keys map 1-1
# to the strings stored in ``User.role`` (see models.ROLES); raw keys still
# serve as a fallback when an unknown role appears.
ROLE_LABELS = {
    "admin": "Admin",
    "editor": "Editor",
    "intergroup_member": "Intergroup member",
    "viewer": "Viewer",
}

# What each role can do, for the welcome email of a new user. Every screen of
# the Marathon website is for admins; the other roles come with accounts made
# in another edition of TS Pro.
_NO_SCREENS = ["Sign in and change your own settings. The website's screens are for admins."]
ROLE_PERMISSIONS = {
    "admin": [
        "Add, edit, publish and delete any marathon.",
        "Approve groups that ask for an account, answer claims and manage their accounts.",
        "Edit the website: its look, header, footer, homepage, pages and files.",
        "Put the website online or take it down for maintenance.",
        "Manage users, email, security, backups and every other setting.",
    ],
    "editor": _NO_SCREENS,
    "intergroup_member": _NO_SCREENS,
    "viewer": _NO_SCREENS,
}


# Usernames of new accounts are email addresses. Existing accounts keep
# whatever username they have until someone changes it; a change must be
# to an email address too. The length matches the email column.
USERNAME_MAX_LENGTH = 255
_EMAIL_USERNAME_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s.]+$")


def is_email_username(value):
    """True when ``value`` reads as an email address (one @, a dot in the
    domain, no spaces) and fits the username column."""
    value = (value or "").strip()
    return len(value) <= USERNAME_MAX_LENGTH and bool(_EMAIL_USERNAME_RE.match(value))


PASSWORD_MIN_LENGTH = 12
PASSWORD_SYMBOLS = "!@#$%^&*?-_=+"
# Bedrock list of obvious-weak passwords that pass the character-class
# rules but should still be rejected. Keep the list short — the policy
# isn't a dictionary attack defender, just a "did you actually pick
# something deliberate" guardrail.
_WEAK_PASSWORDS = {
    "password",
    "password1",
    "password!",
    "password123",
    "letmein",
    "welcome",
    "welcome1",
    "qwerty",
    "admin",
    "administrator",
    "changeme",
    "trustedservants",
}


_TIMING_EQ_HASH = None


def _timing_equalizer_hash():
    """A throwaway password hash to verify against when the submitted
    username matches no account. Without it, unknown-username attempts
    skip the scrypt check and return measurably faster than known-user
    wrong-password attempts — a username-enumeration timing oracle.
    Generated once per process, lazily (scrypt is deliberately slow)."""
    global _TIMING_EQ_HASH
    if _TIMING_EQ_HASH is None:
        _TIMING_EQ_HASH = generate_password_hash("timing-equalizer-not-a-real-password")
    return _TIMING_EQ_HASH


def validate_password_policy(pw, *, username=None, email=None):
    """Return ``(ok, errors)``. ``errors`` is a list of human-readable
    failures — empty when ``ok`` is True. Used by both the admin reset
    modal and the user-facing reset form so a single source of truth
    drives both server- and template-side hint rendering."""
    import string

    errors = []
    if not pw:
        return False, ["Password is required."]
    if len(pw) < PASSWORD_MIN_LENGTH:
        errors.append(f"Use at least {PASSWORD_MIN_LENGTH} characters.")
    if not any(c in string.ascii_lowercase for c in pw):
        errors.append("Add a lowercase letter.")
    if not any(c in string.ascii_uppercase for c in pw):
        errors.append("Add an uppercase letter.")
    if not any(c in string.digits for c in pw):
        errors.append("Add a digit.")
    if not any(c in PASSWORD_SYMBOLS for c in pw):
        errors.append(f"Add a symbol ({PASSWORD_SYMBOLS}).")
    low = pw.lower()
    if low in _WEAK_PASSWORDS:
        errors.append("This password is on the common-weak list — pick something else.")
    if username and username.lower() and username.lower() in low:
        errors.append("Password must not contain your username.")
    if email:
        local = email.split("@", 1)[0].lower()
        if local and len(local) >= 4 and local in low:
            errors.append("Password must not contain your email address.")
    return (not errors), errors


# Generator alphabet: every character class the policy requires, minus
# the look-alikes (0/O, 1/l/I) that get misread when a password is
# copied off a welcome email by hand. 70 symbols, ~6.13 bits each.
PASSWORD_GEN_ALPHABET = (
    "abcdefghijkmnopqrstuvwxyz"  # no l
    "ABCDEFGHJKLMNPQRSTUVWXYZ"  # no I, O
    "23456789" + PASSWORD_SYMBOLS  # no 0, 1
)
PASSWORD_GEN_LENGTHS = (16, 20, 24, 32)
PASSWORD_GEN_DEFAULT_LENGTH = 16


def _generate_password(length=PASSWORD_GEN_DEFAULT_LENGTH, *, username=None, email=None):
    """Generate a random password that passes ``validate_password_policy``
    for the given account.

    Each character is an independent ``secrets.choice`` (a CSPRNG with no
    modulo bias) over ``PASSWORD_GEN_ALPHABET``. Class coverage and the
    no-username / no-email rules are met by rejection: a draw that fails
    the policy is thrown away and redrawn whole, so every accepted
    password is uniform over the valid ones. Forcing one character per
    class into fixed slots and shuffling would skew that distribution.
    At 16 characters about one draw in five fails.

    ``length`` is clamped to ``PASSWORD_GEN_LENGTHS``' range; the
    default 16 characters is ~98 bits, 20 is ~122."""
    import secrets

    try:
        length = int(length)
    except (TypeError, ValueError):
        length = PASSWORD_GEN_DEFAULT_LENGTH
    length = max(PASSWORD_GEN_LENGTHS[0], min(length, PASSWORD_GEN_LENGTHS[-1]))
    while True:
        pw = "".join(secrets.choice(PASSWORD_GEN_ALPHABET) for _ in range(length))
        if validate_password_policy(pw, username=username, email=email)[0]:
            return pw
