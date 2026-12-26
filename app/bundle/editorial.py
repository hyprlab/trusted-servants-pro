# SPDX-License-Identifier: AGPL-3.0-or-later
"""The officers and stories of the Fellowship website in a bundle, and the
posts older bundles carried. Posts no longer travel: they belong to the
install they were written on."""

from datetime import date, datetime

from ..models import EntitySlugHistory, IntergroupOfficer, Post, Story, db
from . import pick, refs, replace_all, whole

STORY_TEXT = ("summary", "body", "featured_image_filename", "author_bio")
STORY_FLAGS = ("is_featured", "is_draft", "is_archived")
STORY_DAYS = {"sobriety_date": date, "story_date": date, "published_at": datetime}
POST_TEXT = (
    "summary",
    "body",
    "featured_image_filename",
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
)
POST_FLAGS = ("is_announcement", "is_event", "is_online", "is_draft", "is_archived")


def _when(kind, text):
    """A date or a time as a bundle writes it, None when it can't be read."""
    try:
        return kind.fromisoformat(text) if text else None
    except (TypeError, ValueError):
        return None


# ———— Officers ————


def officers():
    order = IntergroupOfficer.query.order_by(IntergroupOfficer.sort_order, IntergroupOfficer.id)
    return [pick(o, ("id", "role", "name", "phone", "email", "sort_order")) for o in order]


def store_officers(given):
    """Replace the officers. They keep their ids, because blocks on pages
    refer to them."""
    replace_all(
        IntergroupOfficer,
        [
            IntergroupOfficer(
                id=whole(o, "id", None),
                role=o["role"].strip()[:200],
                sort_order=whole(o, "sort_order", 0),
                **{k: o.get(k) or None for k in ("name", "phone", "email")},
            )
            for o in given or []
            if (o.get("role") or "").strip()
        ],
    )


# ———— Stories ————


def stories():
    """Every story, drafts and archived ones too, with the date it was
    published on."""
    return [
        {
            **pick(st, ("slug", "title", "author_name", *STORY_TEXT)),
            **{k: bool(getattr(st, k)) for k in STORY_FLAGS},
            **{k: v.isoformat() if (v := getattr(st, k)) else None for k in STORY_DAYS},
        }
        for st in Story.query.order_by(Story.id)
    ]


def story_files(given):
    named = {st["featured_image_filename"] for st in given if st["featured_image_filename"]}
    return named | refs.files(*(st[k] for st in given for k in ("body", "summary")))


def store_stories(given):
    """Replace the stories with the same address and add the others."""
    slugs = {st.get("slug") for st in given if st.get("slug")}
    Story.query.filter(Story.slug.in_(slugs)).delete(synchronize_session=False)
    db.session.flush()
    for st in given:
        title = (st.get("title") or "").strip()
        if not title:
            continue
        db.session.add(
            Story(
                slug=st.get("slug") or None,
                title=title[:255],
                author_name=st.get("author_name") or None,
                **{k: st.get(k) for k in STORY_TEXT},
                **{k: bool(st.get(k)) for k in STORY_FLAGS},
                **{k: _when(kind, st.get(k)) for k, kind in STORY_DAYS.items()},
            )
        )


# ———— Posts of older bundles ————


def store_posts(given):
    """Replace the posts, but for those still waiting for review. They keep
    their ids, which their old addresses refer to."""
    for old in Post.query.filter(Post.is_pending_review.is_(False)).all():
        db.session.delete(old)
    db.session.flush()
    for po in given:
        title = (po.get("title") or "").strip()
        if not title:
            continue
        db.session.add(
            Post(
                id=whole(po, "id", None),
                slug=po.get("slug") or None,
                title=title[:255],
                event_starts_at=_when(datetime, po.get("event_starts_at")),
                event_ends_at=_when(datetime, po.get("event_ends_at")),
                **{k: po.get(k) for k in POST_TEXT},
                **{k: bool(po.get(k)) for k in POST_FLAGS},
            )
        )


def store_old_addresses(given):
    """Replace the old addresses of posts."""
    EntitySlugHistory.query.filter_by(entity_type="post").delete(synchronize_session=False)
    db.session.flush()
    for h in given:
        old, new = ((h.get(k) or "").strip()[:255] for k in ("old_slug", "new_slug"))
        post = whole(h, "entity_id", None)
        if (h.get("entity_type") or "").strip() != "post" or not old or not new or post is None:
            continue
        db.session.add(
            EntitySlugHistory(
                entity_type="post",
                entity_id=post,
                old_slug=old,
                new_slug=new,
                changed_at=_when(datetime, h.get("changed_at")) or datetime.utcnow(),
            )
        )
