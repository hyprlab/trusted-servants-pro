# SPDX-License-Identifier: AGPL-3.0-or-later
"""Blog body blocks: reading time, sanitizing posted blocks, plain text,
and resolving categories and tags."""

import re

from ..models import BlogCategory, BlogTag, db
from .slugs import _normalize_slug, _unique_blog_taxonomy_slug


# ---------------------------------------------------------------------------
# Blog — long-form editorial posts with categories + tags. The same
# data table can serve many distinct frontend "blogs" by filtering
# the page-block on category/tag, which lets a fellowship host one
# blog per committee or group without parallel data tables.
# ---------------------------------------------------------------------------
def _estimate_reading_minutes(text):
    """Rough reading-time estimate. ~225 words per minute is the canonical
    number for English prose; we round up so a one-line post still
    reads as "1 min". Returns None on empty input so the column can
    stay NULL."""
    if not text:
        return None
    word_count = len(re.findall(r"\b\w+\b", text))
    if word_count <= 0:
        return None
    return max(1, (word_count + 224) // 225)


# Block types the visual blog-body editor knows how to render. The
# save handler drops unknown types so a tampered form post can't
# slip an arbitrary block schema into storage. Keep in sync with
# the JS palette in `static/js/post_body_editor/` AND the public
# render macro in `templates/_blog_blocks.html`.
_BLOG_BLOCK_TYPES = {
    "paragraph",
    "heading",
    "image",
    "button",
    "list",
    "quote",
    "callout",
    "separator",
    "video",
    "code",
    "section",
}


def _sanitize_blog_body_blocks(raw):
    """Normalize the JSON payload submitted by the visual block editor.
    Returns a JSON string ready for storage (or NULL when the input
    is empty / malformed). Strips unknown block types, coerces field
    types, caps string lengths, and limits nesting so a malicious
    form post can't smuggle arbitrary HTML or oversized payloads.

    The editor always submits a JSON array; the per-block ``data``
    dict is shaped by ``renderBlock()`` in post_body_editor/canvas.js."""
    import json

    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError):
        return None
    if not isinstance(parsed, list):
        return None
    out = _sanitize_blog_block_list(parsed, depth=0)
    if not out:
        return None
    return json.dumps(out, ensure_ascii=False)


def _sanitize_blog_block_list(items, depth):
    """Walk a list of `{type, data}` block dicts, drop unknown types,
    coerce each block's data through `_sanitize_blog_block_data`, and
    return the cleaned list. Hard caps:
      * 200 blocks per list
      * 1 level of nesting (the Section block carries its own
        children, but a Section can't contain another Section).
    Both caps protect the JSON column from forged or runaway payloads."""
    if not isinstance(items, list):
        return []
    out = []
    for entry in items[:200]:
        if not isinstance(entry, dict):
            continue
        t = entry.get("type")
        if t not in _BLOG_BLOCK_TYPES:
            continue
        # Disallow nested sections beyond depth 1 — keeps the schema
        # shallow and the editor predictable.
        if t == "section" and depth >= 1:
            continue
        d = entry.get("data") if isinstance(entry.get("data"), dict) else {}
        clean = _sanitize_blog_block_data(t, d, depth=depth)
        out.append({"type": t, "data": clean})
    return out


