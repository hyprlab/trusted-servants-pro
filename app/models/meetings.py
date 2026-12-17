# SPDX-License-Identifier: AGPL-3.0-or-later
"""Meetings: their schedules and schedule changes, locations, files, and
the links to the libraries and readings they use."""

from datetime import datetime

from sqlalchemy.ext.associationproxy import association_proxy

from .base import db

FILE_CATEGORIES = ("documents", "scripts", "external_links", "videos", "images")


DAYS_OF_WEEK = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


meeting_reading_selections = db.Table(
    "meeting_reading_selections",
    db.Column("meeting_id", db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), primary_key=True),
    db.Column("reading_id", db.Integer, db.ForeignKey("reading.id", ondelete="CASCADE"), primary_key=True),
)


# Per-meeting per-reading visibility on the public web frontend. A reading
# present in this table is shown on the meeting's public detail page in the
# same place files-marked-public are listed. Independent from the granular-
# mode selection table above (which controls *which readings the meeting
# scopes itself to* on the backend).
meeting_reading_public = db.Table(
    "meeting_reading_public",
    db.Column("meeting_id", db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), primary_key=True),
    db.Column("reading_id", db.Integer, db.ForeignKey("reading.id", ondelete="CASCADE"), primary_key=True),
)


class MeetingLibrary(db.Model):
    __tablename__ = "meeting_libraries"
    meeting_id = db.Column(db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), primary_key=True)
    library_id = db.Column(db.Integer, db.ForeignKey("library.id", ondelete="CASCADE"), primary_key=True)
    mode = db.Column(db.String(16), nullable=False, default="all")  # 'all' | 'granular'
    # Whole-library public toggle. When True AND mode='all', every item in
    # the library is shown on the public meeting page; ignored when mode
    # is 'granular' (per-item flags on `meeting_reading_public` win there).
    public_visible = db.Column(db.Boolean, nullable=False, default=False)

    meeting = db.relationship("Meeting", back_populates="library_assocs")
    library = db.relationship("Library", back_populates="meeting_assocs")


