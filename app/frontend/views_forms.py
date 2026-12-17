# SPDX-License-Identifier: AGPL-3.0-or-later
"""The contact form and the custom forms pages embed: rendering, file-type
checks and the POST handlers.
"""

import os

from flask import abort, current_app, redirect, render_template, request, url_for

from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .branded_email import (
    _branded_field,
    _email_submission_fields,
    _email_submission_local,
    _render_branded_email,
)
from .context import _client_ip, _frontend_context, _frontend_gate, _page_og, _site
from .layouts import SUBMISSION_FORM_TEMPLATES, _template_meta
from .template_settings import template_css_vars, template_settings


def _accept_matches(rule, file_storage):
    """Check whether an uploaded ``FileStorage`` satisfies an HTML5
    ``accept``-style rule (comma-separated list of extensions and / or
    MIME types). Mirrors the client-side behaviour built into the
    file picker so a tampered POST can't bypass the field's type
    restriction.

    Each token in ``rule`` is one of:

      • ``.ext`` — case-insensitive extension match against the
        uploaded filename's tail.
      • ``image/*`` — wildcard MIME-type match by main type.
      • ``application/pdf`` — exact MIME-type match.

    Empty rule string skips validation (anything goes). Returns True
    when *any* token in the rule matches the uploaded file.
    """
    if not rule:
        return True
    fname = (getattr(file_storage, "filename", None) or "").strip().lower()
    mime = (getattr(file_storage, "mimetype", None) or "").strip().lower()
    ext = ""
    if "." in fname:
        ext = "." + fname.rsplit(".", 1)[-1]
    for token in rule.split(","):
        token = token.strip().lower()
        if not token:
            continue
        if token.startswith("."):
            if ext == token:
                return True
        elif token.endswith("/*"):
            main = token[:-2]
            if main and mime.startswith(main + "/"):
                return True
        elif "/" in token:
            if mime == token:
                return True
        else:
            # Bare token without leading dot — treat as extension
            # for forgiving admin input (e.g. ``pdf`` vs ``.pdf``).
            if ext == "." + token:
                return True
    return False


@bp.route("/contact")
@public_section("Contact us", gate=lambda s: bool(getattr(s, "contact_form_enabled", False)))
def contact():
    """Public contact-us page. Honors the ``contact_form_enabled``
    SiteSetting toggle: when off the page returns 404 (matches every
    other admin-controlled public surface)."""
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "contact_form_enabled", False):
        abort(404)
    # When the admin set a custom slug, the canonical /contact path
    # redirects to /<custom-slug>. The page_detail catch-all calls
    # this function directly so request.path will be /<custom-slug>
    # in that branch and this check skips.
    _custom = (site.contact_form_slug or "").strip()
    if _custom and request.path.rstrip("/") == "/contact":
        return redirect(url_for("frontend.page_detail", slug=_custom))
    ctx = _frontend_context(site)
    return render_template("frontend/contact.html", **ctx)