def _sanitize_blog_block_data(t, d, depth=0):
    """Per-type field coercion for the visual block editor. Each branch
    cherry-picks the fields it cares about so a forged payload can't
    smuggle extra keys into storage. Length caps are generous but
    bounded; rich-text fields (`md`) ride through the existing
    bleach-allowlist markdown filter on the render side, so storing
    raw markdown here is safe.

    ``depth`` lets the Section branch recursively sanitize its
    children with a depth +1 so nested sections are dropped."""

    def s(v, cap=10000):
        if v is None:
            return ""
        return str(v)[:cap]

    def margin_rem(v, default):
        # Margin inputs are numeric rem values. Coerce to float,
        # clamp to a sensible range, and round to 2 dp so we don't
        # persist 3.0000000001 noise from input rounding.
        try:
            n = float(v)
        except (TypeError, ValueError):
            return default
        if n < 0:
            n = 0
        elif n > 20:
            n = 20
        return round(n, 2)

    if t == "paragraph":
        return {"md": s(d.get("md"), 20000)}
    if t == "heading":
        try:
            lvl = int(d.get("level") or 2)
        except (TypeError, ValueError):
            lvl = 2
        lvl = lvl if lvl in (2, 3, 4) else 2
        return {"level": lvl, "text": s(d.get("text"), 400)}
    if t == "image":
        try:
            w = int(d.get("width_pct") or 100)
        except (TypeError, ValueError):
            w = 100
        w = max(20, min(100, w))
        align = (d.get("align") or "center").lower()
        if align not in ("left", "center", "right"):
            align = "center"
        # Box-shadow intensity. Empty string means no shadow; the
        # four named tiers (sm/md/lg/xl) match the recipes already
        # used by the page-builder image block in `_blocks.html`
        # so a writer who knows one knows the other.
        shadow = (d.get("shadow") or "").lower()
        if shadow not in ("", "sm", "md", "lg", "xl"):
            shadow = ""
        return {
            "src": s(d.get("src"), 1000),
            "alt": s(d.get("alt"), 400),
            "caption": s(d.get("caption"), 600),
            "align": align,
            "width_pct": w,
            "shadow": shadow,
            # Per-image vertical spacing — defaults to 1.5rem to
            # preserve the longstanding `.bb-image { margin: 1.5rem
            # auto }` CSS default, so existing posts keep their
            # familiar spacing until the writer dials it. Shares the
            # same `margin_rem` clamp the Section block uses.
            "margin_top": margin_rem(d.get("margin_top"), 1.5),
            "margin_bottom": margin_rem(d.get("margin_bottom"), 1.5),
        }
    if t == "button":
        style = (d.get("style") or "primary").lower()
        if style not in ("primary", "secondary"):
            style = "primary"
        align = (d.get("align") or "left").lower()
        if align not in ("left", "center", "right"):
            align = "left"
        return {
            "label": s(d.get("label"), 200) or "Click here",
            "url": s(d.get("url"), 1000) or "#",
            "style": style,
            "align": align,
            "new_tab": bool(d.get("new_tab")),
        }
    if t == "list":
        items = d.get("items") if isinstance(d.get("items"), list) else []
        clean_items = []
        for item in items[:200]:
            clean_items.append(s(item, 1000))
        return {"ordered": bool(d.get("ordered")), "items": clean_items}
    if t == "quote":
        return {"text": s(d.get("text"), 4000), "author": s(d.get("author"), 200)}
    if t == "callout":
        variant = (d.get("variant") or "info").lower()
        if variant not in ("info", "warn", "success", "danger"):
            variant = "info"
        return {"variant": variant, "title": s(d.get("title"), 200), "md": s(d.get("md"), 8000)}
    if t == "separator":
        return {}
    if t == "video":
        return {"url": s(d.get("url"), 1000), "caption": s(d.get("caption"), 400)}
    if t == "code":
        return {"lang": s(d.get("lang"), 40), "code": s(d.get("code"), 20000)}
    if t == "section":
        # Container block. Stores top + bottom margin (in rem) and a
        # recursive child block list. Inner sections are stripped by
        # the depth gate in `_sanitize_blog_block_list`.
        return {
            "margin_top": margin_rem(d.get("margin_top"), 3),
            "margin_bottom": margin_rem(d.get("margin_bottom"), 3),
            "blocks": _sanitize_blog_block_list(
                d.get("blocks") if isinstance(d.get("blocks"), list) else [], depth=depth + 1
            ),
        }
    return {}


def _blog_blocks_to_plain_text(blocks):
    """Best-effort plain-text projection of the block list. Used as the
    word-count source for the auto reading-time estimate. Skips block
    types that don't carry prose (image / separator / video URL)."""
    if not blocks:
        return ""
    bits = []
    for b in blocks:
        if not isinstance(b, dict):
            continue
        t = b.get("type")
        d = b.get("data") or {}
        if t == "paragraph":
            bits.append(str(d.get("md") or ""))
        elif t == "heading":
            bits.append(str(d.get("text") or ""))
        elif t == "list":
            for it in d.get("items") or []:
                bits.append(str(it))
        elif t == "quote":
            bits.append(str(d.get("text") or ""))
            bits.append(str(d.get("author") or ""))
        elif t == "callout":
            bits.append(str(d.get("title") or ""))
            bits.append(str(d.get("md") or ""))
        elif t == "code":
            bits.append(str(d.get("code") or ""))
        elif t == "image":
            bits.append(str(d.get("caption") or ""))
            bits.append(str(d.get("alt") or ""))
        elif t == "section":
            # Recurse into the section's children so prose inside a
            # section contributes to the reading-time estimate.
            bits.append(_blog_blocks_to_plain_text(d.get("blocks") or []))
    return " ".join(filter(None, bits))


def _resolve_blog_category_ids(form):
    """Pull selected category ids out of the multi-checkbox form. Filters
    out anything that doesn't resolve to an existing row so a stale
    deleted id doesn't error the save."""
    raw = form.getlist("category_ids") if hasattr(form, "getlist") else []
    out = []
    for v in raw:
        try:
            cid = int(v)
        except (TypeError, ValueError):
            continue
        if BlogCategory.query.get(cid):
            out.append(cid)
    return out


def _resolve_blog_tag_assignments(form):
    """Resolve tag assignments from the form. Supports two inputs:
    a multi-select of existing tag ids (``tag_ids``) AND a free-text
    field of comma-separated names (``tag_names_new``). New names are
    auto-created with a unique slug. Returns a list of BlogTag rows
    (existing + newly-added). Caller still has to commit."""
    raw_ids = form.getlist("tag_ids") if hasattr(form, "getlist") else []
    rows = []
    seen = set()
    for v in raw_ids:
        try:
            tid = int(v)
        except (TypeError, ValueError):
            continue
        t = BlogTag.query.get(tid)
        if t and t.id not in seen:
            seen.add(t.id)
            rows.append(t)
    new_names = (form.get("tag_names_new") or "").strip()
    if new_names:
        for raw_name in new_names.split(","):
            name = raw_name.strip()[:80]
            if not name:
                continue
            existing = BlogTag.query.filter(db.func.lower(BlogTag.name) == name.lower()).first()
            if existing:
                if existing.id not in seen:
                    seen.add(existing.id)
                    rows.append(existing)
                continue
            slug = _unique_blog_taxonomy_slug(BlogTag, _normalize_slug(name) or name.lower())
            tag = BlogTag(name=name, slug=slug)
            db.session.add(tag)
            db.session.flush()
            seen.add(tag.id)
            rows.append(tag)
    return rows
