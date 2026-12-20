# SPDX-License-Identifier: AGPL-3.0-or-later
"""The admin search: the index of admin screens and settings, its scoring,
the search API and the results page."""

from flask import jsonify, render_template, request, url_for
from flask_login import current_user, login_required

from ..models import (
    BlogPost,
    Library,
    LibraryItem,
    Location,
    MediaItem,
    Meeting,
    MeetingFile,
    Page,
    Post,
    Story,
    User,
)
from .core import _get_site_setting, bp

# Friendly labels for the most common navigation endpoints so the
# live "currently online" widget can show readable destinations
# instead of raw paths. Falls back to a tidied path when the endpoint
# isn't in the table.
_ENDPOINT_LABELS = {
    "main.index": "Dashboard",
    "main.meetings": "Meetings",
    "main.meeting_detail": "Meeting detail",
    "main.meeting_new": "Creating a meeting",
    "main.libraries": "Libraries",
    "main.library_detail": "Library detail",
    "main.library_new": "Creating a library",
    "main.intergroup_library_detail": "Intergroup library",
    "main.library_item_view": "Library item detail",
    "main.library_item_new": "Adding a library item",
    "main.intergroup": "Intergroup",
    "main.zoom_tech": "Zoom Tech",
    "main.zoom_accounts": "Zoom Accounts",
    "main.posts": "Announcements & Events",
    "main.post_new": "Composing a post",
    "main.post_edit": "Editing a post",
    "main.stories": "Stories",
    "main.story_new": "Composing a story",
    "main.story_edit": "Editing a story",
    "main.wp_import_start": "WordPress importer",
    "main.wp_import_map": "WordPress importer · Map",
    "main.wp_import_fields": "WordPress importer · Fields",
    "main.wp_import_dry_run": "WordPress importer · Preview",
    "main.media": "File browser",
    "main.locations": "Meeting locations",
    "main.watchtower": "Watchtower",
    "main.watchtower_visitors": "Watchtower · Visitors",
    "main.watchtower_access": "Watchtower · Access",
    "main.watchtower_deletes": "Watchtower · Deletes",
    "main.watchtower_requests": "Watchtower · Requests",
    "main.watchtower_not_found": "Watchtower · 404s",
    "main.frontend_dashboard": "Web Frontend",
    "auth.users": "Settings → Users",
}


def _endpoint_label(endpoint, path):
    if endpoint and endpoint in _ENDPOINT_LABELS:
        return _ENDPOINT_LABELS[endpoint]
    if endpoint and endpoint.startswith("main.frontend_"):
        return "Web Frontend"
    if not path:
        return "—"
    # Strip the /tspro prefix and trim trailing slashes for a tidier
    # fallback on routes the lookup table hasn't covered.
    stub = path
    if stub.startswith("/tspro"):
        stub = stub[len("/tspro") :] or "/"
    return stub


