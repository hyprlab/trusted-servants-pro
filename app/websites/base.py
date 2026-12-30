# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the shared code asks of a public website. The answers here are the
Fellowship website's, whose own code is all over ``app/``: most say "nothing
of its own", and the caller goes on with the built-in way. The website of a
module answers for itself where it differs.

``site`` is the ``SiteSetting`` row. Imports are inside the methods, as this
is loaded with the models."""


class Website:
    kind = "fellowship"
    label = "Fellowship website"
    # What Settings > Modules says about it.
    about = "The public website of one fellowship: its meetings, events, stories, library and pages."
    is_built_in = True

    # ———— Where it is ————

    overview = "main.frontend_dashboard"  # its first admin screen
    branding = ("main.frontend_branding", "Branding")  # where its name, icon and link preview are set
    blueprint = None  # its public pages' own, besides "frontend"
    admin_path = ""  # what the addresses of its own admin screens start with
    admin_endpoints = ""  # and their endpoints
    homepage_field = "homepage_page_id"  # the column of SiteSetting with its homepage
    reserved_slugs = frozenset()  # addresses a page of it can't have, besides everyone's
    needs_format = 0  # the oldest bundle format that knows it

    def register(self, app):
        """Add its blueprint, template globals and whatever else it needs."""

    most_sent = 0  # bytes a request to its blueprint may have, 0 for no limit of its own

    def too_large(self):
        """What someone reads who sent more."""

    # ———— Data ————

    def migrate(self, conn, add, newly_added):
        """Bring the module's tables and columns up to date (migrate_sqlite.py)."""

    def prepare(self, site):
        """At each start while it is on, and when it is turned on: make what
        it can't do without. The caller commits."""

    def after_start(self):
        """At each start while it is on, once ``prepare`` is saved."""

    def remembered(self, site):
        """Which of the websites were live when they were turned off, by kind,
        or None when this one doesn't keep that (site_kind.py)."""
        return None

    def remember(self, site, live):
        """Keep that."""

    # ———— Settings ————

    def face(self, site):
        """Its name, description and tab icon, as a search result shows them."""
        from flask import url_for

        own = bool(site and site.frontend_favicon_filename)
        icon = (
            url_for("public.site_frontend_favicon") if own else url_for("static", filename="img/favicon.png")
        )
        return {
            "name": (site.frontend_title if site else "") or "",
            "about": (site.frontend_og_description or site.frontend_tagline or "") if site else "",
            "icon": icon,
        }

    def parts(self, site):
        """The settings its header and footer are read from and saved to."""
        return site

    def nav_model(self):
        """The rows of its menu."""
        from ..models import FrontendNavItem

        return FrontendNavItem

    def utility_bar(self, site):
        """What the bar above its header shows."""
        from ..utility_bar import utility_bar_context

        return utility_bar_context(site)

    def zone(self, site):
        """Its clock."""
        from ..timezone import site_timezone

        return site_timezone(site)

    def fonts(self, site):
        """Its font for each role, or None to work them out from its theme."""
        return None

    def design(self, site):
        """The design values that differ from the Classic theme's, or None to
        work them out from its theme."""
        return None

    # ———— Its files in the File Browser ————

    def list_files(self):
        """List the files it has that the File Browser doesn't know yet."""

    def file_uses(self, names):
        """Where it shows the files with these stored names, as
        ``{name: [(what, whose, address)]}``. Deleting one of them warns first."""
        return {}

    def file_thumb(self, stored, size):
        """The address of a small version of a file, "" for the file itself."""
        return ""

    def file_versions(self, stored):
        """The stored names of what was made from a file, which go with it."""
        return ()

    def take_off_file(self, stored):
        """Stop showing a file that is deleted. Returns what ``put_back_file``
        needs to undo it, as JSON can hold it."""
        return []

    def put_back_file(self, stored, places):
        """Show a restored file again where ``take_off_file`` took it off."""

    # ———— Public pages ————

    def answer(self, site):
        """Before a request to the Fellowship website's addresses: the answer,
        or None when its own view is the one to give it."""
        return None

    def context(self, site, tree=None):
        """What its pages render with, or None for the built-in context."""
        return None

    def not_found(self, site):
        """Its page for an address with nothing at it, or None."""
        return None

    def maintenance(self, site, words, common):
        """Its maintenance page, or None. ``common`` goes to the template."""
        return None

    keeps_pages = False  # finished pages are kept for everyone (page_cache.py)
    unseen_tables = frozenset()  # its tables no public page shows
    page_cookie = ""  # a cookie its pages depend on
    again_cookie = ""  # one that says a page is asked for a second time

    # ———— The page builder ————

    canvas_styles = ()  # stylesheets of its canvas

    builder_category = None  # {"id", "label"} of its elements

    def element_types(self, part=""):
        """Its elements: all of them, or the ones for the "header" or "footer"."""
        return []

    # The elements that show only what the Fellowship website has, for the
    # website of a module to hide.
    def hidden_elements(self):
        return []

    def pick_lists(self):
        """More lists its elements' controls choose from, by name."""
        return {}

    def header_tree(self):
        """Its header as a builder tree, or None: the theme draws it."""
        return None

    def footer_tree(self, layout):
        return None

    def page_templates(self):
        """Its page layouts, or None for the ones in the database."""
        return None

    def fill_page(self, page, key):
        """Put a layout of its own in a new page."""

    def draft_from_template(self, page, key):
        """What a layout of its own changes in a page's draft."""
        return {}

    def is_page_changed(self, page):
        """Whether a page is no longer as its layout made it."""
        return False

    # ———— Emails ————

    # An example of a message to a person and one of a form's entry.
    email_samples = None
    email_pictures = {}  # endpoint of a logo -> (file name, how to read it)

    def email_themes(self):
        from ..frontend.themes import THEMES

        return [(t["key"], t["name"]) for t in THEMES]

    def theme_key(self, site):
        return site.frontend_theme or "classic"

    def email_style(self, site):
        return site.frontend_email_style or ""

    def set_email_style(self, site, key):
        site.frontend_email_style = key

    def email_look(self, site, key):
        """What its emails look like in one of its themes, or None."""
        return None

    def email_name(self, site):
        return getattr(site, "frontend_title", None) if site else None

    def email_logo(self, site, look):
        """``(address, file)`` of the logo for the top of an email, or None
        for the header's or footer's."""
        return None

    def email_shows_name(self, site):
        """Whether the name stands beside the logo."""
        return False

    def email_may_lose_logo(self, site, look):
        """Whether the logo may not read on the top of a themed email."""
        return look["themed"]

    # ———— Email alerts ————

    def alerts(self):
        """The emails it sends the people who run it (alerts.py)."""
        from ..alerts import of_website

        return of_website()

    # ———— TS Pro admin ————

    counts = ()  # its "needs attention" counts (attention.py)
    total_count = ""  # the one that sums them up, on the website's button
    preview_saves = frozenset()  # its saves a preview may stage (staged_preview.py)
    search_words = {}  # menu key -> words the search finds its screen by
    styles = ()  # stylesheets of its admin screens
    uses_drawers = False  # its screens have side panes for the shared pickers too
    words = {}  # sentences on the shared screens that differ (templates)
    thumbs = ""  # template with the drawings of its elements

    def menu(self, rows):
        """Its admin menu, or None for the built-in one. ``rows`` are the
        built-in entries by key."""
        return None

    bar_colors = ""  # template that sets a bar's colors on the Header screen
    menu_chips = {}  # menu key -> (one of the counts, what its chip says)

    def attention(self, user, site):
        """The counts, for a user who may answer them."""
        return {}

    def notifications(self, user, site):
        """The same as notifications, newest first."""
        return ()

    # The parts of the Footer screen that are its own: ``(key, name, icon,
    # about)`` of each, the templates that edit them and the line at the
    # bottom, and what the preview shows.
    footer_sections = ()
    footer_parts = ""
    footer_copyright = ""
    footer_selector = ""

    def footer_screen(self, site):
        """What its Footer screen renders with, or None."""
        return None

    def save_footer(self, site, form):
        """Save the Footer screen's form; False when it isn't its own."""
        return False

    # ———— Bundles ————

    bundle_kind = "frontend"
    bundle_file = "frontend.json"
    own_data = ()  # what it has that never travels, in words
    turnstile_note = ""  # what Settings > Security says about it
    file_prefix = ""  # what the stored names of its uploads start with

    def is_made(self, site):
        """Whether there is anything to put in a bundle."""
        return True

    def collect(self, site, *, stories=True):
        from ..bundle import fellowship

        return fellowship.collect(site, stories=stories)

    def store(self, site, given, uploads):
        from ..bundle import fellowship

        return fellowship.store(site, given, uploads)

    def after_store(self, applied):
        """Once what ``store`` put in place is saved; ``applied`` is its answer."""

    # What others post on it, in words. A pull brings it to a staging copy;
    # nothing else moves it.
    listings = ""

    def add_listings(self, data):
        """Put that in the data of a bundle too."""

    sync_counts = ()  # what of it a sync counts: (key in ``applied``, word)
