# SPDX-License-Identifier: AGPL-3.0-or-later
"""The admin search: its scoring, the search API and the results page. What it
looks through is in search_sections.py."""

from flask import jsonify, render_template, request
from flask_login import login_required

from .core import bp
from .search_sections import sections as _search_sections

# What the live "currently online" list calls the screen someone is on.
# Falls back to a tidied path when the endpoint isn't in the table.
_ENDPOINT_LABELS = {
    "main.index": "Overview",
    "main.marathon_dashboard": "Overview",
    "main.marathon_list": "Marathons",
    "main.marathon_groups": "Groups",
    "main.marathon_group": "A group's marathons",
    "main.marathon_fellowship": "A fellowship's marathons",
    "main.marathon_accounts": "Accounts",
    "main.marathon_account_view": "An account",
    "main.marathon_claims": "Claims",
    "main.marathon_programs": "Fellowship types",
    "main.marathon_desk_new_marathon": "Adding a marathon",
    "main.marathon_desk_edit_marathon": "Editing a marathon",
    "main.marathon_design": "Design & branding",
    "main.marathon_menu": "Header",
    "main.marathon_donations": "Donations",
    "main.media": "Files",
    "main.watchtower": "Watchtower",
    "main.watchtower_visitors": "Watchtower · Visitors",
    "main.watchtower_access": "Watchtower · Access",
    "main.watchtower_deletes": "Watchtower · Deletes",
    "main.watchtower_not_found": "Watchtower · 404s",
    "auth.users": "Settings → Users",
}


def _endpoint_label(endpoint, path):
    if endpoint and endpoint in _ENDPOINT_LABELS:
        return _ENDPOINT_LABELS[endpoint]
    if endpoint and endpoint.startswith("main.frontend_"):
        return "Website"
    if not path:
        return "—"
    # Strip the /tspro prefix and trim trailing slashes for a tidier
    # fallback on routes the lookup table hasn't covered.
    stub = path
    if stub.startswith("/tspro"):
        stub = stub[len("/tspro") :] or "/"
    return stub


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