def _search_sections(tokens, per_section):
    """Backend-wide search. Returns grouped result sections across the
    content the user can already see in the sidebar — meetings,
    libraries + library items, meeting attachments, posts (when
    the module is enabled), media files, locations, and (admin-only)
    users.

    ``tokens`` is the whitespace-split query; every token must match
    somewhere in the row (case-insensitive ``LIKE %tok%`` on each
    searchable column, AND'd across tokens, OR'd across columns).
    ``per_section`` caps each section — the live palette passes a small
    cap (8) to stay compact; the full results page passes a large one.

    Each result carries a ``url`` (relative path navigated to on
    click), a ``label`` (the visible row), a ``snippet`` (small muted
    line), an optional ``date`` (short "Posted …" / "Event …" stamp on
    posts, stories, and blog posts), an ``icon`` (Lucide name), a
    ``_ts`` (epoch seconds of the
    row's last-touched timestamp, 0 when none — used by the full page's
    "Recently updated" sort), and the section carries a ``type``."""
    from sqlalchemy import and_, or_
    from sqlalchemy import func as _sa_func

    PER_SECTION = per_section

    def _match(cols):
        """Build the AND-of-tokens / OR-of-columns predicate. ``cols``
        is a list of SQLAlchemy column expressions; each token must
        match at least one column (LIKE %tok%, case-insensitive)."""
        clauses = []
        for tok in tokens:
            like = f"%{tok.lower()}%"
            clauses.append(or_(*[_sa_func.lower(c).like(like) for c in cols]))
        return and_(*clauses)

    def _ts_of(obj):
        """Epoch seconds of a row's last-touched time (updated_at then
        created_at), or 0.0 when the model carries neither."""
        dt = getattr(obj, "updated_at", None) or getattr(obj, "created_at", None)
        try:
            return dt.timestamp() if dt else 0.0
        except Exception:  # noqa: BLE001
            return 0.0

    sections = []

    # --- Meetings -----------------------------------------------------------
    meetings = (
        Meeting.query.filter(_match([Meeting.name, Meeting.description, Meeting.location]))
        .order_by(Meeting.name)
        .limit(PER_SECTION)
        .all()
    )
    if meetings:
        sections.append(
            {
                "type": "meeting",
                "label": "Meetings",
                "icon": "calendar",
                "items": [
                    {
                        "label": m.name,
                        "snippet": (m.location or m.description or "").strip()[:140],
                        "url": url_for("main.meeting_detail", slug=m.public_slug),
                        "icon": "calendar",
                        "_ts": _ts_of(m),
                    }
                    for m in meetings
                ],
            }
        )

    # --- Libraries ----------------------------------------------------------
    libraries = (
        Library.query.filter(_match([Library.name, Library.description]))
        .order_by(Library.name)
        .limit(PER_SECTION)
        .all()
    )
    if libraries:
        sections.append(
            {
                "type": "library",
                "label": "Libraries",
                "icon": "book",
                "items": [
                    {
                        "label": l.name,
                        "snippet": (l.description or "").strip()[:140] or "Library",
                        "url": (
                            url_for("main.intergroup_library_detail", slug=l.public_slug)
                            if l.is_intergroup
                            else url_for("main.library_detail", slug=l.public_slug)
                        ),
                        "icon": "book",
                        "_ts": _ts_of(l),
                    }
                    for l in libraries
                ],
            }
        )

    # --- Library items (Reading rows) --------------------------------------
    items = (
        LibraryItem.query.filter(
            _match([LibraryItem.title, LibraryItem.body, LibraryItem.original_filename, LibraryItem.url])
        )
        .order_by(LibraryItem.created_at.desc())
        .limit(PER_SECTION)
        .all()
    )
    # Filter out items whose library the current user can't see
    # (Intergroup libraries restricted to admins / IG members). The
    # gate is identical to ``can_edit_library`` minus the editor
    # tier — non-IG libraries are visible to every authenticated
    # user, so we skip the check there.
    visible_items = []
    for it in items:
        lib = it.library
        if lib is not None and lib.is_intergroup and not current_user.can_edit_intergroup_libraries():
            continue
        visible_items.append(it)
    if visible_items:
        sections.append(
            {
                "type": "library_item",
                "label": "Library files",
                "icon": "file-text",
                "items": [
                    {
                        "label": it.title,
                        "snippet": ((it.library.name + " · ") if it.library else "")
                        + (it.original_filename or (it.body or "")[:120]),
                        "url": (
                            url_for("main.intergroup_library_detail", slug=it.library.public_slug)
                            if (it.library and it.library.is_intergroup)
                            else url_for("main.library_detail", slug=it.library.public_slug)
                        )
                        if it.library
                        else "#",
                        "icon": "file-text",
                        "_ts": _ts_of(it),
                    }
                    for it in visible_items
                ],
            }
        )

    # --- Meeting attachments (MeetingFile) ----------------------------------
    mfiles = (
        MeetingFile.query.filter(
            _match(
                [
                    MeetingFile.title,
                    MeetingFile.description,
                    MeetingFile.original_filename,
                    MeetingFile.url,
                    MeetingFile.body,
                ]
            )
        )
        .order_by(MeetingFile.created_at.desc())
        .limit(PER_SECTION)
        .all()
    )
    if mfiles:
        sections.append(
            {
                "type": "meeting_file",
                "label": "Meeting attachments",
                "icon": "file",
                "items": [
                    {
                        "label": f.title,
                        "snippet": (
                            (f.meeting.name + " · " + f.category.replace("_", " "))
                            if f.meeting
                            else "Meeting attachment"
                        ),
                        "url": (url_for("main.meeting_detail", slug=f.meeting.public_slug) + f"#{f.category}")
                        if f.meeting
                        else "#",
                        "icon": "file",
                        "_ts": _ts_of(f),
                    }
                    for f in mfiles
                ],
            }
        )

    # --- Content state/trim helpers (shared by posts/stories/blog) ---------
    def _state_label(obj):
        if getattr(obj, "is_pending_review", False):
            return "Pending review"
        if getattr(obj, "is_draft", False):
            return "Draft"
        if getattr(obj, "is_archived", False):
            return "Archived"
        return "Published"

    def _trim(text, n=110):
        return (text or "").strip()[:n]

    def _day(dt):
        """Short calendar date for a result row's ``date`` slot."""
        return dt.strftime("%b %-d, %Y") if dt else ""

    def _post_date(p):
        """Events are placed by when they happen; everything else by
        when it was posted."""
        if p.is_event and p.event_starts_at:
            return "Event " + _day(p.event_starts_at)
        return ("Posted " + _day(p.display_posted)) if p.display_posted else ""

    # --- Posts (announcements & events) — all states, exhaustive -----------
    s = _get_site_setting()
    if s and s.posts_enabled:
        posts = (
            Post.query.filter(_match([Post.title, Post.summary, Post.body, Post.location_name]))
            .order_by(Post.updated_at.desc())
            .limit(PER_SECTION)
            .all()
        )
        if posts:

            def _post_kind(p):
                k = []
                if p.is_announcement:
                    k.append("Announcement")
                if p.is_event:
                    k.append("Event")
                return " / ".join(k) or "Post"

            sections.append(
                {
                    "type": "post",
                    "label": "Announcements & events",
                    "icon": "megaphone",
                    "items": [
                        {
                            "label": p.title,
                            "snippet": f"{_post_kind(p)} · {_state_label(p)}"
                            + (f" · {_trim(p.summary or p.body)}" if (p.summary or p.body) else ""),
                            "date": _post_date(p),
                            "url": url_for("main.post_edit", pid=p.id),
                            "icon": "megaphone",
                            "_ts": _ts_of(p),
                        }
                        for p in posts
                    ],
                }
            )

    # --- Stories (editors+, module enabled) — all states -------------------
    if s and getattr(s, "stories_enabled", False) and current_user.can_edit():
        stories = (
            Story.query.filter(_match([Story.title, Story.summary, Story.body, Story.author_name]))
            .order_by(Story.updated_at.desc())
            .limit(PER_SECTION)
            .all()
        )
        if stories:
            sections.append(
                {
                    "type": "story",
                    "label": "Stories",
                    "icon": "book-open",
                    "items": [
                        {
                            "label": st.title or "(untitled story)",
                            "snippet": _state_label(st) + (f" · {st.author_name}" if st.author_name else ""),
                            "date": ("Posted " + _day(st.display_posted)) if st.display_posted else "",
                            "url": url_for("main.story_edit", sid=st.id),
                            "icon": "book-open",
                            "_ts": _ts_of(st),
                        }
                        for st in stories
                    ],
                }
            )

    # --- Blog posts (editors+, module enabled) — all states ----------------
    if s and getattr(s, "blog_enabled", False) and current_user.can_edit():
        blogs = (
            BlogPost.query.filter(
                _match([BlogPost.title, BlogPost.summary, BlogPost.body, BlogPost.author_name])
            )
            .order_by(BlogPost.updated_at.desc())
            .limit(PER_SECTION)
            .all()
        )
        if blogs:
            sections.append(
                {
                    "type": "blog",
                    "label": "Blog posts",
                    "icon": "rss",
                    "items": [
                        {
                            "label": b.title or "(untitled)",
                            "snippet": _state_label(b)
                            + (f" · {_trim(b.summary or b.body)}" if (b.summary or b.body) else ""),
                            "date": ("Posted " + _day(b.display_posted)) if b.display_posted else "",
                            "url": url_for("main.blog_edit", bid=b.id),
                            "icon": "rss",
                            "_ts": _ts_of(b),
                        }
                        for b in blogs
                    ],
                }
            )

    # --- Media files (the File Browser) ------------------------------------
    media = (
        MediaItem.query.filter(_match([MediaItem.original_filename]))
        .order_by(MediaItem.created_at.desc())
        .limit(PER_SECTION)
        .all()
    )
    # Mirror the media_list filter — non-admin users don't see the
    # featured images attached to pending-review submissions in the
    # global search either.
    if not current_user.is_admin():
        pending_uploads = {
            p.featured_image_filename
            for p in Post.query.filter(
                Post.is_pending_review.is_(True), Post.featured_image_filename.isnot(None)
            ).all()
            if p.featured_image_filename
        }
        if pending_uploads:
            media = [m for m in media if m.stored_filename not in pending_uploads]
    if media:
        sections.append(
            {
                "type": "media",
                "label": "Files",
                "icon": "folder",
                "items": [
                    {
                        "label": m.original_filename or m.stored_filename,
                        "snippet": (m.mime_type or "File"),
                        "url": url_for("main.media_file", mid=m.id),
                        "icon": "folder",
                        "_ts": _ts_of(m),
                    }
                    for m in media
                ],
            }
        )

    # --- Locations ----------------------------------------------------------
    locs = (
        Location.query.filter(_match([Location.name, Location.address]))
        .order_by(Location.name)
        .limit(PER_SECTION)
        .all()
    )
    if locs:
        sections.append(
            {
                "type": "location",
                "label": "Locations",
                "icon": "map-pin",
                "items": [
                    {
                        "label": l.name,
                        "snippet": (l.address or "").strip()[:140] or "Meeting location",
                        "url": url_for("main.locations"),
                        "icon": "map-pin",
                        "_ts": _ts_of(l),
                    }
                    for l in locs
                ],
            }
        )

    # --- Users (admin-only) -------------------------------------------------
    if current_user.is_admin():
        users = (
            User.query.filter(_match([User.username, User.email]))
            .order_by(User.username)
            .limit(PER_SECTION)
            .all()
        )
        if users:
            sections.append(
                {
                    "type": "user",
                    "label": "Users",
                    "icon": "user",
                    "items": [
                        {
                            "label": u.username,
                            "snippet": (u.email or "") + " · " + u.role.replace("_", " "),
                            "url": url_for("main.watchtower_access") + "?user_id=" + str(u.id),
                            "icon": "user",
                            "_ts": _ts_of(u),
                        }
                        for u in users
                    ],
                }
            )

    # --- Frontend pages (page builder) — frontend editors only -------------
    if current_user.can_edit_frontend():
        pages = (
            Page.query.filter(_match([Page.title, Page.slug]))
            .order_by(Page.updated_at.desc())
            .limit(PER_SECTION)
            .all()
        )
        if pages:

            def _page_state(pg):
                st = "Published" if pg.is_published else "Unpublished"
                if pg.is_private:
                    st += " · Private"
                return st

            sections.append(
                {
                    "type": "page",
                    "label": "Pages",
                    "icon": "file",
                    "items": [
                        {
                            "label": pg.title or pg.slug or "(untitled page)",
                            "snippet": f"Page · {_page_state(pg)}" + (f" · /{pg.slug}" if pg.slug else ""),
                            "url": url_for("main.frontend_page_edit", page_id=pg.id),
                            "icon": "file",
                            "_ts": _ts_of(pg),
                        }
                        for pg in pages
                    ],
                }
            )

    # === Navigation: jump straight to a settings tab or a Web Frontend
    # section. Role-gated so a non-admin never sees an admin-only
    # destination. These trail the content sections so search stays
    # content-first; they turn the modal into a lightweight command
    # palette ("settings data", "branding", …). ----------------------------
    from werkzeug.routing import BuildError as _BuildError

    def _nav_match(*texts):
        hay = " ".join(t for t in texts if t).lower()
        return all(tok.lower() in hay for tok in tokens)

    def _safe_url(endpoint, **kw):
        try:
            return url_for(endpoint, **kw)
        except _BuildError:
            return None

    _is_admin = current_user.is_admin()

    # Settings modal tabs — appearance / your-access / about are visible to
    # everyone; the rest are admin-only, mirroring the tab gating in base.html.
    _settings_tabs = [
        ("appearance", "Appearance", "theme light dark mode", True),
        ("your-access", "Your Access", "role permissions access what can i do", True),
        ("signature", "Reply Signature", "signature contact form reply email sign off", False),
        ("users", "Users", "manage user accounts roles passwords disable", False),
        ("locations", "Global", "global meeting locations defaults", False),
        ("branding", "Branding", "branding logo footer logo open graph link preview home screen icon", False),
        (
            "login-screen",
            "Login Screen",
            "login screen sign in background gradient particles fellowship logo",
            False,
        ),
        ("sidebar", "Sidebar", "sidebar layout order navigation modules", False),
        ("modules", "Modules", "enable disable modules features toggles", False),
        ("email", "Domain / Email", "smtp email domain notifications relay sending", False),
        ("timezone", "Timezone", "server timezone clock", False),
        ("security", "Security", "login security sessions turnstile captcha lockout", False),
        ("data", "Data", "export import backup restore frontend bundle staging sync snapshots", False),
        ("about", "About", "version release notes updates", True),
    ]
    settings_items = []
    for key, label, kw, everyone in _settings_tabs:
        if not everyone and not _is_admin:
            continue
        if _nav_match("settings", label, kw):
            settings_items.append(
                {
                    "label": "Settings · " + label,
                    "snippet": "Open Settings → " + label,
                    "settings_tab": key,
                    "icon": "settings",
                    "_ts": 0.0,
                }
            )
    if settings_items:
        sections.append(
            {
                "type": "settings",
                "label": "Settings",
                "icon": "settings",
                "items": settings_items[:PER_SECTION],
            }
        )

    # Web Frontend module sections — frontend editors only.
    if current_user.can_edit_frontend():
        _fe_sections = [
            ("main.frontend_dashboard", "Overview", "web frontend dashboard status staging sync pull push"),
            ("main.frontend_branding", "Branding", "logo brand name seo favicon og meta search sharing"),
            ("main.frontend_fonts_icons", "Font & icon library", "custom fonts icons typography upload"),
            ("main.frontend_design", "Design", "theme colors design palette fonts width header footer"),
            ("main.frontend_caching", "Caching", "cache performance speed"),
            (
                "main.frontend_cookie_compliance",
                "Privacy & cookies",
                "cookie banner consent gdpr privacy policy",
            ),
            (
                "main.frontend_header",
                "Header",
                "header editor utility bar alert top menu nav mega menu links navigation",
            ),
            ("main.frontend_footer", "Footer", "footer editor bottom"),
            ("main.frontend_templates", "Page templates", "page templates layouts"),
            ("main.frontend_forms", "Forms", "submission contact forms public"),
            ("main.frontend_redirects", "Redirects", "url redirects 301 moved"),
            ("main.frontend_pages", "Pages", "page builder pages list"),
            ("main.frontend_popups", "Popups", "popups modals"),
            ("main.frontend_404", "404 page", "404 not found missing page"),
        ]
        fe_items = []
        for endpoint, label, kw in _fe_sections:
            if not _nav_match("web frontend", label, kw):
                continue
            u = _safe_url(endpoint)
            if u:
                fe_items.append(
                    {
                        "label": "Web Frontend · " + label,
                        "snippet": "Open Web Frontend → " + label,
                        "url": u,
                        "icon": "layout-grid",
                        "_ts": 0.0,
                    }
                )
        if fe_items:
            sections.append(
                {
                    "type": "frontend_section",
                    "label": "Web Frontend",
                    "icon": "layout-grid",
                    "items": fe_items[:PER_SECTION],
                }
            )

    # Snippets are sliced from raw stored text, which for some rows
    # (meeting/library descriptions, post bodies) carries inline HTML.
    # Flatten to plain text so neither the palette nor the results page
    # shows literal "<b><i>…" tags. A char-budget slice can also clip a
    # tag mid-token, so drop any dangling "<…" tail too.
    import html as _html
    import re as _re

    for sec in sections:
        for it in sec["items"]:
            snip = it.get("snippet")
            if not snip:
                continue
            snip = _re.sub(r"<[^>]*>", " ", snip)  # whole tags
            snip = _re.sub(r"<[^>]*$", "", snip)  # dangling truncated tag
            snip = _html.unescape(snip)
            it["snippet"] = _re.sub(r"\s+", " ", snip).strip()

    return sections


