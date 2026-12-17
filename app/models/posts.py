# SPDX-License-Identifier: AGPL-3.0-or-later
"""Posts (announcements and events), stories and the blog, with the
WordPress importer's saved field mappings."""

from datetime import datetime

from sqlalchemy.ext.hybrid import hybrid_property

from .base import db
from .site_settings import SiteSetting


class WpFieldMapping(db.Model):
    """Reusable WordPress-importer custom-field → post-type mapping,
    keyed by source so re-importing the same site auto-loads the last
    mapping. ``site_key`` is ``rest:<host>`` for a REST connection or the
    sentinel ``csv`` for CSV uploads. ``mapping_json`` is the wizard's
    ``{target: {dest_field: wp_field_key}}`` dict. Editable every run —
    this is just the remembered default."""

    __tablename__ = "wp_field_mapping"
    id = db.Column(db.Integer, primary_key=True)
    site_key = db.Column(db.String(255), nullable=False, unique=True, index=True)
    mapping_json = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Post(db.Model):
    """Admin-authored announcement / event posts.

    A single Post can be tagged as an announcement, an event, or both
    (the two booleans are independent — neither set is treated as
    "draft"). Event posts pick up a starts/ends datetime, location
    fields, contact, optional Zoom credentials, and event-website URL.
    Posts are archived manually OR automatically the day after the
    event ends; archived posts move out of the live lists and into the
    public /archive index rather than going dark. Whether the public
    may see a post at all is a separate axis — see
    ``public_visibility`` below."""

    __tablename__ = "post"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    # Explicit URL slug for /event/<slug>. NULL → slugify(title). Editing
    # gated to admins + frontend editors; history tracked in
    # EntitySlugHistory so renames don't break existing links.
    slug = db.Column(db.String(255))
    # Authored text. The DB columns are still named ``summary`` /
    # ``body``; the leading underscore only renames the *Python*
    # attribute so the public ``summary`` / ``body`` names can be
    # hybrid properties that expand ``{event_date}``-style tags (see
    # app/event_tokens.py and the properties below). Writers assign
    # ``post.summary = …`` as before — the setter stores the raw text.
    _summary = db.Column("summary", db.Text)  # short blurb shown in lists / link previews
    _body = db.Column("body", db.Text)  # full content (markdown supported)

    @hybrid_property
    def summary(self):
        """Summary with event date/time tags resolved."""
        from ..event_tokens import expand_for_post

        return expand_for_post(self._summary, self)

    @summary.setter
    def summary(self, value):
        self._summary = value

    @summary.expression
    def summary(cls):
        # Queries (search LIKEs, ordering, bulk updates) address the
        # stored column — matching what the admin actually typed.
        return cls._summary

    @hybrid_property
    def body(self):
        """Body with event date/time tags resolved."""
        from ..event_tokens import expand_for_post

        return expand_for_post(self._body, self)

    @body.setter
    def body(self, value):
        self._body = value

    @body.expression
    def body(cls):
        return cls._body

    @property
    def summary_raw(self):
        """Authored summary, tags intact — for the edit form + Duplicate."""
        return self._summary

    @property
    def body_raw(self):
        """Authored body, tags intact — for the edit form + Duplicate."""
        return self._body

    featured_image_filename = db.Column(db.String(500))

    # Type tags — independent so a single post can be both.
    is_announcement = db.Column(db.Boolean, nullable=False, default=False)
    is_event = db.Column(db.Boolean, nullable=False, default=False)

    # Event timing.
    event_starts_at = db.Column(db.DateTime)
    event_ends_at = db.Column(db.DateTime)

    # Optional auto-archive deadline for *announcements*. When set on a
    # post tagged is_announcement (events ignore this — they already
    # auto-archive past their event_ends_at), the auto-archive sweep
    # flips ``is_archived`` to True once this timestamp passes in the
    # site's local timezone. NULL = no auto-archive (admin clears the
    # post by hand). The edit UI hides this field whenever
    # is_announcement is unchecked so the operator only sees it in the
    # context it applies.
    announcement_auto_archive_at = db.Column(db.DateTime)

    # Event location.
    is_online = db.Column(db.Boolean, nullable=False, default=False)
    location_name = db.Column(db.String(255))
    location_address = db.Column(db.Text)
    google_maps_url = db.Column(db.String(500))

    # Event website (free URL with a label so the link reads as the
    # admin wants it to read on the public site). Retained for
    # backwards compat with older rows + import scripts; new edits
    # use the multi-row ``links_json`` column below, which falls back
    # to this pair when empty so existing posts keep their single
    # link without an explicit migration.
    website_url = db.Column(db.String(500))
    website_label = db.Column(db.String(120))
    # Multi-row "Links" list, replacing the single website_url/label
    # pair on the edit UI. Serialised as a JSON list of
    # ``{"url": str, "label": str, "new_tab": bool}`` dicts. The
    # ``event_links`` property below transparently falls back to the
    # legacy single-pair columns when this is unset so renderers can
    # iterate one consistent collection.
    links_json = db.Column(db.Text)
    # Image gallery — JSON list of up to 10 stored filenames (UUID-
    # prefixed under UPLOAD_FOLDER, same convention as
    # ``featured_image_filename``). Rendered on the public detail
    # page below the description with a lightbox, and editable from
    # the admin post-edit page (upload + File Browser picker). The
    # gallery is independent of the featured image — admins can
    # share or not share an image between the two.
    gallery_json = db.Column(db.Text)

    @property
    def gallery_filenames(self):
        """Decoded list of stored filenames for the post's gallery.

        Filters out non-string entries / blanks so a corrupted blob
        can't crash the renderer; tail-truncates to 10 since that's
        the hard cap the editor enforces. Returns ``[]`` when the
        column is empty so callers can iterate unconditionally."""
        if not self.gallery_json:
            return []
        try:
            import json as _json

            data = _json.loads(self.gallery_json)
        except (ValueError, TypeError):
            return []
        if not isinstance(data, list):
            return []
        out = []
        for entry in data:
            if isinstance(entry, str) and entry.strip():
                out.append(entry.strip())
            if len(out) >= 6:
                break
        return out

    @property
    def event_links(self):
        """Return the resolved list of public links for this post.

        Each entry is a dict with ``url``, ``label``, and ``new_tab``
        keys; entries with no URL are filtered out. When
        ``links_json`` is empty (legacy rows + rows whose admin
        hasn't opened the new editor yet), the legacy
        ``website_url`` / ``website_label`` pair is wrapped into a
        single-item list so the public templates keep rendering the
        same link they always did."""
        import json

        out = []
        if self.links_json:
            try:
                parsed = json.loads(self.links_json)
                if isinstance(parsed, list):
                    for it in parsed:
                        if not isinstance(it, dict):
                            continue
                        url = (it.get("url") or "").strip()
                        if not url:
                            continue
                        # ``style`` picks the button chrome on
                        # templates that render links as buttons —
                        # ``primary`` = solid accent button,
                        # ``secondary`` = ghost / outline button.
                        # Unknown values fall back to ``primary`` so
                        # the link still renders prominently.
                        style = (it.get("style") or "").strip().lower()
                        if style not in ("primary", "secondary"):
                            style = "primary"
                        out.append(
                            {
                                "url": url,
                                "label": (it.get("label") or "").strip() or None,
                                "new_tab": bool(it.get("new_tab", True)),
                                "style": style,
                            }
                        )
            except (ValueError, TypeError):
                out = []
        if not out and self.website_url:
            out.append(
                {
                    "url": self.website_url,
                    "label": self.website_label or None,
                    # Legacy links always opened in a new tab on the
                    # public templates, so mirror that default here.
                    "new_tab": True,
                    # Legacy single-link rendering always used the
                    # primary (solid) button style on the classic +
                    # poster templates, so default to that.
                    "style": "primary",
                }
            )
        return out

    # Zoom (announcements never have these; events do, when online).
    zoom_meeting_id = db.Column(db.String(64))
    zoom_passcode = db.Column(db.String(128))
    zoom_url = db.Column(db.String(500))

    # Contact.
    contact_name = db.Column(db.String(120))
    contact_phone = db.Column(db.String(64))
    contact_email = db.Column(db.String(255))

    # Lifecycle. Posts are in one of four states:
    #   pending  → is_pending_review=True (submitted via /submissionform,
    #              awaiting admin/editor review; NEVER public)
    #   draft    → is_draft=True  (edited in private; not on the public site)
    #   active   → all flags False (live)
    #   archived → is_archived=True (filed under the public /archive)
    is_draft = db.Column(db.Boolean, nullable=False, default=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    # Public visibility — an axis of its own, deliberately independent
    # of the lifecycle flags above (archived decides *where* a post is
    # filed, not *whether* the public may see it):
    #   auto     → follow the lifecycle (public unless draft, pending,
    #              or scheduled for a future ``published_at``)
    #   public   → stay on the public site regardless of draft state or
    #              publish schedule (pending-review submissions are the
    #              one thing this can't override — those are never public
    #              until an admin approves them)
    #   private  → never public: no lists, no detail page, no images, no
    #              search index, whatever the lifecycle says
    # NULL is read as "auto" so rows written before this column existed
    # (and any import path that skips it) behave exactly as they did.
    public_visibility = db.Column(db.String(16), nullable=False, default="auto")
    # Submission holding tank. When True, the post was created via the
    # public /submissionform endpoint and hasn't been reviewed yet.
    # The public site filters these out alongside drafts; the admin
    # Posts page surfaces them under a dedicated "Pending review" tab.
    is_pending_review = db.Column(db.Boolean, nullable=False, default=False)
    # Submitter contact (separate from the post's own contact_* fields,
    # which the admin may want to keep distinct from whoever submitted
    # the request — e.g. a fellowship member submitting an event hosted
    # by someone else). The admin replies to submitter_email.
    submitter_name = db.Column(db.String(120))
    submitter_email = db.Column(db.String(255))
    submitter_phone = db.Column(db.String(64))
    submitter_notes = db.Column(db.Text)
    submitted_at = db.Column(db.DateTime)
    # Public "posted" timestamp surfaced in admin lists + (eventually)
    # the public site's "Posted on …" line. Editable by the admin so a
    # post can be backdated; falls back to created_at when NULL so the
    # display layer always has something to show.
    published_at = db.Column(db.DateTime)
    # True once the admin sets published_at by hand. The editor then
    # keeps it on a draft, even a past date; otherwise a draft opens
    # with "now" so publishing it goes live at once.
    published_at_manual = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    # Source post id when this row was made with Duplicate. The editor
    # uses it to warn before a copy is saved / published still carrying
    # the original's (now past) event date. Plain int, no FK — the
    # source may be deleted later and the copy should keep working.
    duplicated_from_id = db.Column(db.Integer)

    @property
    def public_slug(self):
        """Same shape as ``Meeting.public_slug`` — explicit slug if set,
        slugified title otherwise."""
        from ..colors import slugify

        return slugify(self.slug) if self.slug else slugify(self.title)

    @property
    def display_posted(self):
        """Datetime shown anywhere a "posted on" stamp belongs.
        Prefers the admin-set ``published_at``; falls back to
        ``created_at`` so legacy rows imported before the column
        existed still surface a date."""
        return self.published_at or self.created_at

    # Values the ``public_visibility`` column accepts, with the label
    # the admin picker shows for each. Anything else stored on the row
    # (legacy NULL, a hand-edited DB) reads as "auto".
    VISIBILITY_CHOICES = (
        ("auto", "Follow the post's status"),
        ("public", "Always public"),
        ("private", "Hidden from the public site"),
    )

    @property
    def visibility(self):
        """Normalised ``public_visibility`` — always one of
        auto / public / private."""
        v = (self.public_visibility or "auto").strip().lower()
        return v if v in ("auto", "public", "private") else "auto"

    @property
    def is_publicly_visible(self):
        """Python-side twin of ``frontend._post_live_clause`` — True when
        an anonymous visitor is allowed to see this post right now.

        Kept in lock-step with that SQL clause: pending review is never
        public, ``private`` always wins, ``public`` overrides both the
        draft flag and the publish schedule, and ``auto`` falls back to
        "not a draft, and its publish time has arrived". Archived posts
        stay visible either way — archiving files a post under /archive,
        it doesn't unpublish it.

        Used where a row is already in hand and re-querying would be
        silly (the public image routes, template chips)."""
        if self.is_pending_review:
            return False
        vis = self.visibility
        if vis == "private":
            return False
        if vis == "public":
            return True
        if self.is_draft:
            return False
        if self.published_at:
            from ..timezone import now_local_naive

            if self.published_at > now_local_naive(SiteSetting.query.first()):
                return False
        return True


class Story(db.Model):
    """Recovery story — long-form first-person post.

    Modeled loosely on Post but with blog-style metadata: an explicit
    author byline (often a first name + initial of last name, since
    these are recovery stories), an optional sobriety / clean date,
    and a story_date (the publish / "as of" date the public page shows
    instead of created_at). Drafts and archives behave the same way as
    Post — drafts hide from the public site, archives are kept around
    but hidden too. URLs live at /stories and /stories/<slug>."""

    __tablename__ = "story"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255))
    summary = db.Column(db.Text)
    body = db.Column(db.Text)
    featured_image_filename = db.Column(db.String(500))
    author_name = db.Column(db.String(120))
    author_bio = db.Column(db.Text)
    sobriety_date = db.Column(db.Date)
    story_date = db.Column(db.Date)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    is_draft = db.Column(db.Boolean, nullable=False, default=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    # Editorial "posted on" timestamp — distinct from ``story_date``,
    # which is the in-story milestone date the admin enters (sobriety
    # anniversary, write-up date, etc.). ``published_at`` is purely
    # the publication timestamp; it falls back to created_at when
    # NULL so legacy rows still surface a date.
    published_at = db.Column(db.DateTime)
    # Public-submission holding tank. When True, the story was
    # submitted via the public ``/storyform`` endpoint and hasn't
    # been reviewed yet. The public site filters these out alongside
    # drafts; the admin Stories page surfaces them under a dedicated
    # "Pending review" tab so they can be approved (publish or move
    # to draft) or deleted. Same shape Post uses for its own
    # holding-tank flow.
    is_pending_review = db.Column(db.Boolean, nullable=False, default=False)
    submitter_name = db.Column(db.String(120))
    submitter_email = db.Column(db.String(255))
    submitter_phone = db.Column(db.String(64))
    submitter_notes = db.Column(db.Text)
    submitted_at = db.Column(db.DateTime)
    # Optional file the submitter attached with their story (a
    # written draft document, audio recording, etc). Stored under
    # UPLOAD_FOLDER with a UUID-prefixed filename, same convention
    # the rest of the app uses. Admins download via the admin
    # pending-review row before transferring the content into the
    # story body. Preserved across approve / move-to-draft lifecycle
    # changes so admins can re-read the original submission later;
    # cleaned up when the story is deleted.
    submission_attachment_filename = db.Column(db.String(500))
    submission_attachment_original = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))

    @property
    def public_slug(self):
        from ..colors import slugify

        return slugify(self.slug) if self.slug else slugify(self.title)

    @property
    def display_date(self):
        """Date the public page shows under the title. Prefers the
        admin-set story_date; falls back to created_at."""
        return self.story_date or (self.created_at.date() if self.created_at else None)

    @property
    def display_posted(self):
        """Datetime shown wherever a "posted on" stamp belongs. Prefers
        ``published_at`` (admin-set or imported); falls back to
        ``created_at``."""
        return self.published_at or self.created_at


