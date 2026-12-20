# SPDX-License-Identifier: AGPL-3.0-or-later
"""The WordPress REST source: posts, categories and tags fetched over the
REST API and normalized into the importer's post shape."""

import re

import requests

from .acf import _classify_wp_status
from .fields import MAX_FETCH_POSTS
from .net import safe_get

# ---------------------------------------------------------------------------
# WordPress REST fetcher
# ---------------------------------------------------------------------------


def fetch_wp(site_url, user, app_password, *, max_posts=MAX_FETCH_POSTS):
    """Fetch posts + categories + tags via WP REST API.

    Returns ``(posts, categories, tags, error_msg)`` — on failure
    ``posts`` / ``categories`` / ``tags`` are None and ``error_msg`` is
    a human-readable string.

    Authentication uses HTTP Basic with the admin's WP "Application
    Password" (recommended) or username + password. Anonymous fetches
    work too — pass ``user=None`` and only published posts will be
    returned.
    """
    site_url = (site_url or "").strip().rstrip("/")
    if not site_url:
        return None, None, None, "WordPress site URL is required."
    if not site_url.startswith(("http://", "https://")):
        site_url = "https://" + site_url
    base = site_url + "/wp-json/wp/v2"
    auth = (user, app_password) if (user and app_password) else None

    cats_by_id = {}
    page = 1
    while True:
        try:
            r = safe_get(f"{base}/categories", auth=auth, params={"per_page": 100, "page": page})
        except requests.RequestException as e:
            return None, None, None, f"Could not reach {base}/categories: {e}"
        if r.status_code == 404:
            return (
                None,
                None,
                None,
                (f"WP REST API not reachable at {base} (404). Make sure permalinks are not set to plain."),
            )
        if r.status_code in (401, 403):
            return (
                None,
                None,
                None,
                (f"Authentication failed ({r.status_code}). Verify the username and Application Password."),
            )
        if r.status_code != 200:
            break
        chunk = r.json()
        if not chunk:
            break
        for c in chunk:
            cats_by_id[c["id"]] = {
                "name": c.get("name", ""),
                "slug": (c.get("slug") or "").strip(),
                "description": _strip_html(c.get("description") or "").strip(),
            }
        if len(chunk) < 100:
            break
        page += 1

    # Tags (WP REST exposes tag taxonomies separately from categories).
    # Same pagination shape; failure to reach /tags is non-fatal — the
    # site might just have tags disabled. We zero-fill the dict and
    # carry on so the wizard can still run on category-only sites.
    tags_by_id = {}
    page = 1
    while True:
        try:
            r = safe_get(f"{base}/tags", auth=auth, params={"per_page": 100, "page": page})
        except requests.RequestException:
            break
        if r.status_code == 400 and page > 1:
            break
        if r.status_code != 200:
            break
        chunk = r.json()
        if not chunk:
            break
        for t in chunk:
            tags_by_id[t["id"]] = {
                "name": t.get("name", ""),
                "slug": (t.get("slug") or "").strip(),
            }
        if len(chunk) < 100:
            break
        page += 1

    posts = []
    page = 1
    # When authenticated we also request `trash` so WP-trashed posts (the
    # closest built-in equivalent of "archived") surface in the wizard.
    # Custom plugin-registered statuses with names containing "archive"
    # are surfaced opportunistically via _classify_wp_status — if they're
    # publicly queryable they come through under the publish branch; if
    # not, the admin would need to register them as REST-queryable on
    # their WP site. Fallback retries without trash if WP rejects it
    # (older versions or sites that hide trash from REST).
    statuses_with_trash = "publish,draft,private,pending,trash" if auth else "publish"
    statuses_basic = "publish,draft,private,pending" if auth else "publish"
    statuses = statuses_with_trash
    trash_dropped = False
    while len(posts) < max_posts:
        try:
            r = safe_get(
                f"{base}/posts",
                auth=auth,
                params={
                    "per_page": 50,
                    "page": page,
                    "_embed": "1",
                    "status": statuses,
                    "orderby": "date",
                    "order": "desc",
                },
            )
        except requests.RequestException as e:
            return None, None, None, f"Could not fetch posts: {e}"
        # WP returns 400 ("rest_invalid_param") when a status name isn't
        # accepted (e.g. trash on a hardened install). Drop trash and
        # retry once on the same page so we still get publish/draft.
        if r.status_code == 400 and not trash_dropped and statuses == statuses_with_trash:
            statuses = statuses_basic
            trash_dropped = True
            continue
        if r.status_code == 400 and page > 1:
            # WP returns 400 ("rest_post_invalid_page_number") when paginated
            # past the last page — treat as end-of-list.
            break
        if r.status_code in (401, 403):
            return (
                None,
                None,
                None,
                (f"Authentication failed ({r.status_code}). Verify the username and Application Password."),
            )
        if r.status_code != 200:
            break
        chunk = r.json()
        if not chunk:
            break
        for p in chunk:
            posts.append(_normalize_rest_post(p, cats_by_id, tags_by_id))
        if len(chunk) < 50:
            break
        page += 1

    cats = sorted(
        (
            {"name": v["name"], "slug": v.get("slug", ""), "description": v.get("description", "")}
            for v in cats_by_id.values()
            if v.get("name")
        ),
        key=lambda c: c["name"].lower(),
    )
    tags = sorted(
        ({"name": v["name"], "slug": v.get("slug", "")} for v in tags_by_id.values() if v.get("name")),
        key=lambda t: t["name"].lower(),
    )

    # Legacy ACF-REST fallback. When the modern /wp/v2/posts endpoint
    # returned no ACF data on any post, try the older /acf/v3/posts/<id>
    # namespace once per post (this is the route exposed by the
    # standalone "ACF to REST API" plugin and by ACF Pro on sites that
    # haven't enabled show_in_rest on each field group). We cap the
    # follow-up requests so a hundred-post import doesn't fan out into
    # a hundred extra GETs.
    if posts and not any(p.get("acf") for p in posts):
        fb = _acf_fallback_fetch(site_url, auth, posts)
        if fb:
            for p in posts:
                payload = fb.get(p.get("wp_id"))
                if payload:
                    p["acf"] = _flatten_acf(payload)

    return posts, cats, tags, None


