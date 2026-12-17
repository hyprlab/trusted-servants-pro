# SPDX-License-Identifier: AGPL-3.0-or-later
"""The layout catalogs for every public page type (meetings, events,
announcements, archive, stories, blog, library and the rest), plus the
meetings list's sidebar defaults.
"""

# ---------------------------------------------------------------------------
# Reusable templates for entity-detail pages. Unlike layouts (which apply to
# a single page slug like the homepage), these are picked once and apply to
# every meeting / every event detail page rendered from dynamic data. The
# admin "Templates" section drives selection.
# ---------------------------------------------------------------------------
MEETING_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Two-column card grid with schedule, location, and Zoom side-by-side. Balanced and familiar — matches the original site.",
        "partial": "frontend/meetings/classic.html",
    },
    {
        "key": "card_stack",
        "name": "Card Stack",
        "description": "Gradient hero banner with a big primary action card up top — pulls the join/directions CTA above the fold. Mobile-first, single column.",
        "partial": "frontend/meetings/card_stack.html",
    },
    {
        "key": "magazine",
        "name": "Magazine",
        "description": "Editorial: serif headline, hairline rule, long-form description on the left, sticky meta sidebar (schedule / location / Zoom) on the right.",
        "partial": "frontend/meetings/magazine.html",
    },
    {
        "key": "minimal",
        "name": "Minimal",
        "description": "Spare and typography-driven. No cards — just generous whitespace, an eyebrow label, the meeting name, and a simple labeled list of details.",
        "partial": "frontend/meetings/minimal.html",
    },
]

# Layouts for the public /meetings LIST page (every active meeting,
# all info inline). Picked once and applies to the whole list — visitors
# can filter/search within the chosen layout. Detail-page links remain
# available for permalinks but visitors no longer have to click through
# to see schedule / location / Zoom info.
MEETINGS_LIST_TEMPLATES = [
    {
        "key": "sidebar",
        "name": "Sidebar",
        "description": "Sticky day-filter rail on the left with live counts; expanded meeting cards on the right showing every schedule, address, and Zoom link inline. The rail collapses to a horizontal pill row on mobile.",
        "partial": "frontend/meetings_list/sidebar.html",
    },
    {
        "key": "directory",
        "name": "Directory",
        "description": "Sticky toolbar with a live search box, day chips, and meeting-type filter; below it a dense single-column directory of meeting rows with all info side-by-side. Reads like an org directory page.",
        "partial": "frontend/meetings_list/directory.html",
    },
    {
        "key": "weekboard",
        "name": "Week board",
        "description": "Seven vertical columns (Mon–Sun) with each meeting placed under every day it runs, sorted by start time. Dense, at-a-glance overview. On mobile the columns become a horizontal swipe deck so fellowships with crowded schedules stay scannable.",
        "partial": "frontend/meetings_list/weekboard.html",
    },
]


