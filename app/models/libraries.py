# SPDX-License-Identifier: AGPL-3.0-or-later
"""Libraries, their categories and items (readings), the media library and
the record of deleted files."""

from datetime import datetime

from sqlalchemy.ext.associationproxy import association_proxy

from .base import db
from .meetings import MeetingLibrary

# Seed names for the two default Intergroup libraries that are auto-
# created when the umbrella module is first enabled. Membership in this
# tuple is no longer the gate — that's now ``Library.is_intergroup`` —
# but the names are still used by the migration backfill (to flag
# pre-existing rows on upgrade) and by the module-toggle seeder.
INTERGROUP_LIBRARY_NAMES = ("Intergroup Documents", "Intergroup Minutes")


# Many-to-many link between a Reading and the LibraryCategory rows it's
# tagged with. Currently only used for Intergroup libraries — admins
# define an arbitrary list of categories per library and uploads must
# pick at least one — but the table is general so non-Intergroup
# libraries can opt in later without a schema change.
reading_categories = db.Table(
    "reading_categories",
    db.Column("reading_id", db.Integer, db.ForeignKey("reading.id", ondelete="CASCADE"), primary_key=True),
    db.Column(
        "category_id", db.Integer, db.ForeignKey("library_category.id", ondelete="CASCADE"), primary_key=True
    ),
)


class Library(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False, unique=True)
    description = db.Column(db.Text)
    alert_message = db.Column(db.Text)
    # Marks the library as Intergroup-restricted: edit access is limited
    # to admins + the ``intergroup_member`` role, the row is hidden from
    # the generic /libraries list, and it appears in the Intergroup
    # sidebar subsection. Toggling this flag is admin-only.
    is_intergroup = db.Column(db.Boolean, nullable=False, default=False)
    # Whole-library opt-in for the public Literature Library page
    # (/library). When True, this library and its items become eligible
    # to render on the public page; per-item visibility is then
    # controlled via ``LibraryItem.public_visible``. When False, the
    # library is invisible to the public page regardless of any
    # individual item flags.
    public_visible = db.Column(db.Boolean, nullable=False, default=False)
    # When True, uploads to this library must pick at least one
    # ``LibraryCategory``; when False, categories are still selectable
    # but optional. Surfaced on the library-edit modal as a toggle. Only
    # consulted on Intergroup libraries today, but the column is kept
    # general so non-Intergroup libraries can opt in later.
    categories_required = db.Column(db.Boolean, nullable=False, default=True)
    # Archived libraries drop out of the main /libraries list (they move
    # to its Archived tab) and out of the public Literature Library page,
    # exactly as ``Meeting.archived_at`` behaves. Nothing is deleted and
    # existing meeting associations are untouched, so restoring puts the
    # library back where it was. NULL = active.
    archived_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    items = db.relationship(
        "LibraryItem",
        backref="library",
        cascade="all, delete-orphan",
        lazy="dynamic",
        order_by="LibraryItem.position, LibraryItem.id",
    )

    @property
    def public_slug(self):
        """Slug-form name used in URLs. Same shape as ``Meeting.public_slug``
        — derived live from ``name`` so renaming a library moves its
        canonical URL automatically (no slug column, no history table)."""
        from ..colors import slugify

        return slugify(self.name)

    meeting_assocs = db.relationship("MeetingLibrary", back_populates="library", cascade="all, delete-orphan")
    meetings = association_proxy("meeting_assocs", "meeting", creator=lambda m: MeetingLibrary(meeting=m))
    categories = db.relationship(
        "LibraryCategory",
        back_populates="library",
        cascade="all, delete-orphan",
        order_by="LibraryCategory.position, LibraryCategory.id",
    )


