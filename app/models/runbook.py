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


runbook_account_contacts = db.Table(
    "runbook_account_contact",
    db.Column(
        "account_id", db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column(
        "contact_id", db.Integer, db.ForeignKey("runbook_contact.id", ondelete="CASCADE"), primary_key=True
    ),
)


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
    people = db.relationship(
        "RunbookPerson", back_populates="account", cascade="all, delete-orphan", order_by="RunbookPerson.id"
    )
    renewals = db.relationship("RunbookRenewal", back_populates="account")
    contacts = db.relationship(
        "RunbookContact",
        secondary=runbook_account_contacts,
        back_populates="accounts",
        order_by="RunbookContact.name",
    )

    @property
    def who(self):
        """Who can sign in, as text to search."""
        return " ".join(f"{p.name} {p.email} {p.phone}" for p in self.people)


class RunbookPerson(db.Model):
    """Someone who can sign in to an account. They needn't be a user of TS Pro.
    Who has left stays until the password is changed: they still know it."""

    __tablename__ = "runbook_person"

    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(160), nullable=False)
    email = db.Column(db.String(255), nullable=False, default="")
    phone = db.Column(db.String(64), nullable=False, default="")
    has_left = db.Column(db.Boolean, nullable=False, default=False)
    account = db.relationship("RunbookAccount", back_populates="people")

    @property
    def reach(self):
        return " · ".join(filter(None, [self.email, self.phone]))

    @property
    def fields(self):
        """What the form is filled in with (js/admin/runbook.js)."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "has_left": self.has_left,
        }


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
    """Someone to call when something is wrong, and the accounts it is about."""

    __tablename__ = "runbook_contact"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    role = db.Column(db.String(200), nullable=False, default="")
    phone = db.Column(db.String(64), nullable=False, default="")
    email = db.Column(db.String(255), nullable=False, default="")
    url = db.Column(db.String(500), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    accounts = db.relationship(
        "RunbookAccount",
        secondary=runbook_account_contacts,
        back_populates="contacts",
        order_by="RunbookAccount.name",
    )