# How strongly the live palette and the full results page weight a row.
# Sorting on the full page reuses these tiers; "relevance" is the default.
_SEARCH_SCORE_LABEL_PREFIX = 5  # token starts the label ("zoom" → "Zoom tech")
_SEARCH_SCORE_LABEL = 3  # token appears anywhere in the label
_SEARCH_SCORE_SNIPPET = 1  # token only in the muted snippet line


def _search_relevance(item, toks_lower):
    """Cheap relevance score for one result against the lowercased query
    tokens. Label hits outrank snippet hits; a token that *starts* the
    label outranks one buried mid-string. Used to order the full results
    page; the DB order is the stable tiebreak."""
    label = (item.get("label") or "").lower()
    snip = (item.get("snippet") or "").lower()
    score = 0
    for tok in toks_lower:
        if tok in label:
            score += _SEARCH_SCORE_LABEL_PREFIX if label.startswith(tok) else _SEARCH_SCORE_LABEL
        elif tok in snip:
            score += _SEARCH_SCORE_SNIPPET
    return score


@bp.route("/api/search")
@login_required
def api_search():
    """Live search palette (⌘K). Thin wrapper over ``_search_sections``
    with a small per-section cap so the popup stays compact; the full
    results page (:func:`search_page`) shares the same backend."""
    raw = (request.args.get("q") or "").strip()
    if len(raw) < 2:
        return jsonify(query=raw, total=0, sections=[])
    tokens = [t for t in raw.split() if t]
    if not tokens:
        return jsonify(query=raw, total=0, sections=[])
    sections = _search_sections(tokens, 8)
    total = sum(len(s["items"]) for s in sections)
    return jsonify(query=raw, total=total, sections=sections)


