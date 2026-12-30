# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book: procedures and their history, the accounts the group depends
on, the people who can sign in to them and renewals. It says where a password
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


runbook_account_people = db.Table(
    "runbook_account_people",
    db.Column(
        "account_id", db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), primary_key=True
    ),
    db.Column(
        "person_id", db.Integer, db.ForeignKey("runbook_people.id", ondelete="CASCADE"), primary_key=True
    ),
)


# Who no longer knows a password since it was changed.
runbook_change_people = db.Table(
    "runbook_change_people",
    db.Column(
        "change_id",
        db.Integer,
        db.ForeignKey("runbook_password_change.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    db.Column(
        "person_id", db.Integer, db.ForeignKey("runbook_people.id", ondelete="CASCADE"), primary_key=True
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
    support = db.Column(db.String(300), nullable=False, default="")  # how to reach the provider
    changed_on = db.Column(db.Date)  # when the password was last changed
    notes = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    people = db.relationship(  # who can sign in
        "RunbookPerson",
        secondary=runbook_account_people,
        back_populates="accounts",
        order_by="RunbookPerson.name",
    )
    renewals = db.relationship("RunbookRenewal", back_populates="account")
    changes = db.relationship(
        "RunbookPasswordChange",
        back_populates="account",
        cascade="all, delete-orphan",
        order_by="RunbookPasswordChange.id",
    )
    takeovers = db.relationship("RunbookTakeover", back_populates="account", cascade="all, delete-orphan")

    @property
    def who(self):
        """Who can sign in, as text to search."""
        return " ".join(f"{p.name} {p.email} {p.phone}" for p in self.people)


class RunbookPerson(db.Model):
    """Someone the group counts on: who can sign in to accounts, or whom to
    call. They needn't be a user of TS Pro. Who has left stays on an account
    until its password is changed: they still know it."""

    __tablename__ = "runbook_people"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    role = db.Column(db.String(200), nullable=False, default="")
    email = db.Column(db.String(255), nullable=False, default="")
    phone = db.Column(db.String(64), nullable=False, default="")
    url = db.Column(db.String(500), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    has_left = db.Column(db.Boolean, nullable=False, default=False)
    keeps_user = db.Column(db.Boolean, nullable=False, default=False)  # left, but still uses TS Pro
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    accounts = db.relationship(
        "RunbookAccount",
        secondary=runbook_account_people,
        back_populates="people",
        order_by="RunbookAccount.name",
    )
    changes = db.relationship(  # passwords changed because they left
        "RunbookPasswordChange",
        secondary=runbook_change_people,
        back_populates="people",
        order_by="RunbookPasswordChange.id",
    )
    took_over = db.relationship("RunbookPasswordChange", back_populates="added")
    takeovers = db.relationship(  # who is to take over from them
        "RunbookTakeover",
        foreign_keys="RunbookTakeover.person_id",
        back_populates="person",
        cascade="all, delete-orphan",
    )
    chosen_for = db.relationship(  # from whom they are to take over
        "RunbookTakeover",
        foreign_keys="RunbookTakeover.to_id",
        back_populates="to",
        cascade="all, delete-orphan",
    )

    @property
    def reach(self):
        return " · ".join(filter(None, [self.phone, self.email]))


class RunbookPasswordChange(db.Model):
    """A password changed at a handover, with what it takes to undo that
    (runbook/handover.py). Never the password."""

    __tablename__ = "runbook_password_change"

    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    changed_on = db.Column(db.Date, nullable=False)
    before = db.Column(db.Date)  # the account's date until then
    added_id = db.Column(db.Integer, db.ForeignKey("runbook_people.id", ondelete="SET NULL"))
    account = db.relationship("RunbookAccount", back_populates="changes")
    people = db.relationship("RunbookPerson", secondary=runbook_change_people, back_populates="changes")
    added = db.relationship("RunbookPerson", back_populates="took_over")  # who took over, if anyone


class RunbookTakeover(db.Model):
    """Who is to take over an account from someone, chosen before the
    password is changed."""

    __tablename__ = "runbook_takeover"

    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), primary_key=True
    )
    person_id = db.Column(
        db.Integer, db.ForeignKey("runbook_people.id", ondelete="CASCADE"), primary_key=True
    )
    to_id = db.Column(db.Integer, db.ForeignKey("runbook_people.id", ondelete="CASCADE"), nullable=False)
    account = db.relationship("RunbookAccount", back_populates="takeovers")
    person = db.relationship("RunbookPerson", foreign_keys=[person_id], back_populates="takeovers")
    to = db.relationship("RunbookPerson", foreign_keys=[to_id], back_populates="chosen_for")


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
