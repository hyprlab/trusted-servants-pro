# SPDX-License-Identifier: AGPL-3.0-or-later
"""Text as the search compares it: no accents, no capitals, no punctuation,
one spelling for words that have two."""

import re
import unicodedata
from functools import lru_cache

# Letters that don't come apart into a plain one and an accent.
_LETTERS = str.maketrans(
    {"ø": "o", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "æ": "ae", "œ": "oe", "ı": "i", "ħ": "h", "ŋ": "n"}
)
_GAPS = re.compile(r"[\W_]+")
_JOINED = re.compile(r"(?<=\w)['\u2019.\u02bb\u02bc`](?=\w)")
_SAME = {"saint": "st", "sainte": "ste", "mount": "mt", "fort": "ft"}


@lru_cache(maxsize=20000)
def fold(text):
    """ "São Paulo" and "sao-paulo" are both "sao paulo"."""
    text = unicodedata.normalize("NFKD", (text or "").casefold())
    text = "".join(c for c in text if unicodedata.category(c)[0] != "M")
    text = _GAPS.sub(" ", _JOINED.sub("", unicodedata.normalize("NFC", text.translate(_LETTERS))))
    return " ".join(_SAME.get(word, word) for word in text.split())


def postal(text):
    """A postal code without its spaces and dashes."""
    return re.sub(r"[^0-9A-Z]", "", unicodedata.normalize("NFKC", text or "").upper())
