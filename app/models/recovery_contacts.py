# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recovery contacts, their audit log and the abuse records of the public
contact form, with the helpers that write both."""

from datetime import datetime

from .base import db


class RecoveryContact(db.Model):
    """A single entry on the public Recovery Contacts directory.

    Visitors submit their name plus a phone number and/or email via the
    public ``/contactlist`` page. New rows land with ``approved=False`` and
    are invisible to the public until an admin approves them from the
    Recovery Contacts admin section. ``name`` always renders on the public list;
    ``show_phone`` / ``show_email`` give per-entry granular control over
    whether the phone, the email, or both are displayed — the submitter
    picks a starting preference on the form and the admin can override
    either one at any time. Mirrors ``ContactSubmission``'s audit shape
    (ip_address + created_at) plus an ``approved_at`` stamp."""

    __tablename__ = "recovery_contact"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(255))
    phone = db.Column(db.String(64))
    # Per-entry public display gates. Name is always shown; these decide
    # whether the matching contact field renders on the public list.
    show_phone = db.Column(db.Boolean, nullable=False, default=True)
    show_email = db.Column(db.Boolean, nullable=False, default=True)
    # When True, the entry advertises that the person is open to
    # sponsoring. Set on the public form (a checkbox) and editable by the
    # admin; rendered as a badge on the public list. No separate show
    # toggle — it's a yes/no attribute rather than contact info.
    available_to_sponsor = db.Column(db.Boolean, nullable=False, default=False)
    # "Contact me through the site" opt-in. When True (and an email is on
    # file), a Contact button shows on the public list; the visitor's
    # message is relayed to ``email`` server-side with Reply-To set to the
    # sender, so the address is never exposed. Lets people who hide their
    # phone/email stay reachable. ``contact_count`` tracks how many times
    # they've been contacted this way (shown as a chip in the admin).
    contact_enabled = db.Column(db.Boolean, nullable=False, default=False)
    contact_count = db.Column(db.Integer, nullable=False, default=0)
    # Approval workflow. False = pending review (hidden from public);
    # True = approved (rendered on the public directory).
    approved = db.Column(db.Boolean, nullable=False, default=False)
    # Update-request workflow. When the submitter ticks "I'm updating my
    # existing entry" on the public form, ``wants_update`` is set and the
    # submit handler cross-references the directory by email/phone. If a
    # match is found, ``matched_entry_id`` points at the existing
    # (approved) entry so the admin sees the submission is *both* a new
    # row AND a proposed update to an existing one, and can apply it.
    wants_update = db.Column(db.Boolean, nullable=False, default=False)
    # Set when the submitter ticks "Remove me from the list" — a pending
    # request (matched to the existing entry by name) that an admin
    # actions by deleting the matched entry. A confirmation email is sent
    # to the submitter when the request is filed.
    wants_removal = db.Column(db.Boolean, nullable=False, default=False)
    # Double opt-in for BOTH update and removal requests (kept on these
    # legacy ``removal_*`` columns). The token powers the confirmation
    # link emailed to the submitter; clicking it auto-applies the change
    # (update overwrites the matched entry / removal deletes it) — no
    # admin approval. ``removal_confirmed_at`` is stamped at that point.
    # Until then the request shows in the admin panel so an admin can
    # apply it by hand if the person never confirms.
    removal_token = db.Column(db.String(64))
    removal_confirmed_at = db.Column(db.DateTime)
    matched_entry_id = db.Column(db.Integer, db.ForeignKey("recovery_contact.id", ondelete="SET NULL"))
    # Admin-only note (e.g. why an entry was held). Never public.
    note = db.Column(db.Text)
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    approved_at = db.Column(db.DateTime)
    # Anti-abuse on the self-service update/removal flow.
    #  • ``last_update_request_at`` stamps when an update request was last
    #    filed against this listing; the public form rejects a second update
    #    within 24 h (and flags it) so a malicious actor can't spam the
    #    listing owner with confirmation emails.
    #  • ``requests_locked_until`` is set 7 days out when the listing owner
    #    clicks "I didn't submit this" in a confirmation email — while it's
    #    in the future the form refuses any update OR removal request for
    #    this listing.
    last_update_request_at = db.Column(db.DateTime)
    requests_locked_until = db.Column(db.DateTime)

    # Self-referential link to the existing entry a pending update matched.
    matched_entry = db.relationship("RecoveryContact", remote_side=[id], foreign_keys=[matched_entry_id])

    @property
    def public_phone(self):
        """Phone number to render publicly, or None when the entry has
        no phone or the admin hid it."""
        return self.phone if (self.phone and self.show_phone) else None

    @property
    def public_email(self):
        """Email to render publicly, or None when the entry has no email
        or the admin hid it."""
        return self.email if (self.email and self.show_email) else None


class RecoveryContactLog(db.Model):
    """Audit trail for the Recovery Contacts module: public submissions,
    update/removal requests + their confirmation emails, the email-link
    confirmations, relayed "Contact me" messages, and admin actions
    (approve, edit, apply, remove, …). ``entry_name`` is a snapshot so the
    log stays readable after the underlying entry is deleted."""

    __tablename__ = "recovery_contact_log"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    event = db.Column(db.String(40), nullable=False)  # machine key (drives the icon/colour)
    message = db.Column(db.Text, nullable=False)  # human-readable line
    entry_name = db.Column(db.String(200))  # snapshot of who it concerns
    actor = db.Column(db.String(120))  # 'Visitor', 'admin: jdoe', 'System'
    ip_address = db.Column(db.String(64))


def log_recovery_contact(event, message, entry_name=None, actor=None, ip_address=None):
    """Append a Recovery Contacts audit-log row and commit. Best-effort —
    a logging failure must never break the action it's recording."""
    try:
        db.session.add(
            RecoveryContactLog(
                event=event,
                message=message,
                entry_name=(entry_name or None),
                actor=(actor or None),
                ip_address=(ip_address or None),
            )
        )
        db.session.commit()
    except Exception:  # noqa: BLE001
        db.session.rollback()