# Default content for the "Pro Tips" accordion at the bottom of the
# /meetings page. The admin can override any field via the JSON blob
# stored on `SiteSetting.frontend_meetings_list_protips_json`; missing
# fields fall back to these values, which mirror the kinds of guidance
# fellowships post to help newcomers get the most out of an online
# meeting (mic etiquette, Zoom basics, what to expect, etc.).
MEETINGS_LIST_PROTIPS_DEFAULTS = {
    "enabled": True,
    "heading": "Pro Tips",
    "subheading": "for a great online meeting",
    "icon": "lightbulb",
    "icon_color": "",
    "bg_color": "",
    "items": [
        {
            "icon": "wifi",
            "icon_size": "",
            "question": "Use a stable internet connection",
            "answer": "Wired Ethernet is best; strong Wi-Fi works too. Avoid joining from a moving vehicle — drop-outs disrupt the flow of the meeting and make it hard for others to hear shares.",
        },
        {
            "icon": "headphones",
            "icon_size": "",
            "question": "Wear headphones to prevent echo",
            "answer": "When several attendees are in the same room or running speakers + a mic at once, audio loops back into the call as a delayed echo. Headphones (any kind) eliminate it instantly.",
        },
        {
            "icon": "mic-off",
            "icon_size": "",
            "question": "Mute when you're not speaking",
            "answer": "Background noise — typing, dogs, traffic, fans — broadcasts to the whole meeting. Most clients show a *push-to-talk* shortcut (hold **Space** in Zoom) so you can quickly speak up without leaving yourself muted.",
        },
        {
            "icon": "video",
            "icon_size": "",
            "question": "Turn your camera on if you can",
            "answer": "Faces help the room feel like a meeting instead of a phone call. If your space isn't camera-ready, that's fine — but consider using a plain virtual background or just your name.",
        },
        {
            "icon": "user",
            "icon_size": "",
            "question": "Use a recognisable display name",
            "answer": "First name + last initial works well (e.g. *Alex M*). It helps the chair acknowledge you and keeps the participant list scannable for trusted servants on door duty.",
        },
        {
            "icon": "shield",
            "icon_size": "",
            "question": "Don't share Zoom links publicly",
            "answer": "Meeting IDs and passcodes are for fellowship members. Posting them on public social media invites disruption. Share the meeting page URL instead — newcomers can copy the credentials there.",
        },
        {
            "icon": "clock",
            "icon_size": "",
            "question": "Arrive a few minutes early",
            "answer": "The waiting room (when used) opens shortly before the start time. Joining 5 minutes early lets the host admit you, gives you a moment to greet others, and keeps the meeting itself on schedule.",
        },
        {
            "icon": "help-circle",
            "icon_size": "",
            "question": "Having technical trouble?",
            "answer": "Try leaving and rejoining the meeting first — it resolves most audio/video issues. If you can't get in at all, check the meeting page for an updated Zoom link or reach out via the contact info on the home page.",
        },
    ],
}


def meetings_list_sidebar_links_resolved(site):
    """Return the admin-curated custom links rendered in the Sidebar
    template's day-filter rail. Each link is normalised to:
       {label, url, link_type: "internal"|"external", open_in_new_tab}
    Empty / missing JSON returns an empty list — the public template
    skips the divider + section entirely when the list is empty."""
    import json as _json

    raw = (
        site.frontend_meetings_list_sidebar_links_json
        if site and site.frontend_meetings_list_sidebar_links_json
        else None
    )
    if not raw:
        return []
    try:
        items_raw = _json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(items_raw, list):
        return []
    out = []
    for raw_item in items_raw:
        if not isinstance(raw_item, dict):
            continue
        label = (raw_item.get("label") or "").strip()
        url = (raw_item.get("url") or "").strip()
        if not (label and url):
            continue
        link_type = (raw_item.get("link_type") or "internal").strip().lower()
        if link_type not in ("internal", "external"):
            link_type = "internal"
        out.append(
            {
                "label": label[:200],
                "url": url[:600],
                "link_type": link_type,
                "open_in_new_tab": bool(raw_item.get("open_in_new_tab")),
            }
        )
    return out


def meetings_list_protips_resolved(site):
    """Merge the admin-saved Pro Tips JSON onto the defaults so missing
    fields always have a sensible value. Returns the canonical dict the
    template expects: enabled, heading, subheading, icon, icon_color,
    bg_color, items[]. Items each carry: icon, icon_size, question,
    answer. Empty / unparseable JSON falls back wholesale to defaults."""
    import json as _json

    out = {
        **MEETINGS_LIST_PROTIPS_DEFAULTS,
        "items": [dict(it) for it in MEETINGS_LIST_PROTIPS_DEFAULTS["items"]],
    }
    raw = (
        site.frontend_meetings_list_protips_json
        if site and site.frontend_meetings_list_protips_json
        else None
    )
    if not raw:
        return out
    try:
        cfg = _json.loads(raw)
    except (ValueError, TypeError):
        return out
    if not isinstance(cfg, dict):
        return out
    for k in ("enabled",):
        if k in cfg:
            out[k] = bool(cfg.get(k))
    for k in ("heading", "subheading", "icon", "icon_color", "bg_color"):
        if k in cfg and isinstance(cfg.get(k), str):
            out[k] = cfg[k].strip()
    items_raw = cfg.get("items")
    if isinstance(items_raw, list):
        items = []
        for raw_item in items_raw:
            if not isinstance(raw_item, dict):
                continue
            q = (raw_item.get("question") or "").strip()
            a = (raw_item.get("answer") or "").strip()
            if not (q or a):
                continue
            ic = (raw_item.get("icon") or "").strip()
            ic_size = str(raw_item.get("icon_size") or "").strip()
            items.append(
                {
                    "question": q,
                    "answer": a,
                    "icon": ic,
                    "icon_size": ic_size,
                }
            )
        out["items"] = items
    return out


