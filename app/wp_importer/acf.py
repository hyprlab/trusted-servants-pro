# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reading custom fields: resolving ACF values by alias, parsing their
dates and times, discovering the fields a site's posts carry,
suggesting a mapping, coercing values for their destination, and
reading a post's WordPress status."""

import re
from datetime import datetime

from .fields import (
    _ACF_PREFIX_STRIPS,
    _FALSEY,
    _FIELD_CAPS,
    _TRUTHY,
    ACF_DATE_ALIASES,
    ACF_FIELD_ALIASES,
    ACF_TIME_ALIASES,
    TARGET_FIELDS,
)


def _build_acf_index(acf):
    """Build the lookup tables ``_resolve_acf_value`` uses. Stamped
    under multiple keys so a single ACF field like ``event_contact_name``
    resolves against any of: the literal key, the prefix-stripped key
    (``contact_name``), and the dotted-leaf segment. The same value is
    also indexed with hyphens / spaces normalized to underscores so
    inconsistent author conventions still hit."""
    by_key = {}
    by_leaf = {}
    if not acf:
        return by_key, by_leaf
    for k, v in acf.items():
        if v in (None, ""):
            continue
        lk = k.strip().lower()
        variants = {lk, lk.replace(" ", "_"), lk.replace("-", "_")}
        # Prefix-stripped variants — generalises the common
        # "every ACF field is event_*" convention without forcing
        # every alias list to enumerate the prefixed form.
        stripped = set()
        for v_ in variants:
            for pfx in _ACF_PREFIX_STRIPS:
                if v_.startswith(pfx) and len(v_) > len(pfx):
                    stripped.add(v_[len(pfx) :])
        variants |= stripped
        for kk in variants:
            by_key.setdefault(kk, v)
            leaf = kk.split(".")[-1]
            by_leaf.setdefault(leaf, v)
    return by_key, by_leaf


def _resolve_acf_value(acf, target_field):
    """Return the first non-empty alias hit for ``target_field``, or
    ``None``. Walks ``ACF_FIELD_ALIASES[target_field]`` in declared
    order; resolves against the indexed dict from ``_build_acf_index``
    which carries prefix-stripped variants for sites that namespace
    every field under ``event_*`` / ``announcement_*``."""
    if not acf:
        return None
    by_key, by_leaf = _build_acf_index(acf)
    for alias in ACF_FIELD_ALIASES.get(target_field, ()):
        la = alias.strip().lower()
        if la in by_key:
            return by_key[la]
        if "." not in la and la in by_leaf:
            return by_leaf[la]
    return None


def _resolve_one_alias(by_key, by_leaf, alias):
    """Lookup a single alias against the pre-built indexes. Mirrors
    the resolver's match order — exact key first, then leaf segment."""
    la = alias.strip().lower()
    if la in by_key:
        return by_key[la]
    if "." not in la and la in by_leaf:
        return by_leaf[la]
    return None


def _resolve_event_datetime(acf, side):
    """Resolve an event start / end datetime from ACF, composing a
    real ``datetime`` from whatever the site provides:

      1. Full-datetime alias (single field that already holds both
         date and time) — wins outright when present.
      2. Date alias + time alias composed via ``datetime.combine``.
      3. Date alias alone — datetime defaults to midnight.

    ``side`` is ``'start'`` or ``'end'``. Returns ``None`` when nothing
    parses so the caller falls back to its own default (e.g. the post's
    publish date).
    """
    if not acf:
        return None
    by_key, by_leaf = _build_acf_index(acf)

    # Step 1 — try the dedicated full-datetime aliases first.
    target = "event_starts_at" if side == "start" else "event_ends_at"
    for alias in ACF_FIELD_ALIASES.get(target, ()):
        v = _resolve_one_alias(by_key, by_leaf, alias)
        dt = _parse_acf_datetime(v)
        if dt is not None:
            return dt

    # Step 2 — compose from a date alias + (optionally) a time alias.
    date_part = None
    for alias in ACF_DATE_ALIASES.get(side, ()):
        v = _resolve_one_alias(by_key, by_leaf, alias)
        d = _parse_acf_date(v)
        if d is not None:
            date_part = d
            break

    time_part = None
    for alias in ACF_TIME_ALIASES.get(side, ()):
        v = _resolve_one_alias(by_key, by_leaf, alias)
        t = _parse_acf_time(v)
        if t is not None:
            time_part = t
            break

    if date_part and time_part:
        return datetime.combine(date_part, time_part)
    if date_part:
        return datetime.combine(date_part, datetime.min.time())
    return None


