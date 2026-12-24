# SPDX-License-Identifier: AGPL-3.0-or-later
"""The form studio: creating and editing custom forms and the built-in
forms, with their page, popup and form pickers."""

from flask import abort, flash, redirect, render_template, request, session, url_for

from ..models import CustomForm, FrontendNavItem, Page, db
from ..widths import WIDTH_MODES as _WIDTH_MODES
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .form_fields import (
    _CUSTOM_FORM_FIELD_TYPE_ORDER,
    _RESERVED_FORM_SLUGS,
    _load_form_fields,
    _normalise_module_form_slug,
    _parse_form_fields,
    _slugify_form_title,
)
from .frontend_helpers import _dynbg_config_from_form
from .uploads import _cleanup_retired_asset, _save_upload


@bp.route("/frontend/forms/custom/new", methods=["POST"])
@admin_required
def frontend_custom_form_new():
    """Create a CustomForm stub with placeholder title + slug and drop
    the operator straight onto its edit page. The previous variant
    asked for title + slug inline on the index — the new flow gives
    the builder a single zero-input "+ Add form" button and treats
    naming + URL as the first thing to do on the edit page, alongside
    field building.

    The stub starts disabled so the placeholder URL doesn't get
    surfaced to the public before the operator has filled in fields.
    Slug is auto-suffixed (``untitled-form``, ``untitled-form-2``, …)
    so two quick clicks don't collide on the slug uniqueness index."""
    base_slug = "untitled-form"
    slug = base_slug
    suffix = 2
    while CustomForm.query.filter_by(slug=slug).first():
        slug = f"{base_slug}-{suffix}"
        suffix += 1
    title = "Untitled form" if slug == base_slug else f"Untitled form {suffix - 1}"
    cf = CustomForm(slug=slug, title=title, enabled=False)
    db.session.add(cf)
    db.session.commit()
    return redirect(url_for("main.frontend_custom_form_edit", form_id=cf.id))


@bp.route("/frontend/forms/custom/<int:form_id>/edit", methods=["GET", "POST"])
@admin_required
def frontend_custom_form_edit(form_id):
    """A custom form's settings, in the shared form studio
    (frontend_form_studio.html): fields, page, delivery, look, sharing
    and who can see its inbox."""
    cf = db.session.get(CustomForm, form_id) or abort(404)
    if request.method == "POST":
        cf.title = (request.form.get("title") or cf.title).strip()
        new_slug = _slugify_form_title((request.form.get("slug") or cf.slug).strip().lower())
        if new_slug != cf.slug:
            # Re-run conflict guard on slug change.
            if (
                new_slug in _RESERVED_FORM_SLUGS
                or Page.query.filter_by(slug=new_slug).first()
                or CustomForm.query.filter(CustomForm.slug == new_slug, CustomForm.id != cf.id).first()
            ):
                flash(f"'{new_slug}' is taken or reserved — slug unchanged.", "danger")
            else:
                cf.slug = new_slug
        cf.description = (request.form.get("description") or "").strip() or None
        cf.recipients_csv = (request.form.get("recipients_csv") or "").strip() or None
        cf.redirect_url = (request.form.get("redirect_url") or "").strip() or None
        cf.thank_you_message = (request.form.get("thank_you_message") or "").strip() or None
        cf.enabled = request.form.get("enabled") == "1"
        # Per-form submission access for non-admin roles. Admins always
        # qualify, so they're not a checkbox option; only valid non-admin
        # roles are stored.
        if "submission_roles_present" in request.form or "submission_roles" in request.form:
            _picked = set(request.form.getlist("submission_roles"))
            _allowed = [r for r in ("editor", "intergroup_member", "viewer") if r in _picked]
            cf.submission_roles_csv = ",".join(_allowed) or None
        # Optional per-form dynamic background. Same picker macro + save
        # path the page / site surfaces use: a normalised base key plus
        # the bundled overlay/colour/knob config JSON. Tampered values
        # collapse to None via the dynbg normalisers.
        from .. import dynbg as _dynbg

        cf.bg_dynamic_key = _dynbg.normalize(request.form.get("bg_dynamic_key")) or None
        cf.bg_dynbg_config_json = _dynbg_config_from_form(request.form, "bg_dynbg_config_json")
        # Open Graph / link-preview image. Clear or replace the per-form
        # image; when unset the public page falls back to the frontend OG
        # image. Same upload + retired-asset cleanup the page editor uses.
        if request.form.get("clear_og_image") == "1":
            _old_og = cf.og_image_filename
            cf.og_image_filename = None
            _cleanup_retired_asset(_old_og)
        _og_upload = request.files.get("og_image")
        if _og_upload and _og_upload.filename:
            _old_og = cf.og_image_filename
            _stored_og, _ = _save_upload(_og_upload)
            cf.og_image_filename = _stored_og
            if _old_og and _old_og != _stored_og:
                _cleanup_retired_asset(_old_og)
        # Field builder payload — the page's JS serialises into
        # ``field_<idx>_<attr>`` inputs + a ``field_order`` index list.
        # We always rebuild blocks_json from the incoming form so an
        # empty builder cleanly clears the previous fields.
        import json as _json

        fields = _parse_form_fields(request.form)
        cf.blocks_json = _json.dumps(fields) if fields else None
        db.session.commit()
        flash("Form saved", "success")
        return redirect(url_for("main.frontend_custom_form_edit", form_id=cf.id))
    return render_template(
        "frontend_form_studio.html", site=_get_site_setting(), cf=cf, fs=_form_studio_ctx("custom", cf)
    )


