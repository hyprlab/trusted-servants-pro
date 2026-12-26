# SPDX-License-Identifier: AGPL-3.0-or-later
"""The public website: pages and their revisions, popups, navigation, hero
buttons, layouts, custom icons and fonts, redirects and slug history."""

from datetime import datetime

from .base import db


class UrlRedirect(db.Model):
    __tablename__ = "url_redirect"
    id = db.Column(db.Integer, primary_key=True)
    source_path = db.Column(db.String(2000), unique=True, nullable=False, index=True)
    target_path = db.Column(db.String(2000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class NavItemFields:
    """An item of a website's header menu, with or without a mega menu."""

    # The columns the first mega menu editor made; only the Fellowship
    # website has any.
    columns = ()

    position = db.Column(db.Integer, nullable=False, default=0)
    style = db.Column(db.String(16), nullable=False, default="text")  # text | button | two-line
    label = db.Column(db.String(160))
    line1 = db.Column(db.String(120))
    line2 = db.Column(db.String(120))
    url = db.Column(db.String(500))
    has_megamenu = db.Column(db.Boolean, nullable=False, default=False)
    open_in_new_tab = db.Column(db.Boolean, nullable=False, default=False)
    # When set to a key registered in ``app/forms_registry.py``, clicking
    # this nav item opens the matching form modal instead of navigating
    # to ``url``. The URL still acts as a no-JS / right-click fallback,
    # so admins typically point it at the standalone form page.
    form_trigger = db.Column(db.String(64))
    # The mega menu made in the builder (app/builder/megamenu.py): a tree
    # whose top holds its columns. While unset the panel draws ``columns``.
    megamenu_tree_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @classmethod
    def in_order(cls):
        return cls.query.order_by(cls.position, cls.id).all()

    @property
    def megamenu_tree(self):
        """The builder's mega menu tree when one with content is saved, else
        None (the panel draws ``columns``)."""
        from ..builder.megamenu import stored

        return stored(self.megamenu_tree_json)

    @property
    def shows_megamenu(self):
        """Whether the item opens a mega menu: switched on, with something
        in it."""
        return bool(self.has_megamenu and (self.columns or self.megamenu_tree))

    @property
    def megamenu_column_count(self):
        """How many columns the mega menu shows."""
        tree = self.megamenu_tree
        if tree is not None:
            return sum(1 for c in tree["children"] if isinstance(c, dict) and c.get("type") == "mm_column")
        return min(len(self.columns), 3)


class FrontendNavItem(NavItemFields, db.Model):
    """The Fellowship website's menu."""

    __tablename__ = "frontend_nav_item"
    id = db.Column(db.Integer, primary_key=True)
    columns = db.relationship(
        "FrontendNavColumn",
        cascade="all, delete-orphan",
        order_by="FrontendNavColumn.position, FrontendNavColumn.id",
        backref="nav_item",
    )


class MarathonNavItem(NavItemFields, db.Model):
    """The Marathon website's menu."""

    __tablename__ = "marathon_nav_item"
    id = db.Column(db.Integer, primary_key=True)


class FrontendNavColumn(db.Model):
    __tablename__ = "frontend_nav_column"
    id = db.Column(db.Integer, primary_key=True)
    nav_item_id = db.Column(
        db.Integer, db.ForeignKey("frontend_nav_item.id", ondelete="CASCADE"), nullable=False
    )
    position = db.Column(db.Integer, nullable=False, default=0)
    heading = db.Column(db.String(160))
    links = db.relationship(
        "FrontendNavLink",
        cascade="all, delete-orphan",
        order_by="FrontendNavLink.position, FrontendNavLink.id",
        backref="column",
    )


class FrontendNavLink(db.Model):
    """A block inside a mega-menu column. Despite the legacy "link" name,
    this can be a title, link, button, or section divider — see `kind`."""

    __tablename__ = "frontend_nav_link"
    id = db.Column(db.Integer, primary_key=True)
    column_id = db.Column(
        db.Integer, db.ForeignKey("frontend_nav_column.id", ondelete="CASCADE"), nullable=False
    )
    position = db.Column(db.Integer, nullable=False, default=0)
    kind = db.Column(db.String(16), nullable=False, default="link")  # link | title | button | section
    label = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(500))
    icon_before = db.Column(db.String(64))
    icon_after = db.Column(db.String(64))
    icon_before_color = db.Column(db.String(16))
    icon_after_color = db.Column(db.String(16))
    icon_before_size = db.Column(db.Integer)  # px; None = theme default
    icon_after_size = db.Column(db.Integer)
    link_size = db.Column(db.String(16))  # legacy (deprecated; replaced by link_size_pct)
    # Per-link override of the mega-menu link font size, expressed as
    # an integer percentage where 100 = the active theme's default.
    # NULL means "inherit the global Link font size slider in Mega menu
    # appearance"; a value scopes a custom scale to this one link via an
    # inline ``--fe-mm-link-scale`` on the rendered <a>, beating the
    # cascaded value from the megamenu root.
    link_size_pct = db.Column(db.Integer)
    override_color = db.Column(db.Boolean, nullable=False, default=False)
    custom_color = db.Column(db.String(16))
    button_style = db.Column(db.String(16), nullable=False, default="pill")  # pill | rounded
    open_in_new_tab = db.Column(db.Boolean, nullable=False, default=False)
    # When set to a key registered in ``app/forms_registry.py``, clicking
    # this mega-menu link opens the matching form modal instead of
    # navigating. URL still ships as a no-JS fallback.
    form_trigger = db.Column(db.String(64))


class FrontendHeroButton(db.Model):
    """A call-to-action button rendered under the hero subheading. The primary
    and ghost styles mirror the originals baked into the classic homepage; the
    custom style lets the admin override bg/text colors per button."""

    __tablename__ = "frontend_hero_button"
    id = db.Column(db.Integer, primary_key=True)
    position = db.Column(db.Integer, nullable=False, default=0)
    label = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(500))
    style = db.Column(db.String(16), nullable=False, default="primary")  # primary | ghost | custom
    custom_bg_color = db.Column(db.String(16))
    custom_text_color = db.Column(db.String(16))
    icon_before = db.Column(db.String(64))
    icon_after = db.Column(db.String(64))
    icon_before_color = db.Column(db.String(16))
    icon_after_color = db.Column(db.String(16))
    icon_before_size = db.Column(db.Integer)
    icon_after_size = db.Column(db.Integer)
    open_in_new_tab = db.Column(db.Boolean, nullable=False, default=False)


