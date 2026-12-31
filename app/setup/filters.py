# SPDX-License-Identifier: AGPL-3.0-or-later
"""Jinja filters: file types, HTML sanitizing and Markdown, HTML truncation,
and formatting of names, times, phone numbers, URLs, key fingerprints and
the colors and lengths stored in block data."""

import re
from datetime import UTC

import markdown as md_lib
import nh3
from markupsafe import Markup

# Shared with the blog conversion (blog_convert), which has to read
# the same as this filter.
from ..blog_convert import block_breaks as _markdown_block_breaks
from ..html_as_markdown import as_markdown


def file_type(src):
    """Return a short type key for a filename string or object with original_filename/stored_filename/url."""
    if isinstance(src, str):
        name = src
    else:
        name = getattr(src, "original_filename", None) or getattr(src, "stored_filename", None) or ""
        if not name and getattr(src, "url", None):
            return "link"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext == "pdf":
        return "pdf"
    if ext in ("zip", "7z", "rar", "tar", "gz", "tgz", "bz2"):
        return "zip"
    if ext == "pages":
        return "pages"
    if ext in ("doc", "docx", "rtf", "odt"):
        return "doc"
    if ext in ("xls", "xlsx", "csv", "ods"):
        return "xls"
    if ext in ("ppt", "pptx", "odp"):
        return "ppt"
    if ext in ("jpg", "jpeg", "png", "gif", "webp", "svg", "bmp"):
        return "img"
    if ext in ("mp4", "mov", "avi", "mkv", "webm"):
        return "vid"
    if ext in ("mp3", "wav", "m4a", "ogg", "flac"):
        return "aud"
    if ext in ("txt", "md"):
        return "doc"
    if not ext and getattr(src, "url", None):
        return "link"
    return "file"


# HTML sanitisation runs through nh3 (Rust bindings for ammonia) —
# bleach reached end-of-life and no longer receives security fixes.
# nh3 semantics vs the old bleach calls: disallowed tags are stripped
# but their text kept (same as strip=True), EXCEPT <script>/<style>
# whose contents are removed entirely (an improvement), and <a> tags
# get rel="noopener noreferrer" stamped on (also an improvement).
SAFE_TAGS = {
    "a",
    "b",
    "strong",
    "i",
    "em",
    "u",
    "s",
    "br",
    "span",
    "code",
    "sup",
    "sub",
    "mark",
    "small",
    "abbr",
}
# "rel" is managed by nh3 itself (link_rel stamps noopener noreferrer
# on every <a>) — listing it alongside would be a ValueError.
SAFE_ATTRS = {"a": {"href", "title", "target"}, "abbr": {"title"}, "span": {"class"}}
SAFE_PROTOCOLS = {"http", "https", "mailto", "tel"}

# Broader allowlist for admin-authored rich HTML (markdown output, legacy
# zoom-tech content). Blocks <script>, event handlers, javascript: URIs, etc.
SAFE_RICH_TAGS = SAFE_TAGS | {
    "p",
    "div",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "blockquote",
    "pre",
    "img",
    "figure",
    "figcaption",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
}
SAFE_RICH_ATTRS = {
    "*": {"class", "id"},
    "a": {"href", "title", "target"},
    "abbr": {"title"},
    "img": {"src", "alt", "title", "width", "height"},
    "span": {"class"},
    "td": {"colspan", "rowspan"},
    "th": {"colspan", "rowspan", "scope"},
}


def _clean_html(value, tags, attributes):
    return nh3.clean(str(value), tags=tags, attributes=attributes, url_schemes=SAFE_PROTOCOLS)


def safe_html(value):
    if not value:
        return ""
    return Markup(_clean_html(value, SAFE_TAGS, SAFE_ATTRS))


def safe_rich_html(value):
    """For admin-authored rich HTML (zoom_tech_content, markdown output)."""
    if not value:
        return ""
    return Markup(_clean_html(value, SAFE_RICH_TAGS, SAFE_RICH_ATTRS))


def markdown_filter(value):
    if not value:
        return ""
    html = md_lib.markdown(str(value), extensions=["extra", "nl2br", "sane_lists"])
    return Markup(_clean_html(html, SAFE_RICH_TAGS, SAFE_RICH_ATTRS))


def markdown_plain_filter(value):
    """Markdown written by people outside TS Pro (on a module's website):
    text, lists and links only, with no picture, class or id."""
    html = md_lib.markdown(str(value or ""), extensions=["nl2br", "sane_lists"])
    return Markup(_clean_html(html, SAFE_RICH_TAGS - {"img"}, {"a": {"href", "title"}}))


