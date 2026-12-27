# SPDX-License-Identifier: AGPL-3.0-or-later
"""RELEASE_NOTES.md, parsed for the dashboard's What's new widget.

Editing the Markdown at the repo root is the only step needed to keep
the widget (``templates/index.html``) in sync.

The Markdown file is baked into the Docker image (see Dockerfile).
The parser caches by mtime so dev edits show up without a restart.
"""

import re
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

import markdown as md_lib

from .version import EDITION_DIR

# Files live at the repo root, one level above the ``app/`` package.
_ROOT = Path(__file__).resolve().parent.parent
_RELEASE_NOTES_PATH = _ROOT / "RELEASE_NOTES.md"
# An edition's own notes, listed among TS Pro's. Main has no such file.
_EDITION_NOTES_PATH = EDITION_DIR / "RELEASE_NOTES.md"

_MD_EXT = ["extra", "nl2br", "sane_lists"]


@dataclass
class _Entry:
    version: str
    date: str  # ISO YYYY-MM-DD as written in the source, "" if unparseable
    date_label: str  # Friendly month-day-year for UI ("May 17, 2026"); "" when date is missing or unparseable
    title: str  # The short headline after the date; "" when the header has none
    is_latest: bool  # True when the source header carried "(latest)"
    body_html: str  # Markdown body rendered to HTML


def _date_label(raw: str) -> str:
    """Friendly display form of a date string.

    ISO dates (``2026-05-17``) become ``May 17, 2026``. Any other
    freeform string (``May 2026``, ``April 2026``) passes through
    unchanged so legacy entries keep their original wording.
    """
    if not raw:
        return ""
    if _ISO_DATE.match(raw):
        try:
            return datetime.strptime(raw, "%Y-%m-%d").strftime("%b %-d, %Y")
        except ValueError:
            pass
    return raw


# (mtimes, parsed entries) — recomputed when a file changes on disk.
_release_cache: tuple[list[int], list[_Entry]] | None = None


def _split_sections(text: str) -> list[str]:
    """Return every ``## ...`` section's full text (header line + body).

    The top-of-file H1 + intro paragraphs are discarded — only level-2
    sections survive. Each returned string starts with ``## `` and runs
    up to the line before the next ``## `` (or EOF).
    """
    parts: list[str] = []
    current: list[str] = []
    in_section = False
    for line in text.splitlines():
        if line.startswith("## "):
            if in_section and current:
                parts.append("\n".join(current))
            current = [line]
            in_section = True
        elif in_section:
            current.append(line)
    if in_section and current:
        parts.append("\n".join(current))
    return parts


# Release-notes header: ``## 2.0.4 — 2026-05-17 (latest) — Title``
# Permissive form so older entries with freeform dates ("May 2026") or
# version ranges ("1.8.6 – 1.8.8") still parse. Splits on em-dash (with
# en-dash + ASCII hyphen as fallbacks) into [version, date, title].
# ``(latest)`` is detected wherever it lands and stripped from the
# date label.
_DASH = r"[—–\-]"
# Version capture handles both single versions ("2.0.4", "1.0") and
# ranges ("1.8.6 – 1.8.8", "1.3.0 – 1.3.6") — without this an en-dash
# inside the version range would terminate the match prematurely and
# the second half of the range would be parsed as the date.
# An edition's version ends in its name and a number ("6.2.0-name.1").
_VERSION = r"\d+(?:\.\d+)*(?:-[a-z]+\.\d+|\s*[–\-]\s*\d+(?:\.\d+)*)?"
_RN_HEADER = re.compile(rf"^##\s+(?P<version>{_VERSION})\s+{_DASH}+\s+(?P<rest>.+)$")

_LATEST_FLAG = re.compile(r"\s*\(latest\)\s*", re.IGNORECASE)
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _render(body: str) -> str:
    body = body.strip("\n")
    if not body:
        return ""
    return md_lib.markdown(body, extensions=_MD_EXT)


def _parse_release_notes(text: str) -> list[_Entry]:
    out: list[_Entry] = []
    for section in _split_sections(text):
        header, _, body = section.partition("\n")
        m = _RN_HEADER.match(header)
        if not m:
            continue
        version = m.group("version").strip()
        rest = m.group("rest")
        # Strip `(latest)` from anywhere in the rest of the header so
        # the date / title stay clean. Flag is True when removed.
        is_latest = bool(_LATEST_FLAG.search(rest))
        rest = _LATEST_FLAG.sub(" ", rest).strip()
        # Remaining `rest` splits on the next em-dash into [date, title].
        # If no dash, the whole thing is the date with no title.
        parts = re.split(rf"\s+{_DASH}+\s+", rest, maxsplit=1)
        date_raw = parts[0].strip()
        title = parts[1].strip() if len(parts) == 2 else ""
        out.append(
            _Entry(
                version=version,
                date=date_raw,
                date_label=_date_label(date_raw),
                title=title.strip(),
                is_latest=is_latest,
                body_html=_render(body),
            )
        )
    return out


def _core(entry: _Entry) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", entry.version)[:3])


def _with_edition(own: list[_Entry], entries: list[_Entry]) -> list[_Entry]:
    """An edition's entries, each above the TS Pro release it is built on."""
    out = []
    for entry in entries:
        while own and _core(own[0]) >= _core(entry):
            out.append(own.pop(0))
        out.append(entry)
    return [replace(e, is_latest=not i) for i, e in enumerate(out + own)]


def load_release_notes() -> list[_Entry]:
    """Parsed entries from ``RELEASE_NOTES.md``, newest first."""
    global _release_cache
    paths = [p for p in (_RELEASE_NOTES_PATH, _EDITION_NOTES_PATH) if p.is_file()]
    mtimes = [p.stat().st_mtime_ns for p in paths]
    if _release_cache and _release_cache[0] == mtimes:
        return _release_cache[1]
    found = [_parse_release_notes(p.read_text(encoding="utf-8")) for p in paths]
    entries = _with_edition(found[1], found[0]) if len(found) == 2 else sum(found, [])
    _release_cache = (mtimes, entries)
    return entries
