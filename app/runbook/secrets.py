# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finds text that looks like a password, a key or the number of a card, so it
doesn't end up in the run book, its history and every backup. It can miss one:
this catches a slip, nothing more."""

import re

# "Password: Hunter2", "the PIN is 4821". What follows is judged by _is_value.
LABELED = re.compile(
    r"\b(?:pass(?:word|code|phrase|wd)?|pwd|pin|secret|token|(?:api|access|private|secret|recovery|backup)"
    r"[ _-]?(?:key|code)s?|(?:door|gate|alarm|entry|lock|safe|security)[ _-]?codes?|cv[vc]2?)\b[*_`]*"
    r"\s*(?P<says>is|are|=|:|->|→)\s*(?P<value>\S[^\n]*)",
    re.IGNORECASE,
)
# Keys that say what they are: PEM, GitHub, Slack, AWS, Stripe and the like,
# an authenticator's setup link, a password inside an address.
KNOWN = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\b(?:gh[pousr]_|github_pat_|xox[abprs]-|AKIA|[rs]k_(?:live|test)_|sk-)"
    r"[A-Za-z0-9_-]{8,}|otpauth://\S+|://[^\s/:@]+:[^\s/@]+@"
)
CARD = re.compile(r"(?<![0-9])[2-6](?:[ -]?[0-9]){12,18}(?![0-9])")
ADDRESS = re.compile(r"://|^www\.|^/|[^@]+@[^@]+\.[a-z]{2,}", re.IGNORECASE)
SYMBOL = re.compile(r"[!#$%^&*?~+=@]")
# How a sentence about a password goes on, rather than the password.
SAYS_WHERE = {
    *(
        "in",
        "on",
        "at",
        "with",
        "from",
        "for",
        "by",
        "to",
        "see",
        "ask",
        "the",
        "a",
        "an",
        "our",
        "your",
        "their",
    ),
    *(
        "stored",
        "kept",
        "held",
        "saved",
        "changed",
        "reset",
        "shared",
        "same",
        "not",
        "never",
        "none",
        "unknown",
    ),
    *(
        "required",
        "needed",
        "n/a",
        "tbd",
        "bitwarden",
        "1password",
        "keepass",
        "keepassxc",
        "vaultwarden",
        "lastpass",
    ),
}


def _kinds(token):
    """How many of lower case, upper case, digits and symbols it has."""
    tests = (str.islower, str.isupper, str.isdigit, SYMBOL.match)
    return sum(any(test(c) for c in token) for test in tests)


def _is_value(found):
    """Whether what follows "password:" is one, and not a sentence."""
    words = found["value"].strip(" *_`\"'|").split()
    first = words[0].strip("*_`\"'.,;|") if words else ""
    if len(first) < 3 or first.lower() in SAYS_WHERE or first[0] in "<[({_" or ADDRESS.search(first):
        return False
    if any(c.isdigit() for c in first) or _kinds(first) >= 3:
        return True
    return len(words) == 1 and found["says"].lower() not in ("is", "are")  # "the PIN is optional"


def _is_random(token):
    """A word no one would write, whatever comes before it."""
    if ADDRESS.search(token) or "/" in token:
        return False
    digits = sum(c.isdigit() for c in token)
    return (len(token) >= 8 and _kinds(token) == 4) or (
        len(token) >= 20 and digits >= 4 and _kinds(token) >= 3
    )


def _is_card(number):
    """Whether the digits add up the way they do on a card (Luhn)."""
    digits = [int(c) for c in reversed(number) if c.isdigit()]
    return sum(d if i % 2 == 0 else d * 2 - 9 * (d > 4) for i, d in enumerate(digits)) % 10 == 0


def _looks_secret(line):
    if (
        KNOWN.search(line)
        or any(_is_card(m[0]) for m in CARD.finditer(line))
        or any(_is_value(m) for m in LABELED.finditer(line))
    ):
        return True
    return any(_is_random(word.strip("*_`\"'.,;:|()[]<>")) for word in line.split())


def find(text, before=""):
    """The lines of ``text`` that look like they hold a secret. A line that
    was there ``before`` was let through once, so it isn't asked about again."""
    known = {line.strip() for line in (before or "").splitlines()}
    lines = (line.strip() for line in (text or "").splitlines())
    return [line for line in lines if line and line not in known and _looks_secret(line)]
