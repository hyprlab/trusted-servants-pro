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
        "Edit the Web Frontend module: header, footer, homepage builder, navigation, mega menus, alert bars, theme/design tokens.",
        "Toggle public visibility of the Web Frontend.",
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
        "Cannot reach Settings, Users, the Web Frontend module, or the Intergroup Email Accounts page.",
        "Cannot edit Intergroup-flagged libraries (admin / Intergroup-Member only).",
    ],
    "intergroup_member": _EDITOR_BASE
    + [
        "Edit access to Intergroup-flagged libraries — regular Editors cannot edit those.",
        "May delete any library file regardless of who uploaded it.",
        "Cannot edit the Web Frontend module.",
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
