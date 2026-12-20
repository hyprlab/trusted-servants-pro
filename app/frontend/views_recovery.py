# SPDX-License-Identifier: AGPL-3.0-or-later
"""The recovery contacts list and its sign-up form."""

from flask import abort, redirect, render_template, request, url_for

from .blueprint import bp, public_section
from .branded_email import _branded_field, _render_branded_email
from .context import _frontend_context, _frontend_gate, _site


def _rc_token_hash(token):
    """SHA-256 of a recovery-contacts confirmation token. Only the hash
    is persisted (``RecoveryContact.removal_token``) — a DB leak then
    can't be replayed into live confirm/disavow links. Hex digest is 64
    chars, exactly the column width."""
    import hashlib

    return hashlib.sha256((token or "").encode("utf-8")).hexdigest()


def _rc_lookup_token(token):
    """Resolve a confirmation-link token to its RecoveryContact row.
    Matches on the stored hash; falls back to legacy cleartext rows
    (written before hashing shipped) so outstanding emailed links keep
    working across the upgrade."""
    from ..models import RecoveryContact

    if not token:
        return None
    return (
        RecoveryContact.query.filter_by(removal_token=_rc_token_hash(token)).first()
        or RecoveryContact.query.filter_by(removal_token=token).first()
    )


@bp.route("/contactlist")
@bp.route("/contactlist.pdf", endpoint="recovery_contacts_pdf")
@public_section("Recovery Contacts", gate=lambda s: bool(getattr(s, "recovery_contacts_enabled", False)))
def recovery_contacts():
    """Public Recovery Contacts directory. Renders the approved entries
    plus a submission form. Honors the ``recovery_contacts_enabled`` toggle —
    returns 404 when the module is off, like every other admin-gated
    surface. (Internal identifiers keep the legacy ``recovery_contacts`` name.)

    Two endpoints share this view (mirrors the printlist pattern):
      * ``/contactlist``     — the themed page (directory + search + form).
      * ``/contactlist.pdf`` — a clean, branded WeasyPrint render of the
                               directory for download/printing. Honors an
                               optional ``?q=`` filter so a PDF of a
                               searched view matches what's on screen."""
    from ..models import RecoveryContact

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "recovery_contacts_enabled", False):
        abort(404)
    entries = RecoveryContact.query.filter_by(approved=True).order_by(RecoveryContact.name.asc()).all()

    if request.endpoint == "frontend.recovery_contacts_pdf":
        # Optional search filter, matching the on-screen client-side search
        # (name / public phone / public email, case-insensitive).
        q = (request.args.get("q") or "").strip().lower()
        if q:

            def _hit(e):
                hay = " ".join(filter(None, [e.name, e.public_phone, e.public_email])).lower()
                return q in hay

            entries = [e for e in entries if _hit(e)]
        import re as _re

        from ..timezone import now_in

        heading = getattr(site, "recovery_contacts_heading", None) or "Recovery Contacts"
        site_title = (site.frontend_title if site else None) or "Trusted Servants"
        # Public URL shown on the PDF header, with the scheme + trailing
        # slash stripped (e.g. "riverside.org"). Falls back to the request
        # host when no canonical Site URL is configured.
        _purl = (getattr(site, "site_url", None) or "").strip() or request.url_root
        display_url = _re.sub(r"^https?://", "", _purl).rstrip("/")
        # Full canonical URL of the public directory page, e.g.
        # "https://riverside.org/contactlist" — shown on listings that are
        # reachable only via the site's "Contact me" button.
        _base = _purl.rstrip("/")
        if not _re.match(r"^https?://", _base):
            _base = "https://" + _base
        contact_url = _base + url_for("frontend.recovery_contacts")
        generated_at = now_in(site)
        html = render_template(
            "frontend/recovery_contacts_pdf.html",
            site=site,
            entries=entries,
            heading=heading,
            frontend_title=site_title,
            display_url=display_url,
            contact_url=contact_url,
            query=q,
            generated_at=generated_at,
        )
        from flask import current_app
        from weasyprint import HTML

        from ..pdf_fetch import PdfUrlFetcher

        pdf_bytes = HTML(string=html, base_url=request.url_root, url_fetcher=PdfUrlFetcher()).write_pdf()
        # Filename convention: <site-name-hyphenated>-Recovery-Contacts_<yyyymmdd>.pdf
        name_slug = _re.sub(r"[^A-Za-z0-9]+", "-", site_title).strip("-") or "Site"
        filename = f"{name_slug}-Recovery-Contacts_{generated_at.strftime('%Y%m%d')}.pdf"
        resp = current_app.make_response(pdf_bytes)
        resp.headers["Content-Type"] = "application/pdf"
        resp.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp

    ctx = _frontend_context(site)
    return render_template("frontend/recovery_contacts.html", entries=entries, **ctx)