@bp.route("/contact/submit", methods=["POST"])
def contact_submit():
    """Process a contact-form submission.

    Verifies Turnstile when enabled, persists a ContactSubmission
    row, and emails the public information chair (or whichever
    address the admin configured in ``contact_form_to``) with the
    visitor's email set as the ``Reply-To`` header so the admin
    can reply directly from their inbox. Mail failures don't block
    the submission — the row is still saved and the admin can chase
    the message in the Contact Form admin.
    """
    from flask import flash

    from ..auth import _verify_turnstile
    from ..mail import send_mail
    from ..models import ContactSubmission
    from ..models import db as _db

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "contact_form_enabled", False):
        abort(404)

    f = request.form
    # Honeypot — non-empty value means a bot. Silently redirect with
    # the success flash so the bot can't tell its submission was
    # rejected and try harder. No row written; no email sent.
    honeypot = (f.get("website") or "").strip()
    if honeypot:
        success_msg = (
            getattr(site, "contact_form_success_message", None) or "Thanks — your message has been sent."
        )
        flash(success_msg, "success")
        return redirect(url_for("frontend.contact"))

    # The fields are the Contact form's builder (form_specs): name, email
    # and message always; phone and subject unless removed; any extra
    # fields ride along in the message and the email.
    from ..form_specs import resolve_fields

    fields = resolve_fields("contact", getattr(site, "contact_form_blocks_json", None))
    by_name = {b["name"]: b for b in fields}
    name = (f.get("name") or "").strip()[:200]
    email = (f.get("email") or "").strip()[:255]
    phone = ((f.get("phone") or "").strip()[:64] or None) if "phone" in by_name else None
    subject = ((f.get("subject") or "").strip()[:255] or None) if "subject" in by_name else None
    message = (f.get("message") or "").strip()[:6000]

    missing = []
    extras = []
    for b in fields:
        if b.get("core"):
            val = {"name": name, "email": email, "phone": phone, "subject": subject, "message": message}.get(
                b["name"]
            )
        elif b["type"] == "checkboxes":
            val = ", ".join(v.strip() for v in f.getlist(b["name"]) if v.strip())[:2000]
        else:
            val = (f.get(b["name"]) or "").strip()[:2000]
        if b.get("required") and not val:
            missing.append(b.get("label") or b["name"])
        if not b.get("core") and val:
            extras.append((b.get("label") or b["name"], val))
    if missing:
        flash("Please fill in: " + ", ".join(missing) + ".", "danger")
        return redirect(url_for("frontend.contact"))
    if extras:
        message = (message + "\n\n" + "\n".join(f"{k}: {v}" for k, v in extras))[:8000]
    # Cheap email sanity check — anything past this would be caught
    # by the SMTP server anyway, but we'd rather not write rows that
    # are obvious typos.
    if "@" not in email or "." not in email.split("@", 1)[-1]:
        flash("That email address doesn't look quite right — double-check it?", "danger")
        return redirect(url_for("frontend.contact"))

    if site.turnstile_enabled:
        token = f.get("cf-turnstile-response", "")
        ok, err = _verify_turnstile(site, token, request.remote_addr)
        if not ok:
            flash(err or "Security check failed — please try again.", "danger")
            return redirect(url_for("frontend.contact"))

    success_msg = (
        getattr(site, "contact_form_success_message", None)
        or "Thanks — your message has been sent. We'll be in touch shortly."
    )

    # A second post of the same message (a double click, a resend after a
    # slow reply) saves and emails nothing more.
    from datetime import datetime as _dt
    from datetime import timedelta as _td

    from sqlalchemy import func as _func

    if ContactSubmission.query.filter(
        _func.lower(ContactSubmission.email) == email.lower(),
        ContactSubmission.message == message,
        ContactSubmission.created_at >= _dt.utcnow() - _td(minutes=10),
    ).first():
        flash(success_msg, "success")
        return redirect(url_for("frontend.contact"))

    sub = ContactSubmission(
        name=name,
        email=email,
        phone=phone,
        subject=subject,
        message=message,
        ip_address=(_client_ip() or "")[:64],
    )
    _db.session.add(sub)
    _db.session.commit()

    # Recipients fall back through the most specific to the most
    # generic admin contact: explicit contact_form_to → PIC email →
    # access-request notifications. That way an install that has
    # already configured PIC details but never touched the Contact
    # Form section still routes mail somewhere sensible.
    recipients = (
        getattr(site, "contact_form_to", None)
        or getattr(site, "pic_email", None)
        or getattr(site, "access_request_to", None)
        or ""
    ).strip()
    if site.mail_ready() and recipients:
        # Build a structured plain-text email. Visitor's email is
        # echoed in the body too (in addition to the Reply-To
        # header) so admins reading the message on a phone can
        # tap the address even when their client buries Reply-To.
        site_label = site.frontend_title or "Trusted Servants"
        subject_line = f"[{site_label} contact] " + (subject or f"Message from {name}")
        lines = [
            f"A new contact-form message has come in via the public {site_label} site.",
            "",
            "Reply directly to this email — your reply will go to the visitor.",
            "",
            f"Name:    {name}",
            f"Email:   {email}",
        ]
        if phone:
            lines.append(f"Phone:   {phone}")
        if subject:
            lines.append(f"Subject: {subject}")
        if sub.ip_address:
            lines.append(f"IP:      {sub.ip_address}")
        lines += ["", "─" * 60, "", message, "", "─" * 60]
        try:
            review_url = url_for("main.contact_message", cid=sub.id, _external=True)
            lines += ["", f"View in the admin: {review_url}"]
        except Exception:  # noqa: BLE001 — url_for can fail outside request ctx
            pass
        body_text = "\n".join(lines)

        # Branded HTML twin (same look as every other form email).
        body_html = _render_branded_email(
            site,
            title=(subject or f"Message from {name}"),
            submitted=_email_submission_local(site, sub.created_at),
            intro="Reply directly to this email and your reply goes to the visitor.",
            fields=[
                _branded_field("Name", name),
                _branded_field("Email", email, "email"),
                _branded_field("Phone", phone, "phone"),
                _branded_field("Subject", subject),
                _branded_field("Message", message),
            ],
            cta_url=url_for("main.contact_message", cid=sub.id, _external=True),
            cta_label="View in the admin",
            meta_text=(f"IP {sub.ip_address}" if sub.ip_address else None),
        )

        # Reply-To is the visitor, so admins can hit Reply in their mail
        # client. One attempt only: a send that fails after the server
        # took the message would otherwise deliver it twice.
        ok, err = send_mail(
            site, recipients, subject_line, body_text, body_html=body_html, reply_to=email, reply_to_name=name
        )
        sub.email_sent = bool(ok)
        sub.email_error = (err or None) if not ok else None
        _db.session.commit()

    flash(success_msg, "success")
    return redirect(url_for("frontend.contact"))