# ---------------------------------------------------------------------------
# Form studio: one settings page shape for every public form
# (frontend_form_studio.html). _form_studio_ctx describes a form for it.
# ---------------------------------------------------------------------------
_BUILTIN_FORM_STUDIO = {
    "submission": dict(
        name="Announcements/Events form",
        prefix="submission_form",
        action="main.frontend_form_submission",
        public="frontend.submission_form",
        slug_field="submission_form_slug",
        default_slug="submissionform",
        enabled_field="submission_form_enabled",
        to_field="submission_to",
        submit_field="submission_form_submit_label",
        submit_default="Submit for review",
        success_field="submission_form_success_message",
        success_default="Thank you: your submission was received and will be reviewed before publishing.",
        heading_default="Submit an event or announcement",
        subheading_default="Fill out the form below and an admin will review your submission before publishing it.",
        template_anchor="submission_form",
        template_label="Submission form",
        template_name="Submission form",
        template_shared="the Story form and every custom form",
        about="Visitors send events and announcements; each waits for review on Announcements & Events.",
    ),
    "story": dict(
        name="Story form",
        prefix="story_form",
        action="main.frontend_form_story",
        public="frontend.story_submission_form",
        slug_field="story_form_slug",
        default_slug="storyform",
        enabled_field="story_form_enabled",
        to_field="story_form_to",
        submit_field="story_form_submit_label",
        submit_default="Submit your story",
        success_field="story_form_success_message",
        success_default="Thank you for sharing your story. It will be reviewed before it is published.",
        heading_default="Share your story",
        subheading_default="",
        template_anchor="submission_form",
        template_label="Submission form",
        template_name="Submission form",
        template_shared="the Announcements/Events form and every custom form",
        about="Visitors send recovery stories; each waits as a draft on Stories.",
    ),
    "contact": dict(
        name="Contact form",
        prefix="contact_form",
        action="main.frontend_form_contact",
        public="frontend.contact",
        slug_field="contact_form_slug",
        default_slug="contact",
        enabled_field="contact_form_enabled",
        to_field="contact_form_to",
        submit_field="contact_form_submit_label",
        submit_default="Send message",
        success_field="contact_form_success_message",
        success_default="Thanks: your message has been sent. We'll be in touch shortly.",
        heading_default="Get in touch",
        subheading_default="Send the public information committee a note. Replies come straight to your email.",
        template_anchor="contact",
        template_label="Contact",
        template_name="Contact",
        template_shared="",
        about="Visitors send the public information committee a message by email; each is also kept in the Contact Form inbox.",
    ),
    "recovery_contacts": dict(
        name="Recovery Contacts form",
        prefix="recovery_contacts",
        action="main.frontend_form_recovery_contacts",
        public="frontend.recovery_contacts",
        slug_field=None,
        default_slug="contactlist",
        enabled_field="recovery_contacts_enabled",
        to_field="recovery_contacts_to",
        submit_field="recovery_contacts_submit_label",
        submit_default="Add me to the list",
        success_field="recovery_contacts_success_message",
        success_default="Thanks! Your entry will show once an admin approves it.",
        heading_default="Recovery contacts",
        subheading_default="",
        template_anchor="recovery_contacts",
        template_label="Recovery Contacts",
        template_name="Recovery Contacts",
        template_shared="",
        about="A public phone and email list members add themselves to; entries show once approved on Recovery Contacts.",
    ),
}


