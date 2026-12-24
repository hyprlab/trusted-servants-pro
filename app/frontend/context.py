# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every public page renders with: the site, the shared template
context and its context processors, the enable gates, post visibility
and URLs, the client IP, and the page renderer with its heading index.
"""

from flask import redirect, render_template, request, url_for
from flask_login import current_user

from ..models import FrontendNavItem, Post, SiteSetting
from .blueprint import bp
from .layouts import _template_meta
from .themes import FOOTER_TEMPLATES, HEADER_TEMPLATES, HOMEPAGE_TEMPLATES, MEGAMENU_TEMPLATES


def _site():
    return SiteSetting.query.first()


def _frontend_context(site):
    """Shared context values for every frontend page."""
    if site is not None and site.is_marathon:
        from ..marathons.page_templates import page_context

        return page_context(site)
    header_tpl = _template_meta(
        HEADER_TEMPLATES,
        (site.frontend_header_template if site else None) or "classic",
    )
    # Resolve footer layout the same way as homepage: a CustomLayout row
    # of kind="footer" wins (drag-drop creations); otherwise fall back to
    # the hardcoded FOOTER_TEMPLATES prebuilts.
    import json as _json_footer

    from ..models import CustomLayout as _CL

    footer_key = (site.frontend_footer_template if site else None) or "classic"
    footer_blocks = None
    footer_partial = None
    fcl = _CL.query.filter_by(key=footer_key, kind="footer").first()
    if fcl:
        try:
            footer_blocks = _json_footer.loads(fcl.blocks_json or "[]")
        except (ValueError, TypeError):
            footer_blocks = []
        footer_partial = "frontend/footers/_custom.html"
    else:
        footer_tpl = _template_meta(FOOTER_TEMPLATES, footer_key)
        footer_partial = footer_tpl["partial"]
        footer_key = footer_tpl["key"]
    # Resolve homepage layout: prefer a CustomLayout matching the stored
    # key (covers seeded pre-built presets AND drag-drop creations); fall
    # back to the legacy hardcoded HOMEPAGE_TEMPLATES list.
    import json

    from ..models import CustomLayout

    homepage_key = (site.frontend_homepage_template if site else None) or "classic"
    homepage_blocks = None
    homepage_partial = None
    cl = CustomLayout.query.filter_by(key=homepage_key, kind="homepage").first()
    if cl:
        try:
            homepage_blocks = json.loads(cl.blocks_json or "[]")
        except (ValueError, TypeError):
            homepage_blocks = []
        homepage_partial = "frontend/homepages/_custom.html"
    else:
        homepage_tpl = _template_meta(HOMEPAGE_TEMPLATES, homepage_key)
        homepage_partial = homepage_tpl["partial"]
        homepage_key = homepage_tpl["key"]
    megamenu_tpl = _template_meta(
        MEGAMENU_TEMPLATES,
        (site.frontend_megamenu_template if site else None) or "recovery-blue",
    )
    nav_items = FrontendNavItem.query.order_by(FrontendNavItem.position, FrontendNavItem.id).all()
    from ..blocks import filtered_events, filtered_meetings, site_blocks
    from ..utility_bar import current_live_meeting, utility_bar_context

    block_content = site_blocks(site)
    meetings_groups = filtered_meetings(block_content.get("_meetings"))
    events_list = filtered_events(block_content.get("_events"), site=site)
    utility_bar = utility_bar_context(site)
    live_meeting = current_live_meeting(site) if utility_bar["show_live"] else None
    return {
        "site": site,
        "utility_bar": utility_bar,
        "live_meeting": live_meeting,
        "header_template_partial": header_tpl["partial"],
        "header_template_key": header_tpl["key"],
        "footer_template_partial": footer_partial,
        "footer_template_key": footer_key,
        "footer_blocks": footer_blocks,
        "homepage_template_partial": homepage_partial,
        "homepage_template_key": homepage_key,
        "homepage_blocks": homepage_blocks,
        "block_content": block_content,
        "meetings_groups": meetings_groups,
        "events_list": events_list,
        "megamenu_template_partial": megamenu_tpl["partial"],
        "megamenu_template_key": megamenu_tpl["key"],
        "nav_items": nav_items,
        "frontend_title": (site.frontend_title if site else None) or "Trusted Servants",
        "frontend_tagline": (site.frontend_tagline if site else None) or "A recovery fellowship portal.",
        "frontend_hero_heading": (site.frontend_hero_heading if site else None) or "You are not alone.",
        "frontend_hero_subheading": (site.frontend_hero_subheading if site else None)
        or "Find meetings, connect with your community, and take the next step in your recovery journey.",
        "frontend_about_heading": (site.frontend_about_heading if site else None) or "About the Fellowship",
        "frontend_about_body": (site.frontend_about_body if site else None) or "",
        "frontend_contact_heading": (site.frontend_contact_heading if site else None)
        or "Need Help Right Now?",
        "frontend_contact_body": (site.frontend_contact_body if site else None) or "",
    }


@bp.context_processor
def _inject_popups():
    """Surface every enabled popup to all public-frontend templates so the
    site-wide ``frontend/_popups.html`` partial (included in
    ``frontend/base.html``) can render them. Cheap query against a small
    table; failures degrade to no popups rather than 500ing the page."""
    try:
        from ..models import Popup

        popups = Popup.query.filter_by(is_enabled=True).order_by(Popup.id).all()
    except Exception:
        popups = []
    return {"popups": popups}


@bp.context_processor
def _inject_cookie_compliance():
    """Resolve the cookie-compliance state for the current visitor and
    surface it to every frontend template (the banner partial pulls
    from this). When the module is off, the resolved dict carries
    `enabled: False` and the partial renders nothing. Region inference
    runs per-request — never cached and never persisted."""
    try:
        from .. import cookie_compliance as cc
        from ..models import Page, SiteSetting

        site = SiteSetting.query.first()
        if not site or not getattr(site, "cookie_compliance_enabled", False):
            return {"cookie_compliance": {"enabled": False}}
        configured = getattr(site, "cookie_compliance_mode", "notice") or "notice"
        if getattr(site, "cookie_compliance_auto_region", True):
            effective = cc.infer_visitor_mode(request.headers, configured)
        else:
            effective = configured
        # Policy URL — internal Page wins over external URL when both set.
        policy_url = None
        if getattr(site, "cookie_compliance_policy_page_id", None):
            page = Page.query.get(site.cookie_compliance_policy_page_id)
            if page and page.site_kind == site.site_kind and page.is_published and not page.is_private:
                policy_url = "/" + page.slug
        if not policy_url and getattr(site, "cookie_compliance_policy_external_url", None):
            policy_url = site.cookie_compliance_policy_external_url
        return {
            "cookie_compliance": {
                "enabled": True,
                "mode": effective,
                "configured_mode": configured,
                "auto_region": getattr(site, "cookie_compliance_auto_region", True),
                "position": getattr(site, "cookie_compliance_position", "bottom-bar") or "bottom-bar",
                "title": getattr(site, "cookie_compliance_title", None) or "We use cookies",
                "body": getattr(site, "cookie_compliance_body", None)
                or (
                    "This site uses cookies to function. With your permission "
                    "we also use cookies to understand how the site is used."
                ),
                "accept_label": getattr(site, "cookie_compliance_accept_label", None) or "Accept",
                "reject_label": getattr(site, "cookie_compliance_reject_label", None)
                or ("Reject non-essential" if effective != "notice" else ""),
                "more_label": getattr(site, "cookie_compliance_more_label", None) or "Privacy policy",
                "policy_url": policy_url,
                # 0 is a real setting (a session cookie), so only a missing
                # value falls back to the default.
                "remember_days": (
                    365
                    if getattr(site, "cookie_compliance_remember_days", None) is None
                    else site.cookie_compliance_remember_days
                ),
            }
        }
    except Exception:
        return {"cookie_compliance": {"enabled": False}}


def _page_og(site, title=None, description=None, image_url=None):
    """Build the per-page Open Graph override context consumed by
    ``frontend/base.html``. Any arg left None / empty falls back to the
    site-wide ``frontend_og_*`` defaults set on Branding.

    Returns a dict ready to splat into ``render_template``::

        return render_template(..., **_page_og(site, title=m.title,
                                               image_url=...), **ctx)

    Callers pass an absolute URL for ``image_url`` (use ``_external=True``
    on ``url_for``) — crawlers like Slack / iMessage / Facebook reject
    relative paths and skip the preview when only a relative URL is
    advertised.

    ``description`` is collapsed to a single line and clipped to 280
    characters (a hair above Twitter's classic 200-char description
    sweet spot, comfortably under Facebook's 300-char hard ceiling).
    HTML / Markdown is stripped via the project's `safe_html` filter
    upstream of this call (callers may pass `.body` directly when they
    only have one content column to draw from — the clip below handles
    the unwrap)."""
    desc = (description or "").strip()
    if desc:
        # Collapse all whitespace runs to single spaces and drop
        # anything that looks like a leftover HTML tag — `summary`
        # columns are plain text but `body` columns may be Markdown
        # with embedded HTML and would otherwise emit angle-bracket
        # garbage to the link preview.
        import re as _re

        desc = _re.sub(r"<[^>]+>", " ", desc)
        desc = _re.sub(r"\s+", " ", desc).strip()
        if len(desc) > 280:
            desc = desc[:277].rstrip() + "…"
    return {
        "page_og_title": (title or "").strip() or None,
        "page_og_description": desc or None,
        "page_og_image_url": (image_url or "").strip() or None,
    }


def _frontend_gate(site):
    """Shared gating logic: return None when access is allowed, or a
    response (redirect / 404) when the visitor isn't allowed to see the
    public frontend.

    Module disabled OR frontend_enabled off:
      - signed-in visitors → /tspro dashboard (they're already in;
        bouncing them to login or showing 404 is confusing).
      - anonymous visitors → /tspro login.
    Module on but frontend_enabled off and the visitor IS a frontend
    editor → fall through to render the preview-mode frontend.
    """
    if not site or not site.frontend_module_enabled:
        if current_user.is_authenticated:
            return redirect(url_for("main.index"))
        return redirect(url_for("auth.login"))
    if not site.frontend_enabled:
        if current_user.is_authenticated and current_user.can_edit_frontend():
            return None  # admin/editor preview
        if current_user.is_authenticated:
            return redirect(url_for("main.index"))
        return redirect(url_for("auth.login"))
    return None


def _post_live_clause(site=None):
    """The complete public-visibility gate for posts. Chain it onto
    **every** public ``Post.query`` — a query that omits it leaks
    scheduled, draft, unreviewed, or admin-hidden posts, and because the
    omission is invisible until someone actually uses one of those
    states, it tends to go unnoticed. Callers add their own *topical*
    filters on top (is_event / is_announcement / is_archived); this
    clause owns "may the public see it at all".

    Four rules, in precedence order:

    1. ``is_pending_review`` — a visitor submission awaiting an admin
       decision is never public, and nothing overrides that.
    2. ``public_visibility == 'private'`` — the admin's explicit hide.
       Wins over every lifecycle flag.
    3. ``public_visibility == 'public'`` — the admin's explicit publish.
       Overrides both the draft flag and the publish schedule.
    4. otherwise ('auto', including the NULL legacy rows) — public once
       it isn't a draft and its ``published_at`` has arrived. A NULL
       ``published_at`` (legacy / WP imports) counts as arrived.

    Note what is *absent*: ``is_archived``. Archiving files a post under
    the public /archive — it doesn't unpublish it. Lists that want only
    live posts filter ``is_archived`` themselves.

    ``published_at`` is compared in site-local-naive to match how it's
    stored and parsed from the editor's datetime input.

    ``site`` is optional so callers that already hold the SiteSetting row
    (blocks/listings.py, search.py) can pass it instead of paying for another
    lookup; omitting it falls back to ``_site()`` as before."""
    from sqlalchemy import and_, or_

    from ..timezone import now_local_naive

    scheduled_ok = or_(
        Post.published_at.is_(None),
        Post.published_at <= now_local_naive(site if site is not None else _site()),
    )
    # NULL-safe comparisons: `col != 'private'` is NULL (→ excluded) on a
    # NULL row, so legacy rows are spelled out rather than relying on the
    # column default having backfilled them.
    not_private = or_(Post.public_visibility.is_(None), Post.public_visibility != "private")
    forced_public = Post.public_visibility == "public"
    return and_(
        Post.is_pending_review.is_(False),
        not_private,
        or_(forced_public, and_(Post.is_draft.is_(False), scheduled_ok)),
    )


def _post_in_archive(post):
    """True when the post is in the unified /archive — either explicitly
    archived OR an event whose end-time has already passed (in case the
    auto-archive sweep hasn't run yet). Detail pages use this to flip
    the back-link to "Archive" instead of the live list.

    ``event_ends_at`` is stored naive site-local (parsed from the HTML5
    ``datetime-local`` input the admin types into), so "has it passed?"
    must compare against site-local now, not UTC — otherwise an event
    ending at 7 pm Pacific would look "passed" any time after 11 am UTC
    that day."""
    if not post:
        return False
    if post.is_archived:
        return True
    if post.is_event:
        from ..models import SiteSetting
        from ..timezone import now_local_naive

        ref = post.event_ends_at or post.event_starts_at
        if ref and ref < now_local_naive(SiteSetting.query.first()):
            return True
    return False


def _post_url(post):
    """Canonical public URL for an event/announcement post. Returns
    ``/archive/<slug>`` for posts that live in the unified archive
    (matches `_post_in_archive`); otherwise the live ``/event/<slug>``
    or ``/announcement/<slug>`` URL. Returns "" when there is no slug
    to route to."""
    if not post:
        return ""
    from ..colors import slugify

    slug = getattr(post, "public_slug", None) or slugify(post.title or "")
    if not slug:
        return ""
    if _post_in_archive(post):
        return url_for("frontend.archive_detail", slug=slug)
    if getattr(post, "is_event", False):
        return url_for("frontend.event_detail", slug=slug)
    return url_for("frontend.announcement_detail", slug=slug)


def _render_page(page, site, *, sections=None, preview=False, unsaved=False):
    """Single render path for a Page → ``frontend/page.html``.

    Used by the homepage (``index``), the public ``page_detail``, and the
    editor preview. When ``sections`` is None the page's saved
    ``blocks_json`` is parsed; the preview route passes its own
    ``sections`` (the unsaved editor blocks) and ``preview=True`` so the
    template shows the preview banner. Page-level settings (background,
    layout, SEO) come from ``page``, which the preview may hand over with
    unsaved ones laid over it (``app/page_look.py``).
    """
    from ..builder.legacy import View
    from ..builder.legacy import load as _load_tree

    # The content is a tree of elements, or the list of sections pages
    # were saved as before the builder (app/builder/legacy.py); either
    # way `sections` is the old list, which the heading anchors, the
    # meetings and events data and the Lottie check below walk, and
    # `page_view` renders it (app/builder/ts_render.py).
    tree = _load_tree(page.blocks_json if sections is None else sections)
    page_view = View(tree)
    sections = page_view.sections
    toc_items = _collect_page_headings(sections)
    has_lottie = _sections_have_block_type(sections, "lottie")
    # Per-block data hydration (meetings / events) keyed by block id, so
    # the data-driven blocks stay live in the preview too.
    from ..blocks import filtered_events, filtered_meetings

    pp_meetings_groups_by_id = {}
    pp_events_list_by_id = {}

    def _hydrate(blocks):
        for b in blocks or []:
            if not isinstance(b, dict):
                continue
            bid = b.get("id") or ""
            t = b.get("type")
            d = b.get("data") or {}
            if t == "meetings" and bid:
                pp_meetings_groups_by_id[bid] = filtered_meetings(d)
            elif t == "events" and bid:
                pp_events_list_by_id[bid] = filtered_events(d, site=site)
            elif t == "container":
                _hydrate((d or {}).get("blocks") or [])

    for _sec in sections or []:
        if isinstance(_sec, dict):
            _hydrate(_sec.get("blocks") or [])
    og = _page_og(
        site,
        title=page.og_title or page.title,
        description=page.og_description,
        image_url=(
            url_for("public.public_page_og_image", page_id=page.id, _external=True)
            if page.og_image_filename
            else None
        ),
    )
    return render_template(
        "frontend/page.html",
        page=page,
        sections=sections,
        page_view=page_view,
        toc_items=toc_items,
        has_lottie=has_lottie,
        pp_meetings_groups_by_id=pp_meetings_groups_by_id,
        pp_events_list_by_id=pp_events_list_by_id,
        preview_mode=preview,
        preview_unsaved=unsaved,
        **og,
        **_page_context(site, tree),
    )


def _page_context(site, tree):
    if site is not None and site.is_marathon:
        from ..marathons.page_templates import page_context

        return page_context(site, tree)
    return _frontend_context(site)


def _client_ip():
    """Client IP for logging a submission, preferring an IPv4 form.

    Resolution order:
      1. Cloudflare's optional ``CF-Pseudo-IPv4`` header — an IPv4 the CF
         edge derives for IPv6 visitors when "Pseudo IPv4" is enabled.
      2. The ProxyFix / CF-Connecting-IP resolved ``remote_addr``.
    An IPv4-mapped IPv6 address (``::ffff:1.2.3.4``) is unwrapped to its
    dotted-quad IPv4. A genuine IPv6 visitor (no IPv4 equivalent) is
    returned as-is — that's their real address."""
    import ipaddress

    pseudo = (request.headers.get("CF-Pseudo-IPv4") or "").strip()
    raw = pseudo or (request.remote_addr or "")
    if not raw:
        return "unknown"
    try:
        addr = ipaddress.ip_address(raw)
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
    except ValueError:
        pass
    return raw


def _sections_have_block_type(sections, block_type):
    """Recursively scan `sections` for any block of `block_type`.
    Used by the page route to decide whether to load the Lottie player
    (and any future block type that needs a one-off vendor script).
    """
    # A builder element stands in the list as "hw:<type>" (builder/legacy.py);
    # Lottie is one of those now.
    types = {block_type, "hw:" + block_type}

    def _walk(blocks):
        for b in blocks or []:
            if not isinstance(b, dict):
                continue
            if b.get("type") in types:
                return True
            if _walk((b.get("data") or {}).get("blocks") or []):
                return True
        return False

    for sec in sections or []:
        if isinstance(sec, dict):
            if _walk(sec.get("blocks") or []):
                return True
    return False


def _collect_page_headings(sections):
    """Walk every block in `sections` (recursing into containers) and
    return a flat list of `{level, text, anchor}` dicts in document
    order. Powers the wiki-sidebar block's TOC: each heading block on
    the page becomes a jump-link in the sidebar list.

    Side effect: mutates each visited heading block in-place to add an
    `_anchor` key on its `data` dict so the renderer can stamp the
    matching `id="…"` on its `<hN>` without redoing the slug + dup-
    counting logic. Anchors are stable for a given page-render but
    re-derived each request, so heading text edits flow through
    immediately.

    Only includes blocks of type 'heading' — section titles are not
    listed here because we no longer auto-render them as headings, and
    the admin can drop a Heading block at the top of a section if they
    want it in the TOC."""
    import html as _html
    import re as _re

    out = []
    seen = {}

    def _slug(text):
        s = (text or "").lower()
        s = _re.sub(r"[^a-z0-9]+", "-", s).strip("-")
        if not s:
            s = "section"
        # Ensure uniqueness — duplicate headings get -2, -3, …
        if s in seen:
            seen[s] += 1
            s = f"{s}-{seen[s]}"
        else:
            seen[s] = 1
        return s

    def _walk(blocks):
        for b in blocks or []:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            d = b.get("data") or {}
            if t == "hw:heading":
                # The builder's Heading (builder/legacy.py): its text is HTML
                # and its level is its tag.
                c = ((d.get("props") or {}).get("content") or {}).get("content") or {}
                tag = str(c.get("tags") or "h2")
                if tag not in ("h1", "h2", "h3", "h4", "h5", "h6"):
                    continue
                text = _html.unescape(_re.sub(r"<[^>]*>", "", str(c.get("text") or ""))).strip()
                if not text:
                    continue
                lvl = max(2, min(int(tag[1]), 6))
                anchor = _slug(text)
                d["_anchor"] = anchor
                b["data"] = d
                out.append({"level": lvl, "text": text, "anchor": anchor})
                continue
            if t == "heading":
                text = (d.get("text") or "").strip()
                if not text:
                    continue
                lvl = d.get("level") or 3
                try:
                    lvl = int(lvl)
                except (TypeError, ValueError):
                    lvl = 3
                lvl = max(2, min(lvl, 6))
                anchor = _slug(text)
                d["_anchor"] = anchor
                b["data"] = d
                out.append({"level": lvl, "text": text, "anchor": anchor})
            elif isinstance(d.get("blocks"), list):
                _walk(d.get("blocks") or [])

    for sec in sections:
        if isinstance(sec, dict):
            _walk(sec.get("blocks") or [])
    return out
