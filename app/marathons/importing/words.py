# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a line says besides its time: the title, and whatever names itself or
is easy to tell, such as a speaker ("Maria S."), a kind or a meeting link."""

import re

from .. import platforms
from ..vocab import MEETING_KINDS

LABELS = {
    "title": "title topic theme subject meeting name",
    "speaker": "speaker speakers chair chairs chairperson chairperson(s) leader lead sharing guest facilitator",
    "host": "host hosts group homegroup sponsor committee",
    "kind": "type kind format",
    "language": "language",
    "room": "room location place where",
    "notes": "notes note details description info",
    "online_url": "zoom link url join website",
    "online_id": "id",
    "online_passcode": "passcode password pwd pw code",
}
_FIELD = {word: field for field, words in LABELS.items() for word in words.split()}
_FIELD |= {"home group": "host", "meeting id": "online_id", "zoom id": "online_id", "zoom link": "online_url"}
_FIELD |= {"meeting name": "title", "meeting type": "kind", "guest speaker": "speaker"}
_FIELD |= {
    f"{name}{more}": "online_url"
    for name in (
        "google meet",
        "meet",
        "teams",
        "microsoft teams",
        "ms teams",
        "discord",
        "invite",
        "room",
        "meeting",
    )
    for more in ("", " link", " url", " invite")
    if name not in ("room", "meeting", "meet") or more
}
_BY = {"hosted": "host", "sponsored": "host", "led": "speaker", "chaired": "speaker", "shared": "speaker"}
_NAMES = "|".join(re.escape(w) for w in sorted(_FIELD, key=len, reverse=True))
_LABEL = re.compile(
    rf"(?:^|[|;,(•\t.]|\s[-–—]|\s\s)\s*(?P<label>{_NAMES})\s*[:=]\s*"
    rf"|(?:^|(?<=[\s(]))(?P<by>{'|'.join(_BY)})\s+by\s*:?\s+",
    re.I,
)
LINK = re.compile(rf"(?:https?://|www\.)[^\s<>]+|{platforms.BARE}", re.I)
# "on Google Meet" or "Link:", left when the link beside it has gone into its field.
_PLATFORM = re.compile(
    r"\s*\b(?:(?:join(?: us)?|on|via)\s+)*(?:zoom|google meet|(?:microsoft |ms )?teams|discord|room(?= link| invite))"
    r"(?:\s+(?:link|meeting|room|invite|server|channel))?\s*[:\-–—]?\s*$"
    r"|(?:^|\s)(?:invite|link|url|join)(?:\s+(?:link|url))?\s*[:=]\s*$",
    re.I,
)
_ID = re.compile(
    r"(?:\b(?:zoom|teams|room|meeting)\s+)*\bid\b\s*(?:no\.?|number)?\s*[:#=]?\s*(\d[\d -]{7,20}\d)(?![\d:])",
    re.I,
)
_PASS = re.compile(r"\b(?:pass\s?code|password|pwd|pw)\b\s*[:#=]?\s*([^\s,;|)]+)", re.I)
_SPOKEN = (
    "english spanish español french français german deutsch italian portuguese português russian polish "
    "swedish finnish danish norwegian dutch hebrew arabic farsi persian hindi japanese korean mandarin "
    "cantonese chinese thai vietnamese tagalog greek turkish ukrainian asl"
)
_LANGUAGES = frozenset(_SPOKEN.split())
_KINDS = {k.lower(): k for k in MEETING_KINDS}
_EDGES = " \t-–—:;|,•*("
_ROOM = re.compile(r"(?:room|hall|track|zoom room)\s+[\w-]{1,12}", re.I)
_SPLIT = re.compile(r"\s*[|\t]\s*|(?<![.!?])\s{2,}|\s+[-–—]+\s+")
# "Maria S.", "John Paul D", with where they are from.
_THINGS = r"(?!(?:Step|Group|Room|Part|Vitamin|Hall|Plan|Section|Building|Track|Zoom|Chapter|Tradition)\b)"
_ONE = _THINGS + r"[A-Z][\w'’.-]*(?:\s+[A-Z][\w'’-]+)?\s+[A-Z](?:\.|\b)(?!['’\w])"
_PEOPLE = rf"{_ONE}(?:\s*(?:,|&|\+|/|\band\b)\s*(?:{_ONE}|[A-Z][\w'’-]+))*"
_FROM = r"(?:,?\s+(?:from|of)\s+[^|]{2,60}|\s*\([^)]{2,60}\))?"
_PERSON = re.compile(rf"(?:{_PEOPLE}){_FROM}")
_THEN_PERSON = re.compile(rf"(?:\s*[,:(]\s*|\s+(?:with|w/|by|feat\.?|ft\.?)\s*)({_PEOPLE}{_FROM})\)?\s*$")


def known_kind(text):
    return _KINDS.get(re.sub(r"\s+meetings?$", "", text.strip().lower()), "")


def is_person(text):
    return bool(_PERSON.fullmatch(text.strip()))


def _tidy(text):
    text = text.lstrip(_EDGES + ".").rstrip(_EDGES)
    text = text if re.search(r"\b[A-Z]\.$", text) else text.rstrip(".")
    return text[:-1].rstrip() if text.endswith(")") and "(" not in text else text


def _put(out, field, value):
    value = (
        value.strip() if field == "online_url" else _tidy(value) if not is_person(value) else value.strip()
    )
    if value and not out.get(field):
        out[field] = value


def _pull(out, field, pattern, text):
    """Take a pattern out of the text into a field of its own."""
    m = pattern.search(text)
    if not m:
        return text
    _put(out, field, (m[1] if m.re.groups else m[0]).rstrip(".,;)"))
    before = text[: m.start()]
    if field == "online_url":
        before = _PLATFORM.sub("", before)
    return f"{before} {text[m.end() :]}".strip()


def _labeled(out, text):
    """Take "Speaker: Maria S." and "hosted by ..." into their fields; gives
    what comes before the first of them."""
    marks = list(_LABEL.finditer(text))
    if not marks:
        return text
    for m, following in zip(marks, [*marks[1:], None], strict=True):
        field = _FIELD[re.sub(r"\s+", " ", m["label"].lower())] if m["label"] else _BY[m["by"].lower()]
        _put(out, field, text[m.end() : following.start() if following else None])
    return text[: marks[0].start()]


def _asides(out, text):
    """ "(Spanish)" and "(Speaker meeting)" say what they are."""
    for m in re.finditer(r"\s*[(\[]([^)\]]{2,40})[)\]]", text):
        field = "kind" if known_kind(m[1]) else "language" if m[1].strip().lower() in _LANGUAGES else ""
        if field:
            _put(out, field, known_kind(m[1]) or m[1])
            text = text.replace(m[0], "", 1)
    return text


def _parts(out, text):
    """The pieces between dashes, bars and tabs. The first is the title."""
    columns, titles = bool(re.search(r"[|\t]", text)), []
    for part in filter(str.strip, _SPLIT.split(text)):
        if is_person(part.strip(" \t-–—:;|,•*")):
            out["speaker"] = ", ".join(filter(None, [out.get("speaker"), part.strip(" \t-–—:;|,•*")]))
        elif part.strip().lower() in _LANGUAGES:
            _put(out, "language", part)
        elif _ROOM.fullmatch(part.strip()):
            _put(out, "room", part)
        elif titles and known_kind(part):
            _put(out, "kind", known_kind(part))
        elif titles and columns and not out.get("speaker") and len(part.split()) <= 3:
            _put(out, "speaker", part)
        elif _tidy(part):
            titles.append(_tidy(part))
    return " - ".join(titles)


def read(text):
    """The fields a line fills in, by the names a row has."""
    out = {}
    text = _pull(out, "online_url", LINK, text)
    text = _pull(out, "online_id", _ID, text)
    text = _pull(out, "online_passcode", _PASS, text)
    title = _parts(out, _asides(out, _labeled(out, text)))
    m = _THEN_PERSON.search(title)
    if m and not out.get("speaker"):
        out["speaker"], title = m[1], title[: m.start()]
    if title and out.get("title"):
        out["notes"] = " ".join(filter(None, [title, out.get("notes")]))
    elif title:
        out["title"] = title
    return out


def add_line(row, line):
    """Another line about the same meeting."""
    said = read(line)
    if row.get("title") and said.get("title"):
        said["notes"] = " ".join(filter(None, [row.get("notes"), said.pop("title"), said.get("notes")]))
        row.pop("notes", None)
    for field, value in said.items():
        row.setdefault(field, value)
