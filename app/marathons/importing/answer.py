# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the import dialog (static/marathons/js/importer.js) asks for. The text
or file comes with every question, so nothing is kept between them."""

import json
from contextlib import suppress
from datetime import datetime

from . import lines, table
from .placing import Clue, ReadError

_NOTHING = (
    "No meeting times were found. Each meeting needs one, such as 6:00 PM. The rest can be in any order."
)


def _text(form, upload):
    if upload and upload.filename:
        return table.decode(upload.read(table.MAX_BYTES + 1))
    text = form.get("text", "")
    if len(text.encode("utf-8", "replace")) > table.MAX_BYTES:
        raise ReadError("That is more than 100 KB of text. Take out what isn't the schedule, or split it.")
    if not text.strip():
        raise ReadError("Paste your schedule first.")
    return text


def _clue(form, start, tz_name, online):
    """The start typed in the editor goes before the saved one."""
    with suppress(ValueError):
        start = datetime.strptime(form.get("start", ""), "%Y-%m-%dT%H:%M")
    return Clue(start, tz_name, online)


def _chosen(form):
    """The fields picked for the columns, or None before they are."""
    if "columns" not in form:
        return None
    try:
        fields = json.loads(form["columns"])
    except ValueError:
        fields = None
    if not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
        raise ReadError("The columns have changed. Choose the file again.")
    return fields


def _found(result):
    if not result["rows"]:
        raise ReadError(_NOTHING)
    return result


def answer(form, upload, start, tz_name, online=True):
    """The columns of a table, for the group to match, or the meetings read.
    ``start`` is the marathon's own, on its own clock, and ``online`` whether
    people can join it that way. Raises ReadError."""
    text, clue, fields = _text(form, upload), _clue(form, start, tz_name, online), _chosen(form)
    header = {"1": True, "0": False}.get(form.get("header", ""))
    sheet = table.Table(text, clue, header=header)
    if fields is not None:
        return _found(sheet.read(fields))
    wide = bool(sheet.rows) and len(sheet.rows[0]) > 1
    if form.get("as") != "list" and (sheet.looks_right or (wide and upload)):
        return {"columns": sheet.columns(), "header": sheet.names is not None, "count": len(sheet.body)}
    return _found(lines.read(text, clue))