def _picker_pages(current_id):
    """Every page for the page editor's selector: the homepage, then
    published, private and draft pages (_item_picker.html)."""
    s = _get_site_setting()
    hp = s.current_homepage_id

    def item(p):
        return {
            "href": url_for("main.frontend_page_edit", page_id=p.id),
            "label": p.title or "Untitled",
            "sub": "/" if p.id == hp else "/" + (p.slug or ""),
            "active": p.id == current_id,
            "off": False,
        }

    pages = Page.for_site(s).order_by(Page.title.asc()).all()
    rest = [p for p in pages if p.id != hp]
    return [
        ("Homepage", [item(p) for p in pages if p.id == hp]),
        ("Published", [item(p) for p in rest if p.is_published and not p.is_private]),
        ("Private", [item(p) for p in rest if p.is_published and p.is_private]),
        ("Drafts", [item(p) for p in rest if not p.is_published]),
    ]


def _picker_popups(current_id):
    """Every popup for the popup editor's selector."""
    from ..models import Popup

    return [
        (
            "",
            [
                {
                    "href": url_for("main.frontend_popup_edit", popup_id=p.id),
                    "label": p.title or "Untitled",
                    "sub": "#" + (p.name or "") + ("" if p.is_enabled else " · off"),
                    "active": p.id == current_id,
                    "off": not p.is_enabled,
                }
                for p in Popup.query.order_by(Popup.title.asc()).all()
            ],
        )
    ]


def _picker_forms(current_key):
    """Every form for a form page's selector: built in, then your own.
    ``current_key`` is a built-in key or ``custom-<id>``."""
    from ..forms_overview import form_rows

    rows = form_rows(_get_site_setting())

    def item(r):
        waiting = f" · {r['count']} {r.get('count_label') or 'new'}" if r.get("count") else ""
        return {
            "href": r["settings_url"],
            "label": r["name"],
            "sub": (r.get("public_url") or "") + ("" if r["enabled"] else " · off") + waiting,
            "active": r["key"] == current_key,
            "off": not r["enabled"],
        }

    return [
        ("Built in", [item(r) for r in rows if not r["custom"]]),
        ("Your forms", [item(r) for r in rows if r["custom"]]),
    ]


