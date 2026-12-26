# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading a schedule someone already has: a list pasted from an email, a page
or a flyer, or a spreadsheet as CSV. Nothing here needs a set format, and
nothing is saved: what was read goes back for the group to look over.

  clock.py    times and lengths, wherever they are in a line
  days.py     dates, weekdays and holidays, as headings or beside a time
  zones.py    a list in another time zone than the marathon's
  words.py    what else a line says: title, speaker, kind, Zoom
  online.py   how to join the whole marathon, said above or below the list
  placing.py  which day and which half of it a time falls on
  lines.py    a pasted list, line by line
  answer.py   what the import dialog asks for, step by step
  table.py    CSV: its columns, what each most likely is, and its rows

A row is what schedule_edit.py describes, with ``open`` set when the list gave
no end, and ``upto`` the minutes to the next start. Hours nobody has taken
yet ("8 PM OPEN") are counted, not returned: the editor shows them as open."""

from . import lines, table
from .answer import answer
from .placing import Clue, ReadError

__all__ = ["Clue", "ReadError", "answer", "lines", "table"]
