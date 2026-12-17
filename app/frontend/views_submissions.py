# SPDX-License-Identifier: AGPL-3.0-or-later
"""The story and meeting submission forms and their POST handlers."""

from flask import abort, redirect, render_template, request, url_for

from ..widths import normalize_width_mode, resolve_width
from .blueprint import bp, public_section
from .branded_email import _branded_field, _email_submission_local, _render_branded_email
from .context import _frontend_context, _frontend_gate, _site
from .layouts import SUBMISSION_FORM_TEMPLATES, _template_meta
from .template_settings import template_css_vars, template_settings


@bp.route("/storyform", methods=["GET"])
@public_section("Share your story", gate=lambda s: bool(getattr(s, "story_form_enabled", True)))
def story_submission_form():
    """Public form for submitting a recovery story. Lands a Story row
    in the holding tank (``is_pending_review=True``) when POSTed to
    ``/storyform/submit``. Visitors get a single self-contained page;
    admins themed-flow gets the story material into the existing
    Stories admin pending-review tab, same flow as the
    announcement / event submission pipeline.

    Honours the ``story_form_enabled`` SiteSetting toggle — when off,
    the page 404s and the CTA on the stories list hides itself.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "stories_enabled", False):
        abort(404)
    if not getattr(site, "story_form_enabled", True):
        abort(404)
    # When the admin set a custom slug, the canonical /storyform
    # bounces to /<custom-slug>. The page_detail catch-all invokes
    # this function directly with request.path == /<custom-slug>,
    # so the canonical-path check below only fires on direct
    # /storyform hits.
    _custom = (site.story_form_slug or "").strip()
    if _custom and request.path.rstrip("/") == "/storyform":
        return redirect(url_for("frontend.page_detail", slug=_custom))
    ctx = _frontend_context(site)
    # Reuse the shared Submission Form chrome — the same Classic /
    # Minimal / Split variants the events-submission form and every
    # CustomForm render through. Overrides the dispatcher's
    # default heading / subheading / intro with the story-form-
    # specific copy and points it at the story body partial so the
    # fields render correctly inside whichever variant the admin
    # picked.
    tpl = _template_meta(
        SUBMISSION_FORM_TEMPLATES, (site.frontend_submission_form_template if site else None) or "classic"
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
    _tpl_settings = template_settings(site, "submission_form", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    return render_template(
        "frontend/submission.html",
        submission_partial=tpl["partial"],
        submission_template_key=tpl["key"],
        submission_width_mode=resolve_width(site, width_mode, max_width)[0],
        submission_max_width=resolve_width(site, width_mode, max_width)[1],
        submission_padding_pct=pad_pct,
        tpl_style=tpl_style,
        heading_override=(site.story_form_heading if site else None) or "Share your story",
        # Pass an empty string (not None) when the admin hasn't set
        # a subheading — the dispatcher template treats "" as
        # "explicitly suppress" so the events-form default doesn't
        # bleed onto the story page.
        subheading_override=(site.story_form_subheading if site else None) or "",
        intro_override=(site.story_form_intro if site else None),
        form_body_partial="frontend/_story_form_body.html",
        **ctx,
    )


# Anonymous story-attachment policy: the types a story submission can
# plausibly arrive as (text/document, image, audio), and a per-file cap
# well below the portal-wide MAX_CONTENT_LENGTH. No archives, no HTML,
# no executables — this surface needs no login.
_STORY_ATTACHMENT_EXTS = {
    ".txt",
    ".rtf",
    ".md",
    ".pdf",
    ".doc",
    ".docx",
    ".odt",
    ".pages",
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".heic",
    ".gif",
    ".mp3",
    ".m4a",
    ".aac",
    ".wav",
    ".ogg",
    ".opus",
    ".flac",
}
_STORY_ATTACHMENT_MAX_BYTES = 200 * 1024 * 1024


class _StoryAttachmentTooLarge(Exception):
    """Internal sentinel for the streaming size check below."""


def _story_email_required(site):
    """Whether the story form's email field is required: the field
    builder's ``required`` flag on ``submitter_email`` when the builder
    has been saved, else the legacy ``story_form_email_required`` column.
    Mirrors what ``_story_form_body.html`` marks as required."""
    import json as _json

    raw = getattr(site, "story_form_blocks_json", None) or ""
    try:
        blocks = _json.loads(raw) if raw else []
    except (ValueError, TypeError):
        blocks = []
    for b in blocks if isinstance(blocks, list) else []:
        if isinstance(b, dict) and b.get("name") == "submitter_email":
            return bool(b.get("required"))
    return bool(getattr(site, "story_form_email_required", False))


@bp.route("/storyform/submit", methods=["POST"])
def story_submission_submit():
    """Process a public story submission. Validates required fields,
    runs the Turnstile gate when enabled, saves any uploaded
    attachment to the upload folder, persists a Story row in the
    pending-review state, and emails the configured recipients.

    Mirrors ``/submissionform/submit`` for events/announcements but
    the persisted row lives in the ``story`` table so the existing
    Stories admin surfaces it for review instead of routing through
    Form Submissions."""
    from flask import current_app, flash

    from ..auth import _verify_turnstile
    from ..mail import send_mail
    from ..models import Story

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "stories_enabled", False):
        abort(404)
    if not getattr(site, "story_form_enabled", True):
        abort(404)

    f = request.form
    submitter_name = (f.get("submitter_name") or "").strip()[:120]
    submitter_email = (f.get("submitter_email") or "").strip()[:255]
    body = (f.get("body") or "").strip()
    accepted = f.get("accept_terms") == "1"
    email_required = _story_email_required(site)

    if not submitter_name:
        flash("Please include your name so we can follow up.", "danger")
        return redirect(url_for("frontend.story_submission_form"))
    if email_required and not submitter_email:
        flash("Please include your email so we can follow up.", "danger")
        return redirect(url_for("frontend.story_submission_form"))
    if not body and not (request.files.get("attachment") and request.files["attachment"].filename):
        # Body OR an attached file is required — either way the
        # admin needs something to read. Custom-form behaviour kept
        # the textarea required, but a file-only submission is a
        # reasonable accommodation for visitors who'd rather not
        # paste their story into a browser textarea.
        flash("Either paste your story or upload it as a file.", "danger")
        return redirect(url_for("frontend.story_submission_form"))
    if not accepted:
        flash("Please accept the terms before submitting.", "danger")
        return redirect(url_for("frontend.story_submission_form"))

    # Admin sets a real title during review; the form doesn't ask
    # for one (matches the custom form's layout). Default to the
    # submitter's name so the row reads as something coherent in
    # the pending-review list until the admin renames it.
    title = f"Story from {submitter_name}"[:255]

    if site.turnstile_enabled:
        token = f.get("cf-turnstile-response", "")
        ok, err = _verify_turnstile(site, token, request.remote_addr)
        if not ok:
            flash(err or "Security check failed — please try again.", "danger")
            return redirect(url_for("frontend.story_submission_form"))

    from datetime import datetime as _dt

    s = Story()
    s.title = title
    s.slug = None
    s.summary = None
    s.body = body or None
    # Author byline is set by the admin during review — the public
    # form intentionally doesn't ask for one (matches the custom
    # form's original layout).
    s.author_name = None
    s.is_draft = False
    s.is_archived = False
    s.is_pending_review = True
    s.submitter_name = submitter_name
    s.submitter_email = submitter_email or None
    s.submitter_phone = None
    s.submitter_notes = None
    s.submitted_at = _dt.utcnow()

    # Optional attachment — text document, audio recording, etc. The
    # admin downloads it from the pending-review row before editing
    # the draft. Same UPLOAD_FOLDER + UUID-prefix convention used
    # everywhere else; rejected silently when the request didn't ship
    # one. This is an ANONYMOUS upload surface, so unlike the admin
    # upload paths it takes a document/audio/image allowlist and its
    # own size cap (the global TSP_MAX_UPLOAD_MB ceiling is sized for
    # multi-GB restore bundles, far too generous here).
    upload = request.files.get("attachment")
    if upload and upload.filename:
        import os
        import uuid as _uuid

        from werkzeug.utils import secure_filename

        original = secure_filename(upload.filename) or "attachment"
        ext = os.path.splitext(original)[1].lower()
        if ext not in _STORY_ATTACHMENT_EXTS:
            flash(
                "That attachment type isn't accepted — please send a document, image, or audio recording.",
                "danger",
            )
            return redirect(url_for("frontend.story_submission_form"))
        stored = f"{_uuid.uuid4().hex}{ext}"
        target = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
        try:
            written = 0
            with open(target, "wb") as fh:
                while True:
                    chunk = upload.stream.read(1024 * 1024)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > _STORY_ATTACHMENT_MAX_BYTES:
                        raise _StoryAttachmentTooLarge()
                    fh.write(chunk)
            s.submission_attachment_filename = stored
            s.submission_attachment_original = original[:500]
        except _StoryAttachmentTooLarge:
            try:
                os.unlink(target)
            except OSError:
                pass
            flash(
                "That attachment is too large — please keep it under "
                f"{_STORY_ATTACHMENT_MAX_BYTES // (1024 * 1024)} MB.",
                "danger",
            )
            return redirect(url_for("frontend.story_submission_form"))
        except OSError:
            try:
                os.unlink(target)
            except OSError:
                pass
            s.submission_attachment_filename = None
            s.submission_attachment_original = None

    from ..models import db as _db

    _db.session.add(s)
    _db.session.commit()

    # Email the admins. Falls back to access_request_to / submission_to
    # if the dedicated ``story_form_to`` recipient list is blank, so
    # installs that haven't configured stories-specific recipients
    # still see incoming submissions. Reply-to is the submitter's
    # email so admins can respond directly.
    recipients = (
        getattr(site, "story_form_to", None)
        or getattr(site, "submission_to", None)
        or getattr(site, "access_request_to", None)
        or ""
    ).strip()
    if site.mail_ready() and recipients:
        submitter_line = f"{submitter_name}"
        if submitter_email:
            submitter_line += f" <{submitter_email}>"
        lines = [
            f"A new recovery story submission has come in via the "
            f"public {site.frontend_title or 'Trusted Servants'} site.",
            "",
        ]
        if submitter_email:
            lines += ["Reply directly to this email to reach the submitter.", ""]
        lines += [f"Submitter:  {submitter_line}"]
        if s.body:
            lines += ["", "Story:", s.body]
        if s.submission_attachment_original:
            lines += ["", f"Attachment: {s.submission_attachment_original} (download via the Stories admin)"]
        email_body = "\n".join(lines)
        body_html = _render_branded_email(
            site,
            title=title,
            submitted=_email_submission_local(site, s.submitted_at),
            intro=("Reply directly to this email to reach the submitter." if submitter_email else None),
            fields=[
                _branded_field("Submitter", submitter_name),
                _branded_field("Email", submitter_email, "email"),
                _branded_field("Story", s.body),
            ],
            files=(
                [{"name": s.submission_attachment_original, "label": "Attachment"}]
                if s.submission_attachment_original
                else None
            ),
            cta_url=url_for("main.stories", show="pending", _external=True),
            cta_label="Review in the holding tank",
        )
        try:
            send_mail(
                site,
                [r.strip() for r in recipients.split(",") if r.strip()],
                f"[{site.frontend_title or 'Trusted Servants'}] New story submission — {title}",
                email_body,
                body_html=body_html,
                reply_to=submitter_email or None,
            )
        except Exception:  # noqa: BLE001
            current_app.logger.exception("Story submission email failed")

    flash(
        getattr(site, "story_form_success_message", None)
        or "Thank you — your story has been submitted for review.",
        "success",
    )
    return redirect(url_for("frontend.story_submission_form"))


@bp.route("/submissionform")
@public_section(
    "Submit an event or announcement", gate=lambda s: bool(getattr(s, "submission_form_enabled", True))
)
def submission_form():
    """Standalone submission form. Visitors fill out the form to submit
    an event or announcement for admin review. Same form body the
    global modal uses — both POST to ``/submissionform/submit`` so
    the two contexts always stay in sync.

    Honours the ``submission_form_enabled`` SiteSetting toggle: when
    off, the page returns a 404 (matches what other admin-controlled
    public surfaces do when their feature is disabled).

    Layout is picked from ``SUBMISSION_FORM_TEMPLATES`` via the admin
    Templates page (SiteSetting.frontend_submission_form_template).
    Each variant receives the same heading/subheading/intro payload +
    container width / padding knobs + per-template appearance overrides
    (font, size, background, dynbg) the other templated pages get.
    """
    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "submission_form_enabled", True):
        abort(404)
    # When the admin set a custom slug for this form the canonical
    # ``/submissionform`` path is no longer the active URL — redirect
    # to the custom slug instead so the browser bar shows the
    # operator's chosen URL. The page_detail catch-all calls this
    # function directly (request.path == /<custom-slug>) so the
    # canonical-path check below only fires for direct
    # /submissionform hits.
    _custom = (site.submission_form_slug or "").strip()
    if _custom and request.path.rstrip("/") == "/submissionform":
        return redirect(url_for("frontend.page_detail", slug=_custom))
    ctx = _frontend_context(site)

    tpl = _template_meta(
        SUBMISSION_FORM_TEMPLATES, (site.frontend_submission_form_template if site else None) or "classic"
    )
    _tpl_settings = template_settings(site, "submission_form", tpl["key"])
    tpl_style = template_css_vars(_tpl_settings)
    tpl_dynbg_key = _tpl_settings.get("bg_dynamic_key") or (
        site.frontend_submission_form_bg_dynamic_key if site else None
    )
    tpl_dynbg_config = {
        "overlay": _tpl_settings.get("bg_dynbg_overlay"),
        "colors": _tpl_settings.get("bg_dynbg_colors") or [],
        "overlay_scope": _tpl_settings.get("bg_dynbg_overlay_scope"),
        "overlay_size": _tpl_settings.get("bg_dynbg_overlay_size"),
        "overlay_intensity": _tpl_settings.get("bg_dynbg_overlay_intensity"),
        "randomize_colors": _tpl_settings.get("bg_dynbg_randomize_colors", False),
        "randomize_positions": _tpl_settings.get("bg_dynbg_randomize_positions", False),
        "animate": _tpl_settings.get("bg_dynbg_animate", True),
        "tone": _tpl_settings.get("bg_dynbg_tone"),
        # `v` marks a config written since the light/dark rework and
        # `pastel_light` is the retired light-mode wash; both are read
        # only by the classic-recipe fallback (see dynbg.render_key).
        "v": _tpl_settings.get("bg_dynbg_v"),
        "pastel_light": _tpl_settings.get("bg_dynbg_pastel_light"),
        "modes": _tpl_settings.get("bg_dynbg_modes"),
        "knobs": _tpl_settings.get("bg_dynbg_knobs", {}),
    }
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
        submission_partial=tpl["partial"],
        submission_template_key=tpl["key"],
        submission_width_mode=resolve_width(site, width_mode, max_width)[0],
        submission_max_width=resolve_width(site, width_mode, max_width)[1],
        submission_padding_pct=pad_pct,
        tpl_style=tpl_style,
        tpl_dynbg_key=tpl_dynbg_key,
        tpl_dynbg_config=tpl_dynbg_config,
        **ctx,
    )


@bp.route("/submissionform/submit", methods=["POST"])
def submission_submit():
    """Process a public submission. Validates required fields,
    verifies Turnstile when enabled, persists a Post row in the
    pending-review state, and emails the configured admin recipients.

    The Post is created with the same field shapes as a normal
    /tspro/announcementsevents/save call but with ``is_pending_review=
    True`` so the public site's existing draft/archive filters never
    show it. The admin's holding-tank tab on /tspro/announcementsevents
    surfaces it for review.
    """
    from flask import current_app, flash

    from ..auth import _verify_turnstile
    from ..mail import send_mail
    from ..models import Post

    site = _site()
    gate = _frontend_gate(site)
    if gate is not None:
        return gate
    if not site or not getattr(site, "posts_enabled", True):
        abort(404)
    if not getattr(site, "submission_form_enabled", True):
        abort(404)

    # Allowed-types gate. When the admin restricted the form to one
    # of announcements / events, force-set the matching flag and clear
    # the other so a tampered POST can't smuggle the disallowed type
    # through.
    allowed = (getattr(site, "submission_form_allowed_types", None) or "both").lower()

    f = request.form
    title = (f.get("title") or "").strip()[:255]
    if allowed == "announcements":
        is_announcement, is_event = True, False
    elif allowed == "events":
        is_announcement, is_event = False, True
    else:
        is_announcement = f.get("is_announcement") == "1"
        is_event = f.get("is_event") == "1"
    submitter_name = (f.get("submitter_name") or "").strip()[:120]
    submitter_email = (f.get("submitter_email") or "").strip()[:255]

    # Required fields. Title, at least one type, submitter contact.
    if not title:
        flash("A title is required.", "danger")
        return redirect(url_for("frontend.submission_form"))
    if not (is_announcement or is_event):
        flash("Pick at least one type — Announcement or Event.", "danger")
        return redirect(url_for("frontend.submission_form"))
    from ..phone import PHONE_HINT, is_phone

    if not is_phone(f.get("contact_phone")):
        flash("Contact phone: " + PHONE_HINT, "danger")
        return redirect(url_for("frontend.submission_form"))
    if not submitter_name or not submitter_email:
        flash("Please include your name and email so we can follow up.", "danger")
        return redirect(url_for("frontend.submission_form"))

    # Turnstile gate, when enabled.
    if site.turnstile_enabled:
        token = f.get("cf-turnstile-response", "")
        ok, err = _verify_turnstile(site, token, request.remote_addr)
        if not ok:
            flash(err or "Security check failed — please try again.", "danger")
            return redirect(url_for("frontend.submission_form"))

    # Build the Post row. Most fields mirror the admin save endpoint.
    from datetime import datetime as _dt

    def _parse_dt(raw):
        if not raw:
            return None
        try:
            return _dt.fromisoformat(raw.strip())
        except (TypeError, ValueError):
            return None

    p = Post()
    p.title = title
    # Slug is left NULL on submission — the admin chooses one when
    # publishing. Public render still won't see it (pending state).
    p.slug = None
    p.summary = (f.get("summary") or "").strip()[:2000] or None
    p.body = (f.get("body") or "").strip() or None
    p.is_announcement = is_announcement
    p.is_event = is_event
    p.event_starts_at = _parse_dt(f.get("event_starts_at"))
    p.event_ends_at = _parse_dt(f.get("event_ends_at"))
    p.is_online = f.get("is_online") == "1"
    p.location_name = (f.get("location_name") or "").strip()[:255] or None
    p.location_address = (f.get("location_address") or "").strip() or None
    from ..safeurl import sanitize_url

    # URL columns render into raw href attributes on public event pages
    # and Jinja autoescape does NOT block javascript: URIs — values from
    # anonymous submitters must be scheme-validated before storage. An
    # unsafe value is dropped (None); admin reviewers see the field
    # blank rather than a live javascript: link.
    p.google_maps_url = sanitize_url(f.get("google_maps_url"))
    p.website_url = sanitize_url(f.get("website_url"))
    p.website_label = (f.get("website_label") or "").strip()[:120] or None
    p.zoom_meeting_id = (f.get("zoom_meeting_id") or "").strip()[:64] or None
    p.zoom_passcode = (f.get("zoom_passcode") or "").strip()[:128] or None
    p.zoom_url = sanitize_url(f.get("zoom_url"))
    p.contact_name = (f.get("contact_name") or "").strip()[:120] or None
    p.contact_phone = (f.get("contact_phone") or "").strip()[:64] or None
    p.contact_email = (f.get("contact_email") or "").strip()[:255] or None
    p.is_pending_review = True
    p.is_draft = False
    p.is_archived = False
    p.submitter_name = submitter_name
    p.submitter_email = submitter_email
    p.submitter_phone = (f.get("submitter_phone") or "").strip()[:64] or None
    p.submitter_notes = (f.get("submitter_notes") or "").strip()[:2000] or None
    p.submitted_at = _dt.utcnow()

    # Featured image upload (optional). Reuses the same pattern as the
    # admin post_save endpoint but inlined here so we don't have to
    # import the helper across blueprints. Anything that isn't an
    # accepted image type is silently ignored — public submitters
    # don't need surfaced upload errors.
    upload = request.files.get("featured_image")
    if upload and upload.filename:
        import os
        import uuid as _uuid

        ext = os.path.splitext(upload.filename or "")[1].lower()
        if ext in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
            stored = f"{_uuid.uuid4().hex}{ext}"
            target = os.path.join(current_app.config["UPLOAD_FOLDER"], stored)
            try:
                upload.save(target)
                p.featured_image_filename = stored
            except OSError:
                # File-system write failed — drop the image silently;
                # submission still proceeds without it.
                p.featured_image_filename = None

    from ..models import db as _db

    _db.session.add(p)
    _db.session.commit()

    # Email notification to the configured recipients. Falls back to
    # access_request_to when submission_to is blank so installs that
    # already configured admin notifications get submissions routed
    # without separate setup. Body includes every populated field
    # from the submission so admins can review without first opening
    # the holding tank; the featured image (when one was uploaded)
    # rides along as an attachment.
    recipients = (site.submission_to or site.access_request_to or "").strip()
    if site.mail_ready() and recipients:
        kind_label = " + ".join([k for k, v in (("Announcement", is_announcement), ("Event", is_event)) if v])
        section_break = ["", "─" * 60, ""]

        def _line(label, value):
            return f"{label:<14} {value}" if value else None

        def _section(heading, pairs):
            present = [p for p in pairs if p]
            if not present:
                return []
            return [heading] + ["-" * len(heading)] + present + [""]

        intro = [
            f"A new {kind_label.lower()} submission has come in via "
            f"the public {site.frontend_title or 'Trusted Servants'} site.",
            "",
            "Reply directly to this email to reach the submitter.",
            "",
        ]

        # Submitter details — always present (name + email required).
        submitter_section = _section(
            "Submitter",
            [
                _line("Name:", submitter_name),
                _line("Email:", submitter_email),
                _line("Phone:", p.submitter_phone),
                (f"\nNotes from submitter:\n{p.submitter_notes}" if p.submitter_notes else None),
            ],
        )

        # Headline + body. Falls through gracefully when summary /
        # body are blank (form allows them empty).
        content_section = _section(
            "Submission",
            [
                _line("Title:", title),
                _line("Type:", kind_label),
                (f"\nSummary:\n{p.summary}" if p.summary else None),
                (f"\nFull content:\n{p.body}" if p.body else None),
                (
                    f"\nFeatured image: {p.featured_image_filename} (attached to this email)"
                    if p.featured_image_filename
                    else None
                ),
            ],
        )

        # Event-specific block — skipped when the post isn't tagged
        # as an event so an announcement-only submission email isn't
        # padded with empty event headers.
        event_pairs = []
        if is_event:
            event_pairs.append(
                _line(
                    "Starts:",
                    p.event_starts_at.strftime("%a %b %-d, %Y · %-I:%M %p") if p.event_starts_at else None,
                )
            )
            event_pairs.append(
                _line(
                    "Ends:",
                    p.event_ends_at.strftime("%a %b %-d, %Y · %-I:%M %p") if p.event_ends_at else None,
                )
            )
            event_pairs.append(_line("Online:", "Yes" if p.is_online else "No"))
            event_pairs.append(_line("Location:", p.location_name))
            event_pairs.append(_line("Address:", p.location_address))
            event_pairs.append(_line("Maps URL:", p.google_maps_url))
            event_pairs.append(_line("Zoom ID:", p.zoom_meeting_id))
            event_pairs.append(_line("Zoom pass:", p.zoom_passcode))
            event_pairs.append(_line("Zoom URL:", p.zoom_url))
            event_pairs.append(_line("Website:", p.website_url))
            event_pairs.append(_line("Web label:", p.website_label))
        event_section = _section("Event details", event_pairs) if is_event else []

        # Public contact (event posts only — that's where these
        # fields are admin-visible too).
        contact_section = (
            _section(
                "Public contact (will be shown on the post)",
                [
                    _line("Name:", p.contact_name),
                    _line("Phone:", p.contact_phone),
                    _line("Email:", p.contact_email),
                ],
            )
            if is_event
            else []
        )

        review_url = url_for("main.post_edit", pid=p.id, _external=True)
        footer = [
            "─" * 60,
            "Review, edit, approve, or reject in the holding tank:",
            f"  {review_url}",
        ]

        body = "\n".join(
            intro + submitter_section + content_section + event_section + contact_section + footer
        )

        # Featured image rides along as an attachment when present.
        attachments = []
        if p.featured_image_filename:
            from flask import current_app as _ca

            stored = p.featured_image_filename
            path = os.path.join(_ca.config["UPLOAD_FOLDER"], stored)
            # Use a friendlier filename for the email — title +
            # original extension. Falls back to the stored name when
            # the title doesn't yield anything safe.
            ext = os.path.splitext(stored)[1].lower()
            safe = "".join(c if c.isalnum() or c in (" ", "-", "_") else "_" for c in (title or "")).strip()[
                :120
            ]
            friendly = (safe + ext) if (safe and ext) else stored
            mime_guess = (
                {
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                    ".gif": "image/gif",
                    ".webp": "image/webp",
                }
            ).get(ext, "application/octet-stream")
            attachments.append({"path": path, "filename": friendly, "mime_type": mime_guess})

        # Branded HTML twin — same structured sections as the text body.
        _event_rows = []
        if is_event:
            _event_rows = [
                _branded_field(
                    "Starts",
                    p.event_starts_at.strftime("%a %b %-d, %Y · %-I:%M %p") if p.event_starts_at else None,
                ),
                _branded_field(
                    "Ends", p.event_ends_at.strftime("%a %b %-d, %Y · %-I:%M %p") if p.event_ends_at else None
                ),
                _branded_field("Online", "Yes" if p.is_online else "No"),
                _branded_field("Location", p.location_name),
                _branded_field("Address", p.location_address),
                _branded_field("Maps URL", p.google_maps_url, "url"),
                _branded_field("Zoom ID", p.zoom_meeting_id),
                _branded_field("Zoom passcode", p.zoom_passcode),
                _branded_field("Zoom URL", p.zoom_url, "url"),
                _branded_field("Website", p.website_url, "url"),
                _branded_field("Website label", p.website_label),
            ]
        body_html = _render_branded_email(
            site,
            title=title,
            intro="Reply directly to this email to reach the submitter.",
            sections=[
                {
                    "heading": "Submitter",
                    "rows": [
                        _branded_field("Name", submitter_name),
                        _branded_field("Email", submitter_email, "email"),
                        _branded_field("Phone", p.submitter_phone, "phone"),
                        _branded_field("Notes from submitter", p.submitter_notes),
                    ],
                },
                {
                    "heading": "Submission",
                    "rows": [
                        _branded_field("Type", kind_label),
                        _branded_field("Summary", p.summary),
                        _branded_field("Full content", p.body),
                        _branded_field(
                            "Featured image", p.featured_image_filename and "Attached to this email"
                        ),
                    ],
                },
                {"heading": "Event details", "rows": _event_rows},
                {
                    "heading": "Public contact (shown on the post)",
                    "rows": [
                        _branded_field("Name", p.contact_name) if is_event else None,
                        _branded_field("Phone", p.contact_phone, "phone") if is_event else None,
                        _branded_field("Email", p.contact_email, "email") if is_event else None,
                    ],
                },
            ],
            cta_url=review_url,
            cta_label="Review in the holding tank",
        )

        send_mail(
            site,
            recipients,
            f"New {kind_label.lower()} submission: {title}",
            body,
            body_html=body_html,
            attachments=attachments,
        )
        # Mail failures are not surfaced to the visitor — the submission
        # is already persisted; the admin can find it in the holding
        # tank regardless of whether the notification email landed.

    success_msg = (
        getattr(site, "submission_form_success_message", None)
        or "Thank you — your submission has been received and will be reviewed before publishing."
    )
    flash(success_msg, "success")
    return redirect(url_for("frontend.submission_form"))