def _acf_fallback_fetch(site_url, auth, posts, *, max_lookups=200):
    """Per-post fetch of /acf/v3/posts/<id> for sites that don't expose
    ACF on the standard /wp/v2/posts route. Returns ``{wp_id: acf_dict}``;
    silently returns ``{}`` when the namespace 404s on the first probe so
    sites without the legacy plugin pay one cheap request total.
    """
    base = site_url.rstrip("/") + "/wp-json/acf/v3/posts"
    out = {}
    for i, p in enumerate(posts[:max_lookups]):
        pid = p.get("wp_id")
        if not pid:
            continue
        try:
            r = safe_get(f"{base}/{pid}", auth=auth)
        except requests.RequestException:
            return out
        if r.status_code == 404 and i == 0:
            return {}  # legacy namespace not installed
        if r.status_code != 200:
            continue
        try:
            data = r.json()
        except ValueError:
            continue
        acf = (data or {}).get("acf") or {}
        if isinstance(acf, dict) and acf:
            out[pid] = acf
    return out


def _normalize_rest_post(p, cats_by_id, tags_by_id=None):
    """Reduce a WP REST post object to the importer's flat dict shape."""
    cat_ids = p.get("categories") or []
    cat_names = [
        cats_by_id[cid]["name"] for cid in cat_ids if cats_by_id.get(cid) and cats_by_id[cid].get("name")
    ]

    tag_ids = p.get("tags") or []
    tag_names = []
    if tags_by_id:
        tag_names = [
            tags_by_id[tid]["name"] for tid in tag_ids if tags_by_id.get(tid) and tags_by_id[tid].get("name")
        ]

    img_url = None
    embedded = p.get("_embedded") or {}
    media = (embedded.get("wp:featuredmedia") or [None])[0]
    if isinstance(media, dict):
        img_url = media.get("source_url") or ((media.get("media_details") or {}).get("sizes") or {}).get(
            "full", {}
        ).get("source_url")

    author_name = None
    authors = embedded.get("author") or []
    if authors and isinstance(authors[0], dict):
        author_name = (authors[0].get("name") or "").strip() or None

    title = (p.get("title") or {}).get("rendered") or ""
    excerpt = (p.get("excerpt") or {}).get("rendered") or ""
    body = (p.get("content") or {}).get("rendered") or ""

    is_draft = _classify_wp_status(p.get("status"))

    # Full WP publish timestamp — stored as an ISO string so the
    # commit phase can parse it into a real datetime for
    # ``published_at`` on the resulting row, preserving the original
    # post date through the import. ``date`` (YYYY-MM-DD only) stays
    # for the existing event_starts_at fallback.
    raw_date = p.get("date") or p.get("date_gmt") or ""
    # ACF custom fields — modern ACF (≥5.11) appends an `acf` key to the
    # standard /wp/v2/posts response when each field group has
    # `show_in_rest` enabled. We capture it raw here; the importer's
    # ACF mapper (`_extract_acf_map`) walks the dict, flattens nested
    # group fields, and resolves recognised field names to our Post
    # columns at commit time.
    acf_raw = p.get("acf") or {}
    if not isinstance(acf_raw, dict):
        acf_raw = {}
    return {
        "key": f"wp-{p.get('id')}",
        "wp_id": p.get("id"),
        "title": _strip_html(title),
        "slug": (p.get("slug") or "").strip(),
        "summary": _strip_html(excerpt).strip()[:500],
        "body_html": body,
        "categories": cat_names,
        "tags": tag_names,
        "author_name": author_name,
        "date": raw_date[:10],
        "datetime": raw_date,
        "featured_image_url": img_url,
        "is_draft": is_draft,
        "wp_status": p.get("status") or "",
        "url": p.get("link") or "",
        "acf": _flatten_acf(acf_raw),
    }


def _flatten_acf(d, prefix=""):
    """Recursively flatten an ACF payload into a flat dict whose keys are
    dotted paths (``event_details.start_date``) and whose values are
    scalars / lists / dicts left intact at the leaf. Nested groups are
    the most common ACF nesting; repeater rows are kept as lists of
    dicts under their parent name (the mapper can read either form).

    Empty strings / ``False`` / ``None`` are pruned so the resolver
    never matches an empty leaf when a richer alias exists. Filters out
    WP-internal helper keys (``_<name>``) that ACF emits for sibling
    metadata."""
    if not isinstance(d, dict):
        return {}
    out = {}
    for k, v in d.items():
        if not isinstance(k, str) or k.startswith("_"):
            continue
        if v is None or v == "" or v is False:
            continue
        path = f"{prefix}{k}"
        if isinstance(v, dict):
            # Nest one level deep for groups; also stamp the parent
            # path so a mapper looking for "event_details" can pick up
            # the whole sub-dict.
            out[path] = v
            for sk, sv in _flatten_acf(v, prefix=path + ".").items():
                out[sk] = sv
        else:
            out[path] = v
    return out


def _strip_html(s):
    if not s:
        return ""
    import html as _html

    txt = re.sub(r"<[^>]+>", "", str(s))
    return _html.unescape(txt).strip()
