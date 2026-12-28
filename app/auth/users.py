# SPDX-License-Identifier: AGPL-3.0-or-later
"""User management for admins: the Users panel, creating, editing and
deleting accounts, and the welcome email a new account gets."""

from datetime import datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from ..models import ROLES, PasswordResetToken, SiteSetting, User, db
from .blueprint import bp
from .lockout import user_is_locked, user_lockout_expires_in
from .policy import (
    PASSWORD_GEN_ALPHABET,
    PASSWORD_GEN_DEFAULT_LENGTH,
    PASSWORD_GEN_LENGTHS,
    PASSWORD_MIN_LENGTH,
    PASSWORD_SYMBOLS,
    ROLE_LABELS,
    ROLE_PERMISSIONS,
    is_email_username,
    validate_password_policy,
)


def _send_welcome_email(user, plaintext_password, *, reason="created"):
    """Send a user their login credentials + a plain-English breakdown of
    what their role can do. ``reason`` frames *why* they're getting the
    email — ``"created"`` (new account) or ``"reset"`` (an admin reset
    their password). The credential/role content is identical either way;
    only the subject, header, and intro line change so a password reset
    doesn't read as a brand-new welcome. Returns ``(ok, err)`` matching
    the ``mail.send_mail`` contract; silently no-ops (with an informative
    reason) when SMTP isn't configured or the user has no email on file."""
    from ..mail import send_mail

    site = SiteSetting.query.first()
    if not site or not site.smtp_host or not site.smtp_from_email:
        return False, "SMTP is not configured"
    if not user.email:
        return False, "User has no email address"

    role_label = ROLE_LABELS.get(user.role, user.role)
    perms = ROLE_PERMISSIONS.get(user.role, [])
    portal_name = (site.smtp_from_name or "Trusted Servants Pro").strip() or "Trusted Servants Pro"
    is_reset = reason == "reset"
    # Subject + framing differ by reason; the credential block below is
    # shared so the recipient sees the same details regardless.
    if is_reset:
        subject = f"Your {portal_name} password has been reset"
        text_intro = (
            f"An administrator has reset your password on {portal_name}. "
            f"Use the updated sign-in details below."
        )
        html_title = f"Your {portal_name} password was reset"
        html_intro = (
            f"Hello {user.username}, an administrator has reset your password "
            f"on {portal_name}. Use the updated details below to sign in."
        )
    else:
        subject = f"Your {portal_name} account"
        text_intro = f"An account has been created for you on {portal_name}."
        html_title = f"Your {portal_name} account"
        html_intro = (
            f"Hello {user.username}, an account has been created for you on "
            f"{portal_name}. Use the details below to sign in."
        )
    # Prefer the admin-configured canonical URL so the email body never
    # surfaces a Docker bridge IP / internal hostname. Falls back to the
    # request-context URL builder when no override is set.
    from ..routes import _public_url_for

    login_url = _public_url_for("auth.login")

    lines = [
        f"Hello {user.username},",
        "",
        text_intro,
        "",
        "Your sign-in details:",
        f"  Username: {user.username}",
        f"  Email:    {user.email}",
        f"  Password: {plaintext_password}",
        f"  Role:     {role_label}",
        "",
        f"Sign in at: {login_url}",
        "",
        f"What your {role_label} role can do:",
    ]
    for p in perms:
        lines.append(f"  • {p}")
    lines += [
        "",
        "If you did not expect this email, please ignore it or let an administrator know.",
        "",
        "— Trusted Servants Pro",
    ]
    body = "\n".join(lines)
    from ..frontend import _branded_field, _render_branded_email

    body_html = _render_branded_email(
        site,
        title=html_title,
        intro=html_intro,
        fields=[
            _branded_field("Username", user.username),
            _branded_field("Email", user.email, "email"),
            _branded_field("Password", plaintext_password),
            _branded_field("Role", role_label),
            _branded_field(
                f"What your {role_label} role can do", "\n".join(f"• {p}" for p in perms) if perms else None
            ),
        ],
        cta_url=login_url,
        cta_label="Sign in",
        meta_text="If you did not expect this email, please ignore it or let an administrator know.",
    )
    return send_mail(site, user.email, subject, body, body_html=body_html)


