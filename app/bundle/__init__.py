# SPDX-License-Identifier: AGPL-3.0-or-later
"""Website bundles: a zip with the look, menu and pages of the public
websites and every file they use. The website export and import, the staging
sync and its rollback snapshots all use them.

archive.py writes and reads the zip. fellowship.py says what the Fellowship
website puts in and how it is put back, as the website of a module does for
its own (app/websites/); pages.py, library.py (fonts,
icons, files) and editorial.py (stories, officers) are what they share, and
refs.py finds and corrects what refers to a file or a row."""

# 5: the Fellowship website alone. 6: the ones of modules too, and the ids of
# fonts and icons.
FORMAT = 6


def whole(entry, key, default):
    """A whole number from a bundle entry. An explicit 0 is kept (a full-bleed
    page sets one); only a missing or unreadable value gets the default."""
    value = entry.get(key)
    try:
        return default if value is None else int(value)
    except (TypeError, ValueError):
        return default


def pick(row, fields):
    return {name: getattr(row, name) for name in fields}


def replace_all(model, rows):
    """Put ``rows`` in place of everything ``model`` holds."""
    from ..models import db

    for old in model.query.all():
        db.session.delete(old)
    db.session.flush()
    db.session.add_all(rows)
    db.session.flush()