# Layouts for the public /events LIST page (every upcoming event).
# Picked once and applies to the whole list — visitors can browse the
# full event queue in whichever shape the admin chose. Each template
# shares the same upcoming-events data fetched via filtered_events().
EVENTS_LIST_TEMPLATES = [
    {
        "key": "cards",
        "name": "Cards",
        "description": "Vertical stack of event cards — date block on the left, image thumbnail (when present) in the middle, title + summary + meta on the right. Reads top-to-bottom in chronological order. The most flexible default.",
        "partial": "frontend/events_list/cards.html",
    },
    {
        "key": "calendar",
        "name": "Calendar",
        "description": "Month-grid calendar with event chips on the days they occur, plus an inline list of every event in the visible month below the grid. Prev/next buttons step through months without leaving the page.",
        "partial": "frontend/events_list/calendar.html",
    },
    {
        "key": "timeline",
        "name": "Timeline",
        "description": "Vertical timeline with each event placed as a node on a central spine, alternating left/right cards. Big calendar-style date blocks anchor each entry. Editorial feel.",
        "partial": "frontend/events_list/timeline.html",
    },
    {
        # Internal key stays "magazine" so existing saved selections
        # keep working without a data migration; the label visitors +
        # admins see is "Overview".
        "key": "magazine",
        "name": "Overview",
        "description": "Featured-first overview: the next upcoming event renders as a hero with its cover image, then a 3-up grid of subsequent events below. Pulls the eye to what's next while keeping later events scannable.",
        "partial": "frontend/events_list/magazine.html",
    },
    {
        "key": "omni",
        "name": "Omni",
        "description": "All four views in one — a tab switcher at the top lets visitors flip between Overview, Cards, Calendar, and Timeline on the fly. The chosen view persists in their browser via localStorage, so returning visitors land on whichever style they preferred.",
        "partial": "frontend/events_list/omni.html",
    },
]


# Templates shipped for the public /announcements page. Each entry is a
# selectable layout in the admin Templates panel. Currently a single
# omni layout (Cards + GSR Summary), but the catalog is wired so future
# announcement layouts can be added without touching the route or admin
# page — drop a partial in templates/frontend/announcements_list/ and
# append an entry here.
ANNOUNCEMENTS_LIST_TEMPLATES = [
    {
        "key": "omni",
        "name": "Omni",
        "description": "Two views in one — a tab switcher at the top lets visitors flip between full announcement Cards and a paper-styled GSR Summary (titles + summaries set in Libre Baskerville). A separate Archive pill on the right links to /announcements/archive.",
        "partial": "frontend/announcements_list/omni.html",
    },
]


# Layouts for the public /archive page (unified past events + archived
# announcements). Each partial reads the same `archive_items` /
# `year_buckets` / `search_blobs` / `archive_counts` set the route
# emits, and each lays down the same data-attribute hooks
# (data-archive-rail, data-archive-search, data-archive-kind-toggle,
# data-archive-filter, data-archive-results, data-archive-year-section,
# data-archive-load-sentinel, data-archive-pagination) so the shared
# filter + pagination JS in archive.html works across every variant.
ARCHIVE_TEMPLATES = [
    {
        "key": "year-sidebar",
        "name": "Year Sidebar",
        "description": "Sticky filter rail on the left — live search, type checkboxes, year pills — paired with a card stack on the right grouped under year headings. Matches the sidebar chrome of the /meetings list. Best when visitors want to drill in by year.",
        "partial": "frontend/archive/year_sidebar.html",
    },
    {
        "key": "timeline",
        "name": "Timeline",
        "description": "Vertical timeline with a central spine; cards alternate left/right, with each year stamped as a marker along the spine. Compact filter strip at the top instead of a rail. Editorial, chronological feel.",
        "partial": "frontend/archive/timeline.html",
    },
    {
        "key": "compact-list",
        "name": "Compact List",
        "description": "Dense single-column list — one row per item with a date block, type chip, title and short summary inline. No thumbnails. Top filter strip with search + type chips + year pills. Best for fellowships with many archived items.",
        "partial": "frontend/archive/compact_list.html",
    },
    {
        "key": "magazine",
        "name": "Magazine",
        "description": "Newest item as a hero card with cover image, then remaining items as a 3-up grid of editorial cards. Top filter strip with search + type chips + year pills. Pulls the eye to the latest archived item.",
        "partial": "frontend/archive/magazine.html",
    },
]


