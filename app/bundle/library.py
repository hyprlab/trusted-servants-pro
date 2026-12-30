# SPDX-License-Identifier: AGPL-3.0-or-later
"""The fonts, icons and uploaded files a bundle carries."""

import os

from ..models import CustomFont, CustomIcon, MediaItem, db
from . import pick, refs, whole

KINDS = {"font": CustomFont, "icon": CustomIcon}
FIELDS = {
    "font": (
        "name",
        "family",
        "source",
        "stored_filename",
        "google_url",
        "asset_files_json",
        "mime_type",
        "size_bytes",
    ),
    "icon": ("name", "stored_filename", "mime_type", "size_bytes"),
}
MEDIA = ("original_filename", "content_hash", "size_bytes", "mime_type")


def entries(kind, only=None):
    """The fonts or icons, all of them or those whose ids are given."""
    model = KINDS[kind]
    rows = model.query.order_by(model.id).all()
    return [{"id": r.id, **pick(r, FIELDS[kind])} for r in rows if only is None or r.id in only]


def media(names):
    """What the media library knows about the files with these names, so the
    other side doesn't have to work it out again."""
    known = {m.stored_filename: m for m in MediaItem.query}
    return [{"stored_filename": name, **pick(known[name], MEDIA)} for name in sorted(names) if name in known]


def store(kind, given, upload_dir):
    """Add or update the fonts or icons of a bundle, told apart by their file.
    Each keeps its id where that is free; returns the id each has here by the
    one it came with. Bundles made before ids were carried list every one in
    order, and were read as if they were numbered from 1."""
    model, ids = KINDS[kind], {}
    for n, entry in enumerate(given or [], 1):
        stored = entry.get("stored_filename") or ""
        if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
            continue
        source = whole(entry, "id", n)
        row = model.query.filter_by(stored_filename=stored).first()
        if row is None:
            row = model(id=source if db.session.get(model, source) is None else None)
            db.session.add(row)
        for name in FIELDS[kind]:
            setattr(row, name, entry.get(name))
        row.name = (row.name or "")[:120]
        row.size_bytes = whole(entry, "size_bytes", 0)
        if kind == "font":
            row.family, row.source = (row.family or "")[:120], (row.source or "upload")[:16]
        else:
            row.mime_type = row.mime_type or "application/octet-stream"
        db.session.flush()
        ids[source] = row.id
    return ids


def drop_others(kind, keep):
    model = KINDS[kind]
    for row in model.query.all():
        if row.id not in keep:
            db.session.delete(row)
    db.session.flush()


def store_media(given, upload_dir):
    """Add the files to the media library, and complete the ones it has."""
    for entry in given or []:
        stored = entry.get("stored_filename")
        if not stored or not os.path.isfile(os.path.join(upload_dir, stored)):
            continue
        row = MediaItem.query.filter_by(stored_filename=stored).first()
        if row is None:
            row = MediaItem(stored_filename=stored, original_filename=stored, size_bytes=0)
            row.original_filename = entry.get("original_filename") or stored
            db.session.add(row)
        for name in MEDIA:
            if not getattr(row, name) and entry.get(name):
                setattr(row, name, entry[name])


def font_files(fonts):
    """The files of these fonts: a Google font has several."""
    return refs.files(*(f[k] for f in fonts for k in ("stored_filename", "asset_files_json")))