def _form_studio_ctx(key, cf=None):
    from markupsafe import escape

    from ..form_specs import SPECS, resolve_fields
    from ..forms_overview import form_rows

    s = _get_site_setting()
    rows = {r["key"]: r for r in form_rows(s)}
    if key == "custom":
        row = rows.get(f"custom-{cf.id}", {})
        fs = dict(
            key="custom",
            name=cf.title,
            prefix=None,
            is_custom=True,
            action=url_for("main.frontend_custom_form_edit", form_id=cf.id),
            public_path="/" + cf.slug,
            enabled_field="enabled",
            enabled=cf.enabled,
            to_field="recipients_csv",
            to_fallback="",
            to_note="Leave blank to only keep submissions in the inbox, with no email.",
            fields=_load_form_fields(cf),
            field_types=list(_CUSTOM_FORM_FIELD_TYPE_ORDER),
            fb_mode="custom",
            fields_note="",
            template_anchor="submission_form",
            template_label="Submission form",
            template_name="Submission form",
            template_shared="every form except Contact and Recovery Contacts",
            about="A form of your own. Its answers are kept in its inbox and, if you like, emailed.",
            inbox_url=row.get("inbox_url"),
            inbox_label="Open the inbox",
            inbox_about="Submissions to this form are kept in its own inbox, where they can be read, archived, deleted and exported.",
            count=row.get("count", 0),
            count_label="new",
            links=[],
            picker=_picker_forms(f"custom-{cf.id}"),
            delete_url=url_for("main.frontend_custom_form_delete", form_id=cf.id),
        )
        session["fe_last_form"] = f"custom-{cf.id}"
        return fs
    meta = dict(_BUILTIN_FORM_STUDIO[key])
    row = rows.get(key, {})
    fs = dict(
        meta,
        key=key,
        is_custom=False,
        action=url_for(meta["action"]),
        public_path=row.get("public_url") or ("/" + meta["default_slug"]),
        enabled=bool(getattr(s, meta["enabled_field"], False)),
        inbox_url=row.get("inbox_url"),
        count=row.get("count", 0),
        count_label=row.get("count_label", "new"),
    )
    fallback = {
        "submission": ("access_request_to", "Blank sends to the access-request address in Settings"),
        "story": (
            "submission_to",
            "Blank sends to the Announcements/Events form's addresses, then the access-request address in Settings",
        ),
        "contact": (
            "pic_email",
            "Blank sends to the public information chair's email in Settings, then the access-request address",
        ),
        "recovery_contacts": ("access_request_to", "Blank sends to the access-request address in Settings"),
    }[key]
    fb_value = (getattr(s, fallback[0], None) or "").strip()
    if key == "story" and not fb_value:
        fb_value = (s.access_request_to or "").strip()
    if key == "contact" and not fb_value:
        fb_value = (s.access_request_to or "").strip()
    fs["to_fallback"] = fb_value
    fs["to_note"] = fallback[1] + (
        f" (now <b>{escape(fb_value)}</b>)." if fb_value else ", which is empty: set one in Settings or here."
    )
    labels = {
        "submission": "Open Announcements & Events",
        "story": "Open Stories",
        "contact": "Open the Contact Form inbox",
        "recovery_contacts": "Open Recovery Contacts",
    }
    fs["inbox_label"] = labels[key]
    fs["inbox_about"] = {
        "submission": "Submissions wait under <b>Pending review</b> on Announcements &amp; Events, where they are edited and published.",
        "story": "Stories wait as drafts under <b>Pending review</b> on Stories, where they are edited and published.",
        "contact": "Every message is emailed and also kept in the Contact Form inbox, so nothing is lost to a spam folder.",
        "recovery_contacts": "New entries and changes wait for approval on the Recovery Contacts page.",
    }[key]
    if key in SPECS:
        spec = SPECS[key]
        fs["fields"] = resolve_fields(key, getattr(s, f"{meta['prefix']}_blocks_json", None))
        fs["fb_mode"] = spec["mode"]
        fs["field_types"] = spec.get("types", [])
        fs["fields_note"] = {
            "submission": "These fields are set by the form. Change what they say; the event fields show once a visitor picks Event.",
            "story": "These fields are set by the form. Change what they say, and whether an email address is required.",
            "contact": "Name, email and message are always on the form. Phone and subject can be removed, and fields you add arrive with the message.",
        }[key]
    else:
        fs["fb_mode"] = None
    # Menu links that open this form in its pop-up.
    links = []
    for ni in FrontendNavItem.query.filter_by(form_trigger=key).all():
        links.append(
            {
                "label": ni.label or ni.line1 or "Menu item",
                "where": "header menu",
                "href": url_for("main.frontend_header") + "#menu",
            }
        )
    from ..builder.megamenu import form_labels

    for ni in FrontendNavItem.query.filter_by(has_megamenu=True).all():
        for label in form_labels(ni, key):
            links.append(
                {
                    "label": label,
                    "where": "mega menu",
                    "href": url_for("main.frontend_header", item=ni.id) + "#menu",
                }
            )
    fs["links"] = links
    fs["picker"] = _picker_forms(key)
    session["fe_last_form"] = key
    return fs


