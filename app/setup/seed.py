# SPDX-License-Identifier: AGPL-3.0-or-later
"""What a new install starts with, seeded at each boot when missing: the
first admin, the layout presets, the editable footer and the homepage."""

import os

from ..models import User, db


def _seed_homepage_page(app):
    """Ensure there's a Page designated as the public `/` root.

    Runs after `_migrate_sqlite` (which adds the `homepage_page_id`
    column on existing DBs) and after `db.create_all()` (which creates
    the Page table on fresh installs). The function is idempotent —
    it short-circuits when `SiteSetting.homepage_page_id` is already
    set, so it's safe to run on every boot.

    Strategy:
      1. If `SiteSetting.homepage_page_id` is already set → no-op.
      2. Else, look for an existing Page with slug='home' → adopt it.
      3. Else, create a fresh "Home" Page (slug='home', published,
         minimal hero placeholder so the admin sees something on first
         render) and link it.

    Net effect: every install has a homepage Page after first boot. The
    admin can re-point `homepage_page_id` to any other Page from the
    Pages admin if they prefer a different page as the root."""
    import json
    import uuid

    from ..models import Page, SiteSetting

    s = SiteSetting.query.first()
    if s is None:
        # First boot, no SiteSetting yet — skip; we'll seed on the
        # next boot once SiteSetting exists (created lazily on first
        # admin save).
        return
    if s.homepage_page_id:
        existing = Page.query.get(s.homepage_page_id)
        if existing is not None:
            return
        # Stale FK — fall through and re-seed below.
        s.homepage_page_id = None
    # Prefer an existing slug='home' page if the admin happened to
    # create one before this auto-seed ran.
    page = Page.query.filter_by(slug="home", site_kind="fellowship").first()
    if page is None:
        # Single-section blank shell with one hero block so the admin
        # immediately sees the page-builder rather than a blank
        # canvas. The hero defaults match the legacy homepage's
        # opening copy so existing admins recognise the starting
        # point. Block ids use uuid4 hex so they don't collide with
        # any future block additions.
        hero_id = uuid.uuid4().hex[:8]
        sections = [
            {
                "title": "",
                "blocks": [
                    {
                        "id": hero_id,
                        "type": "hero",
                        "data": {
                            "heading": "You are not alone.",
                            "subheading": "Find meetings, connect with your community, and take the next step in your recovery journey.",
                            "eyebrow": "A recovery fellowship portal.",
                            "tagline_enabled": True,
                            "buttons": [],
                        },
                    }
                ],
            }
        ]
        page = Page(
            slug="home",
            title="Home",
            blocks_json=json.dumps(sections),
            template="standard",
            is_published=True,
            is_private=False,
            layout_key="page-blank",
        )
        db.session.add(page)
        db.session.flush()  # populate page.id
    s.homepage_page_id = page.id
    db.session.commit()
    app.logger.info("Seeded homepage Page id=%s slug='home' as SiteSetting.homepage_page_id", page.id)


def _seed_website(app):
    """Let the website that is on make what it can't do without."""
    from .. import edition, site_kind
    from ..models import SiteSetting

    s = SiteSetting.query.first()
    if s is None:  # a new install
        s = SiteSetting()
        db.session.add(s)
        db.session.flush()
    if site_kind.leave_missing(s):
        app.logger.warning(
            "The website that was on isn't part of this version; the public site is off the air"
        )
    edition.settle(s)
    s.website.prepare(s)
    db.session.commit()
    s.website.after_start()