def _parse_acf_date(value):
    """Coerce an ACF date field value into a ``date``. ACF date pickers
    most commonly emit ``YYYY-MM-DD``, ``YYYYMMDD`` (an older ACF save
    format), or whatever ``display_format`` was configured. Returns
    ``None`` when nothing parses."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(int(value)).date()
        except (OSError, OverflowError, ValueError):
            return None
    s = str(value).strip()
    if not s:
        return None
    if s.isdigit() and len(s) == 8:
        try:
            return datetime.strptime(s, "%Y%m%d").date()
        except ValueError:
            pass
    for fmt in (
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%B %d, %Y",
        "%b %d, %Y",
        "%A %B %d, %Y",
        "%A %B %d %Y",
    ):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    # Last try — let the datetime parser have a shot (handles ISO with
    # a time component too — we drop the time when composing later).
    dt = _parse_acf_datetime(s)
    return dt.date() if dt else None


def _parse_acf_time(value):
    """Coerce an ACF time field value into a ``time``. ACF time pickers
    emit ``HH:MM:SS`` or ``HH:MM`` by default; many sites also use a
    12-hour format like "6:00 pm" / "6 PM" in the display_format. We
    try a generous suite so the field's display_format doesn't matter."""
    if value in (None, ""):
        return None
    s = str(value).strip().lower().replace(".", "")
    if not s:
        return None
    # Common shorthand without a colon: "6pm", "11am".
    m = re.fullmatch(r"\s*(\d{1,2})\s*(am|pm)\s*", s)
    if m:
        hour = int(m.group(1)) % 12
        if m.group(2) == "pm":
            hour += 12
        from datetime import time as _time

        return _time(hour, 0)
    # Standard ACF time strings.
    for fmt in ("%H:%M:%S", "%H:%M", "%I:%M:%S %p", "%I:%M %p", "%I %p", "%I:%M:%S%p", "%I:%M%p", "%I%p"):
        try:
            t = datetime.strptime(s, fmt).time()
            return t
        except ValueError:
            continue
    return None


def _parse_acf_datetime(value):
    """Coerce an ACF date / datetime value into a ``datetime``. ACF
    date pickers emit one of: ``YYYY-MM-DD HH:MM:SS`` (DB-save format,
    most common), ``YYYY-MM-DD`` (date-only), Unix timestamp (rare),
    or whatever the field's ``return_format`` is set to. We try a
    suite of common formats and return ``None`` on no match so the
    caller can leave the column NULL."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(int(value))
        except (OSError, OverflowError, ValueError):
            return None
    s = str(value).strip()
    if not s:
        return None
    # Pure-digit values are likely Unix timestamps.
    if s.isdigit() and 8 <= len(s) <= 10:
        try:
            return datetime.fromtimestamp(int(s))
        except (OSError, OverflowError, ValueError):
            pass
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y/%m/%d %H:%M:%S",
        "%Y%m%d%H%M%S",
        "%Y%m%d",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%m/%d/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M",
        "%m/%d/%Y",
        "%d/%m/%Y",
        "%B %d, %Y",
        "%b %d, %Y",
    ):
        try:
            return datetime.strptime(s[: len(fmt) + 6], fmt)
        except (ValueError, TypeError):
            continue
    return None