def _render_custom_form(cf, ctx, errors=None, values=None, success_message=None):
    """Render a CustomForm through the shared "Forms" template chrome —
    the same dispatcher (``frontend/submission.html``) the events /
    announcements submission form uses. Heading / subheading / intro
    come from the CustomForm row; the rest of the templated chrome
    (variant choice, dynamic background, width mode, padding) reads
    from the same SiteSetting columns the submission form is tuned by,
    so flipping the site-wide template choice on the Templates admin
    page swaps EVERY form's look in step.

    ``errors`` is an optional ``{field_name: message}`` dict from a
    failed POST; ``values`` is the previously-typed payload so the
    page re-renders without losing the operator's input.
    ``success_message`` non-None means we're on the post-submit
    thank-you path (form body suppressed; thank-you copy rendered
    where the form would have sat)."""
    import json as _json

    from .. import dynbg

    blocks = []
    if cf.blocks_json:
        try:
            blocks = _json.loads(cf.blocks_json)
        except (ValueError, TypeError):
            blocks = []
    if not isinstance(blocks, list):
        blocks = []

    # Pull the submission-form template settings off SiteSetting so the
    # CustomForm renders with the operator's chosen variant + dynbg +
    # width / padding. Mirrors what frontend.submission_form() builds in
    # views_submissions.py, kept here so the custom form path doesn't depend on
    # that view.
    site = ctx.get("site")
    tpl = _template_meta(
        SUBMISSION_FORM_TEMPLATES, (site.frontend_submission_form_template if site else None) or "classic"
    )
    tpl_settings_dict = template_settings(site, "submission_form", tpl["key"]) if site else {}
    tpl_style = template_css_vars(tpl_settings_dict)
    tpl_dynbg_key = tpl_settings_dict.get("bg_dynamic_key") or (
        site.frontend_submission_form_bg_dynamic_key if site else None
    )
    width_mode = (site.frontend_submission_form_width_mode if site else None) or "boxed"
    width_mode = normalize_width_mode(width_mode, "boxed")
    try:
        max_width = int(site.frontend_submission_form_max_width) if site else 720
    except (TypeError, ValueError):
        max_width = 720
    max_width = max(480, min(2400, max_width))
    try:
        pad_pct = int(site.frontend_submission_form_padding_pct) if site else 5
    except (TypeError, ValueError):
        pad_pct = 5
    pad_pct = max(0, min(20, pad_pct))

    return render_template(
        "frontend/submission.html",
        # Variant + dynbg + width settings — same names the submission
        # form route passes, so the dispatcher's existing logic kicks
        # in unchanged.
        submission_partial=tpl["partial"],
        submission_template_key=tpl["key"],
        submission_width_mode=resolve_width(site, width_mode, max_width)[0],
        submission_max_width=resolve_width(site, width_mode, max_width)[1],
        submission_padding_pct=pad_pct,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        # CustomForm-specific overrides: dispatcher reads these in
        # place of the SiteSetting fallbacks, and the form-body partial
        # swap replaces the events/announcements form body with our
        # blocks-driven custom-form body.
        # Description renders through the variant's INTRO slot, which
        # already pipes through |markdown so the operator can use **bold**,
        # links, lists, etc. Subheading is forced empty so the events-
        # submission default ("Fill out the form below…") doesn't appear
        # under a CustomForm's title — empty string is the "explicitly
        # blank" signal the dispatcher checks for via `is defined`.
        heading_override=cf.title,
        subheading_override="",
        intro_override=cf.description,
        form_body_partial="frontend/_custom_form_body.html",
        # Per-form dynamic background. When the CustomForm has its own
        # dynbg picked, the dispatcher uses it in place of the shared
        # submission-form background; when unset (both falsy) it falls
        # through to the site-wide submission-form dynbg above.
        cform_dynbg_key=(dynbg.normalize(cf.bg_dynamic_key) if cf.bg_dynamic_key else None),
        cform_dynbg_config=cf.bg_dynbg_config_json,
        # Open Graph for the public form page: title/description from the
        # form, image from the form's own OG image when set — otherwise None,
        # which lets frontend/base.html fall back to the site frontend OG
        # image. Keys (page_og_*) are read by frontend/base.html.
        **_page_og(
            site,
            title=cf.title,
            description=cf.description,
            image_url=(
                url_for("public.custom_form_og_image", form_id=cf.id, _external=True)
                if cf.og_image_filename
                else None
            ),
        ),
        # Body-partial context.
        cform=cf,
        cform_blocks=blocks,
        cform_errors=errors or {},
        cform_values=values or {},
        cform_success=success_message,
        **ctx,
    )