@bp.route("/users")
@login_required
def users():
    if not current_user.is_admin():
        flash("Admins only", "danger")
        return redirect(url_for("main.index"))
    user_list = User.query.order_by(User.username).all()
    # Every screen is for admins, so that is the role to give. An account that
    # came with another one keeps it until it is changed.
    offered = [r for r in ROLES if r == "admin" or any(u.role == r for u in user_list)]
    lockouts = {u.id: user_lockout_expires_in(u.username) for u in user_list if user_is_locked(u.username)}
    return render_template(
        "users.html",
        users=user_list,
        roles=offered,
        role_labels=ROLE_LABELS,
        lockouts=lockouts,
        pw_min_length=PASSWORD_MIN_LENGTH,
        pw_symbols=PASSWORD_SYMBOLS,
        pw_gen_lengths=PASSWORD_GEN_LENGTHS,
        pw_gen_default=PASSWORD_GEN_DEFAULT_LENGTH,
        pw_gen_alphabet_size=len(PASSWORD_GEN_ALPHABET),
    )


def _close_access_request(raw_rid, user):
    """Mark an access request handled + archived after its account is
    created. ``raw_rid`` is the form-supplied id (may be blank/garbage);
    a missing or already-archived row is a silent no-op so manual user
    creation is unaffected. Returns the archived request id on success
    (so the caller can tell the Access Requests page to drop the row),
    else ``None``."""
    try:
        rid = int(raw_rid)
    except (TypeError, ValueError):
        return None
    from ..models import AccessRequest

    r = db.session.get(AccessRequest, rid)
    if not r or r.is_archived:
        return None
    r.status = "handled"
    r.handled_at = datetime.utcnow()
    r.is_archived = True
    r.archived_at = datetime.utcnow()
    db.session.commit()
    from .. import activity

    activity.log(
        "access_request.archive",
        entity_type="access_request",
        entity_id=r.id,
        summary=f"Archived request from {r.name} <{r.email}> (created user {user.username})",
    )
    return r.id


def add_user_to_email_list(u):
    """Put a portal user on the Trusted Servants Email List: a new entry
    with their name (or username), email and phone, or, when an entry
    without an account already has their email, that entry linked to
    them. Does nothing if they're already on it. The caller commits.
    Returns "added", "linked" or None."""
    from ..models import TrustedServantSubscriber

    if not u.email or u.trusted_servant_subscription is not None:
        return None
    sub = TrustedServantSubscriber.query.filter(
        func.lower(TrustedServantSubscriber.email) == u.email.lower()
    ).first()
    if sub is None:
        db.session.add(
            TrustedServantSubscriber(
                user_id=u.id,
                name=(u.name or u.username)[:120],
                email=u.email[:255],
                phone=(u.phone or "")[:64] or None,
            )
        )
        return "added"
    if sub.user_id is None:
        sub.user_id = u.id
        return "linked"
    return None


def _back_to_new_user(username, email, name, phone, role):
    """Back to Users with the Add user page open again and filled in as it
    was posted (all but the password), after a create that failed."""
    args = {
        "new": 1,
        "prefill_username": username,
        "prefill_email": email,
        "prefill_name": name or "",
        "prefill_phone": phone or "",
        "prefill_role": role,
    }
    rid = request.form.get("access_request_id")
    if rid:
        args["prefill_rid"] = rid
    if request.form.get("embed") == "1":
        args["embed"] = 1
    return redirect(url_for("auth.users", **args))


