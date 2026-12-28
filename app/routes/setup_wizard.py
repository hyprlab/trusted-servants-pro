# SPDX-License-Identifier: AGPL-3.0-or-later
"""The first-run setup wizard."""

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.security import check_password_hash, generate_password_hash

from ..crypto import encrypt
from ..models import db
from .core import _get_site_setting, bp
from .uploads import _delete_upload, _save_upload

# --- First-run setup wizard ---

WIZARD_STEPS = [
    {
        "n": 1,
        "key": "password",
        "title": "Set a strong admin password",
        "desc": "Before anything else, replace the seeded admin password. This is the only required step.",
    },
    {
        "n": 2,
        "key": "smtp",
        "title": "Email (SMTP)",
        "desc": "Sends the codes and links groups sign up with. Without it, sign-up stays closed and you add groups yourself.",
    },
    {
        "n": 3,
        "key": "theme",
        "title": "Light or dark",
        "desc": "How TS Pro admin looks for your account. Follow system matches your device. You can change it later in Settings → Appearance.",
    },
    {
        "n": 4,
        "key": "branding",
        "title": "Branding",
        "desc": "Your logo at the top of the sidebar. The website has its own, under Design & branding.",
    },
    {
        "n": 5,
        "key": "turnstile",
        "title": "Login bot protection",
        "desc": "Optional Cloudflare Turnstile challenge on the login screen.",
    },
]
WIZARD_TOTAL = len(WIZARD_STEPS)


def _validate_password_strength(pw, user):
    if len(pw) < 12:
        return "Password must be at least 12 characters long."
    categories = sum(
        [
            any(c.islower() for c in pw),
            any(c.isupper() for c in pw),
            any(c.isdigit() for c in pw),
            any((not c.isalnum()) and (not c.isspace()) for c in pw),
        ]
    )
    if categories < 3:
        return "Include at least 3 of: lowercase letters, uppercase letters, numbers, symbols."
    if pw.lower() in {"admin", "password", "administrator", "changeme", "welcome", "trustedservants"}:
        return "That password is too common — please choose something harder to guess."
    if user and user.password_hash and check_password_hash(user.password_hash, pw):
        return "Please choose a password different from your current one."
    return None


# ———— What each step saves. Each returns what is wrong, or None. ————


def _posted(name):
    return (request.form.get(name) or "").strip()


def _save_password(_site):
    password = request.form.get("password", "")
    wrong = _validate_password_strength(password, current_user)
    if not wrong and password != request.form.get("password_confirm", ""):
        wrong = "Passwords do not match."
    if not wrong:
        current_user.password_hash = generate_password_hash(password)
    return wrong


def _save_smtp(site):
    port = _posted("smtp_port")
    if port and not port.isdecimal():
        return "SMTP port must be a number."
    site.smtp_port = int(port) if port else None
    for name in ("smtp_host", "smtp_username", "smtp_from_email", "smtp_from_name"):
        setattr(site, name, _posted(name) or None)
    if _posted("smtp_password"):
        site.smtp_password_enc = encrypt(_posted("smtp_password"))
    security = _posted("smtp_security")
    site.smtp_security = security if security in ("none", "starttls", "ssl") else "starttls"
    return None


def _save_branding(site):
    uploaded = request.files.get("footer_logo")
    if uploaded and uploaded.filename:
        old = site.footer_logo_filename
        site.footer_logo_filename, _ = _save_upload(uploaded)
        if old and old != site.footer_logo_filename:
            _delete_upload(old)
    width = _posted("footer_logo_width")
    if width.isdecimal() and 16 <= int(width) <= 200:
        site.footer_logo_width = int(width)
    site.footer_logo_url = _posted("footer_logo_url") or None


def _save_turnstile(site):
    site.turnstile_site_key = _posted("turnstile_site_key") or None
    if _posted("turnstile_secret_key"):
        site.turnstile_secret_key_enc = encrypt(_posted("turnstile_secret_key"))
    has_keys = site.turnstile_site_key and site.turnstile_secret_key_enc
    site.turnstile_enabled = bool(request.form.get("turnstile_enabled") == "1" and has_keys)


_SAVE = {
    "password": _save_password,
    "smtp": _save_smtp,
    # The browser saved the choice to the account as it was picked.
    "theme": lambda site: None,
    "branding": _save_branding,
    "turnstile": _save_turnstile,
}


def _wizard_guard():
    """Return a redirect response if the caller cannot enter the wizard, else None."""
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    return None


def _wizard_advance(step):
    if step >= WIZARD_TOTAL:
        site = _get_site_setting()
        site.setup_complete = True
        db.session.commit()
        flash("Setup complete. This is your marathon website.", "success")
        return redirect(url_for("main.index"))
    return redirect(url_for("main.setup_step", step=step + 1))


@bp.route("/setup")
@login_required
def setup():
    guard = _wizard_guard()
    if guard:
        return guard
    site = _get_site_setting()
    if site.setup_complete:
        return redirect(url_for("main.index"))
    return redirect(url_for("main.setup_step", step=1))


@bp.route("/setup/<int:step>", methods=["GET", "POST"])
@login_required
def setup_step(step):
    guard = _wizard_guard()
    if guard:
        return guard
    site = _get_site_setting()
    if site.setup_complete:
        return redirect(url_for("main.index"))
    if step < 1 or step > WIZARD_TOTAL:
        return redirect(url_for("main.setup_step", step=1))

    meta, error = WIZARD_STEPS[step - 1], None
    if request.method == "POST":
        # The password is required: skipping it is not allowed.
        if step > 1 and request.form.get("skip") == "1":
            return _wizard_advance(step)
        error = _SAVE[meta["key"]](site)
        if not error:
            db.session.commit()
            return _wizard_advance(step)

    return render_template(
        "setup.html",
        step=step,
        total=WIZARD_TOTAL,
        steps=WIZARD_STEPS,
        step_title=meta["title"],
        step_desc=meta["desc"],
        step_key=meta["key"],
        error=error,
    )
