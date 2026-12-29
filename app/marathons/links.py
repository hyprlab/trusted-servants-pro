# SPDX-License-Identifier: AGPL-3.0-or-later
"""The web addresses people type in. static/marathons/js/links.js does the
same in the browser, so a change here goes there too."""

import re

EXAMPLE = "https://example.org"

# A name in any script, such as münchen.de, but never one with punctuation.
_CHAR = r"[^\s!-/:-@\[-`{-~]"
_LABEL = rf"{_CHAR}(?:(?:{_CHAR}|-)*{_CHAR})?"
_LAST = r"(?:xn--[a-z0-9-]+|[^\s!-@\[-`{-~]{2,})"
_ADDRESS = re.compile(rf"(https?)://((?:{_LABEL}\.)+{_LAST})((?::\d{{1,5}})?(?:[/?#][^\s\\]*)?)", re.I)


def tidy(value):
    """A web address with https:// put in front when it is missing, "" for
    none, or None when it can't be one."""
    value = (value or "").strip()
    if not value:
        return ""
    if not re.match(r"[a-z][a-z0-9+.-]*:(?!\d)", value, re.I):
        value = "https://" + value.lstrip("/")
    found = _ADDRESS.fullmatch(value)
    return f"{found[1].lower()}://{found[2].lower()}{found[3]}" if found else None


def short(address):
    """An address as visitors read it, and as two of them are compared."""
    return re.sub(r"^https?://(?:www\.)?", "", address or "", flags=re.I).rstrip("/")


def problem(example=EXAMPLE):
    """What to say about a field whose address can't be one."""
    return f"That isn't a complete web address. It should look like {example}"
