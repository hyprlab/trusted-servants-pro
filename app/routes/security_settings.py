# SPDX-License-Identifier: AGPL-3.0-or-later
"""Sign-in and mail settings: the login page, Turnstile, two-factor
sign-in, email, reply signature, time zone, alerts and the mail tests."""

import os
from datetime import datetime

from flask import abort, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required

from .. import imgcache
from ..auth import setup_secret
from ..crypto import encrypt
from ..models import SiteSetting, User, db
from .core import _get_site_setting, _safe_referrer, admin_required, bp
from .frontend_helpers import _dynbg_config_from_form
from .hooks import ALERT_PLACES, ALERT_TONES
from .uploads import _picked_image_filename, _save_upload

# --- Login appearance ---


def _save_login_image(site):
    """Keep the posted background picture: an upload, one chosen from the File
    Browser, or none any more. The one before stays in the File Browser."""
    upload = request.files.get("login_bg_image")
    if upload and upload.filename:
        if os.path.splitext(upload.filename)[1].lower() not in imgcache.IMAGE_EXTENSIONS:
            abort(400, description="Choose an image file.")
        site.login_bg_image_filename = _save_upload(upload)[0]
    elif request.form.get("login_bg_image_clear") == "1":
        site.login_bg_image_filename = None
    else:
        site.login_bg_image_filename = (
            _picked_image_filename("login_bg_image_id") or site.login_bg_image_filename
        )