class RecoveryContactAbuse(db.Model):
    """A flagged, likely-malicious self-service request against a Recovery
    Contacts listing — surfaced in Watchtower so an admin can block the IP
    and deal with it. Two kinds:

      • ``rate_limited`` — a second update request hit the same listing
        within 24 h. The second request's data is discarded (not ingested).
      • ``disavowed``    — the listing owner clicked "I didn't submit this"
        in a confirmation email. The request is discarded and the listing
        is locked against further update/removal requests for 7 days
        (``locked_until`` snapshots that deadline).

    ``ip_address`` is the requestor's IP (the abuser), so the Watchtower
    panel can offer a one-click block. Repeat hits from the same kind +
    listing + IP bump ``attempt_count`` / ``last_attempt_at`` rather than
    piling up rows. ``resolved`` lets an admin clear it once handled."""

    __tablename__ = "recovery_contact_abuse"
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    kind = db.Column(db.String(20), nullable=False)  # 'rate_limited' | 'disavowed'
    entry_id = db.Column(db.Integer, db.ForeignKey("recovery_contact.id", ondelete="SET NULL"))
    entry_name = db.Column(db.String(200))  # snapshot of the targeted listing
    entry_email = db.Column(db.String(255))  # snapshot
    ip_address = db.Column(db.String(64))  # requestor (abuser) IP
    detail = db.Column(db.Text)  # human-readable line
    attempt_count = db.Column(db.Integer, nullable=False, default=1)
    last_attempt_at = db.Column(db.DateTime, default=datetime.utcnow)
    locked_until = db.Column(db.DateTime)  # set for 'disavowed'
    resolved = db.Column(db.Boolean, nullable=False, default=False, index=True)
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"))


def record_recovery_contact_abuse(kind, entry, ip_address, detail, locked_until=None):
    """Record (or bump) a Recovery Contacts abuse flag and commit. If an
    unresolved row of the same ``kind`` already exists for this listing +
    IP, increment its ``attempt_count`` instead of adding a duplicate.
    Returns the row, or None on failure (best-effort — never raises)."""
    try:
        name = getattr(entry, "name", None)
        email = getattr(entry, "email", None)
        eid = getattr(entry, "id", None)
        now = datetime.utcnow()
        row = (
            (
                RecoveryContactAbuse.query.filter_by(
                    kind=kind, entry_id=eid, ip_address=ip_address, resolved=False
                ).first()
            )
            if eid is not None
            else None
        )
        if row is not None:
            row.attempt_count = (row.attempt_count or 1) + 1
            row.last_attempt_at = now
            row.detail = detail or row.detail
            if locked_until is not None:
                row.locked_until = locked_until
        else:
            row = RecoveryContactAbuse(
                kind=kind,
                entry_id=eid,
                entry_name=name,
                entry_email=email,
                ip_address=ip_address,
                detail=detail,
                attempt_count=1,
                last_attempt_at=now,
                locked_until=locked_until,
            )
            db.session.add(row)
        db.session.commit()
        return row
    except Exception:  # noqa: BLE001
        db.session.rollback()
        return None