# Layouts for the public /printlist page. Single entry today, but the
# catalog shape mirrors the other pickers so a second printable layout
# can be added without restructuring the admin form.
PRINTLIST_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Branded two-column schedule with day-banded sections. Renders a 2-page letter-size PDF by default; legal is a one-click switch.",
        "partial": "frontend/printlist.html",
    },
]


# Layouts for the public /library page (Literature Library — every
# public-marked Library + its public-marked items). Single layout
# today; mirrors the Archive page's sidebar-rail-with-filters chrome
# so the two pages read as siblings.
LITERATURE_LIBRARY_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Sticky sidebar rail with live search and per-library filter pills, over a stack of library sections — each one listing its public-marked items as compact cards. Mirrors the Archive page's chrome and palette.",
        "partial": "frontend/literature_library.html",
    },
]


# Layouts for the public /fellowships page (the curated peer-fellowship
# index admins manage from Settings → Global). Each layout shares the
# same `fellowships` payload + `sort_options` + `country_buckets` set,
# so a new layout can be added by dropping a partial into
# frontend/fellowships/ and appending an entry here.
FELLOWSHIPS_LIST_TEMPLATES = [
    {
        "key": "sidebar",
        "name": "Sidebar",
        "description": "Sticky filter rail on the left (live search + Virtual/Regional toggle + per-country pills + sort selector) over a grouped card stack on the right. Default layout — mirrors the chrome of the Archive + Library pages.",
        "partial": "frontend/fellowships/sidebar.html",
    },
    {
        "key": "compact",
        "name": "Compact list",
        "description": "Top filter strip (search + chips + sort) over a dense single-column list — one row per fellowship with the country/region inline and the website link at the right edge. Best for sites with a long roster.",
        "partial": "frontend/fellowships/compact.html",
    },
]


# Layouts for the public /submissionform page (visitor-facing form that
# captures event / announcement submissions for admin review). Every
# variant shares the same shared form-body partial
# `frontend/_submission_form_body.html` and reads the same heading /
# subheading / intro strings off SiteSetting. Adding a new layout is one
# partial + one entry in this list.
SUBMISSION_FORM_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Centered single-column page with a heading, subheading, and a soft-shadowed card containing the form. Matches the look the submission form shipped with — safe default.",
        "partial": "frontend/submission/classic.html",
    },
    {
        "key": "minimal",
        "name": "Minimal",
        "description": "Borderless, no card chrome. Serif heading on a thin rule, the subheading + intro flow into the body, and the form fields sit directly on the page. Maximum focus on the writing.",
        "partial": "frontend/submission/minimal.html",
    },
    {
        "key": "split",
        "name": "Split",
        "description": "Two-column layout on desktop: the heading, subheading, and intro markdown sit on the left as a sticky rail; the form card stacks to the right. Collapses to a single column on narrow viewports.",
        "partial": "frontend/submission/split.html",
    },
]


EVENT_TEMPLATES = [
    {
        "key": "classic",
        "name": "Classic",
        "description": "Featured image up top, type chips, summary, then a clean two-column grid of When / Where / Zoom / Website / Contact cards.",
        "partial": "frontend/events/classic.html",
    },
    {
        "key": "poster",
        "name": "Poster",
        "description": "Full-bleed featured image as a darkened backdrop with the title overlaid, then a stylized ticket card with the date block, key details, and CTAs.",
        "partial": "frontend/events/poster.html",
    },
    {
        "key": "timeline",
        "name": "Timeline",
        "description": "Big calendar-style date block on the left (month / day stacked), event content beside it. Reads like a marked-up date in a journal.",
        "partial": "frontend/events/timeline.html",
    },
    {
        "key": "minimal",
        "name": "Minimal",
        "description": "Centered, no images, no chips. A thin date line, a serif title, the body text, and a compact labeled detail block. Maximum focus on the writing.",
        "partial": "frontend/events/minimal.html",
    },
]


