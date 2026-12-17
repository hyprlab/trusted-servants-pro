# SPDX-License-Identifier: AGPL-3.0-or-later
"""Custom form fields: parsing the field builder, decoding blocks and the
slugs of module forms."""

from flask import flash

from ..models import CustomForm, Page
from .core import _get_site_setting

# Routes/slugs we refuse to let a CustomForm claim. Mirrors the same
# set Page.slug uniqueness already protects against — adding a new
# top-level public route should also update this list (cheap to keep
# in sync, since the page builder already references the same names).
_RESERVED_FORM_SLUGS = {
    "tspro",
    "static",
    "auth",
    "login",
    "logout",
    "pub",
    "site-branding",
    "request-access",
    "contact",
    "siteindex",
    "submissionform",
    "meetings",
    "events",
    "library",
    "stories",
    "blog",
    "announcements",
    "page-og-image",
    "page-content",
    "frontend",
}

# Field types the form builder allows. Anything else in incoming blocks
# JSON gets coerced to "text" so a poked-with-curl payload can't store
# a renderer the public template doesn't know about.
_FORM_FIELD_TYPES = {"name", "text", "email", "phone", "textarea", "select", "radio", "checkboxes", "file"}
_FORM_FIELD_TYPES_WITH_OPTIONS = {"select", "radio", "checkboxes"}
# Dropdown order for the Custom Form builder. "name" is a full-name
# field, offered first; the rest follow in a natural data-entry order.
# The built-in forms offer their own types (form_specs.SPECS).
_CUSTOM_FORM_FIELD_TYPE_ORDER = (
    "name",
    "text",
    "email",
    "phone",
    "textarea",
    "select",
    "radio",
    "checkboxes",
    "file",
)


def _name_from_label(label, existing_names=()):
    """snake_case slug from a label, used as the form-field name.
    Reserved characters and runs of underscores collapsed; appends
    ``_2``, ``_3``, … on collision against ``existing_names`` so two
    fields with identical labels don't clobber each other on submit."""
    out = []
    for ch in (label or "").lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in (" ", "-", "_", "."):
            out.append("_")
    base = "".join(out).strip("_")
    while "__" in base:
        base = base.replace("__", "_")
    base = base[:60] or "field"
    if base not in existing_names:
        return base
    n = 2
    while f"{base}_{n}" in existing_names:
        n += 1
    return f"{base}_{n}"


def _parse_form_fields(form):
    """Pull the field-builder's submitted shape out of a Flask form
    object and produce the canonical blocks_json payload — a list of
    field dicts. The builder serializes its state via parallel-array
    inputs keyed by ``field_<idx>_<attr>``; this helper walks the
    indices in submission order so reorders survive the round-trip.

    Returns a Python list (caller json.dumps it onto the model).
    """

    fields = []
    used_names = set()
    # The builder also posts a hidden ordering input "field_order" with
    # comma-separated indices so client-side reorders persist; fall back
    # to numeric ordering of the field_<idx>_type keys if that's absent.
    order_raw = (form.get("field_order") or "").strip()
    if order_raw:
        indices = []
        for tok in order_raw.split(","):
            tok = tok.strip()
            if tok.isdigit():
                indices.append(int(tok))
    else:
        indices = []
        for key in form.keys():
            if key.startswith("field_") and key.endswith("_type"):
                try:
                    indices.append(int(key.split("_", 2)[1]))
                except (IndexError, ValueError):
                    continue
        indices.sort()

    for idx in indices:
        ftype = (form.get(f"field_{idx}_type") or "").strip().lower()
        if ftype not in _FORM_FIELD_TYPES:
            ftype = "text"
        label = (form.get(f"field_{idx}_label") or "").strip()[:200]
        if not label:
            continue
        # Name: prefer the user-supplied value, fall back to derived
        # from label, fall back to ``field_<idx>`` so we never lose
        # the column on submit.
        manual_name = (form.get(f"field_{idx}_name") or "").strip()[:80]
        if manual_name:
            name = manual_name.lower().replace(" ", "_")
            # Ensure uniqueness even when the operator manually typed
            # a colliding name — quietly suffix.
            if name in used_names:
                n = 2
                while f"{name}_{n}" in used_names:
                    n += 1
                name = f"{name}_{n}"
        else:
            name = _name_from_label(label, used_names)
        used_names.add(name)
        placeholder = (form.get(f"field_{idx}_placeholder") or "").strip()[:200]
        # Help-text ceiling is generous (2000 chars) so the checkboxes
        # variant's markdown body has room. Non-checkbox inputs cap at
        # maxlength=500 client-side; this server cap kicks in only for
        # the multi-line checkboxes variant and as a hard upper bound
        # against curl-crafted payloads.
        helptext = (form.get(f"field_{idx}_help") or "").strip()[:2000]
        required = form.get(f"field_{idx}_required") == "1"
        block = {
            "id": f"f-{idx}",
            "type": ftype,
            "name": name,
            "label": label,
            "required": required,
        }
        if placeholder:
            block["placeholder"] = placeholder
        if helptext:
            block["help"] = helptext
        if ftype in _FORM_FIELD_TYPES_WITH_OPTIONS:
            opts_raw = form.get(f"field_{idx}_options") or ""
            opts = [o.strip()[:200] for o in opts_raw.splitlines() if o.strip()]
            block["options"] = opts[:50]  # hard ceiling per field
        if ftype == "file":
            # Accepted file types — comma-separated list of MIME
            # types or extensions (e.g. ``.pdf,.doc,image/*``). The
            # HTML5 ``accept`` attribute drives client-side picker
            # filtering; the server-side handler enforces the same
            # list on submit so a tampered POST can't smuggle a
            # disallowed type through.
            accept = (form.get(f"field_{idx}_accept") or "").strip()[:500]
            if accept:
                block["accept"] = accept
        fields.append(block)

    return fields