def _acf_preview_value(v):
    """Short, human-readable rendering of an ACF-resolved value for
    surfacing on the dry-run preview. Datetimes get a friendly format;
    long strings truncate. Returns a plain string the template can
    drop in without escaping concerns."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, datetime):
        try:
            return v.strftime("%b %-d, %Y %-I:%M %p").replace(" 12:00 AM", "")
        except (ValueError, AttributeError):
            return v.isoformat()
    s = str(v).strip()
    if len(s) > 80:
        s = s[:77] + "…"
    return s


def _coerce_bool(v):
    """Best-effort boolean coercion for ACF / CSV truthy strings. Returns
    ``None`` for values that aren't unambiguously true or false so the
    caller can decide whether to leave the column at its default."""
    if isinstance(v, bool):
        return v
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return bool(v)
    s = str(v).strip().lower()
    if s in _TRUTHY:
        return True
    if s in _FALSEY:
        return False
    return None


def _extract_acf_post_fields(acf, target):
    """Resolve every ACF alias for the Post columns relevant to the
    given target (``events`` or ``announcements``) and return a dict
    suitable for splatting into the ``Post(**…)`` constructor.

    Returns ``({column: value, …}, applied)`` where ``applied`` is a
    list of column names the UI can surface so admins see exactly what
    landed where. Empty list = nothing landed.

    The summary column rides along when the source ACF has a dedicated
    summary / excerpt field — caller is responsible for honouring that
    override before the WP excerpt fallback.
    """
    if not acf or target not in ("events", "announcements"):
        return {}, []

    # Columns both targets accept. Posts on this site share a single
    # ``Post`` model — the ``is_announcement`` / ``is_event`` flags are
    # independent and the public archive mixes both kinds in the same
    # year sections, so an admin who imports a post as an
    # ``announcement`` still wants the event-shaped ACF fields
    # (start/end times, location, zoom, contact, …) to land on the
    # row. Same set for both targets.
    cols = (
        "event_starts_at",
        "event_ends_at",
        "is_online",
        "location_name",
        "location_address",
        "google_maps_url",
        "website_url",
        "website_label",
        "zoom_meeting_id",
        "zoom_passcode",
        "zoom_url",
        "contact_name",
        "contact_phone",
        "contact_email",
        "summary",
    )
    out = {}
    applied = []
    BOOL_COLS = {"is_online"}
    STRING_LIMITS = {
        "location_name": 255,
        "location_address": 8000,
        "google_maps_url": 500,
        "website_url": 500,
        "website_label": 120,
        "zoom_meeting_id": 64,
        "zoom_passcode": 128,
        "zoom_url": 500,
        "contact_name": 120,
        "contact_phone": 64,
        "contact_email": 255,
        "summary": 500,
    }

    for col in cols:
        # Event datetime columns get the composer treatment — many ACF
        # sites split start_date + start_time across two fields.
        if col in ("event_starts_at", "event_ends_at"):
            dt = _resolve_event_datetime(acf, "start" if col == "event_starts_at" else "end")
            if dt is None:
                continue
            out[col] = dt
            applied.append(col)
            continue

        raw = _resolve_acf_value(acf, col)
        if raw is None or raw == "":
            continue
        if col in BOOL_COLS:
            b = _coerce_bool(raw)
            if b is None:
                continue
            out[col] = b
            applied.append(col)
            continue
        # String columns — coerce to str, strip, length-cap.
        s = str(raw).strip()
        if not s:
            continue
        limit = STRING_LIMITS.get(col)
        if limit and len(s) > limit:
            s = s[:limit]
        out[col] = s
        applied.append(col)
    return out, applied


def _humanize_field(key):
    """Pretty label for a discovered field key — leaf segment, spaced,
    title-cased. ``event_details.start_date`` → ``Start Date``."""
    leaf = (key or "").split(".")[-1]
    return leaf.replace("_", " ").replace("-", " ").strip().title() or key


def discover_fields(posts):
    """Aggregate every scalar custom field present across ``posts`` into a
    sorted list of ``{key, label, sample, count}`` for the mapping UI.

    Group / repeater parents (dict / list values) are skipped — only
    directly-mappable scalar leaves surface. ``count`` is how many posts
    carry the field; ``sample`` is a short preview of the first value
    seen, so the admin can recognise the field by its data."""
    agg = {}
    for p in posts or []:
        acf = p.get("acf") or {}
        if not isinstance(acf, dict):
            continue
        for k, v in acf.items():
            if isinstance(v, (dict, list)):
                continue
            if v in (None, "", False):
                continue
            entry = agg.get(k)
            if entry is None:
                entry = {"key": k, "label": _humanize_field(k), "sample": _acf_preview_value(v), "count": 0}
                agg[k] = entry
            entry["count"] += 1
    return sorted(agg.values(), key=lambda e: e["key"].lower())


def _key_index(keys):
    """Index discovered field keys for alias matching, mirroring
    ``_build_acf_index``'s normalisation (lowercase, space/hyphen →
    underscore, common prefix strips, dotted-leaf). Maps each normalised
    variant → the ORIGINAL discovered key so a matched alias resolves to
    a real, selectable field key."""
    by_key, by_leaf = {}, {}
    for k in keys:
        lk = (k or "").strip().lower()
        if not lk:
            continue
        variants = {lk, lk.replace(" ", "_"), lk.replace("-", "_")}
        stripped = set()
        for v_ in variants:
            for pfx in _ACF_PREFIX_STRIPS:
                if v_.startswith(pfx) and len(v_) > len(pfx):
                    stripped.add(v_[len(pfx) :])
        variants |= stripped
        for kk in variants:
            by_key.setdefault(kk, k)
            by_leaf.setdefault(kk.split(".")[-1], k)
    return by_key, by_leaf


def _match_discovered_key(by_key, by_leaf, alias):
    la = (alias or "").strip().lower()
    if la in by_key:
        return by_key[la]
    if "." not in la and la in by_leaf:
        return by_leaf[la]
    return None


def suggest_mapping(posts, targets):
    """Auto-suggested default mapping for each target in ``targets``:
    ``{target: {dest_field: discovered_key}}``. Walks each registry
    field's aliases and picks the first discovered field that matches —
    the same generous matching the legacy auto-mapper used, now surfaced
    as an editable default."""
    keys = set()
    for p in posts or []:
        acf = p.get("acf") or {}
        if not isinstance(acf, dict):
            continue
        for k, v in acf.items():
            if isinstance(v, (dict, list)) or v in (None, "", False):
                continue
            keys.add(k)
    by_key, by_leaf = _key_index(keys)
    out = {}
    for t in targets:
        m = {}
        for f in TARGET_FIELDS.get(t) or []:
            for alias in f.get("aliases", ()):
                hit = _match_discovered_key(by_key, by_leaf, alias)
                if hit:
                    m[f["key"]] = hit
                    break
        out[t] = m
    return out


def _coerce_field(raw, ftype, dest):
    """Coerce a raw ACF value to the destination column's shape."""
    if raw is None:
        return None
    if ftype == "datetime":
        # Prefer a full datetime; fall back to a date at midnight. A pure
        # 8-digit YYYYMMDD is parsed as a date first — the datetime
        # parser's epoch fallback would otherwise misread it as a Unix
        # timestamp.
        s = str(raw).strip()
        if s.isdigit() and len(s) == 8:
            dd = _parse_acf_date(raw)
            return datetime.combine(dd, datetime.min.time()) if dd else None
        dt = _parse_acf_datetime(raw)
        if dt is not None:
            return dt
        dd = _parse_acf_date(raw)
        return datetime.combine(dd, datetime.min.time()) if dd else None
    if ftype == "date":
        return _parse_acf_date(raw)
    if ftype == "bool":
        return _coerce_bool(raw)
    s = str(raw).strip()
    if not s:
        return None
    cap = _FIELD_CAPS.get(dest)
    if cap and len(s) > cap:
        s = s[:cap]
    return s