# Layouts for the public /stories LIST page (every published recovery
# story). Each layout shares the same `all_stories` list and applies a
# distinct visual treatment — paper-textured stacks, magazine grids,
# minimal type, etc. Drop a partial in frontend/stories_list/ and append
# an entry here to add a new option.
# Site Index — auto-populated /siteindex page that lists every public
# surface on the site. Two layout variants today; each is a self-
# contained partial under frontend/site_index/.
SITE_INDEX_TEMPLATES = [
    {
        "key": "grouped",
        "name": "Grouped",
        "description": "Sections by content type (Pages, Meetings, Events, Announcements, Stories, Library), each headed by a small eyebrow with a count chip. Cards within each group land alphabetically. The default — best when the site has a wide mix of content kinds.",
        "partial": "frontend/site_index/grouped.html",
    },
    {
        "key": "alphabet",
        "name": "Alphabet",
        "description": "Single A-Z list — every page from every kind merged into one alphabetical column with a tiny type-chip on each row. Best for sites that want a clean, table-of-contents feel without grouping.",
        "partial": "frontend/site_index/alphabet.html",
    },
]


STORIES_LIST_TEMPLATES = [
    {
        "key": "paper-stack",
        "name": "Paper Stack",
        "description": "Each story rendered as a creased index-card on a warm paper backdrop. Featured-image thumb on the left, serif title + byline + summary on the right. Soft drop shadow + subtle edge-fray for an organic, archive-of-letters feel.",
        "partial": "frontend/stories_list/paper-stack.html",
    },
    {
        "key": "ledger",
        "name": "Ledger",
        "description": "Hand-bound ledger book aesthetic — ruled cream paper sheet with each story as a numbered entry. Marginalia-style date block on the left, serif title + summary inline, hairline rules between rows. No images.",
        "partial": "frontend/stories_list/ledger.html",
    },
    {
        "key": "manuscript",
        "name": "Manuscript",
        "description": "Single column on textured cream stock with a drop-cap initial on each story preview, italic byline, and a small thumbnail floated right. Reads like a literary anthology table-of-contents.",
        "partial": "frontend/stories_list/manuscript.html",
    },
    {
        "key": "broadsheet",
        "name": "Broadsheet",
        "description": "Two-column newspaper-broadsheet layout on aged newsprint. Big serif headlines, small caps bylines, hairline column rule, and a hero story spanning the top. Optional featured image as a halftone-style thumbnail.",
        "partial": "frontend/stories_list/broadsheet.html",
    },
    {
        "key": "minimal-serif",
        "name": "Minimal Serif",
        "description": "Centered, generous white space, big serif titles stacked with fine-print bylines underneath. No images, no cards — just titles + summaries flowing down the page like a literary index.",
        "partial": "frontend/stories_list/minimal-serif.html",
    },
    {
        "key": "magazine",
        "name": "Magazine",
        "description": "Featured story as a hero with cover image; remaining stories as a 3-up grid of illustrated cards. Serif headlines, sans-serif bylines, modern editorial polish.",
        "partial": "frontend/stories_list/magazine.html",
    },
]


