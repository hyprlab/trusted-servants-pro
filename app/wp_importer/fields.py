# SPDX-License-Identifier: AGPL-3.0-or-later
"""The importer's tables: fetch and commit limits, the target post types,
the ACF field-name aliases, the destination fields each target offers,
column length caps, and the CSV columns that are never custom fields."""

# Connect fetches up to this many posts (newest first) into one stash —
# comfortably importable within the 120s request timeout. The COMMIT is
# what's chunked across requests (image downloads dominate the cost);
# see COMMIT_CHUNK_SIZE.
MAX_FETCH_POSTS = 3000
# Posts committed per request when importing. Bounds each commit so a
# large site's image downloads can't blow the request timeout — the
# wizard auto-advances through the chunks behind a progress bar.
COMMIT_CHUNK_SIZE = 200
TARGETS = ("stories", "announcements", "events", "blog", "skip")
TARGET_LABELS = {
    "stories": "Story",
    "announcements": "Announcement",
    "events": "Event",
    "blog": "Blog",
    "skip": "Skip",
}


# ---------------------------------------------------------------------------
# ACF custom-field mapping.
#
# Each Post column we can auto-fill from ACF lists the field-name aliases
# we look for. Resolution is case-insensitive and tries each alias in
# order; the first non-empty leaf wins. Dotted aliases (``event.start``)
# match against the flattened-with-dots ACF dict produced by
# ``_flatten_acf``. This is intentionally generous because ACF field
# names are site-defined — a fellowship using "venue_name" or "place"
# or "location" all want the same target column.
# ---------------------------------------------------------------------------
ACF_FIELD_ALIASES = {
    # Event timing. Full-datetime aliases live here; the resolver also
    # composes a real datetime from separate date + time aliases below
    # when no full-datetime field is found, so a site that stores
    # ``event_date`` (YYYYMMDD) alongside ``event_start_time`` ("6:00 pm")
    # still lands a proper start datetime in the row.
    "event_starts_at": [
        "event_starts_at",
        "event_start_at",
        "event_start_datetime",
        "event_start",
        "event_starts",
        "event_datetime",
        "event_date_time",
        "start_datetime",
        "start_date_time",
        "starts_at",
        "date_start",
        "datetime_start",
    ],
    "event_ends_at": [
        "event_ends_at",
        "event_end_at",
        "event_end_datetime",
        "event_end",
        "event_ends",
        "end_datetime",
        "end_date_time",
        "ends_at",
        "date_end",
        "datetime_end",
    ],
    # Event location.
    "is_online": [
        "is_online",
        "online",
        "online_event",
        "online_only",
        "virtual",
        "is_virtual",
        "remote",
        "is_remote",
        "online_meeting",
    ],
    "location_name": [
        "event_location_name",
        "venue_name",
        "venue",
        "place_name",
        "place",
        "location_name",
        "location_title",
        "location",
        "event_location",
        "event_venue",
    ],
    "location_address": [
        "event_location_address",
        "event_address",
        "venue_address",
        "location_address",
        "address",
        "street_address",
        "full_address",
        "address_line_1",
        "address1",
    ],
    "google_maps_url": [
        "google_maps_url",
        "google_maps_link",
        "map_url",
        "map_link",
        "maps_url",
        "maps_link",
        "google_maps",
        "google_map_link",
        "directions_url",
    ],
    # Event website.
    "website_url": [
        "event_website_url",
        "event_website_link",
        "event_website",
        "website_url",
        "website_link",
        "website",
        "event_url",
        "event_link",
        "external_url",
        "link_url",
        "register_url",
        "registration_url",
        "rsvp_url",
        "more_info_url",
        "info_url",
    ],
    "website_label": [
        "event_website_label",
        "event_website_text",
        "website_label",
        "website_text",
        "register_label",
        "registration_label",
        "link_text",
        "link_label",
        "button_label",
        "cta_label",
    ],
    # Event Zoom.
    "zoom_meeting_id": [
        "zoom_meeting_id",
        "zoom_id",
        "meeting_id",
        "zoom_meeting",
    ],
    "zoom_passcode": [
        "zoom_meeting_passcode",
        "zoom_meeting_password",
        "zoom_passcode",
        "zoom_password",
        "meeting_passcode",
        "meeting_password",
        "passcode",
        "password",
    ],
    "zoom_url": [
        "zoom_url",
        "zoom_link",
        "zoom_join_url",
        "join_url",
        "join_link",
        "video_link",
        "video_url",
        "conference_url",
        "conference_link",
    ],
    # Contact (used by both announcements + events).
    "contact_name": [
        "event_contact_name",
        "announcement_contact_name",
        "contact_name",
        "contact_person",
        "contact",
        "host_name",
        "organizer",
        "organiser",
    ],
    "contact_phone": [
        "event_contact_phone",
        "event_contact_number",
        "announcement_contact_phone",
        "contact_phone",
        "contact_number",
        "contact_phone_number",
        "phone",
        "phone_number",
        "telephone",
    ],
    "contact_email": [
        "event_contact_email",
        "announcement_contact_email",
        "contact_email",
        "contact_email_address",
        "email",
        "email_address",
    ],
    # Summary override — ACF sites often duplicate the WP excerpt into a
    # dedicated rich-text field. When present, this beats the excerpt.
    "summary": [
        "announcement_summary",
        "event_summary",
        "summary",
        "excerpt",
        "short_description",
        "tagline",
    ],
}