@bp.route("/users/create", methods=["POST"])
@login_required
def users_create():
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    email = request.form["email"].strip()
    # The username is an email address; left blank, it's the account's email.
    username = request.form.get("username", "").strip() or email
    password = request.form["password"]
    name = (request.form.get("name") or "").strip()[:120] or None
    phone = (request.form.get("phone") or "").strip() or None
    role = "admin"
    if not is_email_username(username):
        flash("The username must be an email address.", "danger")
        return _back_to_new_user(username, email, name, phone, role)
    if User.query.filter(
        (func.lower(User.username) == username.lower()) | (func.lower(User.email) == email.lower())
    ).first():
        flash("Username or email already exists", "danger")
        return _back_to_new_user(username, email, name, phone, role)
    # Same policy the reset flows enforce — an admin typing a throwaway
    # "abc123" here would otherwise mint the one weak account in the DB.
    ok, errors = validate_password_policy(password, username=username, email=email)
    if not ok:
        flash("Password doesn't meet the policy: " + " ".join(errors), "danger")
        return _back_to_new_user(username, email, name, phone, role)
    u = User(
        username=username,
        email=email,
        name=name,
        phone=phone,
        password_hash=generate_password_hash(password),
        role=role,
    )
    # Admin accounts require 2FA — enrolment happens via the one-time
    # wizard at first login, which admins cannot skip. Other roles default
    # off; an admin can flip the per-row switch in the Users tab for them.
    u.mfa_required = role == "admin"
    db.session.add(u)
    db.session.commit()
    from .. import activity

    activity.log(
        "user.create", entity_type="user", entity_id=u.id, summary=f"Created user {username} ({role})"
    )
    flash(f"User {username} created", "success")

    # When this account was created straight from an Access Request (the
    # Create User button forwards the row id as ``access_request_id``),
    # close that request out automatically: mark it handled and archive
    # it so it drops off the active list — the admin shouldn't have to
    # tidy up the request they just acted on.
    archived_rid = _close_access_request(request.form.get("access_request_id"), u)

    # New users join the Trusted Servants Email List unless the form's box
    # is cleared. Someone already on it by this email (added by hand
    # before they had an account) has that entry linked to the account
    # instead of a second one made.
    if request.form.get("add_to_email_list") == "1":
        add_user_to_email_list(u)
        db.session.commit()

    # Optional welcome email. Defaults to opt-in via the form checkbox;
    # falls back to the success path silently when SMTP isn't configured
    # or sending fails — the admin keeps the credentials they typed in
    # the form either way, so a missed email doesn't block account use.
    if request.form.get("send_welcome_email") == "1":
        ok, err = _send_welcome_email(u, password)
        if ok:
            flash(f"Welcome email sent to {u.email}", "success")
        else:
            flash(f"User created but welcome email failed: {err}", "warning")

    if request.form.get("embed") == "1":
        # Carry the archived request id back to the reloaded iframe so it
        # can ping the parent Access Requests page to drop that row live
        # (see the postMessage in users.html).
        kwargs = {"embed": 1}
        if archived_rid:
            kwargs["archived_request"] = archived_rid
        return redirect(url_for("auth.users", **kwargs))
    return redirect(url_for("auth.users"))