# Layouts for the public /blog index page. Selected via
# SiteSetting.frontend_blog_list_template; each maps to a partial in
# frontend/blog_list/<key>.html. Every layout receives the same set
# of variables so admins can switch between them freely.
BLOG_LIST_TEMPLATES = [
    {
        "key": "magazine",
        "name": "Magazine",
        "description": "Featured/newest post as a hero with cover image; remaining posts as a 3-up grid of editorial cards. Modern, polished, well-suited as a default editorial homepage.",
        "partial": "frontend/blog_list/magazine.html",
    },
    {
        "key": "cards",
        "name": "Cards",
        "description": "Uniform 3-up grid of editorial cards. No hero — every post gets equal visual weight. Modern, balanced, easy to skim.",
        "partial": "frontend/blog_list/cards.html",
    },
    {
        "key": "minimal",
        "name": "Minimal",
        "description": "Single-column, generous white space, image-light. Title + summary + meta line per entry. Reads like a personal journal index.",
        "partial": "frontend/blog_list/minimal.html",
    },
    {
        "key": "gazette",
        "name": "Gazette",
        "description": "Newspaper broadsheet aesthetic on aged newsprint. Big serif headlines, hairline column rules, masthead at top. Hero spans the top, three columns below. Image-light, text-forward.",
        "partial": "frontend/blog_list/gazette.html",
    },
    {
        "key": "mosaic",
        "name": "Mosaic",
        "description": "Masonry-style CSS-columns grid with mixed card heights, dense and image-forward. Tags surfaced as chips, gradient title. Modern, dynamic, lots of personality.",
        "partial": "frontend/blog_list/mosaic.html",
    },
    {
        "key": "sidebar",
        "name": "Sidebar",
        "description": "Main column of post cards on the left, sticky right-hand sidebar with categories + tag cloud. Classic blog architecture — best when you want filters always visible.",
        "partial": "frontend/blog_list/sidebar.html",
    },
]


# Layouts for the public /blog/<slug> DETAIL page. Each renders the
# same `post` row but emphasises a different reading experience.
BLOG_POST_TEMPLATES = [
    {
        "key": "modern",
        "name": "Modern",
        "description": "Centered post with a hero image, sans-serif title, drop-cap-free body, and an author card at the bottom. Modern editorial polish suitable for most posts.",
        "partial": "frontend/blog/modern.html",
    },
    {
        "key": "longform",
        "name": "Longform",
        "description": "Medium / Substack-style essay treatment. Centered serif body, narrow column, drop-cap on the opening paragraph, italicised dropped header. Designed for reading, not skimming.",
        "partial": "frontend/blog/longform.html",
    },
    {
        "key": "classic",
        "name": "Classic",
        "description": "Main content + sticky right-hand sidebar with related posts, categories. Resembles WordPress / Ghost defaults — familiar, navigation-heavy.",
        "partial": "frontend/blog/classic.html",
    },
    {
        "key": "cover",
        "name": "Cover",
        "description": "Full-bleed featured image with the title overlaid in a parallax-style hero. Below the fold: two-column body + sticky author card. Editorial flagship treatment for marquee posts.",
        "partial": "frontend/blog/cover.html",
    },
]


# Layouts for the public /stories/<slug> DETAIL page (a single recovery
# story). Each template renders the same `story` row but emphasises a
# different reading experience.
STORY_TEMPLATES = [
    {
        "key": "paper",
        "name": "Paper",
        "description": "Classic creased-paper sheet on a warm backdrop — serif title, byline italicised, drop-cap on the opening paragraph, and small wavy rule between the body and the author's note. Featured image rendered as a tipped-in plate above the title.",
        "partial": "frontend/stories/paper.html",
    },
    {
        "key": "letter",
        "name": "Letter",
        "description": "Reads like a hand-typed letter on textured stock — typewriter / serif title, an italic 'Dear reader,' opener line, the story body, and the author's signature byline at the bottom. No featured image; the focus is the writing.",
        "partial": "frontend/stories/letter.html",
    },
    {
        "key": "journal",
        "name": "Journal",
        "description": "Ruled-paper journal page with a margin date stamp on the left. Big serif title, ruled body lines, the sobriety date hand-stamped at the top, and a soft pencil-shading edge to the page.",
        "partial": "frontend/stories/journal.html",
    },
    {
        "key": "anthology",
        "name": "Anthology",
        "description": "Literary anthology layout — a small eyebrow line ('A Recovery Story · 2025'), a centered serif title, a thin rule, italic byline, and a single column of body copy. No image. Maximum focus on the story.",
        "partial": "frontend/stories/anthology.html",
    },
    {
        "key": "magazine",
        "name": "Magazine",
        "description": "Full-bleed featured image with the title overlaid, then a two-column reading layout below — body copy on the left, a sticky author card on the right with the byline, dates, and bio. Modern editorial chrome.",
        "partial": "frontend/stories/magazine.html",
    },
]


def _template_meta(templates, key):
    for t in templates:
        if t["key"] == key:
            return t
    return templates[0]
