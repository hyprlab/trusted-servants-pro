# SPDX-License-Identifier: AGPL-3.0-or-later
"""Data migrations that run at each boot once the schema is current: unique
post slugs, a nullable Trusted Servants user id, and the media library index."""

import hashlib
import os

from ..models import LibraryItem, MediaItem, MeetingFile, db


def _migrate_unique_post_slugs(app):
    """Idempotent sweep: walk every Post in id order and disambiguate
    public_slug collisions by appending ``-2``, ``-3``, ... onto later
    duplicates. Stores the resolved slug explicitly on Post.slug and
    logs each rename to EntitySlugHistory so old URLs continue to 301
    via the history-based redirect path. Runs on every boot — cheap
    against the small post table and safe to repeat (no-op when nothing
    collides)."""
    from ..models import EntitySlugHistory, Post

    used = set()
    renamed = 0
    for p in Post.query.order_by(Post.id).all():
        current = p.public_slug
        if current and current not in used:
            used.add(current)
            continue
        # Collision (or empty) — rebuild from a stable base.
        base = current or "post"
        n = 2
        candidate = f"{base}-{n}"
        while candidate in used:
            n += 1
            candidate = f"{base}-{n}"
        old_slug = current
        p.slug = candidate
        used.add(candidate)
        if old_slug and old_slug != candidate:
            db.session.add(
                EntitySlugHistory(
                    entity_type="post",
                    entity_id=p.id,
                    old_slug=old_slug,
                    new_slug=candidate,
                    changed_by=None,
                )
            )
        renamed += 1
    if renamed:
        db.session.commit()
        app.logger.info(f"Disambiguated {renamed} post slug(s)")


def _migrate_trusted_servant_user_id_nullable(app):
    """Rebuild ``trusted_servant_subscriber`` if its ``user_id`` column
    is still NOT NULL.

    The table shipped in 2.1.2 with ``user_id NOT NULL UNIQUE`` so every
    row was tied to a portal-user account. 2.1.3 lifts that constraint
    so admins can manually add external trusted servants who don't have
    accounts. SQLite's ALTER TABLE can't drop a NOT NULL constraint, so
    we do the canonical table-rebuild dance — copy rows into a fresh
    table with the relaxed schema, drop the old one, rename in place.

    Idempotent: PRAGMA table_info reports the column's NOT NULL state;
    when it's already nullable (fresh installs that picked up the
    updated model from day one) the function is a no-op.
    """
    from sqlalchemy import text

    with db.engine.begin() as conn:
        cols = list(conn.execute(text("PRAGMA table_info(trusted_servant_subscriber)")))
        if not cols:
            return  # table doesn't exist yet — db.create_all() will build it correctly
        user_id_col = next((c for c in cols if c[1] == "user_id"), None)
        if user_id_col is None:
            return
        # PRAGMA table_info columns: cid, name, type, notnull, dflt_value, pk
        if not user_id_col[3]:
            return  # already nullable, nothing to do
        app.logger.info("Rebuilding trusted_servant_subscriber to allow NULL user_id")
        # Preserve any existing rows. The rebuild order has to drop the
        # old table before renaming the new one, so we use a temp name
        # and commit each statement individually via the same engine
        # transaction (begin() above wraps them).
        conn.execute(
            text("""
            CREATE TABLE trusted_servant_subscriber__new (
                id INTEGER NOT NULL,
                user_id INTEGER,
                name VARCHAR(120) NOT NULL,
                phone VARCHAR(64),
                email VARCHAR(255) NOT NULL,
                notes TEXT,
                created_at DATETIME,
                updated_at DATETIME,
                PRIMARY KEY (id),
                FOREIGN KEY(user_id) REFERENCES "user" (id) ON DELETE CASCADE,
                UNIQUE (user_id)
            )
        """)
        )
        conn.execute(
            text("""
            INSERT INTO trusted_servant_subscriber__new
                (id, user_id, name, phone, email, notes, created_at, updated_at)
            SELECT id, user_id, name, phone, email, notes, created_at, updated_at
              FROM trusted_servant_subscriber
        """)
        )
        conn.execute(text("DROP TABLE trusted_servant_subscriber"))
        conn.execute(text("ALTER TABLE trusted_servant_subscriber__new RENAME TO trusted_servant_subscriber"))
        conn.execute(
            text("CREATE INDEX ix_trusted_servant_subscriber_user_id ON trusted_servant_subscriber (user_id)")
        )


def _backfill_media(app):
    """Index any stored_filenames referenced by MeetingFile/LibraryItem into MediaItem."""
    upload_dir = app.config["UPLOAD_FOLDER"]
    known = {m.stored_filename for m in MediaItem.query.all()}
    candidates = set()
    for row in db.session.query(MeetingFile.stored_filename, MeetingFile.original_filename).all():
        if row[0] and row[0] not in known:
            candidates.add((row[0], row[1] or row[0]))
    for row in db.session.query(LibraryItem.stored_filename, LibraryItem.original_filename).all():
        if row[0] and row[0] not in known:
            candidates.add((row[0], row[1] or row[0]))
    for row in (
        db.session.query(LibraryItem.thumbnail_filename)
        .filter(LibraryItem.thumbnail_filename.isnot(None))
        .all()
    ):
        if row[0] and row[0] not in known:
            candidates.add((row[0], row[0]))
    added = 0
    for stored, original in candidates:
        path = os.path.join(upload_dir, stored)
        if not os.path.isfile(path):
            continue
        try:
            h = hashlib.sha256()
            size = 0
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(65536), b""):
                    h.update(chunk)
                    size += len(chunk)
            m = MediaItem(
                stored_filename=stored,
                original_filename=original,
                content_hash=h.hexdigest(),
                size_bytes=size,
            )
            db.session.add(m)
            added += 1
        except OSError:
            continue
    if added:
        db.session.commit()
        app.logger.info(f"Backfilled {added} media items")