def _load_form_fields(cf):
    """Decode CustomForm.blocks_json into a list of field dicts (or
    empty list when unset / malformed). Trust nothing — strip any
    field whose ``type`` isn't in the allowlist, in case a downgrade
    rolled the schema back through this row."""
    return _decode_blocks_json(cf.blocks_json or "")


def _decode_blocks_json(raw):
    """Shared blocks_json → field-list decoder. Reused by CustomForm
    and the three built-in module forms whose blocks_json columns
    live on SiteSetting."""
    import json as _json

    if not raw:
        return []
    try:
        data = _json.loads(raw)
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list):
        return []
    out = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        if entry.get("type") not in _FORM_FIELD_TYPES:
            continue
        out.append(entry)
    return out


_MODULE_FORM_DEFAULT_SLUGS = {
    "submission_form_slug": "submissionform",
    "story_form_slug": "storyform",
    "contact_form_slug": "contact",
}


def _normalise_module_form_slug(raw, exclude_attr=None):
    """Sanitise a user-typed module-form slug and reject it when it
    would collide with another reserved or already-claimed slug.

    Returns the cleaned slug (lowercase, ``[a-z0-9-]`` only) or
    None when blank / rejected. Collisions are flashed via Flask's
    flash so the admin sees why the value didn't save, but the
    rest of the settings still persist.

    Saving the canonical built-in slug for the same column (e.g.
    typing ``submissionform`` into the Announcements/Events form's
    URL field) round-trips to None, so the DB doesn't accumulate
    redundant overrides — the built-in route handles those paths
    natively and the catch-all only kicks in for *different*
    slugs.

    ``exclude_attr`` names the SiteSetting column the caller is
    saving into so we don't conflict against the very value we're
    about to overwrite — e.g. saving ``submission_form_slug`` =
    ``story-submit`` shouldn't reject itself just because it
    previously held the same value."""
    # Blank keeps the built-in address. (_slugify_form_title turns an
    # empty string into "form", so check before calling it.)
    if not (raw or "").strip():
        return None
    cleaned = _slugify_form_title((raw or "").strip().lower())
    if not cleaned:
        return None
    # The canonical default round-trips to None — no alias needed,
    # the built-in route serves that path natively.
    if cleaned == _MODULE_FORM_DEFAULT_SLUGS.get(exclude_attr):
        return None
    # Reserved against the rest of the routing table.
    if cleaned in _RESERVED_FORM_SLUGS:
        flash(f"'{cleaned}' is a reserved URL — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    # Conflict against existing Pages / CustomForms.
    if Page.query.filter_by(slug=cleaned).first():
        flash(f"'{cleaned}' is taken by a Page — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    if CustomForm.query.filter_by(slug=cleaned).first():
        flash(f"'{cleaned}' is taken by a custom form — slug unchanged.", "danger")
        return _peek_existing_module_form_slug(exclude_attr)
    # Conflict against the OTHER module-form slugs. (Skipping the
    # one we're about to overwrite ourselves via ``exclude_attr``.)
    s = _get_site_setting()
    for attr in ("submission_form_slug", "story_form_slug", "contact_form_slug"):
        if attr == exclude_attr:
            continue
        if (getattr(s, attr, None) or "").strip().lower() == cleaned:
            flash(f"'{cleaned}' is taken by another module form — slug unchanged.", "danger")
            return _peek_existing_module_form_slug(exclude_attr)
    return cleaned


def _peek_existing_module_form_slug(attr):
    """Return the previously-stored value of a module-form slug
    column so the conflict-guard helper can restore it when the new
    value is rejected."""
    if not attr:
        return None
    try:
        s = _get_site_setting()
        return getattr(s, attr, None) or None
    except Exception:  # noqa: BLE001
        return None


def _slugify_form_title(title):
    """Lowercase + hyphen-separated slug from a title. Strips characters
    outside ``[a-z0-9-]`` and collapses runs of dashes. Mirrors the
    slug derivation Pages already uses so the two namespaces feel
    consistent — this is the slug an operator gets if they leave the
    slug field blank on create."""
    out = []
    for ch in (title or "").lower():
        if ch.isalnum():
            out.append(ch)
        elif ch in (" ", "-", "_"):
            out.append("-")
    s = "".join(out).strip("-")
    while "--" in s:
        s = s.replace("--", "-")
    return s[:120] or "form"
