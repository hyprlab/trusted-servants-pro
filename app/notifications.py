# SPDX-License-Identifier: AGPL-3.0-or-later
"""Notifications Center — derived, per-user attention feed.

Notifications are *derived* from live state, not stored as event rows:
each render walks the same attention sources the sidebar badges use
(accounts to approve, claims to answer, low disk space) and turns each
item into a notification keyed by a stable string
(``marathon_account:42``, ``marathon_claim:17`` …). Watchtower's own
items are left to its sidebar chip. The only thing persisted is the user's
*dismissals* (``models.NotificationDismissal``).

This keeps the feature self-maintaining — there's no place an event can
be missed and no stored row that can drift from reality — while still
supporting "clear" + a live uncleared count:

  * ``active(user)``       — notification dicts the user hasn't dismissed.
  * ``unread_count(user)`` — how many of those there are (the chip).
  * ``dismiss``/``dismiss_all`` — record a clear.

Each source is gated by role so a user only ever sees notifications for
sections they can act on.
"""

from datetime import datetime

from flask import current_app, url_for

from .diskcheck import disk_warning
from .models import NotificationDismissal, SiteSetting, db


def _site():
    try:
        return SiteSetting.query.first()
    except Exception:  # noqa: BLE001
        return None


def note(key, category, icon, title, body, url, ts=None):
    return {
        "key": key,
        "category": category,
        "icon": icon,
        "title": title,
        "body": body,
        "url": url,
        "ts": ts,
    }


# ———— Sources: each yields what ``user`` can act on ————
# Locked accounts are left out: the sidebar's Watchtower button carries them.


def _low_disk(user, site):
    """The admin banner's source (app/diskcheck.py). The key is stable, so a
    dismissal sticks until the condition clears."""
    if not user.is_admin():
        return
    dw = disk_warning(current_app.config.get("DATA_DIR"))
    if dw:
        yield note(
            "disk_space:low",
            "System",
            "hard-drive",
            f"Low disk space — {dw['label']} {dw['percent']}% full",
            f"{dw['free_gb']} GB free of {dw['total_gb']} GB. Free space before backups, uploads, or updates fail.",
            url_for("main.backups_list"),
        )


def _website(user, site):
    """What waits for an answer on the website that is on, for its editors."""
    if not (site and site.frontend_module_enabled and user.can_edit_frontend()):
        return ()
    return site.website.notifications(user, site)


SOURCES = (_low_disk, _website)


def _items(user):
    """Every notification the user can currently see, before dismissal
    filtering, as ``{key, category, icon, title, body, url, ts}`` (``ts`` may
    be None). A source that fails is left out: the feed never breaks a page."""
    if not user or not getattr(user, "is_authenticated", False):
        return []
    site, out = _site(), []
    for source in SOURCES:
        try:
            out.extend(source(user, site))
        except Exception:  # noqa: BLE001
            current_app.logger.exception("Notifications: %s failed", source.__name__)
    return out


def dismissed_keys(user):
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    rows = db.session.query(NotificationDismissal.key).filter(NotificationDismissal.user_id == user.id).all()
    return {r[0] for r in rows}


def active(user, prune=False):
    """Notification dicts the user hasn't dismissed, newest first.

    ``prune=True`` (used on the modal-open read) drops dismissals whose
    underlying item has resolved — keeping the table tidy and letting a
    recurring key surface again next time."""
    items = _items(user)
    keys = {it["key"] for it in items}
    dk = dismissed_keys(user)
    if prune and dk:
        stale = dk - keys
        if stale:
            (
                NotificationDismissal.query.filter(
                    NotificationDismissal.user_id == user.id, NotificationDismissal.key.in_(stale)
                ).delete(synchronize_session=False)
            )
            db.session.commit()
            dk -= stale
    out = [it for it in items if it["key"] not in dk]
    out.sort(key=lambda it: (it["ts"] is not None, it["ts"] or datetime.min), reverse=True)
    return out


def unread_count(user):
    """Number of uncleared notifications — drives the sidebar chip.
    Read-only (no prune) so it's safe to call from the context processor
    on every page render."""
    items = _items(user)
    if not items:
        return 0
    dk = dismissed_keys(user)
    if not dk:
        return len(items)
    return sum(1 for it in items if it["key"] not in dk)


def dismiss(user, key):
    """Record that ``key`` was cleared by ``user`` (idempotent)."""
    if not user or not getattr(user, "is_authenticated", False) or not key:
        return False
    key = str(key)[:128]
    if not (NotificationDismissal.query.filter_by(user_id=user.id, key=key).first()):
        db.session.add(NotificationDismissal(user_id=user.id, key=key, dismissed_at=datetime.utcnow()))
        db.session.commit()
    return True


def dismiss_all(user):
    """Clear every currently-active notification for ``user``. Returns
    how many were newly dismissed."""
    items = active(user)
    have = dismissed_keys(user)
    now = datetime.utcnow()
    n = 0
    for it in items:
        if it["key"] not in have:
            db.session.add(NotificationDismissal(user_id=user.id, key=it["key"][:128], dismissed_at=now))
            n += 1
    if n:
        db.session.commit()
    return n