@bp.route("/users/<int:uid>/update", methods=["POST"])
@login_required
def users_update(uid):
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    u = db.session.get(User, uid)
    if not u:
        flash("User not found", "danger")
        return redirect(
            url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
        )
    new_role = request.form.get("role")
    if new_role in ROLES:
        # Promotion to admin brings the 2FA requirement with it — same
        # policy as admin account creation. (Demotion doesn't clear it;
        # an admin can turn it off for non-admin roles afterwards.)
        if new_role == "admin" and u.role != "admin":
            u.mfa_required = True
        u.role = new_role
    new_username = request.form.get("username", "").strip()
    if new_username and new_username != u.username:
        # An existing username may stay as it is; a new one is an email.
        if not is_email_username(new_username):
            flash("A new username must be an email address.", "danger")
            return redirect(
                url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
            )
        # Case-insensitive collision check — login lookup is also
        # case-insensitive, so two usernames that differ only in case
        # would collide at sign-in time even if SQLite considers them
        # distinct strings.
        clash = User.query.filter(
            func.lower(User.username) == new_username.lower(),
            User.id != u.id,
        ).first()
        if clash:
            flash(f"Username {new_username} is already in use", "danger")
            return redirect(
                url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
            )
        u.username = new_username
    new_email = request.form.get("email", "").strip()
    if new_email and new_email.lower() != (u.email or "").lower():
        clash = User.query.filter(
            func.lower(User.email) == new_email.lower(),
            User.id != u.id,
        ).first()
        if clash:
            flash(f"Email {new_email} is already in use", "danger")
            return redirect(
                url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
            )
        u.email = new_email
    # Name + phone are optional and editable on every user-row save.
    # The form always submits the field (possibly blank), so a missing
    # key here is treated as "no change" rather than "clear" — an admin
    # can clear by submitting the field empty since "" → None below.
    if "name" in request.form:
        u.name = (request.form.get("name") or "").strip()[:120] or None
    if "phone" in request.form:
        u.phone = (request.form.get("phone") or "").strip() or None
    # Disabled / self-reset toggles only ride along with the Edit modal
    # (the inline role form omits them). The marker key keeps the inline
    # path's behaviour unchanged — a checkbox that the admin un-ticked
    # would otherwise be missing from the post body and indistinguishable
    # from "didn't touch it."
    if "disabled_present" in request.form:
        new_disabled = request.form.get("disabled") == "1"
        if new_disabled and u.id == current_user.id:
            flash("You can't disable your own account", "danger")
            return redirect(
                url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
            )
        if new_disabled != u.disabled:
            u.disabled = new_disabled
            from .. import activity

            activity.log(
                "user.disable" if new_disabled else "user.enable",
                entity_type="user",
                entity_id=u.id,
                summary=f"{'Disabled' if new_disabled else 'Re-enabled'} {u.username}",
            )
            if new_disabled:
                # Killing all live sessions reinforces the disable —
                # without this the user_loader still evicts on the next
                # request, but session-touching activity until then could
                # write last_seen / last_path one more time.
                from ..models import LoginSession

                (
                    LoginSession.query.filter(
                        LoginSession.user_id == u.id, LoginSession.ended_at.is_(None)
                    ).update(
                        {"ended_at": datetime.utcnow(), "end_reason": "admin_reset"},
                        synchronize_session=False,
                    )
                )
    # 2FA toggle from the edit modal (marker key distinguishes "untouched"
    # from "unticked", same pattern as the disabled / self-reset toggles).
    if "mfa_present" in request.form:
        want_mfa = request.form.get("mfa_required") == "1"
        if want_mfa and not u.mfa_required:
            u.mfa_required = True
        elif not want_mfa and (u.mfa_required or u.mfa_enabled):
            if u.is_admin():
                flash("Two-factor authentication can't be turned off for admin accounts.", "danger")
            else:
                u.clear_mfa()
    if "reset_allowed_present" in request.form:
        new_allowed = request.form.get("password_reset_allowed") == "1"
        if new_allowed != u.password_reset_allowed:
            u.password_reset_allowed = new_allowed
            if not new_allowed:
                (
                    PasswordResetToken.query.filter(
                        PasswordResetToken.user_id == u.id, PasswordResetToken.used_at.is_(None)
                    ).update({"used_at": datetime.utcnow()}, synchronize_session=False)
                )
    db.session.commit()
    from .. import activity

    activity.log(
        "user.update",
        entity_type="user",
        entity_id=u.id,
        summary=f"Updated user {u.username} (role={u.role})",
    )
    flash("User updated", "success")
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


@bp.route("/users/<int:uid>/delete", methods=["POST"])
@login_required
def users_delete(uid):
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    if uid == current_user.id:
        flash("Cannot delete yourself", "danger")
        return redirect(
            url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
        )
    u = db.session.get(User, uid)
    if u:
        from .. import activity

        # Log BEFORE the cascade nukes the row — entity_id stays valid
        # but the FK on activity_log uses ON DELETE SET NULL so rows
        # describing this user remain intact (and the username is in
        # the summary string for posterity).
        activity.log("user.delete", entity_type="user", entity_id=u.id, summary=f"Deleted user {u.username}")
        db.session.delete(u)
        db.session.commit()
        flash("User deleted", "success")
    return redirect(
        url_for("auth.users", embed=1) if request.form.get("embed") == "1" else url_for("auth.users")
    )


@bp.route("/users/bulk-delete", methods=["POST"])
@login_required
def users_bulk_delete():
    """Delete the checked users in one POST. Mirrors ``users_delete``'s
    guards: admin-only, and the current admin is never deleted (their id
    is silently skipped even if it arrives in the list)."""
    embed = request.form.get("embed") == "1"
    back = url_for("auth.users", embed=1) if embed else url_for("auth.users")
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    ids = []
    for raw in request.form.getlist("ids"):
        try:
            ids.append(int(raw))
        except (TypeError, ValueError):
            continue
    ids = [i for i in set(ids) if i != current_user.id]
    if not ids:
        flash("No users selected.", "info")
        return redirect(back)
    from .. import activity

    deleted = 0
    for u in User.query.filter(User.id.in_(ids)).all():
        activity.log("user.delete", entity_type="user", entity_id=u.id, summary=f"Deleted user {u.username}")
        db.session.delete(u)
        deleted += 1
    db.session.commit()
    flash(f"Deleted {deleted} user{'s' if deleted != 1 else ''}.", "success")
    return redirect(back)
