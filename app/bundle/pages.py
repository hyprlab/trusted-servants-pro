# SPDX-License-Identifier: AGPL-3.0-or-later
"""The pages of a website in a bundle: everything that shapes how one looks
and who can see it."""

from .. import page_look
from ..models import Page, db
from . import pick, refs, whole

AS_IS = (
    "blocks_json",
    "bg_image_filename",
    "bg_color",
    "bg_color_dark",
    "bg_dynbg_config_json",
    "heading_color",
    "heading_font",
    "subheading_color",
    "subheading_font",
)
OR_NONE = ("bg_dynamic_key", "og_title", "og_description", "og_image_filename")
# (what a page has when the bundle doesn't say, the longest it can be)
WORDS = {
    "template": ("standard", 16),
    "layout_key": ("custom", 64),
    "bg_mode": ("cover", 16),
    "bg_color_dark_mode": ("same", 16),
    "width_mode": ("boxed", 16),
    "heading_align": ("auto", 16),
}
NUMBERS = tuple(k for k in page_look.RANGES if not k.startswith("particle_"))
FIELDS = (*AS_IS, *OR_NONE, *WORDS, *NUMBERS, *page_look.PARTICLE_FIELDS, "slug", "title")


def entries(kind):
    return [
        {**pick(p, FIELDS), "is_published": bool(p.is_published), "is_private": bool(p.is_private)}
        for p in Page.query.filter_by(site_kind=kind).order_by(Page.id)
    ]


def files(given):
    names = {p[k] for p in given for k in ("bg_image_filename", "og_image_filename") if p[k]}
    return names | refs.files(*(p[k] for p in given for k in ("blocks_json", "bg_dynbg_config_json")))


def _values(p, slug):
    """What a page gets from its entry; what an older bundle lacks gets its
    default."""
    return {
        "title": (p.get("title") or slug)[:200],
        "is_published": bool(p.get("is_published", True)),
        "is_private": bool(p.get("is_private", False)),
        **{k: p.get(k) for k in AS_IS},
        **{k: p.get(k) or None for k in OR_NONE},
        **{k: (p.get(k) or usual)[:most] for k, (usual, most) in WORDS.items()},
        **{k: whole(p, k, page_look.RANGES[k][2]) for k in NUMBERS},
        **page_look.particle_values(p),
    }


def _address(slug, kind):
    """``slug``, or another when a page of the other website has it: that one
    is left alone."""
    slug = (slug or "").strip()
    taken = slug and Page.query.filter(Page.slug == slug, Page.site_kind != kind).first()
    return (f"{slug}-{kind}" if taken else slug)[:120]


def moved(given, kind):
    """The new address of each page that can't have its own here, by the old
    one."""
    slugs = {(p.get("slug") or "").strip() for p in given or []} - {""}
    return {f"/{s}": f"/{new}" for s in slugs if (new := _address(s, kind)) != s}


def find(slug, kind):
    return Page.query.filter_by(slug=_address(slug, kind), site_kind=kind).first() if slug else None


def store(given, kind):
    """Add the pages, or update the ones with the same address: those keep
    their history, and lose a draft made before. Other pages stay."""
    for entry in given or []:
        slug = _address(entry.get("slug"), kind)
        if not slug:
            continue
        row = find(entry["slug"], kind)
        if row is None:
            row = Page(slug=slug, site_kind=kind)
            db.session.add(row)
        for name, value in _values(entry, slug).items():
            setattr(row, name, value)
        row.draft_json = row.draft_saved_at = None
        db.session.flush()
