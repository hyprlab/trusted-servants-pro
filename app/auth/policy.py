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


def _missing_kinds(pw):
    """What a password has none of, as advice."""
    kinds = {
        "Add a lowercase letter.": str.islower,
        "Add an uppercase letter.": str.isupper,
        "Add a number.": str.isdigit,
        "Add a symbol.": lambda c: not c.isalnum() and not c.isspace(),
    }
    return [advice for advice, is_kind in kinds.items() if not any(map(is_kind, pw))]


def validate_password_policy(pw, *, username=None, email=None):
    """``(ok, errors)`` for a password someone typed: the first admin's, in
    the setup wizard. Everyone else gets a generated one."""
    if not pw:
        return False, ["Password is required."]
    errors = [] if len(pw) >= PASSWORD_MIN_LENGTH else [f"Use at least {PASSWORD_MIN_LENGTH} characters."]
    errors += _missing_kinds(pw)
    low = pw.lower()
    if low in _WEAK_PASSWORDS:
        errors.append("This password is too common. Pick something else.")
    if username and username.lower() in low:
        errors.append("Password must not contain your username.")
    local = (email or "").split("@", 1)[0].lower()
    if len(local) >= 4 and local in low:
        errors.append("Password must not contain your email address.")
    return (not errors), errors


# Letters and digits without the look-alikes (0/O, 1/l/I), because people
# write these passwords down and type them on phones.
_GENERATED_FROM = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_GROUPS, _GROUP_LENGTH = 4, 4


def generate_password(*, username=None, email=None):
    """A random password such as ``k7mQ-Tf3w-9hXe-Rv2n``: 16 characters from
    57, about 93 bits. The hyphens make it easier to copy by hand.

    Each character is an independent ``secrets.choice``. One that doesn't
    pass the policy is thrown away whole and drawn again, which keeps every
    accepted password equally likely."""
    import secrets

    while True:
        groups = (
            "".join(secrets.choice(_GENERATED_FROM) for _ in range(_GROUP_LENGTH)) for _ in range(_GROUPS)
        )
        pw = "-".join(groups)
        if validate_password_policy(pw, username=username, email=email)[0]:
            return pw
