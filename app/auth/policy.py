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

# Plain-text bullet list of capabilities included in the welcome email
# sent to a freshly-created user. Each role's list is fully expanded —
# inherited capabilities are repeated rather than abbreviated as
# "Inherits every Editor capability above" — so the recipient can see
# the complete picture of what their role unlocks without having to
# cross-reference another role's bullets. Order follows: positives
# (what you can do) first, then restrictions (what you can't).
_VIEWER_BASE = [
    "View meetings, libraries, readings, and uploaded files.",
    "View Zoom accounts and the calendar.",
    "Customize your own dashboard widgets and order.",
    "Manage submissions for any form an admin grants your role access to — the form appears in the sidebar's Forms section with its own inbox and archive, where you can view, archive, delete, and export entries (you cannot edit the form itself).",
]

_EDITOR_BASE = _VIEWER_BASE + [
    "Edit existing meetings, locations, schedules, and Zoom accounts (cannot create new meetings or delete existing ones — admin / Intergroup Member only).",
    "Add, edit, reorder, and delete files inside existing libraries (subject to per-row restrictions on library files).",
    "Cannot create new libraries or edit library settings (name, description, alert message) — admin / Intergroup Member only.",
    "Upload media and manage file attachments on meetings.",
]

ROLE_PERMISSIONS = {
    "admin": [
        "Full access to every feature in TS Pro.",
        "View meetings, libraries, readings, uploaded files, Zoom accounts, and the calendar.",
        "Create, edit, reorder, and delete meetings, locations, schedules, and Zoom accounts.",
        "Create, edit, reorder, and delete libraries and the readings inside them — any uploader, any library.",
        "Upload media and manage file attachments on meetings.",
        "Edit the website module: header, footer, page builder (alpha), navigation, mega menus, alert bars, theme/design tokens.",
        "Toggle public visibility of the website.",
        "Edit the Intergroup Documents and Intergroup Minutes libraries.",
        "Read and edit the Intergroup Email Accounts page.",
        "Manage users, access requests, modules, site settings, and security.",
        "Manage submissions for every form, and grant other roles per-form access to specific form inboxes.",
        "Import and export the full data archive (database + uploads).",
        "Customize your own dashboard widgets and order.",
    ],
    "editor": _EDITOR_BASE
    + [
        "Library files: may rename, edit, or delete only those whose uploader was another Editor. Admin-uploaded, Intergroup-Member-uploaded, and legacy library files are protected; this restriction does not apply to files attached to meetings.",
        "Cannot reach Settings, Users, the website module, or the Intergroup Email Accounts page.",
        "Cannot edit Intergroup-flagged libraries (admin / Intergroup-Member only).",
    ],
    "intergroup_member": _EDITOR_BASE
    + [
        "Edit access to Intergroup-flagged libraries — regular Editors cannot edit those.",
        "May delete any library file regardless of who uploaded it.",
        "Cannot edit the website module.",
        "Cannot reach Settings, Users, or the Intergroup Email Accounts page (admin-only).",
    ],
    "viewer": _VIEWER_BASE
    + [
        "Read-only access across TS Pro.",
        "Cannot edit, upload, or reach admin areas.",
    ],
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