def _seed_admin(app):
    from werkzeug.security import generate_password_hash

    if User.query.count() == 0:
        password = os.environ.get("TSP_ADMIN_PASSWORD", "").strip()
        email = os.environ.get("TSP_ADMIN_EMAIL", "admin@example.com").strip()
        # Usernames are email addresses. TSP_ADMIN_USERNAME is used when it
        # is one; otherwise (unset, or an old plain "admin") the seeded
        # admin signs in with TSP_ADMIN_EMAIL.
        from ..auth import is_email_username

        username = os.environ.get("TSP_ADMIN_USERNAME", "").strip()
        if not is_email_username(username):
            if username:
                app.logger.warning(
                    "TSP_ADMIN_USERNAME %r is not an email address; seeding "
                    "the admin with the username %s (TSP_ADMIN_EMAIL).",
                    username,
                    email,
                )
            username = email
        # Production: refuse to seed admin/admin. The installer always
        # generates a random TSP_ADMIN_PASSWORD into the .env file, but
        # someone bringing the image up manually (docker run / a
        # hand-written compose) can easily miss it, and a public
        # /tspro/auth/login with `admin` / `admin` is a takeover in one
        # request. Fail loudly so the operator notices and supplies a
        # real password rather than silently shipping a known default.
        is_debug = os.environ.get("TSP_DEBUG", "").lower() in ("1", "true", "yes")
        if not password:
            if is_debug:
                password = "admin"
                app.logger.warning(
                    "TSP_ADMIN_PASSWORD not set — seeding %s/admin "
                    "because TSP_DEBUG=1. Do NOT run with this in "
                    "production.",
                    username,
                )
            else:
                raise RuntimeError(
                    "TSP_ADMIN_PASSWORD is required on first boot. "
                    "Set a strong password via environment variable "
                    "(the bundled installer generates one automatically; "
                    "manual docker-run setups need to provide it). "
                    "TSP_DEBUG=1 falls back to admin/admin for local dev."
                )
        u = User(username=username, email=email, password_hash=generate_password_hash(password), role="admin")
        # Admin accounts require 2FA — the first login walks through the
        # enrolment wizard. Debug/dev seeds skip the requirement so local
        # bring-up (and the demo container) stays frictionless.
        u.mfa_required = not is_debug
        db.session.add(u)
        db.session.commit()
        app.logger.info(f"Seeded admin user: {username}")


def _seed_custom_layouts(app):
    """Insert / refresh the pre-built marketing layout presets. Custom
    layouts created via the drag-and-drop builder are kept untouched —
    only rows with ``is_prebuilt = True`` get re-seeded."""
    import json

    from ..models import CustomLayout

    PRESETS = [
        {
            "key": "classic",
            "name": "Classic",
            "description": "Hero, four quick-link cards, upcoming meetings, about pillars, and a contact card. Our original homepage layout.",
            "blocks": ["hero", "quick_links", "meetings", "about", "contact"],
        },
        {
            "key": "long-form",
            "name": "Long-form",
            "description": "Story-driven layout: hero, about pillars, three-up features, testimonials, contact. Best for fellowships that want to share their story before the call to action.",
            "blocks": ["hero", "about", "features", "testimonials", "contact"],
        },
        {
            "key": "features-focus",
            "name": "Features focus",
            "description": "Hero, then three feature columns, then a bold call-to-action banner, then contact. Conversion-friendly.",
            "blocks": ["hero", "features", "cta", "contact"],
        },
        {
            "key": "social-proof",
            "name": "Social proof",
            "description": "Hero, stats row, three-up features, testimonials, CTA, contact. Lots of validation cues for newcomers.",
            "blocks": ["hero", "stats", "features", "testimonials", "cta", "contact"],
        },
        {
            "key": "support-first",
            "name": "Support-first",
            "description": "Hero with a prominent CTA, the meetings list immediately below, then about + contact. Best when finding a meeting is the most-clicked action.",
            "blocks": ["hero", "cta", "meetings", "about", "contact"],
        },
        {
            "key": "info-dense",
            "name": "Info-dense",
            "description": "Hero, four quick links, three-up features, FAQ accordion, contact. Great for sites with lots of pre-meeting questions to answer.",
            "blocks": ["hero", "quick_links", "features", "faq", "contact"],
        },
        {
            "key": "minimal",
            "name": "Minimal",
            "description": "Just hero + contact card. Use this when the rest of the site does the heavy lifting.",
            "blocks": ["hero", "contact"],
        },
    ]
    for p in PRESETS:
        row = CustomLayout.query.filter_by(key=p["key"]).first()
        blocks_json = json.dumps([{"type": b} for b in p["blocks"]])
        if row is None:
            db.session.add(
                CustomLayout(
                    key=p["key"],
                    name=p["name"],
                    description=p["description"],
                    blocks_json=blocks_json,
                    kind="homepage",
                    is_prebuilt=True,
                )
            )
        elif row.is_prebuilt:
            row.name = p["name"]
            row.description = p["description"]
            row.blocks_json = blocks_json
    db.session.commit()


