# SPDX-License-Identifier: AGPL-3.0-or-later
"""The CSV source: WP All Export's Posts CSV or a generic WordPress CSV,
parsed into the importer's post shape."""

import csv
import io
import re
from datetime import datetime

from .acf import _classify_wp_status
from .fields import _ACF_ALIAS_SET, _CSV_BUILTIN_COLS

# ---------------------------------------------------------------------------
# CSV parser — accepts either WP All Export's "Posts" CSV or a generic
# WordPress CSV with `Title`, `Categories`, `Date`, `Content`, etc.
# ---------------------------------------------------------------------------


def parse_csv(file_obj, *, max_posts=2000):
    """Parse a WordPress posts CSV. Returns
    ``(posts, categories, tags, err)`` — categories and tags are
    each lists of ``{name, slug, description?}`` dicts. The CSV is
    expected to carry a ``Categories`` column (pipe / comma / semi-
    colon delimited); tags can ride in a separate ``Tags`` column.
    Sites that store everything in a single ``Tags`` column still
    parse — those values just become categories on the WordPress
    side, then map to whichever target the admin picks."""
    try:
        raw = file_obj.read().decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            file_obj.seek(0)
            raw = file_obj.read().decode("latin-1")
        except UnicodeDecodeError:
            return None, None, None, "Could not decode the CSV — expected UTF-8."
    reader = csv.DictReader(io.StringIO(raw))
    if not reader.fieldnames:
        return None, None, None, "CSV is empty or has no header row."

    has_separate_tags = any(
        (h or "").strip().lower() in ("tags", "post_tag", "post tags") for h in (reader.fieldnames or [])
    )
    posts = []
    cats_set = set()
    tags_set = set()
    for i, row in enumerate(reader):
        if i >= max_posts:
            break
        title = _csv_field(row, "Title", "post_title", "Post Title").strip()
        if not title:
            continue
        if has_separate_tags:
            # New shape — Tags column is a real WP tag list.
            cats_raw = _csv_field(row, "Categories", "post_category", "Category")
            tags_raw = _csv_field(row, "Tags", "post_tag", "post tags")
        else:
            # Legacy fallthrough — Tags column was synonymous with
            # Categories. Keep historical behavior so an old CSV
            # doesn't suddenly start dropping rows on the tag side.
            cats_raw = _csv_field(row, "Categories", "post_category", "Category", "Tags")
            tags_raw = ""
        cat_names = [c.strip() for c in re.split(r"[|;,]", cats_raw or "") if c.strip()]
        tag_names = [t.strip() for t in re.split(r"[|;,]", tags_raw or "") if t.strip()]
        for c in cat_names:
            cats_set.add(c)
        for t in tag_names:
            tags_set.add(t)
        date_raw = _csv_field(row, "Date", "post_date", "Published", "Publish Date")
        date_iso = ""
        datetime_iso = ""
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"):
            try:
                parsed = datetime.strptime(date_raw[:19], fmt)
                date_iso = parsed.date().isoformat()
                # Only emit a datetime when the source had real time
                # info; date-only formats round-trip back to date_iso.
                if fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                    datetime_iso = parsed.isoformat()
                else:
                    datetime_iso = date_iso
                break
            except (ValueError, IndexError):
                continue
        body = _csv_field(row, "Content", "post_content", "Body")
        excerpt = _csv_field(row, "Excerpt", "post_excerpt", "Summary").strip()
        author = _csv_field(row, "Author", "post_author").strip() or None
        slug = _csv_field(row, "Slug", "post_name", "URL Slug").strip()
        img_url = _csv_field(row, "Featured Image", "Image URL", "Attachment URL").strip() or None
        status = _csv_field(row, "Status", "post_status").strip()
        permalink = _csv_field(row, "Permalink", "URL", "Link").strip()
        is_draft = _classify_wp_status(status)
        # Harvest ACF / custom-field-style columns. We sniff for two
        # patterns: explicit ``acf_<name>`` prefix (WP All Export's
        # default for ACF fields) and any column whose name appears in
        # the mapper's known-alias set (so an admin who exports raw
        # field names without the prefix still lands their data in the
        # right slot). Built-in WP columns are excluded so a column
        # named ``Title`` doesn't get smuggled into the ACF dict.
        acf_csv = {}
        for col, val in row.items():
            if not col:
                continue
            v = (val or "").strip() if isinstance(val, str) else val
            if not v:
                continue
            key = None
            lcol = col.strip().lower()
            if lcol.startswith("acf_") or lcol.startswith("acf:"):
                key = col.strip()[4:]
            elif lcol.startswith("meta:"):
                key = col.strip()[5:]
            elif lcol in _ACF_ALIAS_SET and lcol not in _CSV_BUILTIN_COLS:
                key = col.strip()
            if key:
                acf_csv[key] = v
        posts.append(
            {
                "key": f"csv-{i + 1}",
                "wp_id": None,
                "title": title,
                "slug": slug,
                "summary": excerpt[:500],
                "body_html": body,
                "categories": cat_names,
                "tags": tag_names,
                "author_name": author,
                "date": date_iso,
                "datetime": datetime_iso,
                "featured_image_url": img_url,
                "is_draft": is_draft,
                "wp_status": status,
                "url": permalink,
                "acf": acf_csv,
            }
        )
    if not posts:
        return (
            None,
            None,
            None,
            (
                "No rows with a Title column. Make sure the CSV has a "
                "header row including Title (or post_title)."
            ),
        )
    cats_list = [{"name": n, "slug": "", "description": ""} for n in sorted(cats_set)]
    tags_list = [{"name": n, "slug": ""} for n in sorted(tags_set)]
    return posts, cats_list, tags_list, None


def _csv_field(row, *keys):
    for k in keys:
        v = row.get(k)
        if v is not None and str(v).strip():
            return str(v)
    return ""