def markdown_inline_filter(value):
    """Inline-friendly markdown — same processing + bleach allowlist
    as `markdown`, but strips the single outer `<p>` wrapper that
    Python-Markdown adds by default. Used for contexts where the
    rendered fragment sits inside an inline element (`<span>`,
    `<li>` flow content) — the wrapping `<p>` would force a block
    boundary the parser can't honour and would inflate spacing
    with paragraph margins. Multi-paragraph inputs keep all their
    `<p>` tags intact so authors can still embed line breaks when
    they want them."""
    if not value:
        return ""
    html = md_lib.markdown(str(value), extensions=["extra", "nl2br", "sane_lists"])
    cleaned = _clean_html(html, SAFE_RICH_TAGS, SAFE_RICH_ATTRS).strip()
    # Drop the outer <p>...</p> only when the entire fragment is
    # a SINGLE paragraph — if the inner content has its own <p>
    # tags, leave them all alone (multi-paragraph input).
    if cleaned.startswith("<p>") and cleaned.endswith("</p>"):
        inner = cleaned[3:-4]
        if "<p>" not in inner and "</p>" not in inner:
            cleaned = inner
    return Markup(cleaned)


def markdown_block_filter(value):
    """Block-friendly markdown rendering for admin-authored prose. Same
    allowlist as `markdown` but auto-inserts the blank line Python-
    Markdown requires before a list/heading/blockquote when the user
    types one directly under a paragraph. Hard line-breaks within a
    paragraph still work (nl2br stays on). Use this filter for fields
    where the user types `paragraph⏎- item` and expects a list. The
    standard `markdown` filter is left intact for legacy fields whose
    persisted content was authored against the no-preprocessing
    behaviour."""
    if not value:
        return ""
    prepped = _markdown_block_breaks(str(value))
    html = md_lib.markdown(prepped, extensions=["extra", "nl2br", "sane_lists"])
    return Markup(_clean_html(html, SAFE_RICH_TAGS, SAFE_RICH_ATTRS))


def as_markdown_filter(value, mode=""):
    """What the Markdown editor (_md_live.html) opens a field of HTML as, or
    None when the text is the same. ``mode`` is how the page shows it."""
    render = markdown_block_filter if mode in ("block", "doc") else markdown_filter
    text = str(value or "").replace("\r\n", "\n")
    opened = as_markdown(text, render)
    return opened if opened != text else None