def _seed_footer_layouts(app):
    """Seed the editable Recovery Blue footer as a CustomLayout
    (kind='footer', is_prebuilt=False) on first boot. Unlike the
    homepage layouts above (is_prebuilt=True, locked from edits) this
    one is intentionally editable — admins can rearrange its blocks in
    the layout builder, and the corresponding admin content sections
    on the Footer page populate the block content. The other footer
    presets (classic / minimal / stacked / mega) stay non-editable in
    FOOTER_TEMPLATES with their own Jinja files.

    The seed only inserts when the row is missing (idempotent at boot);
    once seeded, edits stick and we never overwrite. If the admin
    deletes the seeded row, it WILL come back on next boot — that's
    intentional so a wiped footer can always be restored to a known
    starting point."""
    import json

    from ..models import CustomLayout

    KEY = "recovery-blue"
    if CustomLayout.query.filter_by(key=KEY).first():
        return  # Already seeded (or admin-customised) — leave alone.
    blocks = [
        {
            "type": "row",
            "cols": 1,
            "columns": [
                [{"type": "meeting_locations"}],
            ],
        },
        {
            "type": "row",
            "cols": 1,
            "columns": [
                [{"type": "contact_section"}],
            ],
        },
        {
            "type": "row",
            "cols": 3,
            "columns": [
                [{"type": "brand"}],
                [{"type": "copyright"}],
                [{"type": "secondary_nav"}],
            ],
        },
    ]
    db.session.add(
        CustomLayout(
            key=KEY,
            name="Recovery Blue",
            description=(
                "Fellowship-style footer: meeting-location cards, a contact "
                "section, then brand + copyright + secondary nav at the bottom. "
                "Editable — drag blocks around in the layout builder."
            ),
            blocks_json=json.dumps(blocks),
            kind="footer",
            is_prebuilt=False,
        )
    )
    db.session.commit()
    app.logger.info("Seeded Recovery Blue footer CustomLayout")


