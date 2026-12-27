# SPDX-License-Identifier: AGPL-3.0-or-later
"""Every live "needs attention" count, keyed by the ``data-live-chip`` keys
the templates use.

The one source for the number chips: the first render (``inject_globals``)
and the ``/_live/counts`` poller both read it, so a chip's polled value can't
drift from the page. Each count is gated by role exactly like its chip."""

from flask_login import current_user
from sqlalchemy import func

from .models import (
    AccessRequest,
    BackupTarget,
    ContactSubmission,
    CustomForm,
    FormSubmission,
    MarathonAccount,
    MarathonClaim,
    Post,
    RecoveryContact,
    SiteSetting,
    Story,
    db,
)

KEYS = (
    "pending_access",
    "unread_contact",
    "locked_accounts",
    "pending_posts",
    "pending_stories",
    "pending_recovery_contacts",
    "recovery_contacts_abuse",
    "pending_marathon_accounts",
    "pending_marathon_claims",
    "marathon_reviews",
    "notifications",
)


def _or(fallback, count, *args):
    """A count, or ``fallback`` when its query fails: a chip never breaks a page."""
    try:
        return count(*args)
    except Exception:  # noqa: BLE001
        return fallback


def _locked_accounts():
    from .auth import currently_locked_usernames

    return len(currently_locked_usernames())


def _contact_abuse():
    from .watchtower import recovery_contact_abuse_count

    return recovery_contact_abuse_count()


def _admin_counts():
    return {
        "pending_access": AccessRequest.query.filter_by(status="pending", is_archived=False).count(),
        "unread_contact": ContactSubmission.query.filter_by(is_read=False, is_archived=False).count(),
        "locked_accounts": _or(0, _locked_accounts),
        "recovery_contacts_abuse": _or(0, _contact_abuse),
    }


def _waiting(model):
    return model.query.filter(model.is_pending_review.is_(True), model.is_archived.is_(False)).count()


def may_review_contacts(user, site):
    from .permissions import user_meets_role

    if not site or not site.recovery_contacts_enabled:
        return False
    return user_meets_role(user, site.recovery_contacts_required_role or "admin")


def may_review_marathons(user, site):
    """Whether fellowship accounts wait for this user's answer: the Marathon
    website is on and the user edits it."""
    return bool(site and site.frontend_module_enabled and site.is_marathon and user.can_edit_frontend())


def _review_counts(user, site):
    """Submissions waiting for an answer, each behind its module's switch."""
    counts = {}
    if site and user.can_edit() and site.posts_enabled:
        counts["pending_posts"] = _waiting(Post)
    if site and user.can_edit() and site.stories_enabled:
        counts["pending_stories"] = _waiting(Story)
    if may_review_contacts(user, site):
        counts["pending_recovery_contacts"] = RecoveryContact.query.filter_by(approved=False).count()
    if may_review_marathons(user, site):
        counts["pending_marathon_accounts"] = MarathonAccount.query.filter_by(status="pending").count()
        counts["pending_marathon_claims"] = MarathonClaim.query.filter_by(status="pending").count()
        counts["marathon_reviews"] = counts["pending_marathon_accounts"] + counts["pending_marathon_claims"]
    return counts


def _form_counts(user):
    """New submissions per form, keyed ``form_submissions_<id>``. Every form
    the user may read is there, at 0 too, so the poller can hide its chip."""
    allowed = {
        f.id for f in CustomForm.query.all() if user.is_admin() or user.role in f.submission_role_set()
    }
    counts = {f"form_submissions_{fid}": 0 for fid in allowed}
    if allowed:
        rows = (
            db.session.query(FormSubmission.form_id, func.count())
            .filter(
                FormSubmission.is_archived.is_(False),
                FormSubmission.is_seen.is_(False),
                FormSubmission.form_id.in_(allowed),
            )
            .group_by(FormSubmission.form_id)
        )
        counts.update({f"form_submissions_{fid}": n for fid, n in rows})
    return counts


def _failed_backups():
    return sum(1 for t in BackupTarget.query.all() if t.last_status == "failed")


def _forms_attention():
    from .routes.dashboard import _forms_widget_data

    return _forms_widget_data()[1]


def _dashboard_counts(user):
    admin = user.is_admin()
    return {
        "backups_failed": _or(0, _failed_backups) if admin else 0,
        "forms_attention": _or(0, _forms_attention) if admin else 0,
    }


def _notifications(user):
    from .notifications import unread_count

    return unread_count(user)


def counts(*, include_dashboard=False):
    """The current user's counts. ``include_dashboard`` adds the two chips
    only the dashboard shows (failed backups, forms awaiting action), so other
    pages don't pay for their queries."""
    out = dict.fromkeys(KEYS, 0)
    user = current_user
    if not user.is_authenticated:
        return {**out, **({"backups_failed": 0, "forms_attention": 0} if include_dashboard else {})}
    site = _or(None, SiteSetting.query.first)
    if user.is_admin():
        out.update(_or({}, _admin_counts))
    out.update(_or({}, _review_counts, user, site))
    out["notifications"] = _or(0, _notifications, user)
    out.update(_or({}, _form_counts, user))
    if include_dashboard:
        out.update(_dashboard_counts(user))
    return out