@bp.route("/phonelist")
def recovery_contacts_legacy_redirect():
    """The page moved from /phonelist to /contactlist — keep any old
    links / bookmarks / nav items working by redirecting."""
    return redirect(url_for("frontend.recovery_contacts"))


@bp.route("/contactlist/submit", methods=["POST"])
def recovery_contacts_submit():
    """Process a public Recovery Contacts submission.

    Runs the honeypot + Turnstile guards, then writes an UNAPPROVED
    ``RecoveryContact`` row (invisible to the public until an admin
    approves it) and optionally emails the configured recipients so the
    admin knows there's an entry awaiting review. The submitter picks a
    starting phone/email display preference; the admin can override it.
    """
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    from flask import flash

    from ..auth import _verify_turnstile
    from ..mail import send_mail
    from ..models import RecoveryContact, log_recovery_contact, record_recovery_contact_abuse
    from ..models import db as _db

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "recovery_contacts_enabled", False):
        abort(404)

    success_msg = (
        getattr(site, "recovery_contacts_success_message", None)
        or "Thanks — your entry has been submitted and will appear once an admin approves it."
    )

    f = request.form
    # Honeypot — a non-empty hidden field means a bot. Silently flash the
    # success message so it can't tell it was rejected; no row written.
    if (f.get("website") or "").strip():
        flash(success_msg, "success")
        return redirect(url_for("frontend.recovery_contacts"))

    name = (f.get("name") or "").strip()[:200]
    email = (f.get("email") or "").strip()[:255]
    phone = (f.get("phone") or "").strip()[:64]
    # Submitter's starting display preference. The public form always
    # renders both checkboxes pre-checked, so an unchecked box arrives
    # as an ABSENT field — read absence as "hide", which both honours
    # the visitor's choice and is the privacy-preserving default.
    show_phone = f.get("show_phone") == "1"
    show_email = f.get("show_email") == "1"
    available_to_sponsor = f.get("available_to_sponsor") == "1"
    contact_enabled = f.get("contact_enabled") == "1"
    wants_update = f.get("wants_update") == "1"
    wants_removal = f.get("wants_removal") == "1"

    if not name:
        flash("Your name is required.", "danger")
        return redirect(url_for("frontend.recovery_contacts"))
    # Email is mandatory — it's how the removal confirmation is sent and
    # how the admin reaches the person.
    if not email:
        flash("An email address is required.", "danger")
        return redirect(url_for("frontend.recovery_contacts"))
    if "@" not in email or "." not in email.split("@", 1)[-1]:
        flash("That email address doesn't look quite right — double-check it?", "danger")
        return redirect(url_for("frontend.recovery_contacts"))

    if site.turnstile_enabled:
        token = f.get("cf-turnstile-response", "")
        ok, err = _verify_turnstile(site, token, request.remote_addr)
        if not ok:
            flash(err or "Security check failed — please try again.", "danger")
            return redirect(url_for("frontend.recovery_contacts"))

    # Update + removal requests are matched to the existing listing by
    # EMAIL (case-insensitive). Email is mandatory, and it's the stable
    # key the confirmation link is tied to.
    needs_confirm = wants_update or wants_removal
    matched_id = None
    if needs_confirm:
        email_n = email.strip().lower()
        if email_n:
            for cand in RecoveryContact.query.filter_by(approved=True).all():
                if (cand.email or "").strip().lower() == email_n:
                    matched_id = cand.id
                    break

    # ── Anti-abuse on the self-service update/removal flow ──────────────
    # Both checks need the matched (target) listing + the requestor's IP.
    target = RecoveryContact.query.get(matched_id) if matched_id else None
    now = _dt.utcnow()
    req_ip = (request.remote_addr or "")[:64]
    if needs_confirm and target is not None:
        # 7-day disavow lock — refuses BOTH update and removal requests
        # after the listing owner reported a prior request as not theirs.
        if target.requests_locked_until and target.requests_locked_until > now:
            kind_word = "removal" if wants_removal else "update"
            record_recovery_contact_abuse(
                "disavowed",
                target,
                req_ip,
                f"Blocked {kind_word} request while the listing is locked "
                "(owner previously reported a request as not theirs).",
                locked_until=target.requests_locked_until,
            )
            log_recovery_contact(
                "request_blocked",
                f"{kind_word.capitalize()} request blocked — listing locked after a disavowed request",
                entry_name=target.name,
                actor="Visitor",
                ip_address=req_ip,
            )
            flash(
                "This listing is temporarily locked and can't accept update or "
                "removal requests right now. If this is your listing, please "
                "contact us directly.",
                "danger",
            )
            return redirect(url_for("frontend.recovery_contacts"))
        # 24-hour update rate-limit (updates only). Discard the 2nd update
        # — its data is never ingested — and flag it.
        if (
            wants_update
            and target.last_update_request_at
            and (now - target.last_update_request_at) < _td(hours=24)
        ):
            record_recovery_contact_abuse(
                "rate_limited", target, req_ip, "Second update request within 24 hours — discarded."
            )
            log_recovery_contact(
                "update_rate_limited",
                "Update request blocked — submitted more than once in 24 hours",
                entry_name=target.name,
                actor="Visitor",
                ip_address=req_ip,
            )
            flash(
                "You can only request an update to a listing once every 24 hours. "
                "Please wait and try again later.",
                "danger",
            )
            return redirect(url_for("frontend.recovery_contacts"))

    # Update + removal are both double opt-in: stash a confirmation token
    # and email the submitter a link. Clicking it auto-applies the change
    # (no admin approval). The request still shows in the admin panel so
    # an admin can apply it manually if the person never confirms.
    confirm_token = None
    if needs_confirm:
        import secrets

        confirm_token = secrets.token_urlsafe(32)

    entry = RecoveryContact(
        name=name,
        email=email or None,
        phone=phone or None,
        show_phone=show_phone,
        show_email=show_email,
        available_to_sponsor=available_to_sponsor,
        contact_enabled=contact_enabled,
        wants_update=wants_update,
        wants_removal=wants_removal,
        removal_token=_rc_token_hash(confirm_token) if confirm_token else None,
        matched_entry_id=matched_id,
        approved=False,
        ip_address=(request.remote_addr or "")[:64],
    )
    _db.session.add(entry)
    _db.session.commit()

    # Stamp the update rate-limit clock on the matched listing so a second
    # update within 24 h is rejected above.
    if wants_update and target is not None:
        target.last_update_request_at = now
        _db.session.commit()

    site_label = site.frontend_title or "Trusted Servants"

    if needs_confirm:
        # Email the submitter a confirmation link (the opt-in mechanism)
        # plus a "this wasn't me" link that discards the request and locks
        # the listing against further requests for 7 days.
        if site.mail_ready() and email:
            try:
                confirm_url = url_for(
                    "frontend.recovery_contacts_confirm", token=confirm_token, _external=True
                )
                disavow_url = url_for(
                    "frontend.recovery_contacts_disavow", token=confirm_token, _external=True
                )
            except Exception:  # noqa: BLE001
                _root = request.url_root.rstrip("/")
                confirm_url = _root + "/contactlist/confirm/" + confirm_token
                disavow_url = _root + "/contactlist/disavow/" + confirm_token
            if wants_removal:
                subj = "Confirm your removal request"
                msg = [
                    f"Hi {name},",
                    "",
                    f"We received a request to remove you from the {site_label} Recovery Contacts list.",
                    "Click the link below to confirm — you'll be removed automatically:",
                    "",
                    confirm_url,
                ]
            else:
                subj = "Confirm your listing update"
                msg = [
                    f"Hi {name},",
                    "",
                    f"We received an update to your {site_label} Recovery Contacts listing.",
                    "Click the link below to confirm — your listing updates automatically:",
                    "",
                    confirm_url,
                ]
            msg += [
                "",
                "Didn't request this?",
                "Someone may have submitted it without your permission. Click below to "
                "report it — the request will be discarded and your listing locked "
                "against further changes for 7 days:",
                "",
                disavow_url,
            ]
            if wants_removal:
                _vtitle = "Confirm your removal request"
                _vintro = (
                    f"Hi {name}, we received a request to remove you from the "
                    f"{site_label} Recovery Contacts list. Confirm below and you'll "
                    "be removed automatically."
                )
            else:
                _vtitle = "Confirm your listing update"
                _vintro = (
                    f"Hi {name}, we received an update to your {site_label} Recovery "
                    "Contacts listing. Confirm below and your listing updates "
                    "automatically."
                )
            body_html = _render_branded_email(
                site,
                title=_vtitle,
                intro=_vintro,
                buttons=[
                    {
                        "url": confirm_url,
                        "label": ("Confirm removal" if wants_removal else "Confirm update"),
                        "style": "primary",
                    },
                    {"url": disavow_url, "label": "I didn't request this", "style": "danger"},
                ],
                meta_text=(
                    "Didn't request this? Use the second button to report it — the "
                    "request is discarded and your listing is locked against further "
                    "changes for 7 days."
                ),
            )
            send_mail(site, email, subj, "\n".join(msg), body_html=body_html)
        # NOTE: removal requests do NOT email the admin at submission time.
        # The admin is only notified once the person clicks the confirmation
        # link (see recovery_contacts_confirm) — so a bad actor can't get
        # someone removed, or even prompt the admin to act, without the real
        # owner confirming. Gated by the removal-alerts toggle there.
        if wants_removal:
            success_msg = (
                "Thanks — we've emailed you a confirmation link. Click it to confirm, "
                "and you'll be removed from the list automatically."
            )
        else:
            success_msg = (
                "Thanks — we've emailed you a confirmation link. Click it to confirm, "
                "and your listing updates automatically."
            )
    else:
        # Brand-new entry. Surfaces as a chip in the admin panel; only
        # send an admin email when the new-submission alert is on.
        recipients = (
            getattr(site, "recovery_contacts_to", None) or getattr(site, "access_request_to", None) or ""
        ).strip()
        if getattr(site, "recovery_contacts_email_alerts", False) and site.mail_ready() and recipients:
            subject_line = f"New Recovery Contacts entry from {name}"
            lines = [
                f"A new Recovery Contacts entry has been submitted on the public {site_label} site.",
                "It is awaiting your approval and is not yet visible to the public.",
                "",
                f"Name:  {name}",
            ]
            if phone:
                lines.append(f"Phone: {phone}" + ("" if show_phone else "  (submitter asked to hide)"))
            if email:
                lines.append(f"Email: {email}" + ("" if show_email else "  (submitter asked to hide)"))
            if available_to_sponsor:
                lines.append("Available to sponsor: yes")
            try:
                lines += ["", f"Review: {url_for('main.recovery_contacts', show='pending', _external=True)}"]
            except Exception:  # noqa: BLE001
                pass
            body_html = _render_branded_email(
                site,
                title=f"New listing from {name}",
                intro="It is awaiting your approval and is not yet visible to the public.",
                fields=[
                    _branded_field("Name", name),
                    _branded_field(
                        "Phone",
                        (phone + ("" if show_phone else "  (submitter asked to hide)")) if phone else None,
                    ),
                    _branded_field(
                        "Email",
                        (email + ("" if show_email else "  (submitter asked to hide)")) if email else None,
                    ),
                    _branded_field("Available to sponsor", "Yes" if available_to_sponsor else None),
                ],
                cta_url=url_for("main.recovery_contacts", show="pending", _external=True),
                cta_label="Review in the admin",
            )
            send_mail(site, recipients, subject_line, "\n".join(lines), body_html=body_html)

    # Audit log.
    _ip = (request.remote_addr or "")[:64]
    _sent = " — confirmation link sent" if (site.mail_ready() and email) else ""
    if wants_removal:
        log_recovery_contact(
            "removal_requested", f"Removal requested{_sent}", entry_name=name, actor="Visitor", ip_address=_ip
        )
    elif wants_update:
        log_recovery_contact(
            "update_requested", f"Update requested{_sent}", entry_name=name, actor="Visitor", ip_address=_ip
        )
    else:
        log_recovery_contact(
            "submitted", "New listing submitted", entry_name=name, actor="Visitor", ip_address=_ip
        )

    flash(success_msg, "success")
    return redirect(url_for("frontend.recovery_contacts"))
