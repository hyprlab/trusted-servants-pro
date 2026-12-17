# SPDX-License-Identifier: AGPL-3.0-or-later
"""The recovery contacts email links (confirm and disavow) and the
throttled contact relay.
"""

from flask import abort, redirect, render_template, request, url_for

from .blueprint import bp
from .branded_email import _branded_field, _render_branded_email
from .context import _frontend_context, _frontend_gate, _site
from .views_recovery import _rc_lookup_token


@bp.route("/contactlist/confirm/<token>")
@bp.route("/contactlist/confirm-removal/<token>", endpoint="recovery_contacts_confirm_removal")
def recovery_contacts_confirm(token):
    """Landing page for the confirmation link emailed to the submitter for
    an update or a removal. Clicking it **auto-applies** the change — no
    admin approval: a removal deletes the matched entry, an update writes
    the submitted values onto the matched entry (or publishes the request
    as a new listing if nothing matched). The request row is then cleared.
    Until confirmed, the request stays visible in the admin panel so an
    admin can apply it by hand if the person never clicks."""
    from datetime import datetime as _dt

    from ..mail import send_mail
    from ..models import RecoveryContact, log_recovery_contact
    from ..models import db as _db

    site = _site()
    if not site:
        abort(404)
    entry = _rc_lookup_token(token)
    if entry is None or not (entry.wants_update or entry.wants_removal):
        return _render_rc_confirm(site, status="invalid", kind=None, name=None)

    is_removal = bool(entry.wants_removal)
    kind = "removal" if is_removal else "update"
    name = entry.name
    if entry.removal_confirmed_at:
        return _render_rc_confirm(site, status="already", kind=kind, name=name)

    entry.removal_confirmed_at = _dt.utcnow()
    target = entry.matched_entry

    if is_removal:
        # Auto-remove: delete the matched entry + the request row.
        _db.session.delete(entry)
        if target is not None:
            RecoveryContact.query.filter_by(matched_entry_id=target.id).update({"matched_entry_id": None})
            _db.session.delete(target)
        _db.session.commit()
        log_recovery_contact(
            "removal_confirmed",
            "Removal confirmed via email link — entry deleted automatically",
            entry_name=name,
            actor="Visitor",
        )
        # Optional admin FYI that the removal went through.
        recipients = (
            getattr(site, "recovery_contacts_to", None) or getattr(site, "access_request_to", None) or ""
        ).strip()
        if getattr(site, "recovery_contacts_removal_alerts", False) and site.mail_ready() and recipients:
            site_label = site.frontend_title or "Trusted Servants"
            body_html = _render_branded_email(
                site,
                title=f"{name} was removed from the list",
                intro=(
                    f"{name} confirmed their removal from the {site_label} Recovery "
                    "Contacts list and has been taken off it automatically. No action needed."
                ),
            )
            send_mail(
                site,
                recipients,
                f"Recovery Contacts removal confirmed — {name}",
                "\n".join(
                    [
                        f"{name} confirmed their removal from the {site_label} "
                        "Recovery Contacts list and has been taken off it automatically.",
                        "",
                        "No action needed.",
                    ]
                ),
                body_html=body_html,
            )
    else:
        # Auto-apply update onto the matched entry (or publish as new).
        if target is not None:
            target.name = entry.name
            target.phone = entry.phone
            target.email = entry.email
            target.show_phone = entry.show_phone
            target.show_email = entry.show_email
            target.available_to_sponsor = entry.available_to_sponsor
            target.contact_enabled = entry.contact_enabled
            target.approved = True
            target.approved_at = _dt.utcnow()
            _db.session.delete(entry)
            _db.session.commit()
            log_recovery_contact(
                "update_confirmed",
                "Listing update confirmed via email link — applied automatically",
                entry_name=name,
                actor="Visitor",
            )
        else:
            # Nothing matched — this is effectively a brand-new listing
            # wearing an "update" hat. The email link only proves the
            # submitter controls that address, NOT that they belong on
            # the list, so it goes through the same admin moderation
            # queue as any new submission instead of publishing itself.
            entry.wants_update = False
            entry.removal_token = None
            entry.approved = False
            _db.session.commit()
            log_recovery_contact(
                "update_confirmed",
                "Update confirmed via email link — no matching listing; "
                "queued for admin approval as a new submission",
                entry_name=name,
                actor="Visitor",
            )
            return _render_rc_confirm(site, status="pending", kind=kind, name=name)

    return _render_rc_confirm(site, status="confirmed", kind=kind, name=name)


def _render_rc_confirm(site, status, kind, name):
    ctx = _frontend_context(site)
    return render_template(
        "frontend/recovery_contacts_confirm.html", status=status, kind=kind, confirm_name=name, **ctx
    )


