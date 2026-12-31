# SPDX-License-Identifier: AGPL-3.0-or-later
"""Site-wide settings: the SiteSetting singleton and the custom links of the
admin sidebar."""

from datetime import datetime

from ..login_bg import NEW_INSTALL as _LOGIN_NEW
from .base import db


class NavLink(db.Model):
    """Custom sidebar navigation link to an external URL."""

    __tablename__ = "nav_link"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    url = db.Column(db.String(1000), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class SiteSetting(db.Model):
    """Singleton: portal-wide branding/customization."""

    __tablename__ = "site_setting"
    id = db.Column(db.Integer, primary_key=True)
    footer_logo_filename = db.Column(db.String(500))
    footer_logo_url = db.Column(db.String(1000))
    footer_logo_width = db.Column(db.Integer, default=32)
    # Canonical public URL for this portal. Used by emails and any other
    # outbound message that needs an absolute link — without this set,
    # `url_for(..., _external=True)` falls back to whatever Host header
    # the request carried (often a Docker bridge IP). Stored without a
    # trailing slash; helpers in app/routes/site_settings.py normalize before use.
    site_url = db.Column(db.String(255))
    intergroup_enabled = db.Column(db.Boolean, nullable=False, default=False)
    # Umbrella "Intergroup" module: when on, the sidebar gets an Intergroup
    # subsection that surfaces the Intergroup Email page plus shortcuts to
    # the Intergroup Minutes and Intergroup Documents libraries. Independent
    # of ``intergroup_enabled`` (which still gates the Email page itself).
    intergroup_module_enabled = db.Column(db.Boolean, nullable=False, default=True)
    intergroup_module_required_role = db.Column(db.String(32), nullable=False, default="viewer")
    ig_intro = db.Column(db.Text)
    ig_webmail_url = db.Column(db.String(1000))
    ig_incoming_host = db.Column(db.String(255))
    ig_incoming_port = db.Column(db.String(16))
    ig_outgoing_host = db.Column(db.String(255))
    ig_outgoing_port = db.Column(db.String(16))
    ig_setup_notes = db.Column(db.Text)
    ig_learn_more_url = db.Column(db.String(1000))
    ig_page_title = db.Column(db.String(120))
    dash_show_stats = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_intergroup = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_meetings = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_libraries = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_files = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_pic = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_server_metrics = db.Column(db.Boolean, nullable=False, default=True)
    dash_order_json = db.Column(db.Text)  # JSON array of widget keys in display order
    pic_name = db.Column(db.String(200))
    pic_email = db.Column(db.String(255))
    pic_phone = db.Column(db.String(64))
    # What the fellowship calls this position ("Public Information and
    # Communications Chair"); empty means Public Information Chair.
    pic_title = db.Column(db.String(200))

    @property
    def pic_role_label(self):
        """The Public Information Chair's title as this fellowship uses it."""
        return (self.pic_title or "").strip() or "Public Information Chair"

    # Whom people ask about TS Pro, which may be someone else (help_contact.py).
    help_contact = db.Column(db.String(40))
    help_title = db.Column(db.String(200))
    help_name = db.Column(db.String(200))
    help_email = db.Column(db.String(255))
    help_phone = db.Column(db.String(64))

    zoom_tech_enabled = db.Column(db.Boolean, nullable=False, default=False)
    zoom_tech_title = db.Column(db.String(120))
    zoom_tech_content = db.Column(db.Text)
    zoom_tech_blocks_json = db.Column(db.Text)
    # The page's Markdown (app/zoom_tech_doc.py). The page is either
    # Markdown or blocks (``zoom_tech_format``, blank meaning whichever
    # is stored); the other version is kept, to go back to.
    zoom_tech_body = db.Column(db.Text)
    zoom_tech_format = db.Column(db.String(16))
    # The page's look (zoom_tech_doc.DESIGN): colors, fonts, sizes.
    zoom_tech_design_json = db.Column(db.Text)
    zoom_tech_template = db.Column(db.String(16), nullable=False, default="standard")
    # The alert bar every signed-in user sees (Settings > Alert bar): the
    # message (Markdown), its tone (info, success, warning, danger), where
    # it shows (a comma list of ALERT_PLACES keys), whether people can
    # close it, and when it stops (site-local, blank for until turned
    # off). ``alert_version`` goes up when the message changes or the bar
    # is turned on again, so a closed alert shows once more.
    alert_enabled = db.Column(db.Boolean, nullable=False, default=False)
    alert_message = db.Column(db.Text)
    alert_tone = db.Column(db.String(16), nullable=False, default="info")
    alert_places = db.Column(db.String(64), nullable=False, default="top")
    alert_dismissible = db.Column(db.Boolean, nullable=False, default=True)
    alert_until = db.Column(db.DateTime)
    alert_version = db.Column(db.Integer, nullable=False, default=0)
    # Optional details: with ``alert_details_enabled``, clicking the bar
    # opens a window with a title (blank for the tone's name) and the
    # details (Markdown) under the message.
    alert_details_enabled = db.Column(db.Boolean, nullable=False, default=False)
    alert_title = db.Column(db.String(200))
    alert_details = db.Column(db.Text)
    # When the alert was posted (site-local): set when the message changes
    # or the bar is turned on, unless the admin sets it; shown in the
    # details window with ``alert_show_posted``.
    alert_posted_at = db.Column(db.DateTime)
    alert_show_posted = db.Column(db.Boolean, nullable=False, default=False)
    # Announcements & Events module toggle. Default True so existing
    # installs don't lose data the moment the column is added.
    posts_enabled = db.Column(db.Boolean, nullable=False, default=True)
    # Per-module role gates. Each value is one of: viewer (any signed-in
    # user), editor (admin + editor), intergroup_member (admin +
    # intergroup_member), admin (admin only). Defaults preserve the
    # historical behavior — Posts admin-only, Intergroup/Zoom-Tech open
    # to all, Website reserved for admins.
    intergroup_required_role = db.Column(db.String(32), nullable=False, default="viewer")
    zoom_tech_required_role = db.Column(db.String(32), nullable=False, default="viewer")
    posts_required_role = db.Column(db.String(32), nullable=False, default="admin")
    frontend_module_required_role = db.Column(db.String(32), nullable=False, default="admin")
    # Sidebar ordering. Mode: auto-asc | auto-desc | manual. Auto modes
    # ignore the JSON and sort items alphabetically inside each section
    # (Main → External → Admin order is fixed). Manual mode reads
    # sidebar_order_json: {"sections": [...], "main": [...], "intergroup": [...]}.
    sidebar_sort_mode = db.Column(db.String(16), nullable=False, default="auto-asc")
    sidebar_order_json = db.Column(db.Text)
    smtp_host = db.Column(db.String(255))
    smtp_port = db.Column(db.Integer)
    smtp_username = db.Column(db.String(255))
    smtp_password_enc = db.Column(db.LargeBinary)
    smtp_from_email = db.Column(db.String(255))
    smtp_from_name = db.Column(db.String(200))
    smtp_security = db.Column(db.String(16), nullable=False, default="starttls")  # none|starttls|ssl
    # --- Outgoing mail transport selection ---
    # 'smtp' (default) sends directly via the smtp_* columns above.
    # 'relay' POSTs each message as JSON to a TSP email-relay container
    # over HTTPS (port 443 behind a reverse proxy) — for hosts like
    # DigitalOcean that block outbound SMTP ports (25/465/587). The
    # relay holds the real SMTP credentials; this app only needs the
    # relay base URL + a shared API key. The smtp_from_email /
    # smtp_from_name columns are reused for the From header in both
    # modes, so switching transports doesn't change the sender.
    mail_transport = db.Column(db.String(16), nullable=False, default="smtp")  # smtp|relay
    relay_url = db.Column(db.String(500))  # e.g. https://relay.example.com
    relay_api_key_enc = db.Column(db.LargeBinary)  # encrypted shared secret
    # Last relay connection-test outcome, shown as a status pill on the
    # Settings → Domain / Email tab. Written by /settings/relay-test
    # (a Bearer-auth GET to the relay's /api/health). relay_status is
    # 'ok' | 'fail' | None (never tested); relay_status_detail holds the
    # human-readable reason (the relay's error or our connection error)
    # so the pill can surface why a failed relay isn't working.
    relay_status = db.Column(db.String(16))  # ok|fail|None
    relay_status_detail = db.Column(db.String(500))
    relay_checked_at = db.Column(db.DateTime)
    # Who gets the email alerts (app/alerts.py): these, submission_to,
    # story_form_to, contact_form_to and recovery_contacts_to.
    access_request_to = db.Column(db.String(500))
    backup_alert_to = db.Column(db.String(500))
    storage_alert_to = db.Column(db.String(500))
    runbook_alert_to = db.Column(db.String(500))
    alerts_off = db.Column(db.Text)  # keys of the ones turned off, comma-separated
    # The email when storage is nearly full (app/storage_alert.py).
    storage_alert_enabled = db.Column(db.Boolean, nullable=False, default=True)
    storage_alert_sent = db.Column(db.String(64))  # disks already reported, comma-separated

    @property
    def website(self):
        """The public website that is on (app/websites/)."""
        from ..websites import of

        return of(self)

    @property
    def current_homepage_id(self):
        """The page id of the homepage of the website that is on."""
        return getattr(self, self.website.homepage_field)

    @current_homepage_id.setter
    def current_homepage_id(self, page_id):
        setattr(self, self.website.homepage_field, page_id)

    def mail_ready(self):
        """True when outgoing mail is configured for the active transport.

        Callers gate notification sends on this instead of checking
        ``smtp_host`` directly, so the API-relay transport (which has
        no local SMTP host) still sends. Both transports need a From
        address — without one the message has no usable sender."""
        if not self.smtp_from_email:
            return False
        if (self.mail_transport or "smtp") == "relay":
            return bool(self.relay_url)
        return bool(self.smtp_host)

    # Where to email new submissions made via the public /submissionform.
    # Comma-separated list, mirrors access_request_to. Falls back to
    # access_request_to when blank so installs that already configured
    # admin notifications get submissions for free.
    submission_to = db.Column(db.String(500))
    # Public submission form configuration. Settings live alongside
    # the recipient list above so the Forms admin page can read all
    # submission-form columns from one row. All admin-tunable copy
    # is admin-only — visitors only see what survives the renderer.
    submission_form_enabled = db.Column(db.Boolean, nullable=False, default=True)
    # Optional override of the form's field set. Same shape as
    # ``CustomForm.blocks_json`` (a JSON list of field dicts produced
    # by the field builder UI). When NULL, the form renders its
    # built-in default field set; when set, the saved blocks drive
    # what's shown on the public form. Each module's POST handler
    # uses name heuristics to map submitted values back into the
    # row's structured columns (see _match_module_field_names).
    submission_form_blocks_json = db.Column(db.Text)
    # Customizable public URL slug. When set, the form is served at
    # ``/<slug>`` (in addition to its canonical ``/submissionform``);
    # admin-facing URL surfaces (forms registry, nav-link picker,
    # CTAs) prefer the customized slug so the public site reads it
    # the way the admin wants. NULL keeps the form on its built-in
    # path only.
    submission_form_slug = db.Column(db.String(120))
    # Stories submission form gate — same shape as
    # ``submission_form_enabled`` for announcements/events. When off,
    # the public ``/storyform`` endpoint 404s and the stories-list
    # CTA hides itself. Heading / subheading / success message
    # columns mirror the events/announcements submission form so the
    # Forms admin can render a single settings page for both.
    story_form_enabled = db.Column(db.Boolean, nullable=False, default=True)
    story_form_heading = db.Column(db.String(200))
    story_form_subheading = db.Column(db.String(500))
    story_form_intro = db.Column(db.Text)
    story_form_success_message = db.Column(db.String(500))
    story_form_submit_label = db.Column(db.String(100))
    story_form_to = db.Column(db.String(500))
    # Per-field labels / help text. Each falls back to a baked
    # default at render time so a fresh install renders the form
    # exactly like the original "Story Submission Form" custom
    # form the user had built — admins only need to touch these
    # when they want to deviate. Wired up via the Story Form
    # settings page; persisted as plain text so editors aren't
    # locked into a structured editor.
    story_form_name_label = db.Column(db.String(120))
    story_form_email_label = db.Column(db.String(120))
    story_form_email_required = db.Column(db.Boolean, nullable=False, default=False)
    story_form_story_label = db.Column(db.String(120))
    story_form_story_placeholder = db.Column(db.String(200))
    story_form_file_label = db.Column(db.String(120))
    story_form_file_help = db.Column(db.Text)
    story_form_terms_label = db.Column(db.String(120))
    story_form_terms_intro = db.Column(db.String(200))
    story_form_terms_text = db.Column(db.Text)
    story_form_terms_checkbox_label = db.Column(db.String(200))
    story_form_blocks_json = db.Column(db.Text)
    story_form_slug = db.Column(db.String(120))
    submission_form_heading = db.Column(db.String(200))
    submission_form_subheading = db.Column(db.String(500))
    submission_form_modal_heading = db.Column(db.String(200))
    submission_form_intro = db.Column(db.Text)
    submission_form_success_message = db.Column(db.String(500))
    # 'both' | 'announcements' | 'events' — drives which type
    # checkboxes the form exposes. 'both' shows both checkboxes
    # (default); 'announcements' or 'events' restricts to a single
    # type and skips the picker.
    submission_form_allowed_types = db.Column(db.String(16), nullable=False, default="both")
    submission_form_submit_label = db.Column(db.String(100))
    # Public /submissionform layout — picked from SUBMISSION_FORM_TEMPLATES
    # in app.frontend. Mirrors the pattern other templated public pages
    # use (template key + width / padding knobs + a standalone dynbg
    # fallback). Per-template font / size / colour overrides live in the
    # shared frontend_template_settings_json bucket under "submission_form".
    frontend_submission_form_template = db.Column(db.String(64), nullable=False, default="classic")
    frontend_submission_form_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_submission_form_max_width = db.Column(db.Integer, nullable=False, default=720)
    frontend_submission_form_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_submission_form_bg_dynamic_key = db.Column(db.String(64))
    frontend_submission_form_bg_dynbg_config_json = db.Column(db.Text)
    # Sign-in screen. The defaults are what a new install shows, from
    # login_bg.NEW_INSTALL; _migrate_sqlite keeps its own for a column added
    # to an existing install, so those keep their look.
    # The login_particle_* columns are no longer used: the particles are gone.
    login_particle_effect = db.Column(db.String(32), nullable=False, default="off")
    login_particle_speed = db.Column(db.Integer, nullable=False, default=30)
    login_particle_size = db.Column(db.Integer, nullable=False, default=185)
    login_particle_color = db.Column(db.String(16))
    login_particle_opacity = db.Column(db.Integer, nullable=False, default=100)
    login_bg_color = db.Column(db.String(32))  # the solid color
    login_bg_colors = db.Column(db.Text)  # JSON array of hex codes: the old wave's, now only read
    login_transition_enabled = db.Column(db.Boolean, nullable=False, default=True)
    login_transition = db.Column(
        db.String(16), nullable=False, default=_LOGIN_NEW["login_transition"]
    )  # login_bg.TRANSITIONS
    # Login background type: login_bg.MODES. NULL or "wave" on an install
    # that hasn't saved the panel since; login_bg._saved_mode() reads those.
    login_bg_mode = db.Column(db.String(16), default=_LOGIN_NEW["login_bg_mode"])
    login_bg_gradient_json = db.Column(db.Text)  # CSS gradient: type, angle, position, colors
    login_bg_dynamic_key = db.Column(db.String(64), default=_LOGIN_NEW["login_bg_dynamic_key"])
    login_bg_dynbg_config_json = db.Column(db.Text, default=_LOGIN_NEW["login_bg_dynbg_config_json"])
    login_bg_image_filename = db.Column(db.String(500))  # an upload; also in the File Browser
    # Recolor the fellowship logo white or black with the panel's text:
    # off | light | dark | both (the theme modes it applies in).
    login_logo_adapt = db.Column(db.String(8), nullable=False, default=_LOGIN_NEW["login_logo_adapt"])
    turnstile_enabled = db.Column(db.Boolean, nullable=False, default=False)
    turnstile_site_key = db.Column(db.String(128))
    turnstile_secret_key_enc = db.Column(db.LargeBinary)
    # Backend (admin / /tspro) Open Graph metadata. When the public web
    # frontend module is enabled, these tags are emitted only on /tspro/*
    # URLs. Otherwise they apply site-wide.
    og_enabled = db.Column(db.Boolean, nullable=False, default=False)
    og_title = db.Column(db.String(200))
    og_description = db.Column(db.Text)
    og_image_filename = db.Column(db.String(500))
    # Frontend (public marketing site) Open Graph metadata. Independent of
    # the backend OG fields above so the link previews shown when /
    # /meeting/foo, /about, etc. are shared can differ from the previews
    # admins see when sharing /tspro URLs.
    frontend_og_enabled = db.Column(db.Boolean, nullable=False, default=False)
    frontend_og_title = db.Column(db.String(200))
    frontend_og_description = db.Column(db.Text)
    frontend_og_image_filename = db.Column(db.String(500))
    # Favicon for TS Pro admin (/tspro and the sign-in screen). When None,
    # the bundled static/img/favicon.png is used.
    favicon_filename = db.Column(db.String(500))
    # Frontend-specific favicon. Independent of the admin /tspro favicon.
    # When None, the bundled static/img/favicon.png fallback is used.
    frontend_favicon_filename = db.Column(db.String(500))
    # iOS / iPadOS "Add to Home Screen" icon + display name for the
    # admin /tspro pages. When the filename is None, the bundled
    # static/img/apple-touch-icon_tspro.png fallback is used. When the
    # name is None, the browser uses the page <title> instead.
    apple_touch_icon_filename = db.Column(db.String(500))
    apple_touch_icon_name = db.Column(db.String(100))
    # iOS / iPadOS "Add to Home Screen" icon + display name for the
    # public website. Independent of the admin equivalents above.
    frontend_apple_touch_icon_filename = db.Column(db.String(500))
    frontend_apple_touch_icon_name = db.Column(db.String(100))
    # Site-wide design overrides — JSON map of token_key → override
    # value. Layered on top of the active theme's defaults (see
    # app/design/theme_defaults.py). Empty / unset means use the theme's value.
    frontend_design_json = db.Column(db.Text)
    # Customizable public 404. Headline, subheadline, optional uploaded
    # illustration, and a CTA button label + URL. All optional —
    # sensible defaults are emitted by the public template when blank.
    frontend_404_heading = db.Column(db.String(200))
    frontend_404_subheading = db.Column(db.Text)
    frontend_404_cta_label = db.Column(db.String(120))
    frontend_404_cta_url = db.Column(db.String(500))
    frontend_404_image_filename = db.Column(db.String(500))
    # What the 404 page shows beyond its text (Website → 404 page).
    frontend_404_show_sub = db.Column(db.Boolean, nullable=False, default=True)
    frontend_404_show_art = db.Column(db.Boolean, nullable=False, default=True)
    frontend_404_show_home = db.Column(db.Boolean, nullable=False, default=True)
    # Public-facing website
    # Module gate: when False, hides the website admin from the sidebar entirely,
    # blocks the admin editor routes, and the public homepage won't serve.
    frontend_module_enabled = db.Column(db.Boolean, nullable=False, default=True)
    # Which website the public side is: "fellowship" (the Fellowship website)
    # or one that a module adds (app/websites/). One column, so only one of
    # them can ever be on; frontend_module_enabled turns it on or off.
    site_kind = db.Column(db.String(16), nullable=False, default="fellowship")
    # The page that covers the public site during maintenance
    # (app/maintenance.py). Not frontend_*, so frontend sync never copies it.
    maintenance_on = db.Column(db.Boolean, nullable=False, default=False)
    maintenance_json = db.Column(db.Text)
    # Built-in MCP server (Website → Agent access): off until an admin
    # turns it on. Not a frontend_* column, so frontend sync never copies it.
    mcp_enabled = db.Column(db.Boolean, nullable=False, default=False)
    # Which Page renders at the public `/` root. Nullable for the brief
    # window between column add and the auto-seed running; in normal
    # operation always points at a Page row. The Pages admin surfaces a
    # "Make Homepage" action that writes this column, and the sidebar's
    # "Homepage" link routes to that page's edit screen.
    homepage_page_id = db.Column(
        db.Integer, db.ForeignKey("page.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Public visibility: when False (but module is enabled), signed-in editors
    # and admins can still preview while the public root redirects to login.
    frontend_enabled = db.Column(db.Boolean, nullable=False, default=False)
    # ── Cookie & privacy compliance (managed from Website → Privacy & cookies) ──
    # Module gate. When False, no banner is rendered and the public site
    # behaves as it did before the feature existed.
    cookie_compliance_enabled = db.Column(db.Boolean, nullable=False, default=False)
    # Prompt behaviour. Trade-off ladder:
    #   notice  — informational banner ("we use cookies"), one button to dismiss
    #   consent — opt-in by default (Accept / Reject non-essential) with an
    #             explicit choice required before the banner disappears
    #   strict  — opt-in, AND non-essential cookies are blocked entirely until
    #             accept is clicked. Closest to GDPR Article 7 (informed,
    #             unambiguous, freely-given consent)
    cookie_compliance_mode = db.Column(db.String(16), nullable=False, default="notice")
    # When True, the server uses Accept-Language + CDN country headers to
    # auto-pick a mode per visitor — EU/UK → strict, California (where
    # detectable) → consent, else → the configured `cookie_compliance_mode`.
    # The admin's choice is the floor: auto can only escalate, never relax.
    cookie_compliance_auto_region = db.Column(db.Boolean, nullable=False, default=True)
    # Banner copy. Defaults filled in at first load so admins see a sensible
    # banner immediately even before they customise.
    cookie_compliance_title = db.Column(db.String(200))
    cookie_compliance_body = db.Column(db.Text)
    cookie_compliance_accept_label = db.Column(db.String(60))
    cookie_compliance_reject_label = db.Column(db.String(60))
    cookie_compliance_more_label = db.Column(db.String(60))
    # Where the banner anchors on screen. Values: bottom-bar (full-width
    # strip), bottom-left, bottom-right, modal (centered backdrop).
    cookie_compliance_position = db.Column(db.String(16), nullable=False, default="bottom-bar")
    # Privacy policy link. Either an internal Page (preferred — admin can
    # generate one with a click) or an external URL. Both nullable; the
    # banner just hides the "More info" link when neither is set.
    cookie_compliance_policy_page_id = db.Column(
        db.Integer, db.ForeignKey("page.id", ondelete="SET NULL"), nullable=True, index=True
    )
    cookie_compliance_policy_external_url = db.Column(db.String(500))
    # How long a remembered choice survives in the visitor's browser
    # before they're prompted again. Default 365 days — long enough to
    # respect their answer without violating common practice (most
    # jurisdictions recommend re-prompting at least once a year).
    cookie_compliance_remember_days = db.Column(db.Integer, nullable=False, default=365)
    # ── Frontend asset caching (managed from Website → Caching) ──
    # Master switch. When on, image/static responses get long-lived
    # public Cache-Control so returning visitors serve them straight from
    # the browser/Cloudflare cache instead of re-downloading every visit.
    # Freshness is handled by a cache-bust token (?v=) appended to asset
    # URLs — see app/imgcache.py — so changes still appear immediately.
    media_cache_enabled = db.Column(db.Boolean, nullable=False, default=True)
    # max-age (seconds) for images. Default 7 days.
    media_cache_max_age = db.Column(db.Integer, nullable=False, default=604800)
    # Add `immutable` to image responses (skip revalidation entirely until
    # the URL token changes). Safe because every cached image URL carries
    # the bust token.
    media_cache_immutable = db.Column(db.Boolean, nullable=False, default=True)
    # Also long-cache /static CSS/JS/font assets. These are busted by the
    # app build-id (changes on every deploy), so it's always safe.
    media_cache_static_assets = db.Column(db.Boolean, nullable=False, default=True)
    # max-age (seconds) for /static assets. Default 30 days.
    media_cache_static_max_age = db.Column(db.Integer, nullable=False, default=2592000)
    # Auto-advance the bust token whenever an image is uploaded/replaced so
    # visitors pick up the change without waiting for the cache to expire.
    media_cache_autobump = db.Column(db.Boolean, nullable=False, default=True)
    # Monotonic cache-bust counter. Appended as ?v= to image URLs; bumped
    # on image change (when autobump on) and by the "Clear cache" button.
    media_cache_version = db.Column(db.Integer, nullable=False, default=1)
    # When the admin last cleared the cache (manual bump). Display only.
    media_cache_cleared_at = db.Column(db.DateTime)
    frontend_title = db.Column(db.String(200))
    frontend_tagline = db.Column(db.String(500))
    frontend_tagline_enabled = db.Column(db.Boolean, nullable=False, default=True)
    frontend_hero_heading = db.Column(db.String(200))
    frontend_hero_subheading = db.Column(db.String(500))
    # Hero heading typography
    frontend_hero_heading_font = db.Column(
        db.String(32), nullable=False, default="fraunces"
    )  # 'fraunces' | 'inter'
    frontend_hero_heading_size = db.Column(db.Integer, nullable=False, default=100)  # percent of default
    frontend_hero_heading_grad_start = db.Column(db.String(16))  # hex; None = theme default
    frontend_hero_heading_grad_end = db.Column(db.String(16))
    # Hero subheading typography — independent of the heading so admins
    # can mix-and-match (e.g. serif heading + sans-serif subheading,
    # different sizes, different colours). Subheading uses a single
    # solid colour rather than a gradient since the body of the
    # subheading is usually short enough that a gradient looks busy.
    # Defaults preserve the legacy look (Inter, 100%, theme muted).
    frontend_hero_subheading_font = db.Column(
        db.String(32), nullable=False, default="inter"
    )  # 'fraunces' | 'inter'
    frontend_hero_subheading_size = db.Column(db.Integer, nullable=False, default=100)  # percent of default
    frontend_hero_subheading_color = db.Column(db.String(16))  # hex; None = theme default
    # When on, heading + subheading colors auto-derive from the chosen
    # background's lightness so text stays readable on dark or light bgs.
    frontend_hero_text_dynamic = db.Column(db.Boolean, nullable=False, default=False)
    # Hero background generator
    frontend_hero_bg_style = db.Column(
        db.String(16), nullable=False, default="frosty"
    )  # frosty | solid | gradient | image
    frontend_hero_bg_color = db.Column(db.String(16))  # solid color, or gradient start
    frontend_hero_bg_color_2 = db.Column(db.String(16))  # gradient end
    frontend_hero_bg_gradient_angle = db.Column(db.Integer, nullable=False, default=180)
    frontend_hero_bg_hue = db.Column(db.Integer, nullable=False, default=225)  # frosty primary hue
    frontend_hero_bg_hue_2 = db.Column(db.Integer, nullable=False, default=170)  # frosty accent hue
    frontend_hero_bg_blur = db.Column(db.Integer, nullable=False, default=80)  # frosty blob blur px
    frontend_hero_bg_opacity = db.Column(db.Integer, nullable=False, default=45)  # 0-100 (frosty)
    frontend_hero_bg_randomize = db.Column(db.Boolean, nullable=False, default=False)
    frontend_hero_bg_image_filename = db.Column(db.String(500))
    frontend_hero_bg_image_mode = db.Column(db.String(16), nullable=False, default="cover")  # cover | tile
    frontend_hero_bg_image_scale = db.Column(db.Integer, nullable=False, default=100)  # percent
    # Video bg: muted, autoplay, object-fit: cover (no letterboxing).
    # Optional dynamic-background catalog key for the hero. When set
    # (and `frontend_hero_bg_style == 'dynamic'`), the hero renders the
    # matching `app/dynbg/catalog.py` preset behind the heading + CTA. Stored
    # separately from the bg-style picker so the admin can flip back
    # and forth between dynamic and the other modes without losing
    # their preset selection.
    frontend_hero_bg_dynamic_key = db.Column(db.String(64))
    frontend_hero_bg_video_filename = db.Column(db.String(500))
    frontend_hero_bg_video_mode = db.Column(db.String(16), nullable=False, default="loop")  # loop | bounce
    frontend_hero_bg_video_speed = db.Column(
        db.Integer, nullable=False, default=100
    )  # percent (50/100/150/200/300)
    # Sinewave: JSON-encoded list of 1–4 hex colors painted as an animated
    # multi-color gradient (same generator as the login screen background).
    frontend_hero_sinewave_colors = db.Column(db.Text)
    # Particle overlay (optional, layers on top of any bg style)
    frontend_hero_particle_enabled = db.Column(db.Boolean, nullable=False, default=False)
    frontend_hero_particle_effect = db.Column(db.String(32), nullable=False, default="stars")
    frontend_hero_particle_speed = db.Column(db.Integer, nullable=False, default=100)
    frontend_hero_particle_size = db.Column(db.Integer, nullable=False, default=100)
    # Vertical height of the hero block, in vh. 0 means "auto" — fall
    # back to the existing padding-derived height so installs that
    # never visit the field keep their current look. Two columns so
    # the admin can dial desktop and mobile separately (a single shared
    # value makes it hard to keep a tall poster-hero on desktop AND a
    # phone-friendly compact hero on mobile).
    frontend_hero_height_vh_desktop = db.Column(db.Integer, nullable=False, default=0)
    frontend_hero_height_vh_mobile = db.Column(db.Integer, nullable=False, default=0)
    frontend_about_heading = db.Column(db.String(200))
    frontend_about_body = db.Column(db.Text)
    frontend_contact_heading = db.Column(db.String(200))
    frontend_contact_body = db.Column(db.Text)
    frontend_footer_text = db.Column(db.Text)
    # Header layout
    frontend_header_width_mode = db.Column(
        db.String(16), nullable=False, default="site"
    )  # 'site' | 'boxed' | 'full' (app/widths.py)
    frontend_header_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_header_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_header_height = db.Column(db.Integer, nullable=False, default=72)
    frontend_header_template = db.Column(db.String(64), nullable=False, default="classic")
    frontend_footer_template = db.Column(db.String(64), nullable=False, default="classic")
    frontend_homepage_template = db.Column(db.String(64), nullable=False, default="classic")
    frontend_megamenu_template = db.Column(db.String(64), nullable=False, default="recovery-blue")
    # Reusable templates for entity-detail pages. Unlike layouts (which are
    # tied to a specific page slug), these apply to every meeting / every
    # event detail page rendered from dynamic content. Pickers live on the
    # admin's "Templates" page.
    frontend_meeting_template = db.Column(db.String(64), nullable=False, default="classic")
    # Picks the layout for the public /meetings list page (filter sidebar
    # vs directory toolbar vs week-grid). See MEETINGS_LIST_TEMPLATES in
    # app/frontend/layouts.py for the catalog.
    frontend_meetings_list_template = db.Column(db.String(64), nullable=False, default="sidebar")
    # Picks the layout for the public /events list page (cards / calendar
    # / timeline / magazine). See EVENTS_LIST_TEMPLATES.
    frontend_events_list_template = db.Column(db.String(64), nullable=False, default="cards")
    frontend_events_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_events_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_events_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_events_list_heading = db.Column(db.String(200))
    frontend_events_list_subheading = db.Column(db.String(500))
    # Picks the layout for the public /announcements page. See
    # ANNOUNCEMENTS_LIST_TEMPLATES in app/frontend/layouts.py for the catalog.
    frontend_announcements_list_template = db.Column(db.String(64), nullable=False, default="omni")
    frontend_announcements_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_announcements_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_announcements_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_announcements_list_heading = db.Column(db.String(200))
    frontend_announcements_list_subheading = db.Column(db.String(500))
    # Custom URL for the "Submit" pill next to the Archive pill on the
    # public /announcements page. NULL = link to the built-in
    # submission form (the pill hides when that form is disabled).
    frontend_announcements_list_submit_url = db.Column(db.String(500))
    # Archive (/archive) — layout picker + pagination strategy + initial
    # page size for the unified past-events + archived-announcements list.
    # `frontend_archive_template` chooses one of ARCHIVE_TEMPLATES
    # (year-sidebar / timeline / compact-list / magazine). Pagination
    # mode is 'infinite' (load next page_size cards on scroll-to-end) or
    # 'numbered' (page_size at a time with bottom-of-list page links).
    frontend_archive_template = db.Column(db.String(64), nullable=False, default="year-sidebar")
    frontend_archive_pagination_mode = db.Column(db.String(16), nullable=False, default="infinite")
    frontend_archive_page_size = db.Column(db.Integer, nullable=False, default=20)
    frontend_archive_bg_dynamic_key = db.Column(db.String(64))
    frontend_archive_bg_dynbg_config_json = db.Column(db.Text)
    # Fellowships Index (/fellowships) — public list of peer recovery
    # fellowships the admin curates from Settings → Global. Mirrors the
    # archive / library list shape: layout picker, container width
    # controls, optional heading + subheading, dynbg, and a default
    # client-side sort mode (name-asc / name-desc / country-asc).
    frontend_fellowships_enabled = db.Column(db.Boolean, nullable=False, default=False)
    frontend_fellowships_list_template = db.Column(db.String(64), nullable=False, default="sidebar")
    frontend_fellowships_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_fellowships_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_fellowships_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_fellowships_list_heading = db.Column(db.String(200))
    frontend_fellowships_list_subheading = db.Column(db.String(500))
    frontend_fellowships_list_sort_mode = db.Column(db.String(32), nullable=False, default="name-asc")
    frontend_fellowships_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_fellowships_list_bg_dynbg_config_json = db.Column(db.Text)
    # Stories module — recovery-story long-form posts at /stories and
    # /stories/<slug>. Toggle hides the admin entry + 404s the public
    # routes; required role gates who in the admin area can create /
    # edit them. List + detail templates pick the public layout.
    stories_enabled = db.Column(db.Boolean, nullable=False, default=False)
    stories_required_role = db.Column(db.String(32), nullable=False, default="admin")
    # Trusted Servants Email List — admin-managed contact roster + blast
    # email surface. The dashboard widget invites signed-in users to add
    # themselves; admins manage the roster and send updates from the
    # /email-list page. Disabled by default so existing installs
    # don't surface a new sidebar entry without an admin opting in.
    trusted_servants_enabled = db.Column(db.Boolean, nullable=False, default=False)
    trusted_servants_required_role = db.Column(db.String(32), nullable=False, default="admin")
    frontend_stories_list_template = db.Column(db.String(64), nullable=False, default="paper-stack")
    frontend_stories_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_stories_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_stories_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_stories_list_heading = db.Column(db.String(200))
    frontend_stories_list_subheading = db.Column(db.String(500))
    # Optional "Submit a story" CTA on the public stories-list page.
    # ``_form`` is an identifier resolved to a URL at render time:
    #   "" / NULL     → no button shown (default)
    #   "submission"  → registry form, /submissionform
    #   "contact"     → registry form, /contact
    #   "custom:<id>" → CustomForm row, URL is /<slug> resolved live
    # Stored as id (not URL) so slug renames on the CustomForm don't
    # silently break the link. ``_label`` is the visible button text;
    # defaults to "Share your story" in the public render when null.
    frontend_stories_list_submit_form = db.Column(db.String(64))
    frontend_stories_list_submit_label = db.Column(db.String(100))
    frontend_story_template = db.Column(db.String(64), nullable=False, default="paper")
    # Blog module — long-form editorial posts at /blog and /blog/<slug>.
    # Same module-toggle + required-role plumbing as Stories. List +
    # detail templates pick the public layout. Categories and tags
    # power per-blog filtering on the page-block so a single posts
    # table can serve many distinct frontend "blogs" (one per group
    # or committee).
    blog_enabled = db.Column(db.Boolean, nullable=False, default=False)
    runbook_enabled = db.Column(db.Boolean, nullable=False, default=False)  # admins only, always
    runbook_seeded = db.Column(db.Boolean, nullable=False, default=False)  # has had its first procedures
    blog_required_role = db.Column(db.String(32), nullable=False, default="admin")
    frontend_blog_list_template = db.Column(db.String(64), nullable=False, default="magazine")
    frontend_blog_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_blog_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_blog_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_blog_list_heading = db.Column(db.String(200))
    frontend_blog_list_subheading = db.Column(db.String(500))
    frontend_blog_post_template = db.Column(db.String(64), nullable=False, default="modern")
    # Container width controls for the blog detail page (`/blog/<slug>`).
    # Same shape as the blog-list controls above: `boxed` caps the
    # content at `max_width` pixels and centres it with viewport-%
    # gutters; `full` lets the content span the viewport. Defaults
    # match the list page so the two read as a pair.
    frontend_blog_post_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_blog_post_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_blog_post_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    frontend_blog_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_blog_list_bg_dynbg_config_json = db.Column(db.Text)
    frontend_blog_post_bg_dynamic_key = db.Column(db.String(64))
    frontend_blog_post_bg_dynbg_config_json = db.Column(db.Text)
    # Printlist (/printlist) — printable schedule. Subheading sits under
    # the page title; website appears in the header band; page_size
    # drives both the @page CSS rule and the on-screen paper aspect.
    frontend_printlist_subheading = db.Column(db.String(500))
    frontend_printlist_website = db.Column(db.String(200))
    frontend_printlist_page_size = db.Column(db.String(16), nullable=False, default="letter")
    # Literature Library (/library) — public-facing index of every
    # public-marked Library + its public-marked items. Single layout
    # today; the column gives the picker a place to land if a second
    # layout is added later.
    frontend_literature_library_template = db.Column(db.String(64), nullable=False, default="classic")
    # Container width for the /meetings page: 'boxed' uses the max-width
    # below to cap the content column; 'full' spans the viewport with the
    # padding % below applied to each side as `Nvw` gutters.
    frontend_meetings_list_width_mode = db.Column(db.String(16), nullable=False, default="site")
    frontend_meetings_list_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_meetings_list_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    # Customisable title + subheading for the public /meetings page;
    # rendered above the filter rail on every layout. Empty defaults
    # fall back to the layout-supplied copy in the templates.
    frontend_meetings_list_heading = db.Column(db.String(200))
    frontend_meetings_list_subheading = db.Column(db.String(500))
    # Per-section dynamic-background keys. Each is an optional reference
    # into app/dynbg/catalog.py CATALOG; None = no dynamic backdrop. Stored as
    # flat columns (rather than via the per-template settings JSON
    # bucket) because each list/index page renders one layout at a time
    # and the dynbg should follow the page, not the layout variant.
    frontend_meetings_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_events_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_announcements_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_stories_list_bg_dynamic_key = db.Column(db.String(64))
    frontend_story_bg_dynamic_key = db.Column(db.String(64))
    frontend_literature_library_bg_dynamic_key = db.Column(db.String(64))
    frontend_printlist_bg_dynamic_key = db.Column(db.String(64))
    # ── Site Index — auto-populated /siteindex page that lists every
    #     public page (custom Pages + Meetings + Events + Announcements
    #     + Stories + Library items). Each section is independently
    #     toggleable so a fellowship that doesn't use Stories can hide
    #     that group without touching the module flag. Sort mode is
    #     'grouped' (sections by type, alphabetical within) or 'alpha'
    #     (single A-Z list, no grouping).
    frontend_site_index_enabled = db.Column(db.Boolean, nullable=False, default=False)
    frontend_site_index_template = db.Column(db.String(64), nullable=False, default="grouped")
    frontend_site_index_heading = db.Column(db.String(200))
    frontend_site_index_subheading = db.Column(db.String(500))
    frontend_site_index_sort_mode = db.Column(db.String(32), nullable=False, default="grouped")
    frontend_site_index_show_pages = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_show_meetings = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_show_events = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_show_announcements = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_show_stories = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_show_library = db.Column(db.Boolean, nullable=False, default=True)
    frontend_site_index_bg_dynamic_key = db.Column(db.String(64))
    frontend_site_index_bg_dynbg_config_json = db.Column(db.Text)
    # Sibling JSON config for each of the dynbg keys above (overlay +
    # custom colours). Same shape as Page.bg_dynbg_config_json.
    frontend_meetings_list_bg_dynbg_config_json = db.Column(db.Text)
    frontend_events_list_bg_dynbg_config_json = db.Column(db.Text)
    frontend_announcements_list_bg_dynbg_config_json = db.Column(db.Text)
    frontend_stories_list_bg_dynbg_config_json = db.Column(db.Text)
    frontend_story_bg_dynbg_config_json = db.Column(db.Text)
    frontend_literature_library_bg_dynbg_config_json = db.Column(db.Text)
    frontend_printlist_bg_dynbg_config_json = db.Column(db.Text)
    frontend_hero_bg_dynbg_config_json = db.Column(db.Text)
    # "Pro Tips" FAQ-style section rendered at the bottom of /meetings.
    # JSON blob with: enabled, heading, subheading, icon, icon_color,
    # bg_color, items[]. NULL = use defaults from
    # `MEETINGS_LIST_PROTIPS_DEFAULTS` in app/frontend/layouts.py.
    frontend_meetings_list_protips_json = db.Column(db.Text)
    # Admin-curated custom links rendered in the Sidebar template's
    # day-filter rail (below the days, under a divider). JSON list of
    # {label, url, link_type: "internal"|"external", open_in_new_tab}.
    # NULL / empty = no extra links. Resolved by
    # `meetings_list_sidebar_links_resolved()` in app/frontend/layouts.py.
    frontend_meetings_list_sidebar_links_json = db.Column(db.Text)
    frontend_event_template = db.Column(db.String(64), nullable=False, default="classic")
    # Per-template appearance overrides. JSON dict keyed by content type +
    # template key, e.g. {"meeting": {"card_stack": {"bg": "#fff", ...}}}.
    # Each leaf dict allows: bg (hex), heading_font (font key), body_font
    # (font key), heading_size (int %), body_size (int %).
    frontend_template_settings_json = db.Column(db.Text)
    # Global visual theme — applies to every section. The per-section
    # template_* fields above act as overrides when the user picks a layout
    # different from the active theme on a specific page.
    frontend_theme = db.Column(db.String(64), nullable=False, default="classic")
    # Per-theme saved state. JSON map of theme_key -> snapshot of the
    # theme-stateful SiteSetting fields (design tokens, fonts, default mode,
    # per-template settings, mega-menu colours). On theme switch the outgoing
    # theme's state is snapshotted here and the incoming theme's saved state
    # restored, so returning to a theme brings back how it was left. The
    # theme switcher modal exposes Reset-to-default and Return-to-last-state.
    frontend_theme_states_json = db.Column(db.Text)
    # Default appearance mode for first-time visitors: 'light', 'dark',
    # or 'system' (follows the visitor's OS preference). A returning
    # visitor's localStorage choice always wins over this default.
    frontend_default_theme = db.Column(db.String(16), nullable=False, default="system")
    # The look of the emails while the Fellowship website is on: a theme key,
    # "standard", or empty to follow the theme (app/email_styles.py).
    frontend_email_style = db.Column(db.String(64))
    # Footer container dimensions — mirrors header_width_mode pattern.
    frontend_footer_width_mode = db.Column(
        db.String(16), nullable=False, default="site"
    )  # 'site' | 'boxed' | 'full' (app/widths.py)
    frontend_footer_max_width = db.Column(db.Integer, nullable=False, default=1160)
    frontend_footer_padding_pct = db.Column(db.Integer, nullable=False, default=5)
    # Structured footer content. JSON-encoded dict of:
    #   {brand: {show: bool, show_logo: bool, tagline: str},
    #    columns: [{title, links: [{label, url, open_in_new_tab}]}],
    #    social:  [{icon, label, url}],   // small icon row
    #    secondary_nav: [{label, url}],   // optional bottom-row legal links
    #    copyright: str}                   // markdown supported
    frontend_footer_blocks_json = db.Column(db.Text)
    # Brand-block custom logo for the public footer. The brand block can
    # use either the header logo (`frontend_logo_filename`) or this
    # dedicated custom logo, toggled via the brand-block's `logo_source`
    # field stored inside `frontend_footer_blocks_json`.
    frontend_brand_logo_filename = db.Column(db.String(500))
    # Footer background mode. 'dark' (default) → footer always renders
    # against the dark palette regardless of the page-level light/dark
    # theme. 'light' → footer follows the page theme (light when page is
    # in light mode, dark when page is in dark mode). Picked from the
    # Footer admin's Background section.
    frontend_footer_bg_mode = db.Column(db.String(16), nullable=False, default="dark")
    # Minimum footer height in vh — admin-tunable so the footer can be a
    # punchy full-bleed band (e.g. 50vh) or stay tight to its content
    # (default 0 = no min-height; just whatever the content needs).
    frontend_footer_min_height_vh = db.Column(db.Integer, nullable=False, default=0)
    # Footer text scaling (50-200%) — desktop-first; child rules use
    # `em` so descendants automatically inherit the scaled base size.
    # Mobile media queries cap how high the scale can climb so a
    # 200% desktop setting doesn't blow out a phone viewport.
    frontend_footer_font_scale = db.Column(db.Integer, nullable=False, default=100)
    # Per-section font overrides. JSON dict like
    # {"display": "fraunces", "heading": "inter", "body": "inter"}.
    # Empty / missing keys fall back to the active theme's defaults.
    frontend_fonts_json = db.Column(db.Text)
    # Per-block content for the homepage builder. JSON-encoded dict:
    # { "features": [{icon,title,body}], "cta": {...}, "stats": [...],
    #   "testimonials": [...], "faq": [...], "quick_links": [...] }
    # Each block partial reads its own key with sensible defaults if blank.
    frontend_blocks_json = db.Column(db.Text)
    # The page builder's own settings (app/builder/host.py): a JSON object
    # holding its design presets and global styles by name.
    builder_settings_json = db.Column(db.Text)
    # The site header and footer made in the page builder (app/builder/
    # site_parts.py): on when *_builder is set, drawn from the tree (JSON,
    # the builder's) in place of the theme's header or the chosen footer
    # layout. The tree stays when switched off, to switch back to.
    frontend_header_builder = db.Column(db.Boolean, nullable=False, default=False)
    frontend_header_tree_json = db.Column(db.Text)
    frontend_footer_builder = db.Column(db.Boolean, nullable=False, default=False)
    frontend_footer_tree_json = db.Column(db.Text)
    # Mega menu appearance
    frontend_mega_bg_color = db.Column(db.String(16), nullable=False, default="#0B5CFF")
    frontend_mega_text_color = db.Column(db.String(16), nullable=False, default="#ffffff")
    frontend_mega_radius_bl = db.Column(db.Integer, nullable=False, default=18)
    frontend_mega_radius_br = db.Column(db.Integer, nullable=False, default=18)
    # Optional dynamic background for the mega-menu panel (same dynbg system as
    # the hero / pages). When a key is set, the panel renders the animated
    # backdrop behind its links and the solid bg-colour above steps aside.
    frontend_mega_bg_dynamic_key = db.Column(db.String(64))
    frontend_mega_bg_dynbg_config_json = db.Column(db.Text)
    # Render the mega-menu dynamic background in its dark variant even when the
    # site is in light mode (so a dark panel sits behind light mega-menu text).
    frontend_mega_bg_dynbg_dark = db.Column(db.Boolean, nullable=False, default=False)
    # Independent dark-mode mega-menu colours. When unset, the renderer falls
    # back to a sensible dark surface + the auto dark_variant of the light text.
    frontend_mega_bg_color_dark = db.Column(db.String(16))
    frontend_mega_text_color_dark = db.Column(db.String(16))
    # Blend between the solid background colour (0) and the dynamic background
    # (100). Implemented as the dynbg layer's opacity over the solid colour, so
    # the admin can dial the effect from "just the colour" to "just the dynbg".
    frontend_mega_bg_dynbg_blend = db.Column(db.Integer, nullable=False, default=100)
    # Staggered reveal animation when the mega menu opens (titles/links/buttons
    # fade in one after the other with a small slide + rotate).
    frontend_megamenu_animate = db.Column(db.Boolean, nullable=False, default=True)
    # Duration of each block's reveal animation, in milliseconds.
    frontend_megamenu_animate_ms = db.Column(db.Integer, nullable=False, default=320)
    # Panel-level fade-in when the menu opens on hover. Independent
    # from the staggered link reveal above — admins can pair a
    # snappy panel show with a slow link stagger, or vice versa.
    # When False, the panel snaps in/out without a transition.
    frontend_megamenu_panel_fade = db.Column(db.Boolean, nullable=False, default=True)
    # Duration of the panel's opacity + slide-in transition, in
    # milliseconds. Reads through `--fe-mm-fade-ms` on the panel.
    frontend_megamenu_panel_fade_ms = db.Column(db.Integer, nullable=False, default=180)
    # Mobile-only overrides (apply under the @media (max-width: 720px)
    # breakpoint the rest of the megamenu styling uses). The animate
    # toggle lets admins suppress the staggered-link entrance on phones
    # where the choreography reads as jitter; the two _ms columns
    # carry independent speeds for the panel fade and link stagger so
    # the desktop tuning stays untouched. NULL on either _ms column
    # would fall through to the desktop value; storing NOT NULL +
    # default keeps the renderer logic simple.
    frontend_megamenu_animate_mobile = db.Column(db.Boolean, nullable=False, default=True)
    frontend_megamenu_animate_mobile_ms = db.Column(db.Integer, nullable=False, default=320)
    frontend_megamenu_panel_fade_mobile_ms = db.Column(db.Integer, nullable=False, default=180)
    # Optional size overrides for the mega-menu block-title heading and
    # the link rows below it, expressed as integer percentages where
    # 100 = the theme's baked default. Sliders run 50 – 200 (half-size
    # to double-size) with 100 in the middle. Nullable: when unset (or
    # set to exactly 100) the CSS falls back to each theme's baked
    # base — Recovery Blue's 2 rem heading + 1.2 rem link, Classic's
    # 0.875 rem heading + 0.9375 rem link — multiplied by 1.
    frontend_megamenu_heading_size = db.Column(db.Integer)
    frontend_megamenu_subheading_size = db.Column(db.Integer)
    frontend_logo_filename = db.Column(db.String(500))
    frontend_logo_width = db.Column(db.Integer, nullable=False, default=40)
    # Utility bar (above header). Sits at the very top of every public
    # page. ``utility_bar_left_json`` / ``utility_bar_right_json`` each
    # hold an ordered list of items: {kind: 'link'|'button'|'text'|'icon',
    # label, url, icon, open_in_new_tab}. Kind 'icon' renders just the
    # icon glyph; 'text' is plain text; 'link' is a styled anchor; and
    # 'button' is a pill button. ``utility_bar_enabled`` is a hard
    # off-switch — when False the bar is hidden site-wide regardless of
    # other settings. ``utility_bar_live_meetings`` toggles the centre
    # live-meeting badge — when a hybrid/online meeting is currently
    # running, the bar turns yellow and surfaces a Join button.
    utility_bar_enabled = db.Column(db.Boolean, nullable=False, default=True)
    utility_bar_bg_color = db.Column(db.String(16))
    utility_bar_text_color = db.Column(db.String(16))
    # Dark-mode pair of the two above (Design → Header). Empty = the
    # light color in both modes, as before these existed.
    utility_bar_bg_color_dark = db.Column(db.String(16))
    utility_bar_text_color_dark = db.Column(db.String(16))
    utility_bar_left_json = db.Column(db.Text)
    utility_bar_right_json = db.Column(db.Text)
    utility_bar_live_meetings = db.Column(db.Boolean, nullable=False, default=False)
    # Which item shows by default on mobile when the bar collapses to a
    # horizontal swipe strip. Format: "<side>:<index>" where side is
    # 'left' or 'right' and index is 0-based within that side's list
    # (e.g. 'right:0' for the first right-side item). Empty string =
    # let the renderer default to the first available item. When the
    # live-meeting bar is showing it always pins to the top of the
    # mobile bar regardless of this setting.
    utility_bar_mobile_default = db.Column(db.String(32))
    # Under-header alert bar
    header_alert_enabled = db.Column(db.Boolean, nullable=False, default=False)
    header_alert_message = db.Column(db.Text)
    header_alert_bg_color = db.Column(db.String(16))
    header_alert_text_color = db.Column(db.String(16))
    header_alert_bg_color_dark = db.Column(db.String(16))
    header_alert_text_color_dark = db.Column(db.String(16))
    header_alert_icon = db.Column(db.String(32))
    header_alert_icon_position = db.Column(db.String(8), nullable=False, default="before")
    setup_complete = db.Column(db.Boolean, nullable=False, default=False)
    # IANA timezone name (e.g. "America/Los_Angeles"). Used to resolve
    # "today" / "now" for meetings display and other time-dependent
    # rendering, so what the server thinks is "right now" matches the
    # fellowship's wall clock regardless of where the host runs.
    timezone = db.Column(db.String(64), nullable=False, default="UTC")

    # ── Contact form (public /contact page) ────────────────────────
    # Independent of the existing /submissionform (which collects
    # announcements + events). The contact form is a generic "get in
    # touch" page whose submissions email the contact shown beside it
    # and land in the admin's Contact Form section. Turnstile is
    # reused from the site-wide settings above.
    contact_form_enabled = db.Column(db.Boolean, nullable=False, default=False)
    # Recipient(s) — comma-separated. Falls back to the contact beside the
    # form, then access_request_to, so a fresh install still routes mail somewhere
    # sensible. The form's reply-to header is set to the visitor's
    # address so admins can reply directly from their inbox.
    contact_form_to = db.Column(db.String(500))
    contact_form_heading = db.Column(db.String(200))
    contact_form_subheading = db.Column(db.String(500))
    contact_form_intro = db.Column(db.Text)
    contact_form_success_message = db.Column(db.String(500))
    contact_form_submit_label = db.Column(db.String(100))
    contact_form_subject_required = db.Column(db.Boolean, nullable=False, default=False)
    contact_form_show_phone = db.Column(db.Boolean, nullable=False, default=True)
    contact_form_blocks_json = db.Column(db.Text)
    contact_form_slug = db.Column(db.String(120))
    # Who is shown beside the form: "help" for the contact in Need help?,
    # else the Public Information Chair (help_contact.on_website).
    contact_form_person = db.Column(db.String(8))

    @property
    def contact_page_email(self):
        from ..help_contact import on_website

        return on_website(self).email

    # Per-channel toggles for the contact panel rendered on the
    # /contact page aside. Each channel is shown only when (a) the
    # contact has that detail AND (b) the matching
    # toggle below is on. Lets admins surface email-only / name-only
    # combinations without having to clear details they still want
    # to use elsewhere in TS Pro admin.
    contact_form_show_pic_name = db.Column(db.Boolean, nullable=False, default=True)
    contact_form_show_pic_email = db.Column(db.Boolean, nullable=False, default=True)
    contact_form_show_pic_phone = db.Column(db.Boolean, nullable=False, default=True)

    # Container width for the public /contact page. Mirrors the same
    # boxed/full + max-width + side-padding shape every other list /
    # detail surface uses (events_list, announcements_list, etc.).
    # 'boxed' caps content at `max_width` px and centers; 'full' spans
    # the viewport with `padding_pct` % vw gutters.
    contact_form_width_mode = db.Column(db.String(16), nullable=False, default="site")
    contact_form_max_width = db.Column(db.Integer, nullable=False, default=1160)
    contact_form_padding_pct = db.Column(db.Integer, nullable=False, default=5)

    # ── Recovery Contacts module (public /contactlist page) ─────────────────
    # A public directory of names + phone/email that visitors submit
    # themselves; entries stay hidden until an admin approves them.
    # Module toggle + role gate mirror the other module pairs (Stories,
    # Blog, Trusted Servants). The page-config columns below drive the
    # public page chrome; per-entry rows live in ``RecoveryContact``.
    # Turnstile + the hidden honeypot guard the public submission form.
    recovery_contacts_enabled = db.Column(db.Boolean, nullable=False, default=False)
    recovery_contacts_required_role = db.Column(db.String(32), nullable=False, default="admin")
    recovery_contacts_heading = db.Column(db.String(200))
    recovery_contacts_subheading = db.Column(db.String(500))
    recovery_contacts_intro = db.Column(db.Text)
    recovery_contacts_success_message = db.Column(db.String(500))
    recovery_contacts_submit_label = db.Column(db.String(100))
    # Optional recipient(s) emailed when a new entry is submitted —
    # comma-separated, falls back to ``access_request_to`` so the admin
    # gets a heads-up that something's waiting to be approved.
    recovery_contacts_to = db.Column(db.String(500))
    # Admin email-alert toggles. New submissions always surface as a chip
    # in the admin panel; these decide whether an email is *also* sent.
    # ``email_alerts`` covers new entries + update requests; removal
    # alerts fire only after the submitter confirms via the emailed link.
    # Both default off so the portal stays quiet unless the admin opts in.
    recovery_contacts_email_alerts = db.Column(db.Boolean, nullable=False, default=False)
    recovery_contacts_removal_alerts = db.Column(db.Boolean, nullable=False, default=False)
    # Container width — same boxed/full + max-width + side-padding shape
    # every other public list surface uses (contact_form, events_list…).
    recovery_contacts_width_mode = db.Column(db.String(16), nullable=False, default="site")
    recovery_contacts_max_width = db.Column(db.Integer, nullable=False, default=1160)
    recovery_contacts_padding_pct = db.Column(db.Integer, nullable=False, default=5)

    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
