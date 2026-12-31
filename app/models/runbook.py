# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book: procedures and their history, the accounts the group depends
on, the people who can sign in to them, their services and what those are paid
with. It says where a password is kept, never what it is, and has only the
last four digits of a card (app/runbook/)."""

from datetime import datetime
from urllib.parse import urlsplit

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


def _people_of_a_change(table):
    person = db.ForeignKey("runbook_people.id", ondelete="CASCADE")
    change = db.ForeignKey("runbook_password_change.id", ondelete="CASCADE")
    return db.Table(
        table,
        db.Column("change_id", db.Integer, change, primary_key=True),
        db.Column("person_id", db.Integer, person, primary_key=True),
    )


# Who no longer knows a password since it was changed, and who can sign in
# and hasn't been given the new one yet.
runbook_change_people = _people_of_a_change("runbook_change_people")
runbook_change_news = _people_of_a_change("runbook_change_news")


class RunbookAccount(db.Model):
    """An account the group depends on, without its password."""

    __tablename__ = "runbook_account"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    purpose = db.Column(db.String(300), nullable=False, default="")
    url = db.Column(db.String(500), nullable=False, default="")
    login = db.Column(db.String(200), nullable=False, default="")
    kept_in = db.Column(db.String(300), nullable=False, default="")  # where the password is
    has_two_factor = db.Column(db.Boolean, nullable=False, default=False)
    second_factor = db.Column(
        db.String(300), nullable=False, default=""
    )  # not used since 6.15 (RunbookFactor)
    support = db.Column(db.String(300), nullable=False, default="")  # how to reach the provider
    changed_on = db.Column(db.Date)  # when the password was last changed
    notes = db.Column(db.Text, nullable=False, default="")
    icon = db.Column(db.String(200), nullable=False, default="")  # "": by its name (runbook/icons.py)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    people = db.relationship(  # who can sign in
        "RunbookPerson",
        secondary=runbook_account_people,
        back_populates="accounts",
        order_by="RunbookPerson.name",
    )
    services = db.relationship(
        "RunbookService",
        back_populates="account",
        cascade="all, delete-orphan",
        order_by="RunbookService.due_on",
    )
    changes = db.relationship(
        "RunbookPasswordChange",
        back_populates="account",
        cascade="all, delete-orphan",
        order_by="RunbookPasswordChange.id",
    )

    factors = db.relationship(  # the ways to get its two-factor codes
        "RunbookFactor", back_populates="account", cascade="all, delete-orphan", order_by="RunbookFactor.id"
    )

    @property
    def site(self):
        """Its sign-in page, as short as a list needs: digitalocean.com."""
        return (urlsplit(self.url).hostname or "").removeprefix("www.")

    @property
    def two_factor(self):
        """The ways to get its codes, as text to search."""
        return ", ".join(f.name for f in self.factors)

    @property
    def who(self):
        """Who can sign in, as text to search."""
        return " ".join(f"{p.name} {p.email} {p.phone}" for p in self.people)


class RunbookFactor(db.Model):
    """A way to pass an account's two-factor authentication, and where the
    code for it is found. Never the code."""

    __tablename__ = "runbook_factor"

    # What each is called, its icon, and what to say about it.
    KINDS = {
        "app": ("Authenticator app", "smartphone", "Which app, on whose phone"),
        "email": ("Email", "mail", "Email address"),
        "text": ("Text message", "message-square", "Phone number"),
        "call": ("Phone call", "phone", "Phone number"),
        "passkey": ("Passkey", "fingerprint", "Where it is saved"),
        "key": ("Security key", "usb", "Who has it"),
        "codes": ("Backup codes", "list", "Where they are kept, not the codes"),
        "other": ("Something else", "shield", "Where the code comes from"),
    }

    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind = db.Column(db.String(20), nullable=False)
    detail = db.Column(db.String(300), nullable=False, default="")
    account = db.relationship("RunbookAccount", back_populates="factors")

    @property
    def label(self):
        return self.KINDS.get(self.kind, self.KINDS["other"])[0]

    @property
    def icon(self):
        return self.KINDS.get(self.kind, self.KINDS["other"])[1]

    @property
    def name(self):
        return f"{self.label}: {self.detail}" if self.detail else self.label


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
    news = db.relationship(  # new passwords they haven't been given yet
        "RunbookPasswordChange", secondary=runbook_change_news, back_populates="waiting"
    )

    @property
    def reach(self):
        return " · ".join(filter(None, [self.phone, self.email]))


class RunbookPasswordChange(db.Model):
    """A password that was changed, with what it takes to undo that
    (runbook/handover.py). Never the password."""

    __tablename__ = "runbook_password_change"

    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    changed_on = db.Column(db.Date, nullable=False)
    before = db.Column(db.Date)  # the account's date until then
    account = db.relationship("RunbookAccount", back_populates="changes")
    people = db.relationship("RunbookPerson", secondary=runbook_change_people, back_populates="changes")
    waiting = db.relationship("RunbookPerson", secondary=runbook_change_news, back_populates="news")


class RunbookService(db.Model):
    """Something of an account that ends on a day unless someone renews it."""

    __tablename__ = "runbook_renewal"  # what they were called in 6.10 to 6.13

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    due_on = db.Column(db.Date, nullable=False)
    every_months = db.Column(db.Integer, nullable=False, default=12)  # 0: once
    remind_days = db.Column(db.Integer, nullable=False, default=30)  # 0: off
    cost = db.Column(db.String(80), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    icon = db.Column(db.String(200), nullable=False, default="")  # "": by its name, else its account's
    is_done = db.Column(db.Boolean, nullable=False, default=False)  # one that doesn't come back
    renewed_on = db.Column(db.Date)
    reminded_on = db.Column(db.Date)  # the last email about it (runbook/reminders.py)
    account_id = db.Column(
        db.Integer, db.ForeignKey("runbook_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_id = db.Column(db.Integer, db.ForeignKey("runbook_payment.id", ondelete="SET NULL"), index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    account = db.relationship("RunbookAccount", back_populates="services")
    payment = db.relationship("RunbookPayment", back_populates="services")

    @property
    def under(self):
        """Its account and what pays for it, as text to search."""
        return f"{self.account.name} {self.payment.name if self.payment else ''}"


class RunbookPayment(db.Model):
    """What services are paid with: a card, of which only the last four digits
    are kept, or an account with a payment app."""

    __tablename__ = "runbook_payment"

    CARDS = {
        "visa": "Visa",
        "mastercard": "Mastercard",
        "amex": "American Express",
        "discover": "Discover",
        "card": "Other card",
    }
    APPS = {"paypal": "PayPal", "venmo": "Venmo", "cashapp": "Cash App", "zelle": "Zelle"}

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(20), nullable=False)
    last4 = db.Column(db.String(4), nullable=False, default="")
    holder = db.Column(db.String(160), nullable=False, default="")  # the name on it
    handle = db.Column(db.String(255), nullable=False, default="")  # an app's email, phone or username
    billing_address = db.Column(db.String(500), nullable=False, default="")  # the street
    billing_city = db.Column(db.String(120), nullable=False, default="")
    billing_state = db.Column(db.String(80), nullable=False, default="")
    billing_zip = db.Column(db.String(20), nullable=False, default="")
    due_on = db.Column("expires_on", db.Date)  # the last day of the month on the card
    remind_days = db.Column(db.Integer, nullable=False, default=30)  # 0: off
    reminded_on = db.Column(db.Date)  # the last email about it (runbook/reminders.py)
    notes = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    services = db.relationship("RunbookService", back_populates="payment", order_by="RunbookService.due_on")

    @property
    def is_card(self):
        return self.kind in self.CARDS

    @property
    def label(self):
        return {**self.CARDS, **self.APPS}.get(self.kind, "Payment method")

    @property
    def name(self):
        """What it is called in lists: "Visa ending in 4242"."""
        if self.last4:
            return f"{'Card' if self.kind == 'card' else self.label} ending in {self.last4}"
        whose = self.handle or self.holder
        return f"{self.label}, {whose}" if whose else self.label

    @property
    def expires(self):
        """The date as it is on the card."""
        return f"{self.due_on:%m/%y}" if self.due_on else ""

    @property
    def address(self):
        """The billing address, the way it is written on an envelope."""
        town = " ".join(filter(None, [self.billing_state, self.billing_zip]))
        return "\n".join(
            filter(None, [self.billing_address, ", ".join(filter(None, [self.billing_city, town]))])
        )

    @property
    def pays_for(self):
        """Its services, as text to search."""
        return " ".join(s.name for s in self.services)