@bp.route("/search")
@login_required
def search_page():
    """Full-page search — everything the palette finds, uncapped, with
    type filtering and sorting. ``q`` is the query; ``type`` narrows to a
    single section type (default ``all``); ``sort`` is one of
    ``relevance`` (default), ``name``, ``name_desc``, ``recent``."""
    raw = (request.args.get("q") or "").strip()
    type_filter = (request.args.get("type") or "all").strip()
    sort = (request.args.get("sort") or "relevance").strip()
    if sort not in ("relevance", "name", "name_desc", "recent"):
        sort = "relevance"

    tokens = [t for t in raw.split() if t] if len(raw) >= 2 else []
    # Generous per-section cap — the page is meant to show "all" results
    # without the palette's 8-row squeeze, while still bounding a runaway
    # query. Sections at the cap surface a "showing first N" note.
    PAGE_CAP = 100
    sections = _search_sections(tokens, PAGE_CAP) if tokens else []

    toks_lower = [t.lower() for t in tokens]
    for sec in sections:
        for it in sec["items"]:
            it["_score"] = _search_relevance(it, toks_lower)

    # Counts + chip metadata reflect the *unfiltered* result set so the
    # type pills always show the full breakdown.
    type_labels = [(s["type"], s["label"], s.get("icon", "search"), len(s["items"])) for s in sections]
    total = sum(len(s["items"]) for s in sections)

    if type_filter != "all":
        sections = [s for s in sections if s["type"] == type_filter]

    def _sort_items(items):
        if sort == "name":
            return sorted(items, key=lambda i: (i.get("label") or "").lower())
        if sort == "name_desc":
            return sorted(items, key=lambda i: (i.get("label") or "").lower(), reverse=True)
        if sort == "recent":
            return sorted(items, key=lambda i: i.get("_ts") or 0, reverse=True)
        # relevance — stable sort keeps the DB order as the tiebreak
        return sorted(items, key=lambda i: i.get("_score") or 0, reverse=True)

    for s in sections:
        s["items"] = _sort_items(s["items"])

    ctx = dict(
        q=raw,
        sections=sections,
        type_filter=type_filter,
        sort=sort,
        type_labels=type_labels,
        total=total,
        page_cap=PAGE_CAP,
    )
    # AJAX filter/sort changes (X-Requested-With set by the page's fetch) only
    # need the swappable results region, not the whole page chrome.
    if request.headers.get("X-Requested-With") == "fetch":
        return render_template("_search_results_region.html", **ctx)
    return render_template("search_results.html", **ctx)