class Meeting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    # Explicit URL slug for the public detail page. When NULL the public
    # site falls back to slugify(name). Editing this is gated to admins +
    # frontend editors. Changes are logged to EntitySlugHistory so old
    # links 301-redirect to the current slug.
    slug = db.Column(db.String(255))
    description = db.Column(db.Text)
    alert_message = db.Column(db.Text)  # admin-only — shown on the backend meeting list / detail page
    public_alert_message = db.Column(db.Text)  # rendered on the public meeting detail page
    # Optional auto-expiry for the public alert. When set, the alert
    # is shown to the public only until this timestamp; the next page
    # load past the cutoff also clears the message + expiry from the
    # DB so the field empties itself on the admin side too. NULL =
    # no expiry (the alert sticks until the admin clears it).
    public_alert_expires_at = db.Column(db.DateTime)
    day_of_week = db.Column(db.String(32))  # legacy, unused by new UI
    time = db.Column(db.String(32))  # legacy, unused by new UI
    location = db.Column(db.String(255))
    location_notes = db.Column(db.Text)  # admin-only context shown alongside the address
    # Optional extended-content section rendered on the public meeting
    # detail page below the schedule/zoom/files blocks. JSON list of
    # {title, body} dicts; body is Markdown. Gated by the boolean
    # toggle so admins can park draft content without exposing it.
    extended_content_enabled = db.Column(db.Boolean, nullable=False, default=False)
    extended_blocks_json = db.Column(db.Text)
    zoom_meeting_id = db.Column(db.String(64))
    zoom_passcode = db.Column(db.String(128))
    zoom_link = db.Column(db.String(1000))
    zoom_opens_time = db.Column(db.String(16))  # "HH:MM"
    # Per-platform enable toggles. Zoom defaults on so existing online
    # meetings keep showing their Zoom details after upgrade; Meet/Teams
    # default off. When a platform is off it renders nowhere (backend
    # detail page or any frontend theme); its stored values are kept so
    # re-enabling restores them.
    zoom_enabled = db.Column(db.Boolean, nullable=False, default=True)
    gmeet_enabled = db.Column(db.Boolean, nullable=False, default=False)
    gmeet_link = db.Column(db.String(1000))
    gmeet_meeting_id = db.Column(db.String(64))
    gmeet_passcode = db.Column(db.String(128))
    teams_enabled = db.Column(db.Boolean, nullable=False, default=False)
    teams_link = db.Column(db.String(1000))
    teams_meeting_id = db.Column(db.String(64))
    teams_passcode = db.Column(db.String(128))
    meeting_type = db.Column(db.String(16), nullable=False, default="in_person")  # in_person|online|hybrid
    logo_filename = db.Column(db.String(500))
    zoom_account_id = db.Column(db.Integer, db.ForeignKey("zoom_account.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    archived_at = db.Column(db.DateTime)
    show_otp = db.Column(db.Boolean, nullable=False, default=True)

    zoom_account = db.relationship("ZoomAccount", foreign_keys=[zoom_account_id])
    files = db.relationship("MeetingFile", backref="meeting", cascade="all, delete-orphan", lazy="dynamic")
    library_assocs = db.relationship("MeetingLibrary", back_populates="meeting", cascade="all, delete-orphan")
    libraries = association_proxy(
        "library_assocs", "library", creator=lambda lib: MeetingLibrary(library=lib)
    )
    selected_library_items = db.relationship("LibraryItem", secondary=meeting_reading_selections)
    public_library_items = db.relationship("LibraryItem", secondary=meeting_reading_public)
    schedules = db.relationship(
        "MeetingSchedule",
        backref="meeting",
        cascade="all, delete-orphan",
        lazy="select",
        order_by="MeetingSchedule.day_of_week, MeetingSchedule.start_time",
    )

    @property
    def conferencing_platforms(self):
        """Normalized list of enabled + populated video platforms, in
        display order (Zoom, Google Meet, Teams). Backend detail page and
        every frontend theme iterate this so the three platforms render
        identically. A platform is included only when its toggle is on AND
        it has at least a join link / meeting ID / passcode — so an enabled
        but empty platform never renders an empty card. ``opens_time`` is
        Zoom-only (others carry None). ``short`` is the compact name used on
        "Join …" buttons (Teams → "Teams"); ``label`` is the full name used
        for card headings."""
        specs = (
            (
                "zoom",
                "Zoom",
                "Zoom",
                self.zoom_enabled,
                self.zoom_link,
                self.zoom_meeting_id,
                self.zoom_passcode,
                self.zoom_opens_time,
            ),
            (
                "gmeet",
                "Google Meet",
                "Google Meet",
                self.gmeet_enabled,
                self.gmeet_link,
                self.gmeet_meeting_id,
                self.gmeet_passcode,
                None,
            ),
            (
                "teams",
                "Microsoft Teams",
                "Teams",
                self.teams_enabled,
                self.teams_link,
                self.teams_meeting_id,
                self.teams_passcode,
                None,
            ),
        )
        out = []
        for key, label, short, enabled, link, mid, passcode, opens in specs:
            if enabled and (link or mid or passcode):
                out.append(
                    {
                        "key": key,
                        "label": label,
                        "short": short,
                        "link": link,
                        "meeting_id": mid,
                        "passcode": passcode,
                        "opens_time": opens,
                    }
                )
        return out

    def files_by_category(self, category):
        return self.files.filter_by(category=category).order_by(MeetingFile.position, MeetingFile.id).all()

    def public_files(self):
        """Return all files this meeting has marked publicly visible,
        sorted in admin-defined order. Used by the public meeting-detail
        templates to render the Files & Readings block."""
        return (
            self.files.filter_by(public_visible=True)
            .order_by(MeetingFile.category, MeetingFile.position, MeetingFile.id)
            .all()
        )

    @property
    def public_slug(self):
        """Effective public-frontend slug. Explicit ``slug`` wins; otherwise
        derive from the meeting name. Both branches feed through the same
        ``slugify`` so '/MEETING/' URLs and stored slugs always normalise."""
        from ..colors import slugify

        return slugify(self.slug) if self.slug else slugify(self.name)

    def library_mode(self, library):
        for a in self.library_assocs:
            if a.library_id == library.id:
                return a.mode
        return "all"

    def visible_library_items(self, library):
        if self.library_mode(library) == "granular":
            sel_ids = {r.id for r in self.selected_library_items}
            return [r for r in library.items if r.id in sel_ids]
        return library.items.all()

    def selected_ids_for_library(self, library):
        sel_ids = {r.id for r in self.selected_library_items}
        return [r.id for r in library.items if r.id in sel_ids]

    def extended_blocks(self):
        """Decode the per-meeting extended-content blocks. Returns a list
        of {title, body} dicts; non-list/malformed payloads collapse to
        an empty list. Empty entries (no title and no body) are
        filtered so the public renderer's "do we have anything?" check
        is just a truthiness test."""
        import json as _json

        raw = (self.extended_blocks_json or "").strip()
        if not raw:
            return []
        try:
            data = _json.loads(raw)
        except (ValueError, TypeError):
            return []
        if not isinstance(data, list):
            return []
        out = []
        for item in data:
            if not isinstance(item, dict):
                continue
            title = (item.get("title") or "").strip()
            body = (item.get("body") or "").strip()
            if not (title or body):
                continue
            out.append({"title": title, "body": body})
        return out

    def public_library_visible(self, library):
        """Whole-library public toggle for `library`. Only meaningful when
        the meeting's mode for that library is 'all' — granular mode falls
        back to the per-item flags on `meeting_reading_public`."""
        for a in self.library_assocs:
            if a.library_id == library.id:
                return bool(a.public_visible)
        return False

    def effective_public_library_items(self):
        """Resolved list of LibraryItems to show on the public meeting page.

        Combines:
          * granular per-item flags from `meeting_reading_public` (used in
            'granular' mode), plus
          * every item from libraries whose `MeetingLibrary.public_visible`
            is True AND whose mode is 'all' (whole-library opt-in).

        De-duplicated by id, ordered to follow each library's own
        `Library.items` sequence so the public page reads in the same
        order the librarian curated."""
        per_item_ids = {r.id for r in self.public_library_items}
        whole_library_ids = []
        for a in self.library_assocs:
            if a.public_visible and (a.mode or "all") == "all":
                whole_library_ids.append(a.library_id)
        if not per_item_ids and not whole_library_ids:
            return []
        # Walk the included libraries in order; within each library walk
        # the items in the library's own item ordering.
        out = []
        seen = set()
        for a in self.library_assocs:
            lib = a.library
            if not lib:
                continue
            if a.library_id in whole_library_ids:
                for r in lib.items:
                    if r.id not in seen:
                        seen.add(r.id)
                        out.append(r)
                continue
            # Granular case — pick only the per-item-flagged readings.
            for r in lib.items:
                if r.id in per_item_ids and r.id not in seen:
                    seen.add(r.id)
                    out.append(r)
        return out


class MeetingSchedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)  # 0=Monday..6=Sunday
    start_time = db.Column(db.String(8), nullable=False)  # "HH:MM"
    duration_minutes = db.Column(db.Integer, nullable=False, default=60)
    opens_time = db.Column(db.String(8))  # "HH:MM", optional per-day Zoom opens
    zoom_account_id = db.Column(db.Integer, db.ForeignKey("zoom_account.id", ondelete="SET NULL"))

    zoom_account = db.relationship("ZoomAccount", backref="schedules")

    @property
    def day_name(self):
        return DAYS_OF_WEEK[self.day_of_week] if 0 <= self.day_of_week < 7 else "?"

    def end_minutes(self):
        h, m = self.start_time.split(":")
        return int(h) * 60 + int(m) + int(self.duration_minutes or 0)

    def start_minutes(self):
        h, m = self.start_time.split(":")
        return int(h) * 60 + int(m)

    @property
    def end_time(self):
        total = self.end_minutes()
        return f"{(total // 60) % 24:02d}:{total % 60:02d}"


class MeetingScheduleChange(db.Model):
    """A pending future schedule swap for a Meeting.

    Stores a *complete* replacement schedule (one full week's worth)
    plus the date it goes live. Until ``effective_date`` arrives the
    row sits dormant — the meeting's existing ``schedules`` rows keep
    rendering. On or after ``effective_date`` the sweep helper
    (``_apply_meeting_schedule_changes`` in routes) replaces every
    ``MeetingSchedule`` row on the parent meeting with the contents
    of ``schedules_json`` and deletes this change row.

    ``schedules_json`` is the same shape ``_parse_schedule_form``
    produces: a list of ``{day, start_time, duration, opens_time,
    zoom_account_id}`` dicts so the activation step is a 1:1 swap."""

    __tablename__ = "meeting_schedule_change"
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(
        db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Site-local calendar date the swap goes live. Stored as a Date
    # (no time component) — the swap activates at the start of this
    # day in the site's configured timezone.
    effective_date = db.Column(db.Date, nullable=False, index=True)
    # Optional admin-authored note explaining what's changing and why.
    # Shown on the meeting modal next to the pending row.
    note = db.Column(db.String(500))
    # JSON list mirroring _parse_schedule_form's output shape.
    schedules_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))

    meeting = db.relationship(
        "Meeting",
        backref=db.backref(
            "schedule_changes", cascade="all, delete-orphan", order_by="MeetingScheduleChange.effective_date"
        ),
    )