@bp.route("/contactlist/disavow/<token>")
def recovery_contacts_disavow(token):
    """The "I didn't submit this" link in a confirmation email. Discards
    the pending update/removal request without applying it, locks the
    matched listing against further update/removal requests for 7 days,
    and records the requestor's IP as a flagged abuse event so an admin
    can block it from Watchtower."""
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    from types import SimpleNamespace

    from ..mail import send_mail
    from ..models import db as _db
    from ..models import log_recovery_contact, record_recovery_contact_abuse

    site = _site()
    if not site:
        abort(404)
    entry = _rc_lookup_token(token)
    if entry is None or not (entry.wants_update or entry.wants_removal):
        return _render_rc_confirm(site, status="invalid", kind=None, name=None)

    kind = "removal" if entry.wants_removal else "update"
    name = entry.name
    if entry.removal_confirmed_at:
        # Already confirmed/applied — too late to disavow.
        return _render_rc_confirm(site, status="already", kind=kind, name=name)

    target = entry.matched_entry
    req_ip = entry.ip_address or ""  # IP that filed the request
    snap_email = entry.email
    lock_until = _dt.utcnow() + _td(days=7)

    if target is not None:
        target.requests_locked_until = lock_until
    # Discard the pending request — never apply it.
    _db.session.delete(entry)
    _db.session.commit()

    abuse_target = target if target is not None else SimpleNamespace(id=None, name=name, email=snap_email)
    record_recovery_contact_abuse(
        "disavowed",
        abuse_target,
        req_ip,
        f"Listing owner reported a {kind} request as not theirs — request "
        "discarded; listing locked against changes for 7 days.",
        locked_until=lock_until,
    )
    log_recovery_contact(
        "disavowed",
        f"{kind.capitalize()} request reported as not submitted by the owner — "
        "discarded; listing locked for 7 days",
        entry_name=name,
        actor="Visitor",
        ip_address=req_ip,
    )

    # Optional admin alert (reuses the removal-alerts toggle).
    recipients = (
        getattr(site, "recovery_contacts_to", None) or getattr(site, "access_request_to", None) or ""
    ).strip()
    if getattr(site, "recovery_contacts_removal_alerts", False) and site.smtp_host and recipients:
        site_label = site.frontend_title or "Trusted Servants"
        try:
            _wt_url = url_for("main.watchtower", _external=True)
        except Exception:  # noqa: BLE001
            _wt_url = None
        body_html = _render_branded_email(
            site,
            title=f"Disavowed {kind} request — {name}",
            intro=(
                f"A {kind} request for the {site_label} Recovery Contacts listing "
                f"“{name}” was reported as not submitted by the owner. The "
                "request has been discarded and the listing locked against further "
                "update/removal requests for 7 days."
            ),
            fields=[_branded_field("Requestor IP", req_ip or "unknown")],
            cta_url=_wt_url,
            cta_label="Review in Watchtower",
        )
        send_mail(
            site,
            recipients,
            f"Recovery Contacts: disavowed {kind} request — {name}",
            "\n".join(
                [
                    f"A {kind} request for the {site_label} Recovery Contacts "
                    f'listing "{name}" was reported as not submitted by the owner.',
                    "",
                    f"Requestor IP: {req_ip or 'unknown'}",
                    "The request has been discarded and the listing locked against "
                    "further update/removal requests for 7 days.",
                    "",
                    "Open Watchtower to review it and block the IP if needed.",
                ]
            ),
            body_html=body_html,
        )
    return _render_rc_confirm(site, status="disavowed", kind=kind, name=name)


# ── Contact-relay throttle ──────────────────────────────────────────────
# /contactlist/contact sends outbound mail with Reply-To set to whatever
# the visitor typed, from the site's own (SPF-aligned) domain — an open
# relay in miniature if left unmetered. Two ceilings, tracked in the
# shared ``login_failure`` table so they survive restarts and are shared
# across workers: per requesting IP per hour, and per target listing per
# day (so a rotating-IP attacker still can't flood one person's inbox).
# Kinds are pruned here on their own windows — auth._prune_stale leaves
# them alone.
_RC_CONTACT_IP_WINDOW_SECONDS = 3600
_RC_CONTACT_IP_MAX = 5
_RC_CONTACT_ENTRY_WINDOW_SECONDS = 86400
_RC_CONTACT_ENTRY_MAX = 20


def _rc_contact_throttled(ip, entry_id):
    """True when this IP or the target listing is over its ceiling."""
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    from ..models import LoginFailure

    now = _dt.utcnow()
    checks = (
        ("rc_ip", ip or "", _RC_CONTACT_IP_WINDOW_SECONDS, _RC_CONTACT_IP_MAX),
        ("rc_entry", str(entry_id), _RC_CONTACT_ENTRY_WINDOW_SECONDS, _RC_CONTACT_ENTRY_MAX),
    )
    for kind, key, window, ceiling in checks:
        if not key:
            continue
        n = LoginFailure.query.filter(
            LoginFailure.kind == kind,
            LoginFailure.key == key,
            LoginFailure.failed_at >= now - _td(seconds=window),
        ).count()
        if n >= ceiling:
            return True
    return False


