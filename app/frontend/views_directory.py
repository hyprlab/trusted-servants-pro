# SPDX-License-Identifier: AGPL-3.0-or-later
"""The print list, the literature library and the fellowships list."""

from flask import abort, render_template, request

from ..models import Meeting
from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .context import _frontend_context, _frontend_gate, _site
from .layouts import FELLOWSHIPS_LIST_TEMPLATES, _template_meta
from .template_settings import template_css_vars, template_settings


@bp.route("/printlist")
@bp.route("/printlist.pdf", endpoint="printlist_pdf")
@public_section("Print list")
def printlist():
    """Branded, print-optimized meeting schedule.

    Two endpoints, one render path:
      * ``/printlist``     — the on-screen view; carries Print + Download
                             buttons that the print stylesheet hides.
      * ``/printlist.pdf`` — the same HTML rendered to PDF via WeasyPrint
                             and returned as a download.

    Layout target: 2 letter-sized pages. A two-column flow inside each
    @page brings ~30 meetings into ~2 pages without crowding. Brand
    palette pulls from the active utility-bar bg colour with sensible
    print-friendly fallbacks; logo (if set) lands top-left of the
    header band.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    from sqlalchemy.orm import joinedload

    from ..models import Location

    meetings = (
        Meeting.query.options(joinedload(Meeting.schedules)).filter(Meeting.archived_at.is_(None)).all()
    )
    location_by_name = {}
    for _l in Location.query.all():
        if _l.name:
            location_by_name[_l.name.strip().lower()] = _l
    _day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    day_buckets = [{"day": i, "label": _day_labels[i], "items": []} for i in range(7)]
    for m in meetings:
        loc_norm = (m.location or "").strip().lower()
        loc_rec = location_by_name.get(loc_norm) if loc_norm else None
        for s in m.schedules:
            if 0 <= s.day_of_week < 7:
                day_buckets[s.day_of_week]["items"].append(
                    {"schedule": s, "meeting": m, "location_record": loc_rec}
                )
    for bucket in day_buckets:
        bucket["items"].sort(
            key=lambda it: ((it["schedule"].start_time or "99:99"), (it["meeting"].name or "").lower())
        )
    # Display order Sun → Sat (US calendar convention). The underlying
    # day_of_week enum stays 0=Mon..6=Sun; we just rotate the buckets
    # so Sunday renders first. Matches the meetings_list ordering.
    day_buckets = [day_buckets[6]] + day_buckets[:6]
    from ..timezone import now_in

    generated_at = now_in(site)
    site_title = (site.frontend_title if site else None) or "Trusted Servants"
    tagline = (site.frontend_tagline if site else None) or ""
    subheading = (site.frontend_printlist_subheading if site else None) or ""
    website = (site.frontend_printlist_website if site else None) or ""
    page_size = (site.frontend_printlist_page_size if site else None) or "letter"
    if page_size not in ("letter", "legal"):
        page_size = "letter"
    is_pdf = request.endpoint == "frontend.printlist_pdf"
    html = render_template(
        "frontend/printlist.html",
        site=site,
        meetings_by_day=day_buckets,
        total_meetings=len(meetings),
        generated_at=generated_at,
        frontend_title=site_title,
        frontend_tagline=tagline,
        printlist_subheading=subheading,
        printlist_website=website,
        printlist_page_size=page_size,
        is_pdf=is_pdf,
    )
    if not is_pdf:
        return html
    # PDF render path. base_url lets WeasyPrint resolve site-relative
    # URLs in the rendered HTML; the fetcher then reads the logo at
    # /site-branding/frontend-logo from disk and refuses everything else,
    # so a forged Host header can't make the server fetch from it.
    # write_pdf returns raw bytes; we wrap them in a Flask response with
    # the correct Content-Disposition so browsers download instead of
    # inline-rendering.
    from flask import current_app
    from flask import request as _req
    from weasyprint import HTML

    from ..pdf_fetch import PdfUrlFetcher

    pdf_bytes = HTML(string=html, base_url=_req.url_root, url_fetcher=PdfUrlFetcher()).write_pdf()
    safe_title = (
        "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in site_title).strip() or "meetings"
    )
    filename = f"{safe_title} - Meeting Schedule.pdf"
    resp = current_app.make_response(pdf_bytes)
    resp.headers["Content-Type"] = "application/pdf"
    resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


@bp.route("/library")
@public_section("Library")
def literature_library():
    """Public Literature Library page.

    Every ``Library`` row flagged ``public_visible=True`` becomes a
    section; within each section every ``LibraryItem`` whose
    ``public_visible`` is also True renders as a card with whatever
    surface the item carries (uploaded file, external URL, or
    pasted-body lightbox). Libraries with no surfaceable items after
    the filter are dropped so visitors don't see empty headings.

    Page chrome mirrors ``/archive`` — same sidebar rail with live
    search + filter pills (libraries instead of years), same palette,
    same width admin (boxed/full + max-width + padding pulls from the
    Events list settings). The search blob covers the item title,
    library name, file name, and category tags so a query for
    "anonymity" hits any item whose body or category mentions it.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    ctx = _frontend_context(site)
    from ..models import Library

    libs = (
        Library.query.filter(Library.public_visible.is_(True))
        # Archived libraries drop off the public page, the same way
        # archived meetings do everywhere else in this module.
        .filter(Library.archived_at.is_(None))
        .order_by(Library.name)
        .all()
    )
    library_buckets = []
    total_items = 0
    for lib in libs:
        # Library.items is a dynamic relationship — materialise with
        # .all() and apply the per-item public flag in Python so this
        # path doesn't issue a second SELECT per item.
        items = [it for it in lib.items.all() if it.public_visible]
        if not items:
            continue
        library_buckets.append(
            {
                "id": lib.id,
                "name": lib.name,
                "description": lib.description,
                "items": items,
            }
        )
        total_items += len(items)

    # Per-item search blob — covers title, library name, file name,
    # and category tags so a single query hits across surfaces. Same
    # punctuation strip as the meetings sidebar so apostrophes /
    # quotes / commas don't break matches.
    import re as _re_search

    _PUNCT_STRIP_RE = _re_search.compile(r"[‘’'?!.,;\"“”()\[\]{}]")

    def _item_blob(it, lib_name):
        parts = [it.title.lower() if it.title else "", lib_name.lower() if lib_name else ""]
        if it.original_filename:
            parts.append(it.original_filename.lower())
        if it.url:
            parts.append(it.url.lower())
        for c in it.categories or []:
            parts.append(c.name.lower())
        return _PUNCT_STRIP_RE.sub("", " ".join(p for p in parts if p))

    search_blobs = {}
    for bucket in library_buckets:
        for it in bucket["items"]:
            search_blobs[it.id] = _item_blob(it, bucket["name"])

    # Reuse the events-list width / padding admin settings — same shell
    # as the archive page so the literature library inherits the same
    # horizontal geometry without yet another set of admin controls.
    width_mode = (site.frontend_events_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_events_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_events_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))

    return render_template(
        "frontend/literature_library.html",
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        library_buckets=library_buckets,
        total_items=total_items,
        search_blobs=search_blobs,
        **ctx,
    )


