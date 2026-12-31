# SPDX-License-Identifier: AGPL-3.0-or-later
"""User accounts and roles, access requests, sign-in failures and IP blocks,
sign-in sessions, password reset tokens and MCP tokens."""

from datetime import datetime

from flask_login import UserMixin
from sqlalchemy import func
from sqlalchemy.ext.hybrid import hybrid_property
from werkzeug.security import check_password_hash

from .base import db
from .second_factor import SecondFactor

ROLES = ("admin", "editor", "intergroup_member", "viewer")


class User(SecondFactor, UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # People sign in with their email, and this is the same address. An account
    # from before that may still have its old username here, which works for
    # signing in too (old_username). No new ones are given out.
    username = db.Column(db.String(255), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    # Empty until the account has a password: they get one from a link
    # (auth/password_links.py).
    password_hash = db.Column(db.String(255), nullable=False, default="")
    # When it last changed; empty for one from before this was kept.
    password_set_at = db.Column(db.DateTime)
    role = db.Column(db.String(32), nullable=False, default="viewer")
    # Optional display name (first + last, or however the admin
    # chooses to address them), such as "Jane D.", used wherever
    # the portal shows a person rather than an account, including
    # welcome emails, the Trusted Servants list pre-fill, and the
    # admin Users table.
    name = db.Column(db.String(120))
    # Admin look: "system" (follow the device), "light" or "dark". Empty
    # until first chosen; the browser's earlier choice is carried over then.
    theme_pref = db.Column(db.String(8))
    # Signed under replies to contact messages (admins reply).
    reply_signature = db.Column(db.Text)
    # Optional contact number captured at user creation. Prefilled from
    # the matching access-request row when the admin clicks Create User
    # from the Access Requests page; editable on the Users panel later.
    phone = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    dash_show_stats = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_intergroup = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_meetings = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_libraries = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_files = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_server_metrics = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_online_users = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_access_requests = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_contact_form = db.Column(db.Boolean, nullable=False, default=True)
    # Per-user toggle for the unified Forms dashboard widget. Replaces
    # the standalone contact-form widget (whose column above is kept
    # for backwards-compat with existing rows but no longer surfaces
    # in the dashboard customize modal).
    dash_show_forms = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_deletions = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_currently_online = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_visitor_metrics = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_backups = db.Column(db.Boolean, nullable=False, default=True)
    # Unused: the dashboard's "Join the email list" widget it showed is
    # retired (new users join the list when created). Kept so older
    # databases and backups still load.
    dash_show_trusted_servants = db.Column(db.Boolean, nullable=False, default=True)
    dash_show_release_notes = db.Column(db.Boolean, nullable=False, default=True)
    # When True, the main app sidebar auto-collapses to a hamburger
    # menu while the user is inside the website admin (/frontend/…).
    # The website has its own sub-nav (fe-admin-subnav) so the
    # outer sidebar competes with editing canvas width on laptops; the
    # auto-collapse trades it for the existing mobile sidebar UX so
    # admins get the full content area back. Default on per the user
    # spec ("let the user access it when needed").
    fe_admin_autohide_sidebar = db.Column(db.Boolean, nullable=False, default=True)
    dash_order_json = db.Column(db.Text)

    # Website overview widget toggles + order. Mirrors the main
    # dashboard's dash_show_* / dash_order_json pair so the overview tab
    # at /tspro/frontend/ has the same per-user customise + drag-reorder
    # UX as the home dashboard.
    fe_dash_show_status = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_visitor_metrics = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_pages = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_redirects = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_navigation = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_forms = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_branding = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_show_header_footer = db.Column(db.Boolean, nullable=False, default=True)
    fe_dash_order_json = db.Column(db.Text)

    last_seen_at = db.Column(db.DateTime)
    # Current navigation location for the live "who's online" widget.
    # Updated by the same throttled before_request hook that maintains
    # last_seen_at, but cheap to skip for API polling / static asset
    # paths so the widget itself doesn't pin every viewer to /api/...
    # ``last_endpoint`` stores the Flask endpoint name ("main.meetings"),
    # ``last_path`` stores the URL path ("/tspro/meetings/12") so the
    # widget can show a clickable, human-readable destination.
    last_endpoint = db.Column(db.String(128))
    last_path = db.Column(db.String(500))
    # Per-user gate on the public Forgot Password flow. False blocks
    # the account from generating reset tokens so the user can't drive
    # their own password change — admins can still reset the password
    # via the Settings → Users modal regardless of this flag. Default
    # True preserves the historical behaviour for upgraded installs.
    password_reset_allowed = db.Column(db.Boolean, nullable=False, default=True)
    # Soft account disable. ``True`` blocks new sign-ins (login() refuses
    # the credentials) and invalidates any live session via the
    # user_loader returning None for disabled rows. The row itself is
    # preserved so re-enabling restores access without re-creating the
    # account or losing its history.
    disabled = db.Column(db.Boolean, nullable=False, default=False)

    @hybrid_property
    def display_name(self):
        """What to call them: their name, or else their email."""
        return self.name or self.email or self.username

    @display_name.inplace.expression
    @classmethod
    def _display_name_in_sql(cls):
        return func.coalesce(func.nullif(cls.name, ""), func.nullif(cls.email, ""), cls.username)

    @property
    def old_username(self):
        """The username they can still sign in with, or ""."""
        return "" if self.username.lower() == self.email.lower() else self.username

    @classmethod
    def by_sign_in(cls, typed, but=None):
        """The account ``typed`` signs in to: the one with that email, or
        else that old username. ``but`` leaves one account out."""
        typed = (typed or "").strip().lower()
        others = cls.query.filter(cls.id != (but.id if but else 0))
        if not typed:
            return None
        return (
            others.filter(func.lower(cls.email) == typed).first()
            or others.filter(func.lower(cls.username) == typed).first()
        )

    def set_email(self, email):
        """Another address, which they sign in with from now on. An old
        username stays."""
        if not self.old_username:
            self.username = email
        self.email = email

    @property
    def has_password(self):
        return bool(self.password_hash)

    def check_password(self, password):
        return self.has_password and check_password_hash(self.password_hash, password or "")

    def set_password_hash(self, password_hash):
        """Give the account another password, or none (""). Every session
        and remembered browser it was signed in with ends (get_id)."""
        self.password_hash = password_hash
        self.password_set_at = datetime.utcnow()

    def get_id(self):
        """Flask-Login hook: what sessions and remember-me cookies hold.
        It changes with the password, which signs out every other device."""
        if self.password_set_at is None:
            return str(self.id)
        return f"{self.id}-{self.password_set_at:%Y%m%d%H%M%S%f}"

    @property
    def is_active(self):
        """Flask-Login hook: ``False`` causes ``login_user`` to refuse
        the sign-in. Combined with the user_loader's disabled-check,
        this means a disabled account can neither start a new session
        nor continue an existing one."""
        return not self.disabled

    def can_edit(self):
        """Broad editor gate: meetings, files, libraries, etc. Intergroup
        members inherit every Editor permission AND additionally pass
        the per-library Intergroup gate below."""
        return self.role in ("admin", "editor", "intergroup_member")

    def can_edit_frontend(self):
        """Authorized to edit the website module and preview it
        while the public toggle is off. Admins only — the dedicated
        ``frontend_editor`` role was retired."""
        return self.role == "admin"

    def can_edit_intergroup_libraries(self):
        """True for admins and the dedicated `intergroup_member` role.
        Used by per-library edit gates on Intergroup-flagged libraries
        — regular editors are deliberately excluded so those libraries
        can be delegated to a narrow set of trusted servants."""
        return self.role in ("admin", "intergroup_member")

    def can_edit_library(self, library):
        """Effective edit permission for a single ``Library``. Libraries
        flagged ``is_intergroup`` are gated to admins + intergroup_members
        only; every other library uses the broad editor gate (which
        includes intergroup_members, since they inherit Editor)."""
        if library is not None and getattr(library, "is_intergroup", False):
            return self.can_edit_intergroup_libraries()
        return self.can_edit()

    def can_edit_library_item(self, item):
        """Per-item gate for renaming / editing an existing library
        item (title change, file replacement, body / URL / thumbnail
        swap, inline category re-tag). Editors are restricted to items
        whose creator was another Editor — mirrors
        ``can_delete_library_item`` so a single rule covers both
        rename and delete authority. Admin- and Intergroup-Member-
        uploaded items are protected. Admin / intergroup_member follow
        the broader ``can_edit_library`` gate; viewers fail at that gate."""
        if item is None:
            return False
        if not self.can_edit_library(item.library):
            return False
        if self.role == "editor":
            creator = item.creator
            if creator is None:
                return False
            return creator.role == "editor"
        return True

    # Legacy alias kept for one release while every caller is updated.
    can_edit_reading = can_edit_library_item

    def can_use_editor_tools(self):
        """Generic gate for utility endpoints used during editing
        (markdown preview, etc.). Aliased to ``can_edit`` since every
        role that has editor tools also passes the broad editor gate."""
        return self.can_edit()

    def can_access_form_submissions(self, form):
        """Manage a single CustomForm's submissions — view the inbox /
        archive, archive/restore, delete, and CSV export. Admins always
        qualify; other roles only when the form explicitly grants their
        role (per-form ``submission_roles_csv``). Editing the form itself
        (the builder) stays admin-only and is gated separately."""
        if self.is_admin():
            return True
        return bool(form) and self.role in form.submission_role_set()

    def can_create_meetings(self):
        """Authorized to provision new meetings or delete existing ones.
        Admins and Intergroup Members only — Editors keep their
        authority to edit, schedule, and attach files to existing
        meetings, but creating new entries and removing them is held
        back to the trusted-servant tier."""
        return self.role in ("admin", "intergroup_member")

    def can_rename_media(self, media):
        """Per-file gate for renaming a ``MediaItem`` in the file
        browser. Mirrors ``can_delete_reading``: Editors can rename a
        media item only when its uploader was another Editor. Admin-,
        Intergroup-Member-, and legacy (uploader-unknown) files are
        protected. Admins and Intergroup Members can rename any file.
        Viewers fail the broader ``can_edit`` gate on the route."""
        if media is None:
            return False
        if self.role == "admin":
            return True
        if self.role == "intergroup_member":
            return True
        if self.role == "editor":
            uploader = media.uploader
            if uploader is None:
                return False
            return uploader.role == "editor"
        return False

    def can_manage_libraries(self):
        """Authorized to create new libraries and edit existing
        library metadata (name, description, alert message, the
        Intergroup flag, the category list). Admins and Intergroup
        Members only. Editors can still add / edit / delete files
        inside existing libraries (subject to the per-row gates on
        individual readings), but library provisioning and settings
        changes are held back to the trusted-servant tier so the
        catalog of libraries stays coherent across the portal."""
        return self.role in ("admin", "intergroup_member")

    def can_bulk_edit_categories(self, item):
        """Per-item gate for the multi-select bulk-edit-categories
        action on the library detail page. Mirrors
        ``can_delete_library_item`` exactly: if the user is allowed
        to destroy an item, they're allowed to mass-tag it."""
        return self.can_delete_library_item(item)

    def can_delete_library_item(self, item):
        """Per-library-item deletion gate.

        - Admins: any item.
        - Intergroup members: any item inside a library they can edit
          (they have exclusive edit on Intergroup-flagged libraries; for
          everything else they inherit the broad editor gate).
        - Editors: only items whose creator was another Editor.
          Admin-, Intergroup-Member-, and legacy (creator=None) items
          are protected — Editors can't touch content uploaded by
          users who outrank them. This keeps authoritative content
          (admin uploads, Intergroup-Member uploads of trusted-servant
          material) safe from editor purges.
        - Viewers: never.

        ``item`` is the ``LibraryItem`` row about to be deleted;
        ``None`` is treated as a no-op deny."""
        if item is None:
            return False
        if self.role == "admin":
            return True
        if self.role == "intergroup_member":
            return self.can_edit_library(item.library)
        if self.role == "editor":
            creator = item.creator
            if creator is None:
                return False
            return creator.role == "editor"
        # viewer falls through to deny.
        return False

    # Legacy alias for the old method name. Kept for one release while
    # every caller is migrated to ``can_delete_library_item``.
    can_delete_reading = can_delete_library_item

    def is_admin(self):
        return self.role == "admin"


class AccessRequest(db.Model):
    __tablename__ = "access_request"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(64), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    roles_json = db.Column(db.Text)  # JSON array of selected role labels
    meeting_name = db.Column(db.String(255))
    # Optional note from the requester, in their words.
    message = db.Column(db.Text)
    # The account whose email matched the request's, if any, at submission.
    # Plain id, no foreign key: a later-deleted user just stops matching.
    existing_user_id = db.Column(db.Integer)
    status = db.Column(db.String(16), nullable=False, default="pending")  # pending|handled
    # IP the request was submitted from (best-effort, via _client_ip()).
    # Lets an admin block an abusive requester from Watchtower → Requests.
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    handled_at = db.Column(db.DateTime)
    # Soft-archive flag: handled rows that the admin no longer wants
    # cluttering the active list flip to archived. Independent of
    # status — an archived row keeps its handled/pending state for
    # historical context. Browse the archive via ?view=archived.
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    archived_at = db.Column(db.DateTime)

    @property
    def roles(self):
        """Decoded list of role labels for template rendering. Pure
        read-only property so the rendering path can't accidentally
        mutate the SQLAlchemy instance — earlier code assigned
        ``r.roles = json.loads(...)`` inside the view loop, which is
        functionally fine but conceptually fragile. A property keeps
        the decode in one place and makes the row immutable to the
        rendering layer."""
        import json as _json

        try:
            data = _json.loads(self.roles_json or "[]")
        except (ValueError, TypeError):
            return []
        return data if isinstance(data, list) else []


class LoginFailure(db.Model):
    """One row per failed login attempt. Used by the login rate limiter so
    the counter is shared across gunicorn workers and survives restarts."""

    __tablename__ = "login_failure"
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(8), nullable=False)  # 'ip' or 'user'
    key = db.Column(db.String(255), nullable=False)  # IP string or lower(username)
    failed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (db.Index("ix_login_failure_kind_key_time", "kind", "key", "failed_at"),)


class IPBlock(db.Model):
    """Admin-managed IP block list. The Watchtower request hook rejects
    any inbound request whose source IP matches an unexpired row with a
    403, so a single ban click in the admin UI cuts off a misbehaving
    client at the door. ``expires_at`` is nullable — NULL means
    permanent. ``blocked_by`` references the admin who placed the ban
    so the dashboard can show who acted."""

    __tablename__ = "ip_block"
    id = db.Column(db.Integer, primary_key=True)
    ip = db.Column(db.String(64), nullable=False, unique=True, index=True)
    reason = db.Column(db.String(255))
    blocked_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    blocked_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    expires_at = db.Column(db.DateTime)
    hit_count = db.Column(db.Integer, nullable=False, default=0)
    last_hit_at = db.Column(db.DateTime)

    blocked_by_user = db.relationship("User", foreign_keys=[blocked_by])


class LoginSession(db.Model):
    """Single login session per row. Created on successful sign-in,
    closed (``ended_at`` + ``end_reason``) on logout / timeout / new
    sign-in from the same browser. The User Log surfaces the last 30
    days of these so admins can see who's actively using the portal
    and from where."""

    __tablename__ = "login_session"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    ip = db.Column(db.String(64))
    user_agent = db.Column(db.String(500))
    started_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    last_activity_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    ended_at = db.Column(db.DateTime)
    # 'logout' | 'replaced' | 'expired' | 'admin_reset' | 'forced'
    end_reason = db.Column(db.String(16))

    user = db.relationship("User", foreign_keys=[user_id])

    @property
    def is_active(self):
        return self.ended_at is None


class PasswordResetToken(db.Model):
    """A single-use link that gives an account a password
    (auth/password_links.py). Only the SHA-256 of its token is stored.
    ``kind`` is why it was sent: ``forgot`` (they asked), ``admin`` (an
    admin sent it) or ``invite`` (the account's first password)."""

    __tablename__ = "password_reset_token"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    kind = db.Column(db.String(16), nullable=False, default="forgot")
    # The admin who sent it.
    issued_by_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    # Replaced by a newer link, or the account got its password another way.
    cancelled_at = db.Column(db.DateTime)
    # The password the page last showed, hashed. It becomes the account's
    # once they have typed it back.
    pending_hash = db.Column(db.String(255))
    requested_ip = db.Column(db.String(64))

    user = db.relationship("User", foreign_keys=[user_id])
    issued_by = db.relationship("User", foreign_keys=[issued_by_id])

    @property
    def status(self):
        if self.used_at is not None:
            return "used"
        if self.cancelled_at is not None:
            return "cancelled"
        return "live" if self.expires_at > datetime.utcnow() else "expired"

    def is_valid(self):
        return self.status == "live"


class McpToken(db.Model):
    """An access token for the built-in MCP server (``app/mcp/``).

    Each token belongs to one admin and acts as that admin: an agent's
    change is posted through the same website forms the admin would
    use, and is logged under their name with the token's label. Only the
    SHA-256 of the token is stored; the token itself is shown once, when
    it is made. ``access`` is ``read`` (look only), ``write`` (change, but
    not delete) or ``delete`` (change and delete). A revoked token is kept
    so the activity log can still name it."""

    __tablename__ = "mcp_token"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    # Last four characters, so the admin can tell tokens apart.
    token_hint = db.Column(db.String(8), nullable=False, default="")
    access = db.Column(db.String(16), nullable=False, default="write")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_used_at = db.Column(db.DateTime)
    last_used_ip = db.Column(db.String(64))
    revoked_at = db.Column(db.DateTime)

    user = db.relationship("User", foreign_keys=[user_id])

    ACCESS_LEVELS = (
        ("read", "Read only"),
        ("write", "Read and change"),
        ("delete", "Read, change and delete"),
    )

    @staticmethod
    def hash(raw):
        import hashlib

        return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()

    @classmethod
    def mint(cls, user, name, access):
        """Create a token row; return ``(row, plaintext)``."""
        import secrets

        raw = "tspmcp_" + secrets.token_urlsafe(32)
        row = cls(user_id=user.id, name=name, token_hash=cls.hash(raw), token_hint=raw[-4:], access=access)
        return row, raw

    @property
    def active(self):
        return self.revoked_at is None

    def can_write(self):
        return self.access in ("write", "delete")

    def can_delete(self):
        return self.access == "delete"