@bp.route("/settings/login-appearance-save", methods=["POST"])
@admin_required
def login_appearance_save():
    """Settings > Login Screen. Every background type keeps
    its own settings, so all of them are saved whichever is chosen."""
    import json as _json

    from .. import dynbg as _dynbg
    from .. import login_bg as lb

    s = _get_site_setting()
    f = request.form
    mode = f.get("login_bg_mode")
    if mode in lb.MODES:
        s.login_bg_mode = mode
    _save_login_image(s)
    s.login_bg_color = lb.hex_or_none(f.get("login_bg_color")) or s.login_bg_color
    s.login_bg_gradient_json = _json.dumps(
        lb.normalize_gradient(
            {
                "type": f.get("login_grad_type"),
                "angle": f.get("login_grad_angle"),
                "pos": f.get("login_grad_pos"),
                "shape": f.get("login_grad_shape"),
                "repeat": f.get("login_grad_repeat") == "1",
                "band": f.get("login_grad_band"),
                "colors": f.getlist("login_grad_color"),
            }
        )
    )
    s.login_bg_dynamic_key = _dynbg.normalize(f.get("login_bg_dynamic_key")) or None
    s.login_bg_dynbg_config_json = _dynbg_config_from_form(f, "login_bg_dynbg_config_json")
    adapt = f.get("login_logo_adapt")
    s.login_logo_adapt = adapt if adapt in lb.LOGO_ADAPT else "off"
    transition = f.get("login_transition")
    if transition in lb.TRANSITIONS:
        s.login_transition_enabled = transition != "off"
        s.login_transition = transition if transition != "off" else s.login_transition
    db.session.commit()
    if request.headers.get("X-Requested-With") == "fetch":
        return jsonify(ok=True, image=lb.image_url(lb.image_file(s)))
    flash("Login appearance updated", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


# --- Turnstile (login bot protection) ---


@bp.route("/settings/turnstile-save", methods=["POST"])
@admin_required
def turnstile_save():
    s = _get_site_setting()
    s.turnstile_site_key = (request.form.get("turnstile_site_key") or "").strip() or None
    new_secret = request.form.get("turnstile_secret_key") or ""
    if request.form.get("turnstile_secret_clear") == "1":
        s.turnstile_secret_key_enc = None
    elif new_secret.strip():
        s.turnstile_secret_key_enc = encrypt(new_secret.strip())
    wants_enabled = request.form.get("turnstile_enabled") == "1"
    if wants_enabled and (not s.turnstile_site_key or not s.turnstile_secret_key_enc):
        s.turnstile_enabled = False
        db.session.commit()
        flash("Turnstile not enabled: site key and secret key are both required", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s.turnstile_enabled = wants_enabled
    db.session.commit()
    flash("Login bot protection saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


# --- Multi-factor authentication (TOTP) -------------------------------------
# Self-enrolment for the signed-in admin. Three steps:
#   begin  → mint a provisional secret (held in the session, not the DB) and
#            return the QR + manual key for the authenticator app. To replace
#            the authenticator of an account that has one, it takes the
#            password first; the old one works until the new one is confirmed.
#   enable → confirm the app is producing valid codes, then persist the
#            encrypted secret + freshly minted recovery codes.
#   disable / regen-recovery → re-authenticate with the account password
#            before mutating an already-active second factor.
# All four are admin-only and operate strictly on current_user — an admin
# can never read or change another account's MFA here.


def _setup_key():
    """Which secret in the session is this account's to confirm."""
    return setup_secret.REPLACEMENT if current_user.mfa_enabled else setup_secret.SETTINGS


def _mfa_issuer():
    s = SiteSetting.query.first()
    name = ((s.smtp_from_name if s else None) or "Trusted Servants Pro").strip()
    return name or "Trusted Servants Pro"


@bp.route("/settings/mfa/begin", methods=["POST"])
@login_required
def mfa_begin():
    """Mint a provisional TOTP secret for enrolment and return its QR +
    manual key. The secret lives in the session only until /mfa/enable
    confirms it — abandoning setup never touches the stored credential."""
    from .. import totp

    if current_user.mfa_enabled and not current_user.check_password(request.form.get("password")):
        return jsonify(ok=False, error="Password incorrect."), 400
    secret = totp.generate_secret()
    setup_secret.hold(_setup_key(), secret)
    uri = totp.provisioning_uri(secret, current_user.email, _mfa_issuer())
    return jsonify(ok=True, secret=secret, otpauth_uri=uri, qr=totp.qr_data_uri(uri))


@bp.route("/settings/mfa/enable", methods=["POST"])
@login_required
def mfa_enable():
    """Confirm the provisional secret with a live code, then turn MFA on
    and hand back one-time recovery codes (shown to the admin exactly
    once — only their hashes are stored)."""
    from .. import totp

    key = _setup_key()
    secret = setup_secret.held(key)
    if not secret:
        return jsonify(ok=False, error="Setup expired — start again."), 400
    code = (request.form.get("code") or "").strip()
    if not totp.verify(secret, code):
        return jsonify(ok=False, error="That code didn't match. Check the app and try again."), 400
    user = db.session.get(User, current_user.id)
    replaced = user.mfa_enabled
    recovery = user.enroll_mfa(secret)
    db.session.commit()
    setup_secret.drop(key)
    from .. import activity

    if replaced:
        activity.log("mfa.replace", user=user, summary="Set up a new authenticator for two-factor sign-in")
    else:
        activity.log("mfa.enable", user=user, summary="Enabled two-factor authentication")
    return jsonify(ok=True, recovery_codes=recovery)


@bp.route("/settings/mfa/disable", methods=["POST"])
@login_required
def mfa_disable():
    """Turn MFA off. Re-authenticates with the account password first so a
    walked-up-to, already-unlocked session can't silently strip the second
    factor — and so it works even if the authenticator device is lost."""
    user = db.session.get(User, current_user.id)
    if user.is_admin():
        return jsonify(
            ok=False,
            error="Two-factor authentication is required for admin accounts and can't be turned off.",
        ), 400
    if not (user.mfa_required or user.mfa_enabled):
        return jsonify(ok=False, error="Two-factor authentication isn't enabled."), 400
    password = request.form.get("password") or ""
    if not user.check_password(password):
        return jsonify(ok=False, error="Password incorrect."), 400
    user.clear_mfa()
    db.session.commit()
    from .. import activity

    activity.log("mfa.disable", user=user, summary="Disabled two-factor authentication")
    return jsonify(ok=True)


@bp.route("/settings/mfa/regenerate-recovery", methods=["POST"])
@login_required
def mfa_regenerate_recovery():
    """Issue a fresh set of recovery codes (invalidating the old set).
    Password-gated, mirroring disable."""
    user = db.session.get(User, current_user.id)
    if not user.mfa_enabled:
        return jsonify(ok=False, error="Two-factor authentication isn't enabled."), 400
    password = request.form.get("password") or ""
    if not user.check_password(password):
        return jsonify(ok=False, error="Password incorrect."), 400
    recovery = user.new_recovery_codes()
    db.session.commit()
    from .. import activity

    activity.log("mfa.recovery.regenerate", user=user, summary="Regenerated MFA recovery codes")
    return jsonify(ok=True, recovery_codes=recovery)


# --- Email / SMTP settings ---


@bp.route("/settings/email-save", methods=["POST"])
@admin_required
def email_save():
    s = _get_site_setting()
    s.smtp_host = (request.form.get("smtp_host") or "").strip() or None
    raw_port = (request.form.get("smtp_port") or "").strip()
    try:
        s.smtp_port = int(raw_port) if raw_port else None
    except ValueError:
        flash("SMTP port must be a number", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s.smtp_username = (request.form.get("smtp_username") or "").strip() or None
    new_pw = request.form.get("smtp_password") or ""
    if request.form.get("smtp_password_clear") == "1":
        s.smtp_password_enc = None
    elif new_pw:
        s.smtp_password_enc = encrypt(new_pw)
    s.smtp_from_email = (request.form.get("smtp_from_email") or "").strip() or None
    s.smtp_from_name = (request.form.get("smtp_from_name") or "").strip() or None
    sec = (request.form.get("smtp_security") or "starttls").strip()
    s.smtp_security = sec if sec in ("none", "starttls", "ssl") else "starttls"
    # Transport selection + API-relay credentials.
    transport = (request.form.get("mail_transport") or "smtp").strip()
    s.mail_transport = transport if transport in ("smtp", "relay") else "smtp"
    old_relay_url = s.relay_url
    s.relay_url = (request.form.get("relay_url") or "").strip() or None
    new_key = request.form.get("relay_api_key") or ""
    relay_creds_changed = s.relay_url != old_relay_url
    if request.form.get("relay_api_key_clear") == "1":
        s.relay_api_key_enc = None
        relay_creds_changed = True
    elif new_key:
        s.relay_api_key_enc = encrypt(new_key)
        relay_creds_changed = True
    # A saved URL/key change invalidates the last connection-test result
    # — the pill shouldn't keep claiming "Connected" against credentials
    # that no longer apply. The Email tab re-probes on open to refill it.
    if relay_creds_changed:
        s.relay_status = None
        s.relay_status_detail = None
        s.relay_checked_at = None
    db.session.commit()
    flash("Email settings saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/reply-signature", methods=["POST"])
@admin_required
def reply_signature_save():
    """The signed-in admin's signature for replies to contact messages."""
    sig = (request.form.get("reply_signature") or "").replace("\r\n", "\n").strip()[:2000]
    current_user.reply_signature = sig or None
    db.session.commit()
    flash("Reply signature saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/timezone-save", methods=["POST"])
@admin_required
def timezone_save():
    try:
        from zoneinfo import available_timezones
    except ImportError:
        flash("Timezone support requires Python 3.9+", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    raw = (request.form.get("timezone") or "").strip()
    if not raw or raw not in available_timezones():
        flash("Pick a valid timezone", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    s = _get_site_setting()
    s.timezone = raw
    db.session.commit()
    flash("Timezone saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/alert-save", methods=["POST"])
@admin_required
def alert_save():
    """Settings > Alert bar. The version goes up when the message or the
    details change or the bar is turned on again, so people who closed
    the old one see the new one."""
    s = _get_site_setting()
    f = request.form
    enabled = f.get("alert_enabled") == "1"
    message = (f.get("alert_message") or "").strip()[:2000] or None
    details = (f.get("alert_details") or "").strip()[:20000] or None
    if (
        (message or "") != (s.alert_message or "")
        or (details or "") != (s.alert_details or "")
        or (enabled and not s.alert_enabled)
    ):
        s.alert_version = (s.alert_version or 0) + 1
    # Posted: what the admin typed, if they changed it; otherwise now, when
    # the message changes or the bar is turned on (or it was never set).
    posted_raw = (f.get("alert_posted_at") or "").strip()
    before = s.alert_posted_at.strftime("%Y-%m-%dT%H:%M") if s.alert_posted_at else ""
    if posted_raw and posted_raw != before:
        try:
            s.alert_posted_at = datetime.strptime(posted_raw, "%Y-%m-%dT%H:%M")
        except ValueError:
            pass
    elif (
        (message or "") != (s.alert_message or "")
        or (enabled and not s.alert_enabled)
        or not s.alert_posted_at
    ):
        from ..timezone import now_local_naive

        s.alert_posted_at = (
            now_local_naive(s).replace(second=0, microsecond=0) if message else s.alert_posted_at
        )
    s.alert_show_posted = f.get("alert_show_posted") == "1"
    s.alert_details = details
    s.alert_details_enabled = f.get("alert_details_enabled") == "1"
    s.alert_title = (f.get("alert_title") or "").strip()[:200] or None
    s.alert_enabled = enabled
    s.alert_message = message
    tone = f.get("alert_tone") or "info"
    s.alert_tone = tone if tone in dict((k, 1) for k, _l, _i in ALERT_TONES) else "info"
    keys = [k for k, _l, _h in ALERT_PLACES]
    s.alert_places = ",".join(k for k in keys if k in f.getlist("alert_places"))
    s.alert_dismissible = f.get("alert_dismissible") == "1"
    until = (f.get("alert_until") or "").strip()
    try:
        s.alert_until = datetime.strptime(until, "%Y-%m-%dT%H:%M") if until else None
    except ValueError:
        s.alert_until = None
    db.session.commit()
    if enabled and not message:
        flash("Alert bar saved; it shows once it has a message", "warning")
    elif enabled and not s.alert_places:
        flash("Alert bar saved; pick where it shows", "warning")
    else:
        flash("Alert bar saved", "success")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/email-test", methods=["POST"])
@admin_required
def email_test():
    """Send a test email using the persisted SMTP settings. Returns
    JSON when called via XHR (X-Requested-With) so the settings modal
    can surface the actual SMTP outcome — success, recipient address,
    or the underlying SMTP error — instead of the modal's generic
    'Saved' toast that hides whether the message actually went out.

    Falls back to the legacy flash + redirect flow for non-XHR
    callers (e.g. a no-JS submit) so the page always communicates
    the outcome somehow."""
    from ..frontend import _render_branded_email
    from ..mail import _recipients, send_mail

    s = _get_site_setting()
    wants_json = request.headers.get("X-Requested-With", "").lower() in ("fetch", "xmlhttprequest")
    to_raw = (request.form.get("to") or "").strip() or s.smtp_from_email
    recipients = _recipients(to_raw)
    if not recipients:
        if wants_json:
            return jsonify(ok=False, message="Provide a test recipient"), 200
        flash("Provide a test recipient", "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    relay_mode = (s.mail_transport or "smtp") == "relay"
    if not s.mail_ready():
        if relay_mode:
            msg = (
                "API relay isn't configured yet. Enter the relay URL, "
                "API key, and From-email above, click Save, then run the test."
            )
        else:
            msg = (
                "SMTP isn't configured yet. Enter SMTP host, port, security, "
                "and From-email above, click Save, then run the test."
            )
        if wants_json:
            return jsonify(ok=False, message=msg), 200
        flash(msg, "danger")
        return redirect(_safe_referrer() or url_for("main.index"))
    transport_label = "the API relay" if relay_mode else "SMTP"
    subject = "Trusted Servants Pro test email"
    text = (
        f"This is a test message from Trusted Servants Pro. "
        f"Outgoing email via {transport_label} is configured correctly."
    )
    ok, err = send_mail(
        s, recipients, subject, text, body_html=_render_branded_email(s, title=subject, intro=text)
    )
    if ok:
        msg = f"Test email sent to {', '.join(recipients)}"
        if wants_json:
            return jsonify(ok=True, message=msg), 200
        flash(msg, "success")
    else:
        msg = f"Send failed: {err}"
        if wants_json:
            return jsonify(ok=False, message=msg), 200
        flash(msg, "danger")
    return redirect(_safe_referrer() or url_for("main.index"))


@bp.route("/settings/relay-test", methods=["POST"])
@admin_required
def relay_test():
    """Probe the email relay (Bearer-auth GET /api/health) to confirm
    its URL is reachable and the API key is valid — without sending any
    mail. Always returns JSON ``{ok, message, configured}``.

    Tests the URL/key typed into the form when present, so an admin can
    check the connection *before* committing the settings; an empty API
    key field (its on-load state, since the key is write-only) falls
    back to the stored key, so an unchanged relay can be re-tested too.
    The outcome is persisted on SiteSetting so the Email tab can render
    the status pill on its next open."""
    from ..crypto import decrypt
    from ..mail import relay_health

    s = _get_site_setting()
    url = (request.form.get("relay_url") or "").strip() or (s.relay_url or "")
    typed_key = request.form.get("relay_api_key") or ""
    key = typed_key or (decrypt(s.relay_api_key_enc) if s.relay_api_key_enc else "")
    ok, detail, configured = relay_health(url, key)
    s.relay_status = "ok" if ok else "fail"
    s.relay_status_detail = (detail or "")[:500]
    s.relay_checked_at = datetime.utcnow()
    db.session.commit()
    return jsonify(
        ok=ok, message=detail, configured=configured, checked_at=s.relay_checked_at.isoformat()
    ), 200