def _seed_page_layouts(app):
    """Seed the prebuilt Page layout presets. Mirrors the homepage's
    pattern (kind='homepage', is_prebuilt=True, locked from edits) but
    targets content-page block types — paragraphs, headings, images,
    buttons, lists, and containers — instead of homepage-specific
    blocks. Each preset's blocks_json is a sequence of `{type: <key>}`
    dicts; selecting one in the page editor copies fresh blank blocks
    of those types into page.blocks_json so the admin can fill in the
    actual content.

    Keys are prefixed `page-` to avoid colliding with the homepage
    presets in the shared CustomLayout.key namespace."""
    import json

    from ..models import CustomLayout

    PRESETS = [
        {
            "key": "page-blank",
            "name": "Blank",
            "description": "An empty page with one section. Add any content blocks you like.",
            "blocks": [],
        },
        {
            "key": "page-article",
            "name": "Article",
            "description": "Heading, paragraph, hero image, then more paragraphs. Best for long-form text content.",
            "blocks": ["heading", "paragraph", "image", "paragraph"],
        },
        {
            "key": "page-marketing",
            "name": "Marketing landing",
            "description": "Hero container with a heading + lead paragraph + CTA button, followed by a three-column feature container and a closing CTA.",
            # Built out to match the description: before, both containers
            # were stamped empty.
            "blocks": [
                {
                    "type": "container",
                    "data": {"gap": "1rem"},
                    "blocks": [{"type": "heading"}, {"type": "paragraph"}, {"type": "button"}],
                },
                {
                    "type": "container",
                    "data": {"display": "grid", "grid_columns": "repeat(3, minmax(0, 1fr))", "gap": "1.5rem"},
                    "blocks": [
                        {
                            "type": "container",
                            "data": {"gap": "0.5rem"},
                            "blocks": [{"type": "heading", "data": {"level": 3}}, {"type": "paragraph"}],
                        }
                        for _ in range(3)
                    ],
                },
                {"type": "button"},
            ],
        },
        {
            "key": "page-faq",
            "name": "FAQ",
            "description": "Heading, intro paragraph, and a numbered list. Drop in additional sections to expand.",
            "blocks": ["heading", "paragraph", "list"],
        },
        {
            "key": "page-showcase",
            "name": "Two-column showcase",
            "description": "Two-column hero (image left, heading + paragraph + CTA right) plus a single-column content area underneath — heading + paragraph + bulleted list ready for a guidelines / cards / policy block.",
            # Each entry's `data` field carries the stamped block's
            # initial styling. The user inherits these on layout
            # apply and can edit any of them via the block's
            # settings — they're a starting point, not a constant.
            "blocks": [
                {
                    "type": "split",
                    "data": {"gap": "3rem", "padding": "0", "align": "center"},
                    "left": [{"type": "image"}],
                    "right": [
                        {"type": "heading", "data": {"level": 2}},
                        {"type": "paragraph"},
                        {"type": "button"},
                    ],
                },
                # Single-column section underneath the hero. Stays
                # unstyled by default (transparent, no border / shadow
                # / radius); the admin opts into card chrome via the
                # container settings if they want it. Carries a small
                # gap so the heading + paragraph + list have breathing
                # room without imposing visual chrome.
                {
                    "type": "container",
                    "data": {"gap": "1rem"},
                    "blocks": [
                        {"type": "heading", "data": {"level": 2}},
                        {"type": "paragraph"},
                        {"type": "list"},
                    ],
                },
            ],
        },
        {
            "key": "page-wiki",
            "name": "Wiki",
            "description": "Long-form article on the left with a sticky 'On this page' TOC sidebar on the right. The sidebar auto-populates from heading blocks anywhere on the page.",
            "blocks": [
                {
                    "type": "split",
                    "data": {"gap": "3rem", "padding": "0", "grid_columns": "minmax(0, 1fr) 260px"},
                    "left": [
                        {"type": "heading", "data": {"level": 2}},
                        {"type": "paragraph"},
                        {"type": "heading", "data": {"level": 2}},
                        {"type": "paragraph"},
                    ],
                    "right": [{"type": "toc_sidebar"}],
                },
            ],
        },
    ]
    # Presets that ship their copy as well as their shape.
    from ..page_layout_presets import intergroup_elections

    PRESETS.append(intergroup_elections())
    for p in PRESETS:
        row = CustomLayout.query.filter_by(key=p["key"]).first()
        # Preset entries can either be shorthand strings ("image") or
        # full dicts ({"type":"split","left":[…],"right":[…]}). Strings
        # get wrapped into {type: ...}; dicts pass through verbatim.
        blocks_json = json.dumps([(b if isinstance(b, dict) else {"type": b}) for b in p["blocks"]])
        if row is None:
            db.session.add(
                CustomLayout(
                    key=p["key"],
                    name=p["name"],
                    description=p["description"],
                    blocks_json=blocks_json,
                    kind="page",
                    is_prebuilt=True,
                )
            )
        elif row.is_prebuilt:
            row.name = p["name"]
            row.description = p["description"]
            row.blocks_json = blocks_json
            row.kind = "page"
    db.session.commit()
