# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website: fellowship types (AA, NA...), the fellowship
accounts that post marathons, the marathons and their meetings.

``Fellowship`` (intergroup.py) is the Fellowships index of the other site
and has nothing to do with these. Every time is stored in UTC; a
marathon's ``timezone`` says which clock its schedule was written in."""

from datetime import datetime

from .base import db, load_settings  # noqa: F401
from .pages import NavItemFields
from .second_factor import SecondFactor
from .site_settings import SiteSetting
from .users import User

# "pending" waits for an admin's answer.
ACCOUNT_STATUSES = ("pending", "approved", "declined", "suspended")
MARATHON_FORMATS = ("online", "in_person", "hybrid")
MARATHON_STATUSES = ("draft", "published", "canceled")


class Placed:
    """Where a group or a marathon is (marathons/places.py): what was typed,
    ``region``, the way it's shown, and the names it's searched by."""

    country = db.Column(db.String(2))
    city = db.Column(db.String(120))
    postal_code = db.Column(db.String(20))
    region = db.Column(db.String(200))
    place_terms = db.Column(db.Text)


class MarathonProgram(db.Model):
    """A fellowship type marathons are filed under: AA, NA, CMA..."""

    __tablename__ = "marathon_program"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(24), nullable=False)
    name = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(60), nullable=False, unique=True, index=True)
    color = db.Column(db.String(9), nullable=False, default="#005bff")
    position = db.Column(db.Integer, nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)


# The end of a made-up address: ".invalid" can never be a real one.
STAND_IN = "@no-email.invalid"


class MarathonAccount(Placed, SecondFactor, db.Model):
    """A fellowship's own account on the Marathon website. It is separate
    from ``User``: it never signs in to TS Pro admin."""

    __tablename__ = "marathon_account"
    id = db.Column(db.Integer, primary_key=True)
    group_name = db.Column(db.String(160), nullable=False)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    program_id = db.Column(db.Integer, db.ForeignKey("marathon_program.id", ondelete="SET NULL"))
    contact_name = db.Column(db.String(120), nullable=False, default="")
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255))
    website = db.Column(db.String(500))
    phone = db.Column(db.String(60))
    # How the group meets; one that meets in person has a place.
    meets_online = db.Column(db.Boolean, nullable=False, default=True)
    meets_in_person = db.Column(db.Boolean, nullable=False, default=False)
    about = db.Column(db.Text)
    logo_filename = db.Column(db.String(500))
    timezone = db.Column(db.String(64), nullable=False, default="America/New_York")
    status = db.Column(db.String(16), nullable=False, default="pending", index=True)
    status_note = db.Column(db.Text)
    signup_note = db.Column(db.Text)
    # Rises when the password changes, so every other session signs out.
    session_version = db.Column(db.Integer, nullable=False, default=1)
    reset_token_hash = db.Column(db.String(128), index=True)
    reset_expires_at = db.Column(db.DateTime)
    # Of the password its link's page showed, until that is typed back.
    reset_password_hash = db.Column(db.String(255))
    # Whether the group can ask for a new password itself (/account/forgot).
    password_reset_allowed = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    last_login_at = db.Column(db.DateTime)

    program = db.relationship("MarathonProgram")
    marathons = db.relationship("Marathon", back_populates="account", cascade="all, delete-orphan")
    claims = db.relationship("MarathonClaim", back_populates="account", cascade="all, delete-orphan")

    @classmethod
    def to_approve(cls):
        """The accounts an admin has to answer. One made with a claim gets
        its answer with that."""
        with_claim = cls.claims.any(MarathonClaim.status == "pending")
        return cls.query.filter(cls.status == "pending", ~with_claim)

    @property
    def is_approved(self):
        return self.status == "approved"

    @property
    def place(self):
        """Its place as visitors read it: no room to go to when the group
        only meets online."""
        return self.region if self.meets_in_person or not self.region else f"Based in {self.region}"

    @property
    def reach(self):
        """Its email address, or "" for a group only the admins post for:
        it has a stand-in (accounts.made_by_admin) that no mail goes to."""
        return "" if self.email.endswith(STAND_IN) else self.email