@bp.route("/frontend/forms/submission", methods=["GET", "POST"])
@admin_required
def frontend_form_submission():
    """Settings page for the public Submission Form. GET renders the
    settings form; POST persists every column on SiteSetting that
    drives the form (toggle, copy, success message, allowed types,
    submit button label, recipients)."""
    s = _get_site_setting()
    if request.method == "POST":
        s.submission_form_enabled = request.form.get("submission_form_enabled") == "1"
        s.submission_to = (request.form.get("submission_to") or "").strip()[:500] or None
        s.submission_form_heading = (request.form.get("submission_form_heading") or "").strip()[:200] or None
        s.submission_form_subheading = (request.form.get("submission_form_subheading") or "").strip()[
            :500
        ] or None
        s.submission_form_modal_heading = (request.form.get("submission_form_modal_heading") or "").strip()[
            :200
        ] or None
        s.submission_form_intro = (request.form.get("submission_form_intro") or "").strip() or None
        s.submission_form_success_message = (
            request.form.get("submission_form_success_message") or ""
        ).strip()[:500] or None
        allowed = (request.form.get("submission_form_allowed_types") or "both").strip().lower()
        if allowed not in ("both", "announcements", "events"):
            allowed = "both"
        s.submission_form_allowed_types = allowed
        s.submission_form_submit_label = (request.form.get("submission_form_submit_label") or "").strip()[
            :100
        ] or None
        s.submission_form_slug = _normalise_module_form_slug(
            request.form.get("submission_form_slug"), exclude_attr="submission_form_slug"
        )
        # Field builder — same shape CustomForm uses. When the
        # admin hasn't touched the builder we leave the column NULL
        # so the public form falls back to its built-in defaults.
        import json as _json

        from ..form_specs import normalize_fields

        if "field_order" in request.form:
            s.submission_form_blocks_json = _json.dumps(
                normalize_fields("submission", _parse_form_fields(request.form))
            )
        db.session.commit()
        flash("Announcements/Events form saved", "success")
        return redirect(url_for("main.frontend_form_submission"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("submission"))


@bp.route("/frontend/forms/story", methods=["GET", "POST"])
@admin_required
def frontend_form_story():
    """Settings page for the public Story Submission Form. Mirrors
    the Submission Form settings page — toggle, recipient list, copy
    overrides, submit button label."""
    s = _get_site_setting()
    if request.method == "POST":
        s.story_form_enabled = request.form.get("story_form_enabled") == "1"
        s.story_form_to = (request.form.get("story_form_to") or "").strip()[:500] or None
        s.story_form_heading = (request.form.get("story_form_heading") or "").strip()[:200] or None
        s.story_form_subheading = (request.form.get("story_form_subheading") or "").strip()[:500] or None
        s.story_form_intro = (request.form.get("story_form_intro") or "").strip() or None
        s.story_form_success_message = (request.form.get("story_form_success_message") or "").strip()[
            :500
        ] or None
        s.story_form_submit_label = (request.form.get("story_form_submit_label") or "").strip()[:100] or None
        # The per-field wording lives in the field builder below
        # (story_form_blocks_json). The legacy story_form_*_label /
        # _placeholder / _help / _terms_* columns are read only as
        # fallbacks for installs that never saved the builder, so they
        # are left untouched here rather than blanked.
        s.story_form_slug = _normalise_module_form_slug(
            request.form.get("story_form_slug"), exclude_attr="story_form_slug"
        )
        import json as _json

        from ..form_specs import normalize_fields

        if "field_order" in request.form:
            s.story_form_blocks_json = _json.dumps(
                normalize_fields("story", _parse_form_fields(request.form))
            )
        db.session.commit()
        flash("Story form saved", "success")
        return redirect(url_for("main.frontend_form_story"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("story"))


@bp.route("/frontend/forms/contact", methods=["GET", "POST"])
@admin_required
def frontend_form_contact():
    """Settings page for the public Contact Form. GET renders the
    settings form; POST persists every column on SiteSetting that
    drives the page (toggle, recipient, copy, success message, field
    behaviour, submit-button label). Submissions themselves live on
    the dedicated Contact Form admin section so this page stays
    purely about configuration."""
    s = _get_site_setting()
    if request.method == "POST":
        s.contact_form_enabled = request.form.get("contact_form_enabled") == "1"
        s.contact_form_to = (request.form.get("contact_form_to") or "").strip()[:500] or None
        s.contact_form_success_message = (request.form.get("contact_form_success_message") or "").strip()[
            :500
        ] or None
        s.contact_form_submit_label = (request.form.get("contact_form_submit_label") or "").strip()[
            :100
        ] or None
        s.contact_form_slug = _normalise_module_form_slug(
            request.form.get("contact_form_slug"), exclude_attr="contact_form_slug"
        )
        import json as _json

        from ..form_specs import normalize_fields

        if "field_order" in request.form:
            s.contact_form_blocks_json = _json.dumps(
                normalize_fields("contact", _parse_form_fields(request.form))
            )
        # Page copy and the side panel, moved here from Page templates.
        if "contact_page_copy" in request.form:
            s.contact_form_heading = (request.form.get("contact_form_heading") or "").strip()[:200] or None
            s.contact_form_subheading = (request.form.get("contact_form_subheading") or "").strip()[
                :500
            ] or None
            s.contact_form_intro = (request.form.get("contact_form_intro") or "").strip() or None
            s.contact_form_show_pic_name = request.form.get("contact_form_show_pic_name") == "1"
            s.contact_form_show_pic_email = request.form.get("contact_form_show_pic_email") == "1"
            s.contact_form_show_pic_phone = request.form.get("contact_form_show_pic_phone") == "1"
        db.session.commit()
        flash("Contact form saved", "success")
        return redirect(url_for("main.frontend_form_contact"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("contact"))


@bp.route("/frontend/forms/recovery-contacts", methods=["GET", "POST"])
@admin_required
def frontend_form_recovery_contacts():
    """Settings page for the public Recovery Contacts form. GET renders the
    config form; POST persists the form-mechanic recovery_contacts_*
    SiteSetting columns (visibility, admin alerts + recipient, submit-button
    label, and the success message). Page look-and-feel — heading /
    subheading / intro and container width — lives on the Templates page
    (``frontend_recovery_contacts_template_save``) next to every other page
    template, so it's intentionally NOT written here (saving this form must
    not clobber those values). The entries themselves are reviewed/approved
    on the dedicated Recovery Contacts admin section
    (``main.recovery_contacts``) — this page is configuration only."""
    s = _get_site_setting()
    if request.method == "POST":
        s.recovery_contacts_enabled = request.form.get("recovery_contacts_enabled") == "1"
        s.recovery_contacts_email_alerts = request.form.get("recovery_contacts_email_alerts") == "1"
        s.recovery_contacts_removal_alerts = request.form.get("recovery_contacts_removal_alerts") == "1"
        s.recovery_contacts_to = (request.form.get("recovery_contacts_to") or "").strip()[:500] or None
        s.recovery_contacts_submit_label = (request.form.get("recovery_contacts_submit_label") or "").strip()[
            :100
        ] or None
        s.recovery_contacts_success_message = (
            request.form.get("recovery_contacts_success_message") or ""
        ).strip()[:500] or None
        # Page copy, moved here from Page templates.
        if "rc_page_copy" in request.form:
            s.recovery_contacts_heading = (request.form.get("recovery_contacts_heading") or "").strip()[
                :200
            ] or None
            s.recovery_contacts_subheading = (request.form.get("recovery_contacts_subheading") or "").strip()[
                :500
            ] or None
            s.recovery_contacts_intro = (request.form.get("recovery_contacts_intro") or "").strip() or None
        db.session.commit()
        flash("Recovery Contacts form saved", "success")
        return redirect(url_for("main.frontend_form_recovery_contacts"))
    return render_template("frontend_form_studio.html", site=s, fs=_form_studio_ctx("recovery_contacts"))


@bp.route("/frontend/contact-template/save", methods=["POST"])
@admin_required
def frontend_contact_template_save():
    """Persist the page-level configuration for the public /contact
    page: heading / subheading / Markdown intro plus the per-channel
    PIC visibility toggles. The Forms admin handles form-mechanic
    settings (recipient, fields, success message, bot protection);
    this surface is purely about how the page looks and which PIC
    channels appear in the side panel."""
    s = _get_site_setting()
    # The page copy and side panel are edited with the form now (Forms →
    # Contact form); older posts that still carry them are honored.
    if "contact_form_heading" in request.form:
        s.contact_form_heading = (request.form.get("contact_form_heading") or "").strip()[:200] or None
        s.contact_form_subheading = (request.form.get("contact_form_subheading") or "").strip()[:500] or None
        s.contact_form_intro = (request.form.get("contact_form_intro") or "").strip() or None
        s.contact_form_show_pic_name = request.form.get("contact_form_show_pic_name") == "1"
        s.contact_form_show_pic_email = request.form.get("contact_form_show_pic_email") == "1"
        s.contact_form_show_pic_phone = request.form.get("contact_form_show_pic_phone") == "1"
    # Container-width controls — mirror the events/announcements/stories
    # list endpoints. Width mode falls through to the model default on
    # an out-of-range value rather than blanking it; numeric inputs
    # clamp to the schema bounds.
    width = (request.form.get("contact_form_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.contact_form_width_mode = width
    if "contact_form_max_width" in request.form:
        try:
            max_w = int(request.form.get("contact_form_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.contact_form_max_width = max(640, min(2400, max_w))
    if "contact_form_padding_pct" in request.form:
        try:
            pad = int(request.form.get("contact_form_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.contact_form_padding_pct = max(0, min(20, pad))
    db.session.commit()
    flash("Contact page saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))


@bp.route("/frontend/recovery-contacts-template/save", methods=["POST"])
@admin_required
def frontend_recovery_contacts_template_save():
    """Persist the page-level look-and-feel for the public Recovery
    Contacts page (/contactlist): heading / subheading / Markdown intro
    plus the container-width controls. Mirrors
    ``frontend_contact_template_save`` — the Forms admin keeps the
    form-mechanic settings (visibility, alerts, recipient, submit label,
    success message, bot protection); this surface is purely about how
    the page looks, so it lives next to every other page template."""
    s = _get_site_setting()
    if "recovery_contacts_heading" in request.form:
        s.recovery_contacts_heading = (request.form.get("recovery_contacts_heading") or "").strip()[
            :200
        ] or None
        s.recovery_contacts_subheading = (request.form.get("recovery_contacts_subheading") or "").strip()[
            :500
        ] or None
        s.recovery_contacts_intro = (request.form.get("recovery_contacts_intro") or "").strip() or None
    # Container-width controls — same shape/bounds as the contact +
    # list endpoints. Width mode falls through to the model default on
    # an out-of-range value; numeric inputs clamp to the schema bounds.
    width = (request.form.get("recovery_contacts_width_mode") or "").strip()
    if width in _WIDTH_MODES:
        s.recovery_contacts_width_mode = width
    if "recovery_contacts_max_width" in request.form:
        try:
            max_w = int(request.form.get("recovery_contacts_max_width") or 1160)
        except ValueError:
            max_w = 1160
        s.recovery_contacts_max_width = max(640, min(2400, max_w))
    if "recovery_contacts_padding_pct" in request.form:
        try:
            pad = int(request.form.get("recovery_contacts_padding_pct") or 5)
        except ValueError:
            pad = 5
        s.recovery_contacts_padding_pct = max(0, min(20, pad))
    db.session.commit()
    flash("Recovery Contacts page saved", "success")
    return redirect(_safe_referrer() or url_for("main.frontend_templates"))