def truncate_html_filter(value, length=200, end="…", leeway=5):
    """Shorten rendered HTML to `length` characters of visible text,
    closing any tags left open. Slicing the source instead can cut
    through a tag and print its markup. Same leeway as Jinja's
    `truncate`: text within `length + leeway` is left whole."""
    from html import escape
    from html.parser import HTMLParser

    html = str(value or "")
    void = {"br", "hr", "img", "input", "wbr", "source", "col"}

    class _Cut(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.out, self.open, self.left, self.done = [], [], length, False

        def handle_starttag(self, tag, attrs):
            if self.done:
                return
            self.out.append(self.get_starttag_text())
            if tag not in void:
                self.open.append(tag)

        def handle_startendtag(self, tag, attrs):
            if not self.done:
                self.out.append(self.get_starttag_text())

        def handle_endtag(self, tag):
            if self.done or tag not in self.open:
                return
            while self.open:
                t = self.open.pop()
                self.out.append(f"</{t}>")
                if t == tag:
                    break

        def handle_data(self, data):
            if self.done:
                return
            if len(data) <= self.left:
                self.out.append(escape(data, quote=False))
                self.left -= len(data)
                return
            self.out.append(escape(data[: self.left].rstrip(), quote=False) + end)
            self.done = True
            self.out.extend(f"</{t}>" for t in reversed(self.open))

    probe = HTMLParser(convert_charrefs=True)
    text = []
    probe.handle_data = text.append
    probe.feed(html)
    probe.close()
    if len("".join(text)) <= length + leeway:
        return Markup(html)
    cut = _Cut()
    cut.feed(html)
    cut.close()
    return Markup("".join(cut.out))


def initials_filter(value):
    """Up to two capital letters from a name, for a person's avatar:
    "Jane Doe" → "JD", "Jane D." → "JD", "jane" → "J"."""
    words = [w for w in re.split(r"[\s.]+", str(value or "")) if w and w[0].isalnum()]
    return "".join(w[0] for w in (words[:1] + words[-1:] if len(words) > 1 else words)).upper()


def from_json_filter(value):
    import json

    try:
        return json.loads(value) if value else []
    except (ValueError, TypeError):
        return []


def tspro_fp_filter(public_key):
    """Short fingerprint of a TS Pro Backup site public key."""
    from ..pubkey import fingerprint

    return fingerprint(public_key or "")


def tspro_pq_filter(public_key):
    """True when a TS Pro Backup site public key is post-quantum."""
    from ..pubkey import is_post_quantum

    return is_post_quantum(public_key or "")


def ssh_fp_filter(host_key):
    """SHA256 fingerprint of a saved SFTP server host key."""
    from ..backup_backends import ssh_host_key_fingerprint

    return ssh_host_key_fingerprint(host_key)


def safe_url_filter(value):
    """Render-side URL scheme guard for hrefs fed from model columns.

    Autoescape blocks markup injection but not ``javascript:`` URIs —
    apply to any ``href="{{ ... }}"`` whose value isn't url_for-built.
    Returns "#" for absent/unsafe values."""
    from ..safeurl import safe_href

    return safe_href(value)


def regex_search_filter(value, pattern):
    """Run `re.search(pattern, value)` and return the match's groups
    as a list, or None when there's no match. Lets templates branch
    on a regex hit (e.g. detecting a paragraph whose only content
    is a single markdown link)."""
    import re as _re

    if value is None:
        return None
    m = _re.search(pattern, str(value))
    if not m:
        return None
    groups = m.groups()
    return list(groups) if groups else [m.group(0)]


def fmt12h(value):
    if not value:
        return ""
    try:
        h, m = value.split(":")[:2]
        h = int(h)
        m = int(m)
    except (ValueError, AttributeError):
        return value
    suffix = "AM" if h < 12 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{m:02d} {suffix}"


def phone_fmt(value):
    """Display-only phone formatting — hyphenated NANP, international
    style for other country codes. See app/phone.py."""
    from ..phone import format_phone

    return format_phone(value)


def fmt_site_local(value, fmt="%Y-%m-%d %H:%M %Z"):
    """Format a naive-UTC datetime in the site's configured timezone.

    Every model column the app writes with ``datetime.utcnow()``
    ends up naive in the database (no tzinfo) but conventionally
    UTC. This filter attaches UTC, converts to the site's IANA
    zone, and runs ``strftime`` with the supplied format —
    ``%Z`` in the default format expands to the local tz
    abbreviation (e.g. "PDT", "PST", "EST") so the rendered value
    carries an explicit zone marker instead of an implicit one.
    Falsy / non-datetime inputs return an empty string so callers
    don't need ``{% if x %}…{% endif %}`` guards just for the
    format step. Already-aware datetimes are converted directly
    rather than double-stamped with UTC.
    """
    from datetime import datetime

    if not value or not isinstance(value, datetime):
        return ""
    from flask import g, has_app_context

    from ..models import SiteSetting as _SS
    from ..timezone import site_timezone as _stz

    zone = g.get("_site_zone") if has_app_context() else None
    if zone is None:
        try:
            site = _SS.query.first()
        except Exception:  # noqa: BLE001 — DB hiccup; fall back to UTC
            site = None
        zone = _stz(site)
        if has_app_context():
            g._site_zone = zone
    aware = value if value.tzinfo else value.replace(tzinfo=UTC)
    return aware.astimezone(zone).strftime(fmt)


# `css_color` Jinja filter — translate stored color values into
# CSS-emitable strings. Accepts:
#   • blank / None       → ''        (caller usually skips emission)
#   • '#rgb' / '#rrggbb' → returned verbatim
#   • 'token:<key>'      → 'var(--fe-color-<key-with-dashes>)'
# Used everywhere a color stored in block data lands in inline
# styles, so the `token:` storage form (writable via the editor's
# token picker) round-trips into a live `var(...)` reference. The
# CSS variable comes from `design_css_vars()` on <body>, so a
# token edit under Settings → Design retints every consumer
# automatically — no re-save required.
def _css_color(value):
    if not value:
        return ""
    v = str(value).strip()
    if not v:
        return ""
    if v.startswith("token:"):
        key = v[6:]
        if not key:
            return ""
        return "var(--fe-" + key.replace("_", "-") + ")"
    return v


# A width or other length from block data, for an inline style: a
# number with a unit (a bare number is px), or "" when it is
# anything else, so a stored value can't add other declarations.
_CSS_LEN_RE = re.compile(r"^(\d+(?:\.\d+)?)(px|rem|em|%|vw|vh|ch)?$", re.I)


def _css_length(value):
    m = _CSS_LEN_RE.match(str(value if value is not None else "").strip())
    if not m:
        return ""
    return m.group(1) + (m.group(2) or "px").lower()


def register_filters(app):
    """Register the filters above (the CSS ones are registered with the
    globals), and the phone number pattern and hint."""
    app.template_filter("file_type")(file_type)
    app.template_filter("safe_html")(safe_html)
    app.template_filter("safe_rich_html")(safe_rich_html)
    app.template_filter("markdown")(markdown_filter)
    app.template_filter("markdown_plain")(markdown_plain_filter)
    app.template_filter("markdown_inline")(markdown_inline_filter)
    app.template_filter("markdown_block")(markdown_block_filter)
    app.template_filter("as_markdown")(as_markdown_filter)
    app.template_filter("truncate_html")(truncate_html_filter)
    app.template_filter("initials")(initials_filter)
    app.template_filter("from_json")(from_json_filter)
    app.template_filter("tspro_fp")(tspro_fp_filter)
    app.template_filter("tspro_pq")(tspro_pq_filter)
    app.template_filter("ssh_fp")(ssh_fp_filter)
    app.template_filter("safe_url")(safe_url_filter)
    app.template_filter("regex_search")(regex_search_filter)
    app.template_filter("fmt12h")(fmt12h)
    app.template_filter("phone_fmt")(phone_fmt)

    from ..phone import PHONE_HINT, PHONE_PATTERN

    app.jinja_env.globals["phone_pattern"] = PHONE_PATTERN
    app.jinja_env.globals["phone_hint"] = PHONE_HINT
    app.template_filter("fmt_site_local")(fmt_site_local)
