# SPDX-License-Identifier: AGPL-3.0-or-later
"""What TS Pro's shared code asks of the Marathon website (app/websites/). This
is the one place where the rest of the app meets this module."""

from ..websites.base import Website

KIND = "marathon"


class MarathonWebsite(Website):
    kind = KIND
    label = "Marathon website"
    about = (
        "A public website that lists marathon meetings from many fellowships, with search, a calendar and a "
        "page for each marathon. Fellowships sign up and post their own marathons without using TS Pro admin. "
        "You decide whether new accounts need your approval."
    )
    is_built_in = False

    # ———— Where it is ————

    overview = "main.marathon_dashboard"
    branding = ("main.marathon_design", "Design & branding")
    blueprint = "marathons"
    admin_path = "/tspro/marathons"
    admin_endpoints = "main.marathon_"
    homepage_field = "marathon_homepage_page_id"
    reserved_slugs = frozenset({"marathons", "calendar", "fellowships", "account"})  # views.py
    needs_format = 6

    def register(self, app):
        from .blueprint import bp
        from .modules import import_map

        app.register_blueprint(bp)
        app.jinja_env.globals["mx_import_map"] = import_map

    @property
    def most_sent(self):
        from .artwork import MAX_REQUEST

        return MAX_REQUEST

    def too_large(self):
        from .artwork import MAX_MB

        return f"That is too large to send. A picture can be up to {MAX_MB} MB."

    # ———— Data ————

    def migrate(self, conn, add, newly_added):
        from .migrate import columns

        columns(conn, add, newly_added)

    def prepare(self, site):
        from .seed import ensure_site

        ensure_site(site)

    def after_start(self):
        from .places import fill

        fill()

    def remembered(self, site):
        from ..models.marathons import load_settings

        live = load_settings(site.marathon_settings_json).get("live")
        return live if isinstance(live, dict) else {}

    def remember(self, site, live):
        import json

        from ..models.marathons import load_settings

        site.marathon_settings_json = json.dumps({**load_settings(site.marathon_settings_json), "live": live})

    # ———— Its files in the File Browser ————

    def list_files(self):
        from .files import add_missing

        add_missing()

    def file_uses(self, names):
        from .files import uses

        return uses(names)

    def file_thumb(self, stored, size):
        from .artwork import is_ours
        from .context import art_url

        return art_url(stored, size) if is_ours(stored) else ""

    def file_versions(self, stored):
        from .artwork import is_ours, jpeg_name

        return (jpeg_name(stored),) if is_ours(stored) and jpeg_name(stored) else ()

    def take_off_file(self, stored):
        from .files import take_off

        return take_off(stored)

    def put_back_file(self, stored, places):
        from .files import put_back

        put_back(stored, places)

    # ———— Email alerts ————

    def alerts(self):
        from .alerts import ALERTS

        return ALERTS

    # ———— Settings ————

    def face(self, site):
        from flask import url_for

        from .context import art_url
        from .settings import get

        s = get(site)
        icon = art_url(s["tab_icon"]) or url_for("static", filename="marathons/img/favicon-32.png")
        return {"name": s["name"], "about": s["tagline"], "icon": icon}

    def parts(self, site):
        from .parts import of

        return of(site)

    def nav_model(self):
        from ..models.marathons import MarathonNavItem

        return MarathonNavItem

    def utility_bar(self, site):
        from .parts import utility_bar

        return utility_bar(site)

    def zone(self, site):
        from zoneinfo import ZoneInfo

        from .settings import default_zone

        return ZoneInfo(default_zone(site))

    def fonts(self, site):
        from .settings import fonts

        return fonts(site)

    def design(self, site):
        from .settings import design_tokens

        return design_tokens(site)

    # ———— Public pages ————

    def answer(self, site):
        from .dispatch import before_fellowship

        return before_fellowship(site)

    def context(self, site, tree=None):
        from .page_templates import page_context

        return page_context(site, tree)

    def not_found(self, site):
        from flask import render_template

        from .context import site_context

        return render_template("marathons/404.html", **site_context(site))

    def maintenance(self, site, words, common):
        from flask import render_template

        from .closed import hero

        return render_template("marathons/maintenance.html", **{**hero(site, words), **common})

    keeps_pages = True
    unseen_tables = frozenset({"marathon_claim", "marathon_signup"})
    page_cookie = "mx_tz"
    again_cookie = "mx_again"  # static/marathons/js/head.js

    # ———— The page builder ————

    canvas_styles = ("marathons/css/canvas.css",)

    builder_category = {"id": "marathons", "label": "Marathons"}

    def element_types(self, part=""):
        from ..builder.elements import marathon_parts, marathon_site

        if part:
            return marathon_site.HEADER_TYPES if part == "header" else marathon_site.FOOTER_TYPES
        return [*marathon_parts.TYPES, *marathon_site.TYPES]

    def hidden_elements(self):
        from ..builder.elements.marathon_parts import FELLOWSHIP_BLOCKS

        return [*FELLOWSHIP_BLOCKS, "site_footer_meeting_locations"]

    def pick_lists(self):
        from .queries import programs

        rows = [
            {"id": str(p.id), "name": f"{p.code}: {p.name}" if p.name != p.code else p.code}
            for p in programs()
        ]
        return {"marathon_programs": [{"id": "", "name": "Every fellowship"}, *rows]}

    def header_tree(self):
        from ..builder.marathon_convert import header_tree

        return header_tree()

    def footer_tree(self, layout):
        from ..builder.marathon_convert import footer_tree

        return footer_tree(layout)

    def page_templates(self):
        from .page_templates import TEMPLATES

        return TEMPLATES

    def fill_page(self, page, key):
        from .page_templates import fill

        fill(page, key)

    def draft_from_template(self, page, key):
        from .page_templates import BY_KEY, LOOK, tree_json

        return {**LOOK, "blocks_json": tree_json(BY_KEY[key], page.title)}

    def is_page_changed(self, page):
        from .page_templates import is_changed

        return is_changed(page)

    # ———— Emails ————

    @property
    def email_samples(self):
        from .email_style import SAMPLES

        return SAMPLES

    @property
    def email_pictures(self):
        from . import logos, settings

        return {
            "marathons.email_logo": (
                "logo.png",
                lambda site, made_for: logos.email_png(settings.get(site), made_for),
            )
        }

    def email_themes(self):
        from .themes import THEMES

        return [(t.key, t.name) for t in THEMES]

    def theme_key(self, site):
        from .settings import get

        return get(site)["theme"]

    def email_style(self, site):
        from .settings import get

        return get(site)["email_style"]

    def set_email_style(self, site, key):
        from .settings import save

        save(site, {"email_style": key})

    def email_look(self, site, key):
        from .email_style import look

        return look(site, key)

    def email_name(self, site):
        from .settings import get

        return get(site)["name"]

    def email_logo(self, site, look):
        from .email_style import logo

        return logo(site, look)

    def email_shows_name(self, site):
        from .settings import get

        return get(site)["logo_name"]

    def email_may_lose_logo(self, site, look):
        """With a logo for light and one for dark backgrounds, the right one
        is there."""
        from .settings import get

        now = get(site)
        return not (now["logo"] and now["logo_dark"])

    # ———— TS Pro admin ————

    counts = ("pending_marathon_accounts", "pending_marathon_claims", "marathon_reviews")
    total_count = "marathon_reviews"
    menu_chips = {
        "groups": ("pending_marathon_accounts", "Groups to approve"),
        "claims": ("pending_marathon_claims", "Claims to answer"),
    }
    preview_saves = frozenset({"main.marathon_design_save", "main.marathon_donations_save"})
    styles = ("css/admin/35-marathon-admin.css",)
    uses_drawers = True
    bar_colors = "marathon_admin/_bar_colors.html"
    thumbs = "marathon_admin/_thumbs.html"
    search_words = {
        "marathons": "alkathon holiday schedule feature hide delete",
        "claims": "claimed approve automatic hand over reassign change group owner",
        "groups": "accounts fellowships home groups who posts approve sign up requests waiting password",
        "programs": "fellowship types aa na cma colors order",
        "files": "file browser uploads pictures documents media",
        "menu": "links navigation footer sign-up contact email time zone",
    }

    words = {
        "beside_builder": "The marathon list, the calendar, each marathon's page and the fellowship accounts don't "
        "depend on it.",
        "search": "Opens the list of marathons.",
        "menu_label": "Calendar",
        "menu_link": "/marathons",
        "menu_note": "Sign in and Post a marathon are always at the right end.",
        "header_look": "Its look comes from the theme, and the logo is on Design & branding.",
        "footer_look": "Its colors come from the theme, on Design & branding.",
    }

    def menu(self, rows):
        from .menu import sections

        return sections(rows)

    def attention(self, user, site):
        from .attention import counts

        return counts(user, site)

    def notifications(self, user, site):
        from .attention import notifications

        return notifications(user, site)

    footer_sections = [
        ("mx_donations", "Donations", "hand-coins", "What the website costs and what has come in"),
        ("brand", "Logo and text", "star", "What this website is"),
        ("mx_site_menu", "Menu links", "menu", "The links in the header"),
        ("mx_site_account_links", "Links for groups", "users", "Post a marathon, sign in and contact"),
        ("mx_site_zone", "Time zone", "clock", "Visitors can change theirs"),
        ("powered_by", "Powered by", "zap", "Trusted Servants Pro, at the bottom"),
    ]
    footer_parts = "marathon_admin/_footer_parts.html"
    footer_copyright = "marathon_admin/_copyright_part.html"
    footer_selector = "footer.mx-footer"

    def footer_screen(self, site):
        from .footer import screen

        return screen(self.parts(site))

    def save_footer(self, site, form):
        from .footer import save

        save(site, form)
        return True

    # ———— Bundles ————

    bundle_kind = "marathon"
    bundle_file = "marathon.json"
    file_prefix = "marathon-"
    own_data = ("marathons", "fellowship accounts")
    turnstile_note = "the Marathon website's sign-up form has its own switch, under Groups"

    def is_made(self, site):
        from ..bundle.marathon import is_made

        return is_made(site)

    def collect(self, site, *, stories=True):
        from ..bundle.marathon import collect

        return collect(site)

    def store(self, site, given, uploads):
        from ..bundle.marathon import store

        return store(site, given, uploads)

    def after_store(self, applied):
        from ..bundle.marathon_listings import tidy

        tidy(applied.pop("old_pictures", ()))

    listings = "marathons and groups"
    sync_counts = (("marathons", "marathon"), ("groups", "group"))

    def add_listings(self, data):
        from ..bundle.marathon_listings import add_to

        add_to(data)


WEBSITE = MarathonWebsite()