class CustomLayout(db.Model):
    """A page-layout preset built from a sequence of block types
    (hero, features, testimonials, etc.). The pre-built set is seeded
    on first boot; admins can also create new ones via the drag-and-drop
    builder. ``blocks_json`` is a JSON list of {"type": "<key>"} dicts;
    rendering iterates them in order through the block-iteration template."""

    __tablename__ = "custom_layout"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text)
    blocks_json = db.Column(db.Text, nullable=False, default="[]")
    kind = db.Column(db.String(16), nullable=False, default="homepage")  # homepage | page
    is_prebuilt = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CustomIcon(db.Model):
    """User-uploaded icon (SVG or PNG) usable in mega-menu link icons alongside
    the built-in Lucide set. Reference form in FrontendNavLink.icon_before /
    icon_after: ``custom:<id>`` (e.g. ``custom:42``)."""

    __tablename__ = "custom_icon"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    stored_filename = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(100), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CustomFont(db.Model):
    """Admin-added font available alongside the vendored Inter/Fraunces in the
    Website font pickers. Source is either an uploaded font file
    (TTF/OTF/WOFF/WOFF2 served from /pub/font/<id>) or a Google Fonts CSS
    URL — in the Google case we fetch the CSS, download every referenced
    woff2 file locally, rewrite the URLs, and store the rewritten CSS so
    nothing is served by Google at runtime. Reference form anywhere a
    font key is stored: ``custom:<id>``."""

    __tablename__ = "custom_font"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    family = db.Column(db.String(120), nullable=False)
    source = db.Column(db.String(16), nullable=False, default="upload")  # upload | google
    # source=upload: the font binary itself (TTF/OTF/WOFF/WOFF2).
    # source=google: the rewritten CSS file (text/css) that @font-face's
    #   the local woff2 binaries listed in asset_files_json.
    stored_filename = db.Column(db.String(500))
    # Original Google Fonts URL (stored for the admin's reference only).
    google_url = db.Column(db.String(500))
    # JSON list of stored filenames for additional binary assets — used by
    # source=google to track every woff2 we downloaded so deletion can
    # clean them up.
    asset_files_json = db.Column(db.Text)
    mime_type = db.Column(db.String(100))
    size_bytes = db.Column(db.Integer, default=0)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EntitySlugHistory(db.Model):
    """Append-only log of public-frontend slug changes for meetings and
    posts. Each row says: at ``changed_at``, the entity (``entity_type``,
    ``entity_id``) had its public-facing slug switch from ``old_slug`` to
    ``new_slug``. Drives both the visible history timeline in the admin
    edit screens and the request-time fallback that 301-redirects old
    URLs to the entity's current slug.

    No FK to meeting/post: cleanup-on-delete is handled explicitly in the
    delete handlers so the redirect log can also be retained when an
    entity is archived but kept around. ``entity_type`` is one of
    ``"meeting"`` | ``"post"``."""

    __tablename__ = "entity_slug_history"
    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(16), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)
    old_slug = db.Column(db.String(255), nullable=False)
    new_slug = db.Column(db.String(255), nullable=False)
    changed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    changed_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    __table_args__ = (
        db.Index("ix_entity_slug_history_lookup", "entity_type", "old_slug"),
        db.Index("ix_entity_slug_history_entity", "entity_type", "entity_id"),
    )

    user = db.relationship("User", foreign_keys=[changed_by])