@bp.route("/<slug>", methods=["POST"])
def custom_form_submit(slug):
    """Public submission handler for CustomForm rows. Validates the
    fields declared in ``cf.blocks_json``, persists a ``FormSubmission``
    row, sends one email per recipient, and either redirects to
    ``cf.redirect_url`` or renders the thank-you message inline.

    A failed validation re-renders the form with field-level errors and
    the operator's previously-typed values so they don't have to retype
    everything."""
    import json as _json
    import uuid as _uuid

    from ..mail import send_mail
    from ..models import CustomForm as _CF
    from ..models import FormSubmission as _FS
    from ..models import db as _db

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    cf = _CF.query.filter_by(slug=slug, enabled=True).first()
    if cf is None:
        abort(404)

    blocks = []
    if cf.blocks_json:
        try:
            blocks = _json.loads(cf.blocks_json)
        except (ValueError, TypeError):
            blocks = []
    if not isinstance(blocks, list):
        blocks = []

    # Cloudflare Turnstile — gated by the same SiteSetting toggle the
    # auth login / contact form / events-submission form check. Verify
    # before doing any storage / email work so a failed challenge
    # short-circuits cheaply, and surface the result as a form-level
    # ``__turnstile__`` error so the template re-renders with the
    # banner above the form (rather than associated with any single
    # field). Posted field values still echo back so the visitor
    # doesn't lose their typing.
    if site and getattr(site, "turnstile_enabled", False):
        from ..auth import _verify_turnstile

        token = request.form.get("cf-turnstile-response", "")
        ok, ts_err = _verify_turnstile(site, token, request.remote_addr)
        if not ok:
            # Collect just the user-facing string values so they re-
            # populate the form on re-render. Walk the form once;
            # checkboxes get multi-value handling.
            replay = {}
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                nm = block.get("name")
                if not nm:
                    continue
                if block.get("type") == "checkboxes":
                    replay[nm] = request.form.getlist(nm)
                else:
                    replay[nm] = request.form.get(nm) or ""
            return _render_custom_form(
                cf,
                ctx=_frontend_context(site),
                errors={"__turnstile__": ts_err or "Security check failed — please try again."},
                values=replay,
            ), 400

    # Build the validated payload + capture form-level errors.
    payload = {}
    file_attachments = {}
    errors = {}
    posted_values = {}  # echoed back to the template on validation failure
    upload_dir = current_app.config["UPLOAD_FOLDER"]

    for block in blocks:
        if not isinstance(block, dict):
            continue
        name = block.get("name")
        if not name:
            continue
        ftype = block.get("type") or "text"
        required = bool(block.get("required"))
        if ftype == "checkboxes":
            vals = request.form.getlist(name)
            posted_values[name] = vals
            if required and not vals:
                errors[name] = "Please select at least one option."
                continue
            payload[name] = vals
        elif ftype == "file":
            f = request.files.get(name)
            if f and f.filename:
                accept_rule = (block.get("accept") or "").strip()
                if accept_rule and not _accept_matches(accept_rule, f):
                    errors[name] = f"File type not allowed. Accepted: {accept_rule}"
                    continue
                # UUID-prefix the filename to match the rest of the
                # uploads dir's convention. Storing only the filename
                # in payload (not the full path) keeps the FormSubmission
                # JSON small and references existing assets the
                # operator can already browse via the media admin.
                from werkzeug.utils import secure_filename

                safe = secure_filename(f.filename) or "upload.bin"
                stored = f"{_uuid.uuid4().hex}_{safe}"
                f.save(os.path.join(upload_dir, stored))
                file_attachments[name] = {
                    "stored": stored,
                    "original": f.filename,
                }
                payload[name] = stored
            elif required:
                errors[name] = "Please upload a file."
        else:
            # Covers text / name / email / phone / textarea / select /
            # radio — all single-value inputs. (``name`` is a plain
            # full-name text field; it's only special in that the
            # submissions list prefers it for the submitter's display name.)
            raw = (request.form.get(name) or "").strip()
            posted_values[name] = raw
            if required and not raw:
                errors[name] = "This field is required."
                continue
            if ftype == "email" and raw and "@" not in raw:
                errors[name] = "Please enter a valid email address."
                continue
            payload[name] = raw

    if errors:
        return _render_custom_form(cf, ctx=_frontend_context(site), errors=errors, values=posted_values), 400

    # Persist the submission. The IP comes from ProxyFix-aware
    # request.remote_addr — same source the rest of the app uses for
    # client-side IP capture so logs stay consistent.
    sub = _FS(
        form_id=cf.id,
        payload_json=_json.dumps({"fields": payload, "files": file_attachments}),
        ip=_client_ip(),
    )
    _db.session.add(sub)
    _db.session.commit()

    # Email recipients (best-effort — a failed send doesn't lose the row).
    if cf.recipients_csv:
        rcpts = []
        seen = set()
        for r in cf.recipients_csv.split(","):
            r = r.strip().lower()
            if r and r not in seen:
                seen.add(r)
                rcpts.append(r)
        if rcpts:
            body_lines = [f"New submission to '{cf.title}' at {request.host}/{cf.slug}", ""]
            for block in blocks:
                if not isinstance(block, dict):
                    continue
                name = block.get("name")
                if not name or name not in payload:
                    continue
                label = block.get("label") or name
                val = payload[name]
                if isinstance(val, list):
                    val = ", ".join(val)
                body_lines.append(f"{label}: {val}")
            if file_attachments:
                body_lines.append("")
                body_lines.append("Attachments:")
                for n, info in file_attachments.items():
                    body_lines.append(f"  {n}: {info['original']} (stored as {info['stored']})")
            body_lines.append("")
            body_lines.append(f"IP: {sub.ip}  ·  Submitted at: {sub.created_at:%Y-%m-%d %H:%M} UTC")
            subject = f"[{(site.frontend_title if site else None) or 'Site'}] {cf.title} submission"
            # Use the submission's email field (if any) as Reply-To so
            # the operator can reply directly from their mail client.
            reply_to = None
            for block in blocks:
                if isinstance(block, dict) and block.get("type") == "email":
                    nm = block.get("name")
                    if nm and payload.get(nm):
                        reply_to = payload[nm]
                        break
            # Branded HTML body (multipart/alternative — clients that can't
            # render it fall back to the plain text above). A render failure
            # must never block the notification, so guard it.
            _labels = {
                b.get("name"): (b.get("label") or b.get("name"))
                for b in blocks
                if isinstance(b, dict) and b.get("name")
            }
            _fields = _email_submission_fields(blocks, payload)
            body_html = _render_branded_email(
                site,
                title=cf.title,
                submitted=_email_submission_local(site, sub.created_at),
                intro=(None if _fields else "No field values were submitted."),
                fields=_fields,
                files=[
                    {"name": info.get("original"), "label": _labels.get(n)}
                    for n, info in file_attachments.items()
                ],
                cta_url=url_for("main.frontend_form_submission_detail", sub_id=sub.id, _external=True),
                cta_label="View submission in the admin",
                meta_url=url_for("frontend.page_detail", slug=cf.slug, _external=True),
                meta_text=f"IP {sub.ip or 'unknown'}",
            )
            send_mail(site, rcpts, subject, "\n".join(body_lines), body_html=body_html, reply_to=reply_to)

    # Success handoff: redirect if configured, otherwise render the form
    # template again with a success message inline.
    if cf.redirect_url:
        return redirect(cf.redirect_url)
    msg = cf.thank_you_message or "Thanks — your submission was received."
    return _render_custom_form(cf, ctx=_frontend_context(site), success_message=msg)
