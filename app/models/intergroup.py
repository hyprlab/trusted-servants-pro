# SPDX-License-Identifier: AGPL-3.0-or-later
"""Intergroup: email accounts, officers, the Fellowships Index and the
Trusted Servants email list with its blasts."""

from datetime import datetime

from .base import db


class IntergroupAccount(db.Model):
    __tablename__ = "intergroup_account"
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class IntergroupOfficer(db.Model):
    """Repeatable contact rows surfaced under Settings → Global. Distinct
    from `IntergroupAccount` (which stores email-account credentials for
    the legacy /intergroupemail tooling): officer rows are public-facing
    contact metadata — position / name / phone / email — that admins
    edit through the Global tab and that page blocks pull at render time
    via the `intergroup_member` block. Stored separately so changes to
    the officer roster don't churn IMAP credentials and vice versa.
    """

    __tablename__ = "intergroup_officer"
    id = db.Column(db.Integer, primary_key=True)
    role = db.Column(db.String(200), nullable=False)  # position name, e.g. "Chair"
    name = db.Column(db.String(200))
    phone = db.Column(db.String(64))
    email = db.Column(db.String(255))
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    # The one row that mirrors the Public Information Chair card (its
    # title, name, phone and email); kept in step by routes._sync_pic_officer.
    is_pic = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Fellowship(db.Model):
    """A single entry in the Fellowships Index — a peer recovery
    fellowship the admin chooses to surface to visitors (CMA, AA, NA,
    OA, etc.). Each row is either fully virtual (online-only, no
    geography) or regional (carries a country + state/province/region).
    Rendered publicly at /fellowships through a templates-page-picked
    layout and edited from Settings → Global as a repeatable row table.
    """

    __tablename__ = "fellowship"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    # True = virtual / online-only fellowship (country + state_region
    # ignored). False = regional / geography-bound.
    is_virtual = db.Column(db.Boolean, nullable=False, default=False)
    country = db.Column(db.String(120))  # display-only string
    state_region = db.Column(db.String(120))  # state / province / region — display-only
    url = db.Column(db.String(500))  # fellowship's public website
    sort_order = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class TrustedServantSubscriber(db.Model):
    """One row per entry on the Trusted Servants email list. Two paths
    create rows:

      1. Creating a portal user (auth.users_create, unless its "Add to
         the Email List" box is cleared) adds them with ``user_id`` set,
         or links an entry that already has their email.
      2. An admin adds someone on /email-list, often a contact without
         a portal account: ``user_id`` is NULL.

    ``user_id`` is unique when set so a single user can't accumulate
    duplicate subscriptions, but multiple NULL rows are allowed (SQLite
    treats NULLs as distinct under UNIQUE). Contact details are stored
    separately from User.email / User.phone so a trusted servant can
    list a different preferred phone or email for fellowship-business
    contact than the one tied to their portal login."""

    __tablename__ = "trusted_servant_subscriber"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=True, unique=True, index=True
    )
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(64))
    email = db.Column(db.String(255), nullable=False)
    notes = db.Column(db.Text)  # admin-only annotations
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship(
        "User",
        backref=db.backref("trusted_servant_subscription", uselist=False, cascade="all, delete-orphan"),
    )


class TrustedServantBlast(db.Model):
    """One row per mass email sent to the Trusted Servants list. Records
    who sent, what was sent, how many recipients it went to, and how
    many failed. Failures don't roll back the row — partial sends are
    surfaced via ``failed_count`` so an admin can see the outcome in the
    history list."""

    __tablename__ = "trusted_servant_blast"
    id = db.Column(db.Integer, primary_key=True)
    sent_by_user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    subject = db.Column(db.String(500), nullable=False)
    body_md = db.Column(db.Text, nullable=False)
    recipient_count = db.Column(db.Integer, nullable=False, default=0)
    sent_count = db.Column(db.Integer, nullable=False, default=0)
    failed_count = db.Column(db.Integer, nullable=False, default=0)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    finished_at = db.Column(db.DateTime)
    # The update kept in full, as it went out: the HTML the Markdown
    # rendered to (``{name}`` still in place, filled per person), the
    # audience picked ({"mode", "groups", "picked"}) and every
    # recipient's result ([{"name", "email", "group", "ok", "error"}]).
    # Blank on updates sent before these were kept.
    body_html = db.Column(db.Text)
    audience_json = db.Column(db.Text)
    recipients_json = db.Column(db.Text)

    sent_by = db.relationship("User")

    def audience(self):
        import json

        try:
            return json.loads(self.audience_json or "{}") or {}
        except (ValueError, TypeError):
            return {}

    def recipients(self):
        import json

        try:
            rows = json.loads(self.recipients_json or "[]")
        except (ValueError, TypeError):
            return []
        return rows if isinstance(rows, list) else []