class Page(db.Model):
    """Admin-authored content page rendered at /<slug> on the public
    frontend. Body lives in `blocks_json` using the same schema as the
    Zoom Tech editor (sections of typed blocks rendered through the
    shared `_blocks.html` macros)."""

    __tablename__ = "page"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    # Which website it belongs to (SiteSetting.site_kind). Slugs stay unique
    # across both, so switching websites never makes two pages share one.
    site_kind = db.Column(db.String(16), nullable=False, default="fellowship")

    @classmethod
    def for_site(cls, site):
        """The pages of the website that is on (SiteSetting.site_kind)."""
        return cls.query.filter(cls.site_kind == (site.site_kind if site else "fellowship"))

    blocks_json = db.Column(db.Text)
    template = db.Column(db.String(16), nullable=False, default="standard")  # standard | wiki
    is_published = db.Column(db.Boolean, nullable=False, default=True)
    # Private pages are reachable only by signed-in editors/admins. The
    # public catch-all `/<slug>` route 404s anonymous visitors, and the
    # Site Index / public navigation hides private rows. Combined with
    # ``is_published`` the three states are: Draft (is_published=False),
    # Published (is_published=True, is_private=False), Private
    # (is_published=True, is_private=True).
    is_private = db.Column(db.Boolean, nullable=False, default=False)
    # Active layout preset. Mirrors how homepage tracks its layout via
    # `frontend_homepage_template` — points at a CustomLayout(kind='page')
    # row's `key`. Selecting a preset copies its blocks_json into
    # page.blocks_json so the admin can edit freely; layout_key just
    # tracks "what was last applied" for the picker UI.
    layout_key = db.Column(db.String(64), nullable=False, default="custom")
    # Page background. `bg_image_filename` is the UUID-prefixed name in
    # UPLOAD_FOLDER (None = no bg). `bg_mode` is 'cover' or 'tile'.
    # `bg_tile_scale` is a percent (25..400) applied to the tile's
    # natural size when mode='tile'.
    bg_image_filename = db.Column(db.String(500))
    bg_mode = db.Column(db.String(16), nullable=False, default="cover")
    bg_tile_scale = db.Column(db.Integer, nullable=False, default=100)
    # Optional solid background colour, with separate light + dark
    # mode values. Layers BENEATH the dynamic backdrop and uploaded
    # image (so admins can sit a colour-fill behind a tiled SVG, etc.).
    # `bg_color` is the light-mode hex (#rrggbb / #rgb / blank);
    # `bg_color_dark_mode` controls the dark-mode behaviour:
    #   • 'same'   → use the light value in both modes (no override)
    #   • 'auto'   → derive a dark-mode-friendly variant via
    #                design.derive_dark_color() at render time
    #   • 'manual' → use the value in `bg_color_dark` verbatim
    # Empty `bg_color` means "no colour fill" — the page falls
    # through to whatever the body / theme paints.
    bg_color = db.Column(db.String(16))
    bg_color_dark = db.Column(db.String(16))
    bg_color_dark_mode = db.Column(db.String(16), nullable=False, default="same")
    # Optional dynamic backdrop layered over the page bg. Stores a
    # catalog key from app/dynbg/catalog.py (None = no dynbg). When set, the
    # public renderer paints it as the bottom-most layer, with the
    # uploaded image (if any) and content stacking on top via
    # standard z-index. Mixes cleanly with `bg_image_filename` —
    # admins can pair a tile/cover image with a dynbg or use either
    # alone.
    bg_dynamic_key = db.Column(db.String(64))
    # Overlay + custom-colour config for the dynbg, persisted as a
    # JSON blob so the schema doesn't need to grow another column
    # every time a new dimension is added. Shape:
    #   {"overlay": "<key>", "colors": ["#hex", "#hex", "#hex"]}
    # Empty / omitted keys mean "fall through to brand defaults".
    bg_dynbg_config_json = db.Column(db.Text)
    # Particles over the background and behind the content: one of
    # page_look.PARTICLE_EFFECTS (None = none), with its speed, size and
    # opacity in percent. No color means the site's text colors; the dark
    # one is chosen as bg_color's is.
    particle_effect = db.Column(db.String(32))
    particle_speed = db.Column(db.Integer, nullable=False, default=100)
    particle_size = db.Column(db.Integer, nullable=False, default=100)
    particle_opacity = db.Column(db.Integer, nullable=False, default=100)
    particle_color = db.Column(db.String(64))
    particle_color_dark = db.Column(db.String(64))
    particle_color_dark_mode = db.Column(db.String(16), nullable=False, default="same")
    # Page-wide width formatting. `width_mode` is 'boxed' (centered with
    # max_width) or 'full' (viewport-spanning with full_padding_pct as
    # left/right gutter). `max_width` only matters in boxed mode;
    # `full_padding_pct` only matters in full mode. Together they let
    # the admin choose whether the page hugs a content column or
    # bleeds wide with controllable air on the sides.
    width_mode = db.Column(db.String(16), nullable=False, default="site")
    max_width = db.Column(db.Integer, nullable=False, default=1160)
    full_padding_pct = db.Column(db.Integer, nullable=False, default=4)
    # Per-page page-shell spacing. Each is a pixel value the public
    # renderer stamps as a CSS custom property on the article so the
    # default `.fe-pp` / `.fe-pp-shell` / `.fe-pp-section` rules
    # consume them via `var(--fe-pp-pad-top, 80px)` etc. Defaults
    # match the legacy hard-coded values so existing pages render
    # unchanged. Set any to 0 for a fully flush page (e.g. a hero
    # that sits flush against the header with no top padding).
    pad_top = db.Column(db.Integer, nullable=False, default=80)
    pad_bottom = db.Column(db.Integer, nullable=False, default=96)
    pad_x = db.Column(db.Integer, nullable=False, default=16)
    section_gap = db.Column(db.Integer, nullable=False, default=32)
    # Vertical margin around `.block` elements (containers, blog
    # cards, etc.). The global `.block { margin: 12px 0 }` rule in
    # admin/13-staging-sync-access.css is the source of inter-block whitespace; this column
    # overrides via a CSS custom property scoped to the article so
    # blocks can sit fully flush (e.g. a hero pinned to the header
    # with no gap above) when set to 0.
    block_margin_y = db.Column(db.Integer, nullable=False, default=12)
    # Per-page hero typography overrides. Each is optional — None / blank
    # falls back to the theme's design tokens (handled by CSS via
    # default values in `var(--fe-pp-*, …)`). `heading_align` is one of
    # 'auto' | 'left' | 'center' | 'right' where 'auto' means the
    # layout chooses (left for two-column, center otherwise).
    heading_color = db.Column(db.String(16))
    heading_align = db.Column(db.String(16), nullable=False, default="auto")
    heading_font = db.Column(db.String(64))
    subheading_color = db.Column(db.String(16))
    subheading_font = db.Column(db.String(64))
    # Per-page Open Graph overrides. Empty / unset values fall back to
    # the site-wide ``frontend_og_*`` defaults at render time (handled
    # in ``frontend/views_pages.py::page_detail`` via the ``_page_og`` helper).
    # ``og_image_filename`` is the UUID-prefixed name in UPLOAD_FOLDER;
    # the public serve route is ``/page-og-image/<page_id>``.
    og_title = db.Column(db.String(200))
    og_description = db.Column(db.Text)
    og_image_filename = db.Column(db.String(500))
    # Pending-draft snapshot for already-published pages. When non-null,
    # `draft_json` holds a JSON object capturing every form field of an
    # in-progress edit (title, slug, blocks_json, layout, background,
    # padding, SEO, etc.) without touching the published columns. The
    # public site keeps rendering whatever's in the live columns; the
    # admin's edit screen loads from the draft snapshot when it exists.
    # `draft_saved_at` is the wall-clock of the last "Save as Draft"
    # click, surfaced in the editor banner ("Draft saved 3 minutes ago").
    # Publishing copies the snapshot back to the columns and clears both
    # fields atomically. Distinct from `is_published` (which controls
    # public visibility — a `Draft` visibility page has nothing to do
    # with this column).
    draft_json = db.Column(db.Text)
    draft_saved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class PageRevision(db.Model):
    """Append-only edit history for a Page. Every successful Save (whether
    draft or publish) writes a row here capturing the full page state at
    that moment — same shape as `Page.draft_json` (a JSON object keyed by
    column name). Lets the admin browse past states and Restore one back
    into the draft slot for review before re-publishing. Capped per page
    by `_trim_page_revisions()`; older entries fall off the tail."""

    __tablename__ = "page_revision"
    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(db.Integer, db.ForeignKey("page.id", ondelete="CASCADE"), nullable=False, index=True)
    # Which save produced this row — 'draft' (Save Draft) or 'publish'
    # (Save & Publish). Surfaced as a chip in the History modal so the
    # admin can scan past activity at a glance.
    action = db.Column(db.String(16), nullable=False)
    # Full page snapshot at save time. JSON object whose keys mirror
    # Page columns (title, slug, blocks_json, bg_*, pad_*, og_*, etc.).
    # Restore deserialises this back into `Page.draft_json` so the
    # admin can review before publishing.
    snapshot_json = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    # User who triggered the save (nullable in case the request slipped
    # through without an authenticated user — defensive).
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    page = db.relationship(
        "Page",
        backref=db.backref(
            "revisions",
            lazy="dynamic",
            cascade="all, delete-orphan",
            order_by="PageRevision.created_at.desc()",
        ),
    )
    user = db.relationship("User")


