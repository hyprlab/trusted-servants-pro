# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book: procedures and their history, the accounts the group depends
on, who can sign in to them, renewals and contacts. It says where a password
is kept, never what it is (app/runbook/)."""

from datetime import datetime

from .base import db


class RunbookPage(db.Model):
    """A procedure: what to do when something happens."""

    __tablename__ = "runbook_page"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    section = db.Column(db.String(80), nullable=False, default="")
    body = db.Column(db.Text, nullable=False, default="")  # Markdown
    is_pinned = db.Column(db.Boolean, nullable=False, default=False)
    checked_on = db.Column(db.Date)
    checked_by = db.Column(db.String(120))
    check_months = db.Column(db.Integer, nullable=False, default=12)  # 0: never
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    versions = db.relationship(
        "RunbookVersion",
        back_populates="page",
        cascade="all, delete-orphan",
        order_by="RunbookVersion.id.desc()",
    )


class RunbookVersion(db.Model):
    """A procedure as it was saved. The newest one is what the page says now."""

    __tablename__ = "runbook_version"

    id = db.Column(db.Integer, primary_key=True)
    page_id = db.Column(
        db.Integer, db.ForeignKey("runbook_page.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False, default="")
    saved_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    saved_by = db.Column(db.String(120), nullable=False, default="")
    page = db.relationship("RunbookPage", back_populates="versions")


class RunbookAccount(db.Model):
    """An account the group depends on, without its password."""

    __tablename__ = "runbook_account"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    purpose = db.Column(db.String(300), nullable=False, default="")
    url = db.Column(db.String(500), nullable=False, default="")
    login = db.Column(db.String(200), nullable=False, default="")
    kept_in = db.Column(db.String(300), nullable=False, default="")  # where the password is
    kept_url = db.Column(db.String(500), nullable=False, default="")
    second_factor = db.Column(db.String(300), nullable=False, default="")
    changed_on = db.Column(db.Date)  # when the password was last changed
    notes = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    holders = db.relationship(
        "RunbookHolder", back_populates="account", cascade="all, delete-orphan", order_by="RunbookHolder.id"
    )
    renewals = db.relationship("RunbookRenewal", back_populates="account")


class RunbookHolder(db.Model):
    """Someone who can sign in to an account. The name stays when their TS Pro
    account is deleted: they still know the password."""

    __tablename__ = "runbook_holder"

    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), index=True)
    name = db.Column(db.String(160), nullable=False)
    was_user = db.Column(db.Boolean, nullable=False, default=False)
    account = db.relationship("RunbookAccount", back_populates="holders")
    user = db.relationship("User", backref="runbook_holds")

    @property
    def label(self):
        return (self.user.name or self.user.username) if self.user else self.name

    @property
    def is_gone(self):
        """They had a TS Pro account and lost it, but not the password."""
        return self.was_user and (self.user is None or self.user.disabled)

    @property
    def person(self):
        """What the handover calls them in its address."""
        return f"u{self.user_id}" if self.user_id else f"n{self.name}"


class RunbookRenewal(db.Model):
    """Something that ends on a day unless someone renews it."""

    __tablename__ = "runbook_renewal"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    due_on = db.Column(db.Date, nullable=False)
    every_months = db.Column(db.Integer, nullable=False, default=12)  # 0: once
    remind_days = db.Column(db.Integer, nullable=False, default=30)
    cost = db.Column(db.String(80), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    is_done = db.Column(db.Boolean, nullable=False, default=False)  # one that doesn't come back
    renewed_on = db.Column(db.Date)
    reminded_on = db.Column(db.Date)  # the last email about it (runbook/reminders.py)
    account_id = db.Column(db.Integer, db.ForeignKey("runbook_account.id", ondelete="SET NULL"), index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    account = db.relationship("RunbookAccount", back_populates="renewals")


class RunbookContact(db.Model):
    """Someone to call when something is wrong."""

    __tablename__ = "runbook_contact"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    role = db.Column(db.String(200), nullable=False, default="")
    phone = db.Column(db.String(64), nullable=False, default="")
    email = db.Column(db.String(255), nullable=False, default="")
    url = db.Column(db.String(500), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
