# SPDX-License-Identifier: AGPL-3.0-or-later
"""Finding marathons and groups by words. Each word has to be somewhere in
what is said about one: its name, its text, who holds it, a meeting, or a name
of its place, so "Maryland", "MD" and "mid-atlantic" all find Annapolis. A
word nothing matches is taken for a misspelling, unless it is a real place."""

import re

from flask import g

from ..models import db
from ..models.marathons import Marathon, MarathonAccount, MarathonMeeting, MarathonProgram
from . import platforms
from .fold import fold
from .places import is_known, is_wide
from .vocab import FORMAT_NAMES, OCCASION_NAMES

# Words that say nothing about which one, left out beside others that do.
FILLER = {
    *("a", "an", "and", "any", "are", "around", "at", "by", "for", "from", "in", "is", "near", "nearby"),
    *("of", "on", "or", "the", "to", "with", "within", "city", "county", "province", "state"),
    *("group", "groups", "marathon", "marathons", "meeting", "meetings"),
}
MAX_WORDS = 8
SHORT = 3  # up to here a word is most likely a code: "NA", "MD"
LONGEST_PHRASE = 5


class Entry:
    """What there is to search of one marathon or group: ``text`` is folded
    words with a space around each, ``places`` is "|maryland|md|"."""

    __slots__ = ("id", "places", "text", "tight")

    def __init__(self, number, said, places):
        self.id = number
        self.text = f" {' '.join(fold(str(part)) for part in said if part)} "
        self.places = "|".join(p for p in places if p) or "|"
        self.tight = self.text.replace(" ", "")

    def exact(self, words):
        return f"|{words}|" in self.places or f" {words} " in self.text

    def starts(self, word):
        return f" {word}" in self.text or f"|{word}" in self.places

    def inside(self, word):
        return word in self.tight or f" {word}" in self.places or f"|{word}" in self.places.replace(" ", "")


# ———— One word or phrase ————


def _short(entries, word):
    found = [e for e in entries if e.exact(word)]
    # "4" isn't the start of a postal code, "214" may be.
    return found if found or word in "0123456789" else [e for e in entries if e.starts(word)]


def _wide(entries, word):
    # "India" isn't the start of "Indiana", nor is "Mexico" in New Mexico.
    return [e for e in entries if e.exact(word)] or [e for e in entries if f" {word}" in e.text]


def _long(entries, word):
    # A city: one so named before one that has the name in it.
    if is_known(word):
        named = [e for e in entries if e.exact(word)]
        if named:
            return named
    return [e for e in entries if e.starts(word)] or [e for e in entries if e.inside(word)]


def _having(entries, ask):
    """The entries that match one word, or a phrase that is a place."""
    if " " in ask:
        words = [w for w in ask.split() if w not in FILLER]
        return [e for e in entries if e.exact(ask) or all(f" {w} " in e.text for w in words)]
    if len(ask) <= SHORT:
        return _short(entries, ask)
    return _wide(entries, ask) if is_wide(ask) else _long(entries, ask)


# ———— The words of a search ————


def _asks(words, entries):
    """The search in parts: names of places of several words stay whole, the
    rest is one word each."""
    out, i = [], 0
    while i < len(words):
        for n in range(min(LONGEST_PHRASE, len(words) - i), 1, -1):
            phrase = " ".join(words[i : i + n])
            if is_wide(phrase) or any(f"|{phrase}|" in e.places for e in entries):
                break
        else:
            n = 1
        out.append(" ".join(words[i : i + n]))
        i += n
    return [ask for ask in out if ask not in FILLER] or out


