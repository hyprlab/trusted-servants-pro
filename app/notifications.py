# SPDX-License-Identifier: AGPL-3.0-or-later
"""Notifications Center — derived, per-user attention feed.

Notifications are *derived* from live state, not stored as event rows:
each render walks the same attention sources the sidebar badges use
(unread contact messages, submissions awaiting review, low disk space)
and turns each item into a notification keyed by a stable string
(``contact_msg:42``, ``pending_post:17`` …). Watchtower's own items
are left to its sidebar chips. The only thing persisted is the user's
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

from datetime import datetime, timedelta

from flask import current_app, url_for
from sqlalchemy import func

from . import attention
from .diskcheck import disk_warning
from .models import (
    ContactSubmission,
    CustomForm,
    FormSubmission,
    MarathonAccount,
    MarathonClaim,
    NotificationDismissal,
    Post,
    RecoveryContact,
    SiteSetting,
    Story,
    db,
)


def _site():
    try:
        return SiteSetting.query.first()
    except Exception:  # noqa: BLE001
        return None


def _submission_preview(fs):
    """Short 'value · value' snippet from a FormSubmission payload for the
    notification body — the first couple of non-empty answers."""
    import json as _json

    try:
        fields = (_json.loads(fs.payload_json or "{}").get("fields")) or {}
    except (ValueError, TypeError):
        return ""
    parts = []
    for v in fields.values():
        if isinstance(v, (list, tuple)):
            v = ", ".join(str(x) for x in v)
        v = str(v).strip()
        if v:
            parts.append(v)
        if len(parts) >= 2:
            break
    return " · ".join(parts)[:140]


def _note(key, category, icon, title, body, url, ts=None):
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
# Watchtower items (access requests, locked accounts) are left out: the
# sidebar's Watchtower button already carries their chips.


def _contact_messages(user, site):
    if not user.is_admin():
        return
    unread = ContactSubmission.query.filter_by(is_read=False, is_archived=False)
    for c in unread.order_by(ContactSubmission.created_at.desc()):
        body = (c.subject or c.message or "").strip()[:140]
        url = url_for("main.contact_message", cid=c.id)
        yield _note(
            f"contact_msg:{c.id}",
            "Contact messages",
            "mail",
            f"New message from {c.name}",
            body,
            url,
            c.created_at,
        )


def _low_disk(user, site):
    """The admin banner's source (app/diskcheck.py). The key is stable, so a
    dismissal sticks until the condition clears."""
    if not user.is_admin():
        return
    dw = disk_warning(current_app.config.get("DATA_DIR"))
    if dw:
        yield _note(
            "disk_space:low",
            "System",
            "hard-drive",
            f"Low disk space — {dw['label']} {dw['percent']}% full",
            f"{dw['free_gb']} GB free of {dw['total_gb']} GB. Free space before backups, uploads, or updates fail.",
            url_for("main.backups_list"),
        )


def _waiting(model):
    asked = func.coalesce(model.submitted_at, model.created_at)
    return model.query.filter(model.is_pending_review.is_(True), model.is_archived.is_(False)).order_by(
        asked.desc()
    )


def _submissions(user, site):
    """Announcements, events and stories in the holding tank."""
    if not user.can_edit() or not site:
        return
    if site.posts_enabled:
        for p in _waiting(Post):
            title, body = f"Submission awaiting review: {p.title}", (p.summary or "").strip()[:140]
            url = url_for("main.posts", show="pending")
            yield _note(
                f"pending_post:{p.id}",
                "Submissions",
                "send",
                title,
                body,
                url,
                p.submitted_at or p.created_at,
            )
    if site.stories_enabled:
        for s in _waiting(Story):
            title, body = (
                f"Story awaiting review: {s.title}",
                (s.author_name or s.summary or "").strip()[:140],
            )
            url = url_for("main.stories", show="pending")
            asked = s.submitted_at or s.created_at
            yield _note(f"pending_story:{s.id}", "Submissions", "book-open", title, body, url, asked)


def _recovery_contacts(user, site):
    """New listings, and the updates and removals people ask for themselves."""
    if not attention.may_review_contacts(user, site):
        return
    for rc in RecoveryContact.query.filter_by(approved=False).order_by(RecoveryContact.created_at.desc()):
        if rc.wants_removal:
            verb, icon = "Removal request", "trash"
        elif rc.wants_update:
            verb, icon = "Update request", "rotate-cw"
        else:
            verb, icon = "New listing awaiting review", "user-plus"
        body = " · ".join(p for p in (rc.email, rc.phone) if p)
        url = url_for("main.recovery_contacts")
        yield _note(
            f"recovery_contact:{rc.id}",
            "Recovery Contacts",
            icon,
            f"{verb}: {rc.name}",
            body,
            url,
            rc.created_at,
        )


def _marathon_accounts(user, site):
    if not attention.may_review_marathons(user, site):
        return
    waiting = MarathonAccount.query.filter_by(status="pending").order_by(MarathonAccount.created_at.desc())
    for a in waiting:
        title, body = f"Account to approve: {a.group_name}", f"{a.contact_name} · {a.email}"
        url = url_for("main.marathon_account_view", account_id=a.id)
        yield _note(
            f"marathon_account:{a.id}", "Marathon website", "user-plus", title, body, url, a.created_at
        )


def _marathon_claims(user, site):
    if not attention.may_review_marathons(user, site):
        return
    for c in MarathonClaim.query.filter_by(status="pending").order_by(MarathonClaim.created_at.desc()):
        title, url = f"Marathon claimed: {c.marathon.title}", url_for("main.marathon_list")
        yield _note(
            f"marathon_claim:{c.id}",
            "Marathon website",
            "users",
            title,
            c.account.group_name,
            url,
            c.created_at,
        )


def _form_submissions(user, site):
    """What the custom forms received in the last two weeks, for the roles
    each form names. Archiving or opening one clears it."""
    titles = {
        f.id: f.title or f.slug
        for f in CustomForm.query.all()
        if user.is_admin() or user.role in f.submission_role_set()
    }
    if not titles:
        return
    found = FormSubmission.query.filter(
        FormSubmission.form_id.in_(titles),
        FormSubmission.is_archived.is_(False),
        FormSubmission.is_seen.is_(False),
        FormSubmission.created_at >= datetime.utcnow() - timedelta(days=14),
    )
    for fs in found.order_by(FormSubmission.created_at.desc()).limit(100):
        title, body = f"New submission to {titles.get(fs.form_id, 'a form')}", _submission_preview(fs)
        url = url_for("main.frontend_form_submission_detail", sub_id=fs.id)
        yield _note(f"form_submission:{fs.id}", "Form submissions", "inbox", title, body, url, fs.created_at)


SOURCES = (
    _contact_messages,
    _low_disk,
    _submissions,
    _recovery_contacts,
    _marathon_accounts,
    _marathon_claims,
    _form_submissions,
)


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