# ─────────────────────────────────────────────────────────────────────────────
# Blog module — admin-authored long-form posts with categories and tags.
#
# Where Stories are first-person recovery accounts and Posts are
# announcements/events, BlogPost is the general-purpose blog entity:
# editorial articles, committee updates, group news. A single Blog
# table can serve many distinct front-end "blogs" (committee, group,
# meeting-host) by filtering the public list/block on a chosen
# category or tag — that way two committees can each own a separate
# /<page>/ that surfaces only their own posts without needing
# parallel data tables.
# ─────────────────────────────────────────────────────────────────────────────

# Many-to-many association tables — kept as plain Tables (not models)
# so simple .append() / list manipulation works directly on the post.
blog_post_categories = db.Table(
    "blog_post_categories",
    db.Column("post_id", db.Integer, db.ForeignKey("blog_post.id", ondelete="CASCADE"), primary_key=True),
    db.Column(
        "category_id", db.Integer, db.ForeignKey("blog_category.id", ondelete="CASCADE"), primary_key=True
    ),
)


blog_post_tags = db.Table(
    "blog_post_tags",
    db.Column("post_id", db.Integer, db.ForeignKey("blog_post.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", db.Integer, db.ForeignKey("blog_tag.id", ondelete="CASCADE"), primary_key=True),
)


class BlogCategory(db.Model):
    """Editorial category — a top-level grouping a post can belong to.
    Multiple categories per post are allowed so a single article can
    surface under several committees / sections. The ``color`` field
    is an optional hex used by the public templates to colour-code
    chips. ``position`` lets admins re-order the category list."""

    __tablename__ = "blog_category"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(160), nullable=False, unique=True)
    description = db.Column(db.Text)
    color = db.Column(db.String(16))
    position = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BlogTag(db.Model):
    """Free-form tag for cross-cutting topics — many tags per post,
    many posts per tag. Lighter-weight than categories: no colour, no
    description, just a label + slug used as a filter target on the
    public block + tag-archive routes."""

    __tablename__ = "blog_tag"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    slug = db.Column(db.String(120), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class BlogPost(db.Model):
    """Long-form blog entry. Modeled on Story but with editorial
    metadata and many-to-many category / tag links so a single table
    can power multiple distinct frontend blogs (one per committee,
    group, meeting). Drafts hide from the public site, archives are
    kept around but hidden too. URLs live at /blog and /blog/<slug>."""

    __tablename__ = "blog_post"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    slug = db.Column(db.String(255))
    summary = db.Column(db.Text)
    body = db.Column(db.Text)
    # Drag-and-drop block editor payload. JSON list of {type, data} dicts
    # (see `app/templates/_blog_blocks.html` for the schema). NULL or
    # empty list means "use the legacy markdown `body` column" so older
    # posts keep rendering identically until they're re-edited.
    body_blocks_json = db.Column(db.Text)
    # The block version of a post converted to Markdown, so the
    # conversion can be undone (app/blog_convert.py). NULL otherwise.
    body_blocks_backup_json = db.Column(db.Text)
    featured_image_filename = db.Column(db.String(500))
    author_name = db.Column(db.String(120))
    author_bio = db.Column(db.Text)
    # Date the public page shows under the title. Doubles as the sort
    # key (newest published first). Falls back to created_at when blank.
    published_at = db.Column(db.DateTime)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    is_pinned = db.Column(db.Boolean, nullable=False, default=False)
    is_draft = db.Column(db.Boolean, nullable=False, default=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    # Vestigial — the comments feature was removed from the editor and
    # frontend, but the underlying SQLite column was created with a
    # NOT NULL constraint on existing installs. SQLite can't drop a
    # column in-place, so we keep the attribute on the model purely to
    # satisfy the constraint on INSERT (default=True). No code reads
    # this value anywhere else. If a future migration rebuilds the
    # table, this attribute can be deleted in the same change.
    allow_comments = db.Column(db.Boolean, nullable=False, default=True)
    reading_minutes = db.Column(db.Integer)  # estimated; computed at save-time when blank
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))

    categories = db.relationship(
        "BlogCategory",
        secondary=blog_post_categories,
        order_by="BlogCategory.position, BlogCategory.name",
        backref=db.backref("posts", lazy="dynamic"),
    )
    tags = db.relationship(
        "BlogTag",
        secondary=blog_post_tags,
        order_by="BlogTag.name",
        backref=db.backref("posts", lazy="dynamic"),
    )

    @property
    def public_slug(self):
        from ..colors import slugify

        return slugify(self.slug) if self.slug else slugify(self.title)

    @property
    def display_date(self):
        """Date the public page shows under the title. Prefers the
        admin-set published_at; falls back to created_at."""
        return self.published_at or self.created_at

    # Alias so admin-list / sort code can use a uniform property name
    # across Post / Story / BlogPost without branching by type.
    @property
    def display_posted(self):
        return self.published_at or self.created_at

    @property
    def body_blocks(self):
        """Decoded list-of-dicts version of ``body_blocks_json``. Returns
        an empty list when the column is NULL, blank, or doesn't decode
        to a JSON list — keeps the public render path branch-free."""
        raw = (self.body_blocks_json or "").strip()
        if not raw:
            return []
        try:
            import json

            data = json.loads(raw)
        except (ValueError, TypeError):
            return []
        return data if isinstance(data, list) else []