def _extract_target_fields(acf, target, field_mapping):
    """Resolve the destination fields for ``target`` from ``acf`` using
    the user's ``field_mapping`` (``{target: {dest: wp_key}}``).

    Returns ``(values, applied)`` where ``values`` is ``{dest: coerced}``
    ready to stamp onto the row and ``applied`` is the list of dest cols
    that received a value (for the preview).

    Backward-compatible fallback: when no user mapping exists for the
    target (old stash, or the field step was skipped), Post targets fall
    back to the legacy alias auto-detection so existing imports keep
    landing event/contact data; story/blog get nothing (they had no
    auto-mapping before)."""
    fields = TARGET_FIELDS.get(target)
    if not fields:
        return {}, []
    acf = acf or {}
    tmap = (field_mapping or {}).get(target)
    if not tmap:
        if target in ("events", "announcements"):
            return _extract_acf_post_fields(acf, target)
        return {}, []
    type_by_dest = {f["key"]: f["type"] for f in fields}
    out, applied = {}, []
    for dest, wp_key in tmap.items():
        if not wp_key or dest not in type_by_dest:
            continue
        raw = acf.get(wp_key)
        if raw is None or raw == "":
            continue
        val = _coerce_field(raw, type_by_dest[dest], dest)
        if val is None or val == "":
            continue
        out[dest] = val
        applied.append(dest)
    return out, applied


def _classify_wp_status(raw):
    """Resolve a WP post-status string into a draft flag.

    WP's standard statuses are publish / future / draft / pending /
    private / trash / auto-draft / inherit. ``draft``/``private``/
    ``pending`` route to our Drafts state since the WP intent there
    is unambiguous.

    Archived state is NOT inferred — admins flip per-post archive
    flags on the dry-run screen instead. The ``wp_status`` raw
    string still rides along on each post dict so the wizard can
    show "WP: trash" / "WP: archived" chips and the admin can
    decide whether to land each one in the Archived bucket.

    Returns just ``is_draft`` (a bool). The is_archived second
    value used to ride this signature; callers should default to
    False and let the dry-run override drive it instead.
    """
    s = (raw or "").strip().lower()
    if not s:
        return False
    return s in ("draft", "private", "pending")