class MarathonSignup(db.Model):
    """A sign-up form whose email address nobody has confirmed yet, with the
    code that was sent there (marathons/join_code.py). It becomes an account
    once the code is typed, and is deleted after a day."""

    __tablename__ = "marathon_signup"
    id = db.Column(db.Integer, primary_key=True)
    key_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    email = db.Column(db.String(254), nullable=False)
    form_json = db.Column(db.Text, nullable=False)
    code_hash = db.Column(db.String(64), nullable=False, default="")
    code_expires_at = db.Column(db.DateTime)
    tries = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Marathon(Placed, db.Model):
    __tablename__ = "marathon"
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(
        db.Integer, db.ForeignKey("marathon_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    program_id = db.Column(db.Integer, db.ForeignKey("marathon_program.id", ondelete="SET NULL"), index=True)
    title = db.Column(db.String(200), nullable=False)
    slug = db.Column(db.String(120), nullable=False, unique=True, index=True)
    # The holiday or event it is held for, a key of marathons.vocab.OCCASIONS.
    occasion = db.Column(db.String(40), nullable=False, default="")
    summary = db.Column(db.String(300))
    description = db.Column(db.Text)
    format = db.Column(db.String(16), nullable=False, default="online")
    timezone = db.Column(db.String(64), nullable=False, default="America/New_York")
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    ends_at = db.Column(db.DateTime, nullable=False, index=True)
    # How long it is on each day, for one held every day of the year; 0 for one
    # with days of its own. It starts at the time of day ``starts_at`` has on
    # its clock, ends at times.FOREVER and has no meetings (timetable.Daily).
    daily_minutes = db.Column(db.Integer, nullable=False, default=0)
    # How long the open time slots of the schedule editor are.
    slot_minutes = db.Column(db.Integer, nullable=False, default=60)
    # From one slot's start to the next one's, which leaves a break between
    # them; 0 when each starts as the last one ends.
    slot_every = db.Column(db.Integer, nullable=False, default=0)
    language = db.Column(db.String(60))
    artwork_filename = db.Column(db.String(500))
    artwork_alt = db.Column(db.String(300))
    accent_color = db.Column(db.String(9))

    venue_name = db.Column(db.String(200))
    address = db.Column(db.String(400))
    location_notes = db.Column(db.Text)
    map_url = db.Column(db.String(1000))

    # What it is held on, by its key in marathons/platforms.py.
    platform = db.Column(db.String(16))
    online_url = db.Column(db.String(1000))
    online_id = db.Column(db.String(60))
    online_passcode = db.Column(db.String(120))
    online_phone = db.Column(db.String(300))
    online_notes = db.Column(db.Text)

    contact_name = db.Column(db.String(120))
    contact_email = db.Column(db.String(254))
    contact_phone = db.Column(db.String(60))
    website = db.Column(db.String(500))

    status = db.Column(db.String(16), nullable=False, default="draft", index=True)
    status_note = db.Column(db.String(300))
    # The admin's own switches; the fellowship can't change them.
    is_hidden = db.Column(db.Boolean, nullable=False, default=False)
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    published_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    account = db.relationship("MarathonAccount", back_populates="marathons")
    program = db.relationship("MarathonProgram")
    meetings = db.relationship(
        "MarathonMeeting",
        back_populates="marathon",
        cascade="all, delete-orphan",
        order_by="MarathonMeeting.starts_at, MarathonMeeting.id",
    )
    claims = db.relationship("MarathonClaim", back_populates="marathon", cascade="all, delete-orphan")

    @property
    def is_daily(self):
        return bool(self.daily_minutes)

    @property
    def is_online(self):
        return self.format in ("online", "hybrid")

    @property
    def is_in_person(self):
        return self.format in ("in_person", "hybrid")

    @property
    def held_on(self):
        """The platform it is online on (marathons/platforms.py)."""
        from ..marathons import platforms

        return platforms.of(self.online_url, self.platform)

    @property
    def web_addresses(self):
        """What its page links to: its group's web address, then its own when
        that is another one."""
        from ..marathons import links

        both = {links.short(url): url for url in (self.website, self.account.website) if url}
        return list(both.values())[::-1]

    @property
    def is_public(self):
        """Whether visitors can open it: published or canceled, not hidden,
        from an account in good standing."""
        return bool(
            self.status in ("published", "canceled")
            and not self.is_hidden
            and self.account is not None
            and self.account.is_approved
        )

    @property
    def color(self):
        own = self.accent_color or ""
        return own or (self.program.color if self.program else "") or "#005bff"


class MarathonMeeting(db.Model):
    """One meeting of a marathon. A marathon may hold hundreds."""

    __tablename__ = "marathon_meeting"
    id = db.Column(db.Integer, primary_key=True)
    marathon_id = db.Column(
        db.Integer, db.ForeignKey("marathon.id", ondelete="CASCADE"), nullable=False, index=True
    )
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    ends_at = db.Column(db.DateTime, nullable=False)
    title = db.Column(db.String(200), nullable=False, default="")
    kind = db.Column(db.String(40), nullable=False, default="")
    speaker = db.Column(db.String(200))
    host = db.Column(db.String(200))
    language = db.Column(db.String(60))
    room = db.Column(db.String(120))
    notes = db.Column(db.String(500))
    # A meeting held in another online room than the marathon's.
    online_url = db.Column(db.String(1000))
    online_id = db.Column(db.String(60))
    online_passcode = db.Column(db.String(120))

    marathon = db.relationship("Marathon", back_populates="meetings")

    @property
    def join_url(self):
        """The link to join this meeting: its own room's, else the marathon's.
        None when it has a room of its own that's known by its ID alone."""
        if not self.marathon.is_online:
            return None
        return self.online_url or (None if self.online_id else self.marathon.online_url)

    @property
    def held_on(self):
        from ..marathons import platforms

        return platforms.of_meeting(self)


class MarathonClaim(db.Model):
    """A group's word that a marathon the admins posted is its own
    (marathons/claims.py). An admin answers it, unless claims are automatic."""

    __tablename__ = "marathon_claim"
    id = db.Column(db.Integer, primary_key=True)
    marathon_id = db.Column(
        db.Integer, db.ForeignKey("marathon.id", ondelete="CASCADE"), nullable=False, index=True
    )
    account_id = db.Column(
        db.Integer, db.ForeignKey("marathon_account.id", ondelete="CASCADE"), nullable=False, index=True
    )
    note = db.Column(db.Text)
    status = db.Column(db.String(16), nullable=False, default="pending", index=True)
    answer = db.Column(db.Text)
    # The group it was listed for then, which may be gone since.
    listed_for = db.Column(db.String(160))
    is_automatic = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    answered_at = db.Column(db.DateTime)

    marathon = db.relationship("Marathon", back_populates="claims")
    account = db.relationship("MarathonAccount", back_populates="claims")


class MarathonNavItem(NavItemFields, db.Model):
    """The Marathon website's menu."""

    __tablename__ = "marathon_nav_item"
    id = db.Column(db.Integer, primary_key=True)


# ———— Columns of the shared tables ————

# The settings (marathons/settings.py), what the Header and Footer screens
# hold (marathons/parts.py), and the homepage.
SiteSetting.marathon_settings_json = db.Column(db.Text)
SiteSetting.marathon_parts_json = db.Column(db.Text)
SiteSetting.marathon_homepage_page_id = db.Column(db.Integer)
# The overview's widgets: {"order": [], "hidden": []} (marathons/overview.py).
User.marathon_dash_json = db.Column(db.Text)