def _far(a, b, most):
    """How many letters apart two words are, swapped neighbors counting as
    one; more than ``most`` when it's no use to know."""
    if abs(len(a) - len(b)) > most:
        return most + 1
    before, row = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        older, before, row = before, row, [i]
        for j, y in enumerate(b, 1):
            cost = min(before[j] + 1, row[-1] + 1, before[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, older[j - 2] + 1)
            row.append(cost)
        if min(row) > most:
            return most + 1
    return row[-1]


def _meant(word, entries):
    """The word that was most likely meant, from those in use, or ""."""
    if len(word) <= SHORT or not word.isalpha() or is_wide(word):
        return ""
    # Anapolis is a city as well: then only another place is meant.
    is_city, seen = is_known(word), {}
    for entry in entries:
        for other in set(re.split(r"[ |]", ("" if is_city else entry.text) + entry.places)):
            if len(other) > SHORT:
                seen[other] = seen.get(other, 0) + 1
    most = 1 if is_city or len(word) < 8 else 2
    near = [(_far(word, other, most), -n, other) for other, n in seen.items()]
    return next((other for far, _n, other in sorted(near) if far <= most), "")


def _matching(entries, text):
    """``(the entries that match, the words that were corrected)``."""
    words, fixed = fold(text).split()[:MAX_WORDS], {}
    for ask in _asks(words, entries):
        if " " not in ask and not _having(entries, ask):
            meant = _meant(ask, entries)
            if meant:
                fixed[ask] = meant
    words = [fixed.get(word, word) for word in words]
    found = entries
    for ask in _asks(words, entries):
        keep = {e.id for e in _having(entries, ask)}
        found = [e for e in found if e.id in keep]
    return found, " ".join(words) if fixed else ""


def _ids(entries, text):
    found, meant = _matching(entries, text)
    if meant:
        g.mx_meant = meant
    return [e.id for e in found]


def meant(done=False):
    """The search as it was understood when a word of it was corrected.
    ``done`` forgets it, before another search in the same request."""
    return g.pop("mx_meant", "") if done else g.get("mx_meant", "")


# ———— What there is to search ————


def _of_meetings(ids):
    """``{marathon id: the words of its meetings}``."""
    of = MarathonMeeting
    rows = db.session.query(of.marathon_id, of.title, of.kind, of.speaker, of.host, of.language)
    out = {}
    for number, *said in rows.filter(of.marathon_id.in_(ids)).distinct():
        out.setdefault(number, set()).update(s for s in said if s)
    return out


def _marathon_entries(query):
    m, group, program = Marathon, MarathonAccount, MarathonProgram
    said = (m.title, m.summary, m.description, m.venue_name, m.address, m.language)
    query = query.with_entities(
        m.id,
        m.format,
        m.occasion,
        m.place_terms,
        group.place_terms,
        m.online_url,
        m.platform,
        m.daily_minutes,
        *said,
        group.group_name,
    )
    rows = query.order_by(None).all()
    meetings = _of_meetings([row[0] for row in rows])
    kinds = dict(
        db.session.query(m.id, program.code + " " + program.name).join(program, m.program_id == program.id)
    )
    for number, kind, occasion, own, of_group, link, chosen, daily, *words in rows:
        # A room in another state than the group's own counts as there only.
        places = [own] if kind == "in_person" and own else [own if kind == "hybrid" else "", of_group]
        words += [
            FORMAT_NAMES[kind],
            platforms.of(link, chosen).name if kind != "in_person" else "",
            OCCASION_NAMES.get(occasion),
            "every day daily" if daily else "",
        ]
        yield Entry(number, [*words, kinds.get(number), *meetings.get(number, ())], places)


def marathons(query, text):
    """The marathons of a query (joined to their accounts) that match."""
    return query.filter(Marathon.id.in_(_ids(list(_marathon_entries(query)), text)))


def groups(query, text, *more):
    """The groups of a query that match; ``more`` columns are searched too."""
    group, program = MarathonAccount, MarathonProgram
    kinds = dict(db.session.query(program.id, program.code + " " + program.name))
    rows = query.order_by(None).with_entities(
        group.id, group.program_id, group.place_terms, group.group_name, *more
    )
    entries = [Entry(number, [*said, kinds.get(kind)], [terms]) for number, kind, terms, *said in rows]
    return query.filter(group.id.in_(_ids(entries, text)))