class LibraryCategory(db.Model):
    """Per-library tag definition. Admins manage the list on Intergroup
    libraries via the library-edit modal; uploads in those libraries
    must pick at least one category. Categories are scoped to a single
    library (no cross-library reuse) so renames don't ripple."""

    __tablename__ = "library_category"
    id = db.Column(db.Integer, primary_key=True)
    library_id = db.Column(
        db.Integer, db.ForeignKey("library.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    library = db.relationship("Library", back_populates="categories")
    items = db.relationship("LibraryItem", secondary=reading_categories, back_populates="categories")

    __table_args__ = (db.UniqueConstraint("library_id", "name", name="uq_library_category_name"),)


class LibraryItem(db.Model):
    """A single file / link / pasted-body entry inside a Library.

    Renamed from ``Reading`` in 1.8.x — the table name + column names
    stay as ``reading`` / ``library_id`` so the rename is purely a
    Python-identifier cleanup with no DB migration. Old reading-flavoured
    helper names live on as aliases below for one release while every
    caller is updated."""

    __tablename__ = "reading"
    id = db.Column(db.Integer, primary_key=True)
    library_id = db.Column(db.Integer, db.ForeignKey("library.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    # Optional short blurb shown alongside the title in lists / link
    # previews. Plain text — no markdown rendering. Independent from
    # `body` (the paste-mode long-form content that opens as its own
    # document) so an admin can pin a one-liner on a file or link item
    # without using paste mode.
    summary = db.Column(db.Text)
    body = db.Column(db.Text)
    url = db.Column(db.String(1000))
    stored_filename = db.Column(db.String(500))
    original_filename = db.Column(db.String(500))
    thumbnail_filename = db.Column(db.String(500))
    position = db.Column(db.Integer, nullable=False, default=0)
    # Per-item visibility on the public Literature Library page. Default
    # is True (show) so an admin who flips a library to public sees every
    # item appear without having to click each one on; toggling False
    # hides this specific item even when its parent library is public.
    public_visible = db.Column(db.Boolean, nullable=False, default=True)
    # User who created the library item. Drives the per-item deletion
    # gate for the Editor role (Editors may only delete items whose
    # creator was an editor-tier user — admin-created content is
    # protected). Nullable so legacy rows survive the migration; legacy
    # items are treated as admin-created (uneditable to non-admins) by
    # the gate.
    created_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    creator = db.relationship("User", foreign_keys=[created_by])
    categories = db.relationship(
        "LibraryCategory",
        secondary=reading_categories,
        back_populates="items",
        order_by="LibraryCategory.position, LibraryCategory.id",
    )

    @property
    def url_slug(self):
        """See ``MeetingFile.url_slug`` — same purpose, same shape."""
        from ..colors import slugify

        if self.original_filename:
            name, dot, ext = self.original_filename.rpartition(".")
            if dot and ext and 1 <= len(ext) <= 10 and name:
                return f"{slugify(name)}.{slugify(ext)}"
        return slugify(self.title)


class MediaItem(db.Model):
    __tablename__ = "media_item"
    id = db.Column(db.Integer, primary_key=True)
    stored_filename = db.Column(db.String(500), nullable=False, unique=True)
    original_filename = db.Column(db.String(500), nullable=False)
    content_hash = db.Column(db.String(64), index=True)
    size_bytes = db.Column(db.Integer, default=0)
    mime_type = db.Column(db.String(128))
    uploaded_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    uploader = db.relationship("User", foreign_keys=[uploaded_by])


class DeletedFile(db.Model):
    """Recycle bin row for soft-deleted file-bearing records.

    Deletes through the regular UI (Reading, MeetingFile, MediaItem)
    no longer hard-delete the underlying row + file in one motion;
    they snapshot the row's full state into this table, leave the
    file on disk, and remove the live record. Restoring rebuilds the
    original row from the snapshot at its captured position.

    Three ``source_type`` values today: ``reading`` (library file),
    ``meeting_file`` (meeting attachment), ``media_item`` (file-browser
    only entry, never bound to a reading or meeting). The
    ``parent_type`` / ``parent_id`` / ``parent_label`` columns are
    captured at delete time so the Delete Log can show *where* a file
    came from even if the parent library / meeting was renamed (or
    itself deleted) since.

    ``snapshot_json`` carries every field needed to rebuild the row:
    library_id, title, body, url, position, category ids,
    public_visible, created_by, etc. Stored as JSON so adding fields
    to the underlying model in a future release doesn't require a
    schema migration here.

    ``expires_at`` is the cutoff after which a periodic sweep
    permanently purges the row + on-disk file (subject to the
    no-live-references guard). Admins can also purge any row
    immediately from the Delete Log UI."""

    __tablename__ = "deleted_file"
    id = db.Column(db.Integer, primary_key=True)
    source_type = db.Column(db.String(32), nullable=False, index=True)
    source_id = db.Column(db.Integer)  # original row id, for traceability
    stored_filename = db.Column(db.String(500))
    original_filename = db.Column(db.String(500))
    title = db.Column(db.String(255))
    thumbnail_filename = db.Column(db.String(500))
    parent_type = db.Column(db.String(32))  # 'library' | 'meeting' | None
    parent_id = db.Column(db.Integer)
    parent_label = db.Column(db.String(255))
    snapshot_json = db.Column(db.Text)  # JSON blob of full row state
    deleted_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    deleted_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

    deleter = db.relationship("User", foreign_keys=[deleted_by])