# Aliases used when composing a full datetime from separate date + time
# fields. Tried in order; the first non-empty match wins for each part.
# The resolver only uses these when no full-datetime alias above
# produced a parseable value, so sites that store one combined field
# still take precedence over the date/time split.
ACF_DATE_ALIASES = {
    "start": [
        "event_start_date",
        "event_date",
        "start_date",
        "date_start",
        "date",
        "event_day",
        "day",
        "from_date",
    ],
    "end": [
        "event_end_date",
        "end_date",
        "date_end",
        "event_date",
        "date",  # same-day events
        "until_date",
        "to_date",
    ],
}
ACF_TIME_ALIASES = {
    "start": [
        "event_start_time",
        "event_starts_time",
        "event_start_at",
        "start_time",
        "starts_time",
        "time_start",
        "event_time",
        "from_time",
        "starts",
        "start",
    ],
    "end": [
        "event_end_time",
        "event_ends_time",
        "event_end_at",
        "end_time",
        "ends_time",
        "time_end",
        "until_time",
        "to_time",
        "ends",
        "end",
    ],
}

# Flat set of every alias the mapper recognises — used by the CSV parser
# to decide which columns to treat as ACF input even when they aren't
# prefixed with ``acf_``. Stored lower-case so lookups can compare
# against ``col.strip().lower()``.
_ACF_ALIAS_SET = {alias.lower() for aliases in ACF_FIELD_ALIASES.values() for alias in aliases}


