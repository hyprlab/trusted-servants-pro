# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tells what kind of two-factor method a text is about."""

import re

_ADDRESS = re.compile(r"\S+@\S+\.\S+")
_NUMBER = re.compile(r"\+?[\d\s().-]{7,}")
# The first of these that a text has says what it is.
_SAYS = (
    ("codes", r"(backup|recovery|one-time) codes?"),
    ("passkey", r"passkeys?"),
    ("key", r"yubikeys?|(security|hardware) keys?"),
    ("app", r"authenticat(or|ion)( app)?|authy|totp|duo"),
    ("text", r"(by )?text( messages?)?|sms|texts"),
    ("call", r"(phone |voice )?calls?"),
    ("email", r"e-?mails?"),
)


def kind_of(text):
    if _ADDRESS.search(text):
        return "email"
    said = next((kind for kind, words in _SAYS if re.search(rf"\b({words})\b", text, re.I)), "")
    return said or ("text" if _NUMBER.search(text) else "other")


def read_text(text):
    """The methods in a text such as "info@example.org, 555 010 0100": a
    ``(kind, detail)`` for each. One that isn't a plain list stays whole."""
    parts = [part.strip() for part in re.split(r"[,;\n]", text) if part.strip()]
    if not all(_ADDRESS.fullmatch(part) or _NUMBER.fullmatch(part) or _names_only(part) for part in parts):
        parts = [" ".join(text.split())]
    return [(kind_of(part), "" if _names_only(part) else part[:300]) for part in parts]


def _names_only(part):
    """Whether it says what kind it is and no more: "Authenticator"."""
    return any(re.fullmatch(words, part, re.I) for _kind, words in _SAYS)