@bp.route("/fellowships")
@public_section("Fellowships", gate=lambda s: bool(getattr(s, "frontend_fellowships_enabled", False)))
def fellowships_list():
    """Public Fellowships Index page.

    Renders the admin-curated list of peer recovery fellowships (Crystal
    Meth Anonymous, AA, NA, OA, etc.) the admin manages from Settings →
    Global. Each row carries a name, a Virtual / Regional flag, an
    optional country + state/region, and the fellowship's website URL.
    Page chrome mirrors /archive + /library: a sticky sidebar rail with
    live search, virtual/regional toggle checkboxes, per-country filter
    pills, and a sort selector; the main column groups cards under
    country headings (Virtual gets its own bucket) and renders each
    fellowship as a card with the website CTA.

    The 404 gate honours ``frontend_fellowships_enabled`` so the page
    behaves like every other admin-controlled public surface — toggling
    it off in the admin Templates panel hides the route, /siteindex
    entry, and search index entries in lockstep.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "frontend_fellowships_enabled", False):
        abort(404)
    ctx = _frontend_context(site)

    from datetime import datetime

    from ..models import Fellowship

    rows = Fellowship.query.order_by(Fellowship.sort_order, Fellowship.id).all()

    # Pre-compute the country buckets (one bucket per country observed
    # in the data, plus a "Virtual" bucket for is_virtual rows). The
    # default sort order chosen by the admin decides which bucket
    # heading reads first; the sidebar's sort selector lets visitors
    # re-order on the fly via JS without re-querying the server.
    sort_mode = (site.frontend_fellowships_list_sort_mode if site else None) or "name-asc"
    if sort_mode not in ("name-asc", "name-desc", "country-asc", "newest", "oldest"):
        sort_mode = "name-asc"

    # Map each fellowship to a {country -> bucket} structure for the
    # initial server-rendered layout. Virtual fellowships go under a
    # synthetic "Virtual" bucket so the sidebar's country pills and
    # the main column's section headings stay in sync.
    from collections import OrderedDict

    country_buckets_map = OrderedDict()

    def _country_label(f):
        if f.is_virtual:
            return "Virtual"
        return (f.country or "").strip() or "Other"

    # First-pass: collect rows sorted by initial sort.
    if sort_mode == "name-asc":
        rows.sort(key=lambda f: (f.name or "").lower())
    elif sort_mode == "name-desc":
        rows.sort(key=lambda f: (f.name or "").lower(), reverse=True)
    elif sort_mode == "country-asc":
        rows.sort(
            key=lambda f: (
                1 if f.is_virtual else 0,  # virtual to the end of country sort
                ((f.country or "").lower()),
                ((f.state_region or "").lower()),
                (f.name or "").lower(),
            )
        )
    elif sort_mode == "newest":
        rows.sort(key=lambda f: f.created_at or datetime.min, reverse=True)
    elif sort_mode == "oldest":
        rows.sort(key=lambda f: f.created_at or datetime.min)

    for f in rows:
        label = _country_label(f)
        country_buckets_map.setdefault(label, []).append(f)

    country_buckets = [{"country": k, "items": v} for k, v in country_buckets_map.items()]

    # Per-row search blob — punctuation-stripped lowercase fragments
    # covering name, country, state/region, and URL host so a query
    # for "ireland" hits any Irish fellowship row and a query for
    # "anonymous" matches every Anonymous fellowship's name. Same
    # regex shape as every other client-side search blob on the site.
    import re as _re_search

    _PUNCT_STRIP_RE = _re_search.compile(r"[‘’'?!.,;\"“”()\[\]{}]")

    def _row_blob(f):
        bits = [
            (f.name or "").lower(),
            (f.country or "").lower(),
            (f.state_region or "").lower(),
            "virtual online" if f.is_virtual else "regional",
        ]
        if f.url:
            bits.append(f.url.lower())
        return _PUNCT_STRIP_RE.sub("", " ".join(b for b in bits if b))

    search_blobs = {f.id: _row_blob(f) for f in rows}

    tpl = _template_meta(
        FELLOWSHIPS_LIST_TEMPLATES, (site.frontend_fellowships_list_template if site else None) or "sidebar"
    )
    _tpl_settings = template_settings(site, "fellowships_list", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    tpl_dynbg_key = _tpl_settings.get("bg_dynamic_key") or (
        site.frontend_fellowships_list_bg_dynamic_key if site else None
    )
    tpl_dynbg_config = {
        "overlay": _tpl_settings.get("bg_dynbg_overlay"),
        "colors": _tpl_settings.get("bg_dynbg_colors") or [],
        "overlay_scope": _tpl_settings.get("bg_dynbg_overlay_scope"),
        "overlay_size": _tpl_settings.get("bg_dynbg_overlay_size"),
        "overlay_intensity": _tpl_settings.get("bg_dynbg_overlay_intensity"),
        "randomize_colors": _tpl_settings.get("bg_dynbg_randomize_colors", False),
        "randomize_positions": _tpl_settings.get("bg_dynbg_randomize_positions", False),
        "animate": _tpl_settings.get("bg_dynbg_animate", True),
        "tone": _tpl_settings.get("bg_dynbg_tone"),
        # `v` marks a config written since the light/dark rework and
        # `pastel_light` is the retired light-mode wash; both are read
        # only by the classic-recipe fallback (see dynbg.render_key).
        "v": _tpl_settings.get("bg_dynbg_v"),
        "pastel_light": _tpl_settings.get("bg_dynbg_pastel_light"),
        "modes": _tpl_settings.get("bg_dynbg_modes"),
        "knobs": _tpl_settings.get("bg_dynbg_knobs", {}),
    }

    width_mode = (site.frontend_fellowships_list_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_fellowships_list_max_width) if site else 1160
    except (TypeError, ValueError):
        max_width = 1160
    max_width = max(640, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_fellowships_list_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))

    heading = (site.frontend_fellowships_list_heading if site else None) or "Fellowships"
    subheading = (
        site.frontend_fellowships_list_subheading if site else None
    ) or "Sister recovery fellowships, with links to their own pages."

    # Total counts for the rail (per-pill counts come straight off the
    # bucket lists). `virtual_count` and `regional_count` drive the
    # type-toggle checkbox labels in the rail.
    virtual_count = sum(1 for f in rows if f.is_virtual)
    regional_count = len(rows) - virtual_count

    return render_template(
        "frontend/fellowships_list.html",
        fellowships=rows,
        country_buckets=country_buckets,
        search_blobs=search_blobs,
        sort_mode=sort_mode,
        heading=heading,
        subheading=subheading,
        list_partial=tpl["partial"],
        list_template_key=tpl["key"],
        list_width_mode=resolve_width(site, width_mode, max_width)[0],
        list_max_width=resolve_width(site, width_mode, max_width)[1],
        list_padding_pct=pad_pct,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_config=tpl_dynbg_config,
        virtual_count=virtual_count,
        regional_count=regional_count,
        **ctx,
    )