class Popup(db.Model):
    """Admin-authored modal popup rendered site-wide on the public
    frontend. Triggered by anchor-style ``#<name>`` selectors: any link
    with ``href="#newsletter"`` (or an element carrying
    ``data-popup="newsletter"``), and any page load / hashchange to the
    matching URL hash, opens the popup whose ``name`` is ``newsletter``.

    Body lives in ``blocks_json`` using the exact same schema as
    :class:`Page` — a JSON list of sections of typed blocks rendered
    through the shared ``_blocks.html`` macros — so the page-builder
    drag-and-drop editor and its block palette are reused verbatim. The
    remaining columns are the popup's own chrome: size, padding,
    background, overlay, position, per-device visibility, and trigger
    behaviour.
    """

    __tablename__ = "popup"
    id = db.Column(db.Integer, primary_key=True)
    # Trigger handle. Slugified to ``[a-z0-9-]`` and unique so a given
    # ``#hash`` maps to exactly one popup. This IS the selector — a popup
    # named "newsletter" opens from ``#newsletter``.
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    # Admin-facing label (list table, editor title, accessible name).
    title = db.Column(db.String(200), nullable=False)
    blocks_json = db.Column(db.Text)
    # Master on/off. Disabled popups are not emitted on the public site
    # (but editors can still preview them via the preview route).
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)

    # ── Sizing ──────────────────────────────────────────────────────
    width = db.Column(db.Integer, nullable=False, default=480)  # px
    # Viewport-relative cap so a wide popup still fits small screens.
    max_width_pct = db.Column(db.Integer, nullable=False, default=92)  # % of viewport
    # 'auto' grows to fit content (up to the viewport); 'fixed' pins the
    # panel to ``height`` px (content scrolls inside).
    height_mode = db.Column(db.String(16), nullable=False, default="auto")
    height = db.Column(db.Integer, nullable=False, default=420)  # px (fixed mode)
    padding = db.Column(db.Integer, nullable=False, default=32)  # px, inside the panel

    # ── Appearance ──────────────────────────────────────────────────
    bg_color = db.Column(db.String(16), nullable=False, default="#ffffff")
    # Optional dark-mode override; None = reuse the light value in dark.
    bg_color_dark = db.Column(db.String(16))
    border_radius = db.Column(db.Integer, nullable=False, default=16)  # px
    shadow = db.Column(db.String(8), nullable=False, default="xl")  # none|sm|md|lg|xl

    # ── Overlay (dimmed backdrop behind the panel) ──────────────────
    overlay_enabled = db.Column(db.Boolean, nullable=False, default=True)
    overlay_color = db.Column(db.String(16), nullable=False, default="#0f172a")
    overlay_opacity = db.Column(db.Integer, nullable=False, default=60)  # 0..100

    # ── Position within the viewport ────────────────────────────────
    position = db.Column(db.String(16), nullable=False, default="center")  # center|top|bottom

    # ── Responsiveness ──────────────────────────────────────────────
    show_desktop = db.Column(db.Boolean, nullable=False, default=True)
    show_mobile = db.Column(db.Boolean, nullable=False, default=True)
    # On phones, ignore ``width`` and fill the viewport (minus a small
    # gutter) so narrow screens get a comfortable, full-width sheet.
    mobile_full_width = db.Column(db.Boolean, nullable=False, default=True)

    # ── Behaviour ───────────────────────────────────────────────────
    close_on_overlay = db.Column(db.Boolean, nullable=False, default=True)
    show_close_button = db.Column(db.Boolean, nullable=False, default=True)
    # Optional: open automatically on page load (in addition to the
    # ``#name`` selector trigger), after ``auto_open_delay`` ms.
    auto_open = db.Column(db.Boolean, nullable=False, default=False)
    auto_open_delay = db.Column(db.Integer, nullable=False, default=0)  # ms

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def sections(self):
        """The popup's content as its list of sections, whether it was
        saved as one or as the builder's tree (app/builder/legacy.py).
        Unreadable content is an empty list, so "does this popup have
        content?" is just its truthiness."""
        from ..builder.legacy import sections_of

        return sections_of(self.blocks_json or "[]")

    @property
    def overlay_rgba(self):
        """``overlay_color`` + ``overlay_opacity`` as a CSS ``rgba(...)``
        string for the backdrop fill."""
        hexv = (self.overlay_color or "#0f172a").lstrip("#")
        if len(hexv) == 3:
            hexv = "".join(c * 2 for c in hexv)
        try:
            r, g, b = int(hexv[0:2], 16), int(hexv[2:4], 16), int(hexv[4:6], 16)
        except (ValueError, IndexError):
            r, g, b = 15, 23, 42
        opa = self.overlay_opacity if self.overlay_opacity is not None else 60
        a = max(0, min(100, opa)) / 100.0
        return f"rgba({r}, {g}, {b}, {a:.2f})"