def _rc_record_contact(ip, entry_id):
    """Count a sent relay message against both buckets and prune rows
    older than the longest window."""
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    from ..models import LoginFailure
    from ..models import db as _db

    now = _dt.utcnow()
    if ip:
        _db.session.add(LoginFailure(kind="rc_ip", key=ip, failed_at=now))
    _db.session.add(LoginFailure(kind="rc_entry", key=str(entry_id), failed_at=now))
    try:
        (
            LoginFailure.query.filter(
                LoginFailure.kind.in_(("rc_ip", "rc_entry")),
                LoginFailure.failed_at < now - _td(seconds=_RC_CONTACT_ENTRY_WINDOW_SECONDS),
            ).delete(synchronize_session=False)
        )
    except Exception:  # noqa: BLE001
        _db.session.rollback()
    _db.session.commit()


@bp.route("/contactlist/contact", methods=["POST"])
def recovery_contacts_contact():
    """Relay a visitor's message to a listed person who opted into
    email contact. The recipient's address is never exposed — the email
    is sent server-side to ``entry.email`` with Reply-To set to the
    sender, so the person can reply directly. Bumps ``contact_count``."""
    from flask import flash

    from ..auth import _verify_turnstile
    from ..mail import send_mail
    from ..models import RecoveryContact, log_recovery_contact
    from ..models import db as _db

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "recovery_contacts_enabled", False):
        abort(404)
    back = redirect(url_for("frontend.recovery_contacts"))
    f = request.form

    # Honeypot — silently accept so a bot can't tell.
    if (f.get("website") or "").strip():
        flash("Thanks — your message has been sent.", "success")
        return back

    try:
        eid = int(f.get("eid") or 0)
    except (ValueError, TypeError):
        eid = 0
    entry = RecoveryContact.query.filter_by(id=eid, approved=True).first() if eid else None
    if entry is None or not entry.contact_enabled or not entry.email:
        flash("Sorry — that person isn't reachable through the site.", "danger")
        return back

    vname = (f.get("name") or "").strip()[:200]
    vemail = (f.get("email") or "").strip()[:255]
    vmsg = (f.get("message") or "").strip()[:5000]
    if not vname or not vemail or not vmsg:
        flash("Please include your name, email, and a message.", "danger")
        return back
    if "@" not in vemail or "." not in vemail.split("@", 1)[-1]:
        flash("That email address doesn't look quite right — double-check it?", "danger")
        return back

    if site.turnstile_enabled:
        ok, err = _verify_turnstile(site, f.get("cf-turnstile-response", ""), request.remote_addr)
        if not ok:
            flash(err or "Security check failed — please try again.", "danger")
            return back

    req_ip = (request.remote_addr or "")[:64]
    if _rc_contact_throttled(req_ip, entry.id):
        flash(
            "You've sent quite a few messages recently — please wait a while before sending another.",
            "danger",
        )
        return back

    if not site.mail_ready():
        flash("Contact isn't available right now — please try again later.", "danger")
        return back

    site_label = site.frontend_title or "Trusted Servants"
    subject = f"{vname} would like to connect with you"
    body = "\n".join(
        [
            f"Someone reached out to you through the {site_label} contact list.",
            "Reply directly to this email to respond — it goes straight to them.",
            "",
            f"From: {vname} <{vemail}>",
            "",
            "─" * 56,
            "",
            vmsg,
            "",
            "─" * 56,
        ]
    )
    body_html = _render_branded_email(
        site,
        title=f"{vname} would like to connect with you",
        intro="You received this through the contact list. Reply directly to this email and your reply goes straight to them.",
        fields=[
            _branded_field("From", vname),
            _branded_field("Email", vemail, "email"),
            _branded_field("Message", vmsg),
        ],
    )
    ok, err = send_mail(
        site, entry.email, subject, body, body_html=body_html, reply_to=vemail, reply_to_name=vname
    )
    if not ok:
        flash("Sorry — we couldn't send your message. Please try again later.", "danger")
        return back

    # Only messages that actually left the building count against the
    # relay throttle — a failed SMTP attempt shouldn't eat the budget.
    _rc_record_contact(req_ip, entry.id)
    entry.contact_count = (entry.contact_count or 0) + 1
    _db.session.commit()
    log_recovery_contact(
        "contacted",
        f"Contacted via the site by {vname} <{vemail}>",
        entry_name=entry.name,
        actor="Visitor",
        ip_address=(request.remote_addr or "")[:64],
    )
    flash(f"Thanks — your message has been sent to {entry.name}.", "success")
    return back
