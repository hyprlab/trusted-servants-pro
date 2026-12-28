# SPDX-License-Identifier: AGPL-3.0-or-later
"""The artwork of the marathons and the logos of the groups in TS Pro's File
Browser. A picture is listed from its upload until nothing shows it any more.

The pictures under Design & branding are left out, as the File Browser leaves
out the logos and icons of every website."""

import os
from datetime import UTC, datetime

from flask import current_app, url_for
from sqlalchemy import or_

from ..models import DeletedFile, MediaItem, Page, Popup, SiteSetting, db
from ..models.marathons import Marathon, MarathonAccount

# What shows a picture: the model, and its column with the stored name.
_SHOWN_BY = {
    "marathon": (Marathon, "artwork_filename"),
    "account": (MarathonAccount, "logo_filename"),
}
# Where a page or a part of the website can show one that was picked there.
_PAGES = (
    Page.blocks_json,
    Page.draft_json,
    Page.bg_image_filename,
    Page.og_image_filename,
    Popup.blocks_json,
    SiteSetting.frontend_blocks_json,
    SiteSetting.frontend_footer_blocks_json,
)


def shown_by(stored):
    """The marathons and accounts that show a picture, as ``(kind, row)``."""
    return [
        (kind, row)
        for kind, (model, column) in _SHOWN_BY.items()
        for row in model.query.filter(getattr(model, column) == stored).order_by(model.id)
    ]


def _name(kind, row, stored):
    """What the File Browser calls it: whose it is, and a few characters of
    the stored name. The public address of a file is this name, so two files
    never share one, and a draft's artwork can't be guessed."""
    base, ext = os.path.splitext(stored)
    about = row.slug if kind == "marathon" else f"{row.slug}-logo"
    return f"{about}-{base.rpartition('-')[2][:8]}{ext}"


def add_missing(uploaded_by=None):
    """List every picture in use that isn't listed yet. The caller commits."""
    folder = current_app.config["UPLOAD_FOLDER"]
    known = {stored for (stored,) in db.session.query(MediaItem.stored_filename)}
    for kind, (model, column) in _SHOWN_BY.items():
        for row in model.query.filter(getattr(model, column).isnot(None)).order_by(model.id):
            stored = getattr(row, column)
            path = os.path.join(folder, stored)
            if not stored or stored in known or not os.path.isfile(path):
                continue
            known.add(stored)
            about = os.stat(path)
            # No content hash: an upload of the same picture elsewhere must get
            # a file of its own, as this one goes when its group replaces it.
            item = MediaItem(
                stored_filename=stored,
                original_filename=_name(kind, row, stored),
                size_bytes=about.st_size,
                mime_type=f"image/{os.path.splitext(stored)[1][1:]}",
                uploaded_by=uploaded_by,
                created_at=datetime.fromtimestamp(about.st_mtime, UTC).replace(tzinfo=None),
            )
            db.session.add(item)


def is_kept(stored):
    """Whether something besides a marathon or a group needs the file: a page
    it was picked for, or the Delete Log, which can bring it back."""
    if DeletedFile.query.filter_by(stored_filename=stored).first():
        return True
    item = MediaItem.query.filter_by(stored_filename=stored).first()
    names = [stored, *([f"/pub/{item.original_filename}"] if item else [])]
    return any(
        column.class_.query.filter(or_(*(column.contains(name, autoescape=True) for name in names))).first()
        for column in _PAGES
    )


def forget(stored):
    """Take a deleted picture off the list."""
    if MediaItem.query.filter_by(stored_filename=stored).delete():
        db.session.commit()


def uses(names):
    """Where pictures are shown, as ``{stored name: [(what, whose, address)]}``."""
    out = {}
    for row in Marathon.query.filter(Marathon.artwork_filename.in_(names)).order_by(Marathon.id):
        url = url_for("main.marathon_desk_edit_marathon", marathon_id=row.id, tab="artwork")
        out.setdefault(row.artwork_filename, []).append(("Marathon artwork", row.title, url))
    for row in MarathonAccount.query.filter(MarathonAccount.logo_filename.in_(names)):
        url = url_for("main.marathon_account_view", account_id=row.id)
        out.setdefault(row.logo_filename, []).append(("Group logo", row.group_name, url))
    return out


def take_off(stored):
    """Take a picture off everything that shows it. Returns what
    ``put_back`` needs."""
    found = shown_by(stored)
    for kind, row in found:
        setattr(row, _SHOWN_BY[kind][1], None)
    return [[kind, row.id] for kind, row in found]


def put_back(stored, places):
    """Undo ``take_off``, except where there is another picture by now."""
    for kind, row_id in places:
        model, column = _SHOWN_BY[kind]
        row = db.session.get(model, row_id)
        if row is not None and not getattr(row, column):
            setattr(row, column, stored)
