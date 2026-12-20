# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contact messages and their replies, custom forms and their submissions."""

from datetime import datetime

from .base import db


class ContactSubmission(db.Model):
    """A single contact-form submission from the public /contact page.

    Email goes out to the public information chair at submission time
    with reply-to set to the visitor's email so the admin can reply
    straight from their inbox; the row persists here for audit / when
    the SMTP delivery fails. Mirrors AccessRequest's read/archive
    pattern so the admin UX stays consistent."""

    __tablename__ = "contact_submission"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(64))
    subject = db.Column(db.String(255))
    message = db.Column(db.Text, nullable=False)
    ip_address = db.Column(db.String(64))
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    archived_at = db.Column(db.DateTime)
    email_sent = db.Column(db.Boolean, nullable=False, default=False)
    email_error = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    replies = db.relationship(
        "ContactReply", backref="submission", cascade="all, delete-orphan", order_by="ContactReply.created_at"
    )


class ContactReply(db.Model):
    """A reply to a contact message, written and sent from the message's
    page. ``body`` is what the admin wrote; the email also quotes the
    visitor's message. A reply that failed to send is kept with its
    error so it can be sent again."""

    __tablename__ = "contact_reply"
    id = db.Column(db.Integer, primary_key=True)
    submission_id = db.Column(
        db.Integer, db.ForeignKey("contact_submission.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))
    # Who sent it, as they were named then: the account may be renamed
    # or deleted later.
    sender_name = db.Column(db.String(255))
    subject = db.Column(db.String(255), nullable=False)
    body = db.Column(db.Text, nullable=False)
    email_sent = db.Column(db.Boolean, nullable=False, default=False)
    email_error = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_at = db.Column(db.DateTime)


class CustomForm(db.Model):
    """Admin-authored public form. Schema is the same shape as Page:
    an admin-visible ``title`` for the form list + a public-facing
    ``slug`` that turns into the form's URL on the public site
    (``/<slug>``). The field set lives in ``blocks_json`` as an ordered
    list of typed field blocks rendered by the Phase 2 builder; before
    Phase 2 ships the column is just empty / NULL.

    Submission flow: a public POST to the form's URL deposits a row in
    ``FormSubmission`` and emails the addresses in ``recipients_csv``;
    the operator sees the result in the Form Submissions admin page.

    The legacy events/announcements submission form and the dedicated
    contact form keep their own settings columns on ``SiteSetting`` —
    they pre-date CustomForm and have specialized backend behaviour
    (events-submission creates draft rows, contact-form persists in
    ``ContactSubmission``). CustomForm is for everything new.
    """

    __tablename__ = "custom_form"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    blocks_json = db.Column(db.Text)
    # Comma-separated recipient list. Each address gets one email per
    # submission; addresses are de-duped (lowercased) at send time.
    recipients_csv = db.Column(db.String(2000))
    # Two success behaviours, only one applies. ``redirect_url`` wins
    # when set; otherwise we render ``thank_you_message`` inline.
    redirect_url = db.Column(db.String(500))
    thank_you_message = db.Column(db.Text)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    # Non-admin roles (CSV, e.g. "editor,viewer") allowed to MANAGE this
    # form's submissions — view the inbox/archive, archive/restore, delete,
    # and CSV export. Admins always qualify; empty/NULL = admins only. Drives
    # the per-form "Forms" sidebar list + submission-route gating. Editing
    # the form itself stays admin-only.
    submission_roles_csv = db.Column(db.String(200))
    # Optional dynamic background for the public form page. Same dynbg
    # system as Page/SiteSetting surfaces: ``bg_dynamic_key`` is a
    # catalog key from ``app/dynbg/catalog.py`` (None = no dynbg), and
    # ``bg_dynbg_config_json`` holds the sibling overlay + custom-colour
    # config (same shape as ``Page.bg_dynbg_config_json``). When unset
    # the form falls through to the site-wide submission-form background.
    bg_dynamic_key = db.Column(db.String(64))
    bg_dynbg_config_json = db.Column(db.Text)
    # Open Graph / link-preview image for the public form page (UUID-
    # prefixed filename in UPLOAD_FOLDER). None = fall back to the site
    # frontend OG image. og:title / og:description derive from the form's
    # title + description, so no separate columns are needed.
    og_image_filename = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def submission_role_set(self):
        """Set of non-admin role names granted submission access."""
        return {r.strip() for r in (self.submission_roles_csv or "").split(",") if r.strip()}

    submissions = db.relationship(
        "FormSubmission",
        backref="form",
        cascade="all, delete-orphan",
        order_by="FormSubmission.created_at.desc()",
    )


class FormSubmission(db.Model):
    """One row per public submission to a ``CustomForm``. Payload is a
    JSON blob of ``{field_name: value}`` keyed by the field's ``name``
    in the form's ``blocks_json``. File-typed fields store the saved
    filename (UUID-prefixed under ``UPLOAD_FOLDER``) rather than the
    binary content. ``ip`` is captured for spam triage (the same
    ProxyFix-aware request.remote_addr the rest of the app uses)."""

    __tablename__ = "form_submission"
    id = db.Column(db.Integer, primary_key=True)
    form_id = db.Column(
        db.Integer, db.ForeignKey("custom_form.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payload_json = db.Column(db.Text)
    ip = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    # Archive flag — archived rows drop out of the default submissions
    # list (viewable via the Archived tab) without being deleted, so an
    # operator can clear the inbox without losing the record.
    is_archived = db.Column(db.Boolean, nullable=False, default=False)
    archived_at = db.Column(db.DateTime)
    # "Seen" flag — set the first time an operator opens the submission's
    # detail view. Drives the per-form sidebar/widget "new" count chips:
    # an un-archived, un-seen submission counts as new; viewing it clears
    # the chip. Distinct from archiving (a deliberate filing action).
    is_seen = db.Column(db.Boolean, nullable=False, default=False)
    seen_at = db.Column(db.DateTime)