class Location(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    location_type = db.Column(db.String(16), nullable=False, default="in_person")
    # Legacy single-line address — kept for backward compat. New saves
    # populate the split fields below; legacy rows still read out of
    # `address` as a fallback. The combine helper rebuilds `address`
    # from the split fields on save so callers that read `address`
    # continue to see the canonical string.
    address = db.Column(db.String(500))
    street = db.Column(db.String(255))
    city = db.Column(db.String(120))
    state = db.Column(db.String(64))
    zip_code = db.Column(db.String(20))
    maps_url = db.Column(db.String(1000))
    website_url = db.Column(db.String(1000))
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def address_lines(self):
        """Return the address as a 2-line list ([street], [city, ST zip])
        with empty parts dropped. Used by templates that want to show
        the address split across lines without doing the joining
        themselves. Falls back to the legacy single-line `address` when
        none of the split fields are populated — and applies a smart
        first-comma split so even legacy "1638 R St NW, Washington, DC
        20009" shapes render with city/state/zip on the second line
        instead of running together with the street."""
        if any((self.street, self.city, self.state, self.zip_code)):
            line1 = (self.street or "").strip()
            csz_parts = []
            if self.city:
                csz_parts.append(self.city.strip())
            tail = " ".join(p for p in [(self.state or "").strip(), (self.zip_code or "").strip()] if p)
            line2 = (
                ", ".join([p for p in [", ".join(csz_parts), tail] if p])
                if csz_parts and tail
                else (csz_parts[0] if csz_parts else tail)
            )
            return [line for line in [line1, line2] if line]
        if self.address:
            # Honour explicit newlines in legacy data first.
            nl_lines = [line.strip() for line in self.address.splitlines() if line.strip()]
            if len(nl_lines) > 1:
                return nl_lines
            # Single-line legacy address: split on the first comma so
            # the street stays on line 1 and city/state/zip drops to
            # line 2 (e.g. "1638 R St NW, Washington, DC 20009" →
            # ["1638 R St NW", "Washington, DC 20009"]). Addresses
            # without any commas just render as a single line.
            text = nl_lines[0] if nl_lines else self.address.strip()
            head, sep, tail = text.partition(",")
            if sep and tail.strip():
                return [head.strip(), tail.strip()]
            return [text] if text else []
        return []


class MeetingFile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meeting_id = db.Column(db.Integer, db.ForeignKey("meeting.id", ondelete="CASCADE"), nullable=False)
    category = db.Column(db.String(32), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    url = db.Column(db.String(1000))
    stored_filename = db.Column(db.String(500))
    original_filename = db.Column(db.String(500))
    body = db.Column(db.Text)
    position = db.Column(db.Integer, nullable=False, default=0)
    # Whether this file/link is shown on the public meeting detail page.
    # Off by default — admins explicitly opt files in via the meeting edit
    # screen. Each row toggles independently.
    public_visible = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def url_slug(self):
        """URL-safe display name for the public route. The route looks up
        by id, so this slug is purely decorative — but having it in the URL
        gives visitors a meaningful filename when they hover/right-click
        instead of just an opaque number."""
        from ..colors import slugify

        if self.original_filename:
            # Preserve the extension when present so PDFs land as .pdf etc.
            name, dot, ext = self.original_filename.rpartition(".")
            if dot and ext and 1 <= len(ext) <= 10 and name:
                return f"{slugify(name)}.{slugify(ext)}"
        return slugify(self.title)