# ---------------------------------------------------------------------------
# Destination-field registry — the single extension point for the
# user-defined custom-field mapping (and for future post types).
#
# For each target post type, list the "extra" destination fields a
# discovered WordPress custom field can be mapped onto. Built-in WP
# fields (title, body, featured image, author byline, publish date) are
# auto-mapped elsewhere and are intentionally NOT listed here — only the
# extended, type-specific fields. ``summary`` is the one near-built-in we
# expose so a dedicated ACF excerpt field can override the WP excerpt.
#
#   key      → the destination column on the target model.
#   label    → human label shown in the mapping UI.
#   type     → drives commit-time coercion: text | url | datetime | date | bool.
#   aliases  → seed the auto-suggested default mapping; the admin can
#              override every one. (Reused from ACF_FIELD_ALIASES where a
#              match exists so the two stay in sync.)
#
# Adding a new post type later is just a new entry here plus a branch in
# apply_plan that constructs the row — discovery, suggestion, the mapping
# UI, and value coercion all flow from this table automatically.
# ---------------------------------------------------------------------------
_POST_TARGET_FIELDS = [
    {"key": "summary", "label": "Summary / excerpt", "type": "text", "aliases": ACF_FIELD_ALIASES["summary"]},
    {
        "key": "event_starts_at",
        "label": "Start date & time",
        "type": "datetime",
        "aliases": ACF_FIELD_ALIASES["event_starts_at"] + ACF_DATE_ALIASES["start"],
    },
    {
        "key": "event_ends_at",
        "label": "End date & time",
        "type": "datetime",
        "aliases": ACF_FIELD_ALIASES["event_ends_at"] + ACF_DATE_ALIASES["end"],
    },
    {"key": "is_online", "label": "Online event?", "type": "bool", "aliases": ACF_FIELD_ALIASES["is_online"]},
    {
        "key": "location_name",
        "label": "Location name",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["location_name"],
    },
    {
        "key": "location_address",
        "label": "Location address",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["location_address"],
    },
    {
        "key": "google_maps_url",
        "label": "Google Maps URL",
        "type": "url",
        "aliases": ACF_FIELD_ALIASES["google_maps_url"],
    },
    {
        "key": "website_url",
        "label": "Website / link URL",
        "type": "url",
        "aliases": ACF_FIELD_ALIASES["website_url"],
    },
    {
        "key": "website_label",
        "label": "Website link label",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["website_label"],
    },
    {
        "key": "zoom_meeting_id",
        "label": "Zoom meeting ID",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["zoom_meeting_id"],
    },
    {
        "key": "zoom_passcode",
        "label": "Zoom passcode",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["zoom_passcode"],
    },
    {"key": "zoom_url", "label": "Zoom join URL", "type": "url", "aliases": ACF_FIELD_ALIASES["zoom_url"]},
    {
        "key": "contact_name",
        "label": "Contact name",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["contact_name"],
    },
    {
        "key": "contact_phone",
        "label": "Contact phone",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["contact_phone"],
    },
    {
        "key": "contact_email",
        "label": "Contact email",
        "type": "text",
        "aliases": ACF_FIELD_ALIASES["contact_email"],
    },
]
_STORY_AUTHOR_ALIASES = ["author", "author_name", "byline", "writer", "by", "submitted_by"]
_AUTHOR_BIO_ALIASES = ["author_bio", "bio", "about_author", "author_about", "about_the_author"]
TARGET_FIELDS = {
    "announcements": _POST_TARGET_FIELDS,
    "events": _POST_TARGET_FIELDS,
    "stories": [
        {"key": "summary", "label": "Summary", "type": "text", "aliases": ACF_FIELD_ALIASES["summary"]},
        {"key": "author_name", "label": "Author byline", "type": "text", "aliases": _STORY_AUTHOR_ALIASES},
        {"key": "author_bio", "label": "Author bio", "type": "text", "aliases": _AUTHOR_BIO_ALIASES},
        {
            "key": "story_date",
            "label": "Story date",
            "type": "date",
            "aliases": ["story_date", "date", "story_day"],
        },
        {
            "key": "sobriety_date",
            "label": "Clean / sobriety date",
            "type": "date",
            "aliases": [
                "sobriety_date",
                "clean_date",
                "clean_time",
                "sober_date",
                "recovery_date",
                "anniversary",
                "clean_anniversary",
            ],
        },
    ],
    "blog": [
        {"key": "summary", "label": "Summary", "type": "text", "aliases": ACF_FIELD_ALIASES["summary"]},
        {"key": "author_name", "label": "Author byline", "type": "text", "aliases": _STORY_AUTHOR_ALIASES},
        {"key": "author_bio", "label": "Author bio", "type": "text", "aliases": _AUTHOR_BIO_ALIASES},
    ],
}

# Length caps applied to mapped string/url values at commit, matching the
# destination columns' DB widths.
_FIELD_CAPS = {
    "summary": 500,
    "location_name": 255,
    "location_address": 8000,
    "google_maps_url": 500,
    "website_url": 500,
    "website_label": 120,
    "zoom_meeting_id": 64,
    "zoom_passcode": 128,
    "zoom_url": 500,
    "contact_name": 120,
    "contact_phone": 64,
    "contact_email": 255,
    "author_name": 120,
    "author_bio": 8000,
}

# CSV column headers that are NEVER ACF — they're built-in WP fields
# the parser already maps to other slots. Stops a Title column from
# being treated as an ACF "name"-style field.
_CSV_BUILTIN_COLS = {
    "title",
    "post_title",
    "post title",
    "categories",
    "post_category",
    "category",
    "tags",
    "post_tag",
    "post tags",
    "date",
    "post_date",
    "published",
    "publish date",
    "content",
    "post_content",
    "body",
    "excerpt",
    "post_excerpt",
    "summary",
    "author",
    "post_author",
    "slug",
    "post_name",
    "url slug",
    "featured image",
    "image url",
    "attachment url",
    "status",
    "post_status",
    "permalink",
    "url",
    "link",
}

# Truthy strings ACF / form-style sources use for boolean toggles. Used
# to coerce is_online and the like into a real bool when the source
# emits checkbox-style values rather than Python bools.
_TRUTHY = {"1", "true", "yes", "y", "on", "online", "virtual"}
_FALSEY = {"0", "false", "no", "n", "off", "in-person", "in person", "physical"}


# ACF / CMS field-name prefixes the resolver strips when building its
# lookup index. Sites that put every field under ``event_*``,
# ``announcement_*``, etc. still match plain aliases like
# ``contact_name`` (which would otherwise miss ``event_contact_name``).
_ACF_PREFIX_STRIPS = (
    "event_",
    "evt_",
    "events_",
    "announcement_",
    "announcements_",
    "ann_",
    "story_",
    "stories_",
    "post_",
    "wp_",
    "field_",
)
