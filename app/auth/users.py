# SPDX-License-Identifier: AGPL-3.0-or-later
"""User management for admins: the Users panel, creating, editing and
deleting accounts."""

from datetime import datetime

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import func

from ..models import ROLES, User, db
from . import password_emails, password_links
from .blueprint import bp
from .lockout import user_is_locked, user_lockout_expires_in
from .policy import ROLE_LABELS, is_email_username


@bp.route("/users")
@login_required
def users():
    if not current_user.is_admin():
        flash("Admins only", "danger")
        return redirect(url_for("main.index"))
    user_list = User.query.order_by(User.username).all()
    lockouts = {u.id: user_lockout_expires_in(u.username) for u in user_list if user_is_locked(u.username)}
    return render_template(
        "users.html",
        users=user_list,
        roles=ROLES,
        role_labels=ROLE_LABELS,
        lockouts=lockouts,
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
    was posted, after a create that failed."""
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


def _new_user_from_form():
    """The account the Add user form describes, as ``(user, problem)``. It
    has no password yet: it gets one from a link."""
    email = request.form["email"].strip()
    role = request.form.get("role", "viewer")
    user = User(
        # The username is an email address; left blank, it's the account's email.
        username=request.form.get("username", "").strip() or email,
        email=email,
        name=(request.form.get("name") or "").strip()[:120] or None,
        phone=(request.form.get("phone") or "").strip() or None,
        role=role if role in ROLES else "viewer",
        password_hash="",
    )
    # Admins must use 2FA and set it up at their first sign-in. Others only
    # when an admin turns it on for them.
    user.mfa_required = user.is_admin()
    if not is_email_username(user.username):
        return user, "The username must be an email address."
    taken = (func.lower(User.username) == user.username.lower()) | (func.lower(User.email) == email.lower())
    if User.query.filter(taken).first():
        return user, "Username or email already exists"
    return user, None


def _invite(user):
    """Email a new account the link for its first password. False when that
    wasn't asked for or didn't work: the admin then gets the link itself."""
    if request.form.get("send_welcome_email") != "1":
        return False
    link, url = password_links.issue(user, "invite", by=current_user)
    ok, err = password_emails.send_link(user, "invite", url)
    if ok:
        flash(f"Link sent to {user.email}. It works for {password_links.valid_for('invite')}.", "success")
        return True
    link.cancelled_at = datetime.utcnow()
    db.session.commit()
    flash(f"The link wasn't sent: {err}. Get one here and pass it on.", "warning")
    return False


@bp.route("/users/create", methods=["POST"])
@login_required
def users_create():
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    from .. import activity

    u, problem = _new_user_from_form()
    if problem:
        flash(problem, "danger")
        return _back_to_new_user(u.username, u.email, u.name, u.phone, u.role)
    db.session.add(u)
    db.session.commit()
    said = f"Created user {u.username} ({u.role})"
    activity.log("user.create", entity_type="user", entity_id=u.id, summary=said)
    flash(f"User {u.username} created", "success")
    # Made for an access request: that one is dealt with, and its page
    # (around the Settings iframe) drops the row (users.html).
    archived_rid = _close_access_request(request.form.get("access_request_id"), u)
    # Someone already on the list by this email is linked to the account.
    if request.form.get("add_to_email_list") == "1":
        add_user_to_email_list(u)
        db.session.commit()
    embed = request.form.get("embed") == "1"
    return redirect(
        url_for(
            "auth.users",
            embed=1 if embed else None,
            archived_request=archived_rid if embed else None,
            # Opens the dialog that makes a link.
            link_for=None if _invite(u) else u.id,
        )
    )


def _users_page():
    return redirect(url_for("auth.users", embed=1 if request.form.get("embed") == "1" else None))


def _rename(u):
    """Take over a changed username and email. Returns what is wrong, or ""."""

    def taken(column, value):
        # Without regard to case, as sign-in looks them up.
        return User.query.filter(func.lower(column) == value.lower(), User.id != u.id).first()

    username = request.form.get("username", "").strip()
    if username and username != u.username:
        # An existing username may stay as it is; a new one is an email.
        if not is_email_username(username):
            return "A new username must be an email address."
        if taken(User.username, username):
            return f"Username {username} is already in use"
        u.username = username
    email = request.form.get("email", "").strip()
    if email and email.lower() != (u.email or "").lower():
        if taken(User.email, email):
            return f"Email {email} is already in use"
        u.email = email
    return ""


def _set_disabled(u, disabled):
    from .. import activity

    if disabled == u.disabled:
        return
    u.disabled = disabled
    verb = "disable" if disabled else "enable"
    said = f"{'Disabled' if disabled else 'Re-enabled'} {u.username}"
    activity.log(f"user.{verb}", entity_type="user", entity_id=u.id, summary=said)
    if disabled:
        activity.close_session(u, reason="admin_reset")


def _set_two_factor(u, wanted):
    if wanted:
        u.mfa_required = True
    elif u.is_admin():
        flash("Two-factor authentication can't be turned off for admin accounts.", "danger")
    else:
        u.clear_mfa()


def _set_switches(u):
    """The switches of the Edit dialog. Each comes with a ``*_present``
    field, since the role form in the list has none of them."""
    form = request.form
    if "disabled_present" in form:
        _set_disabled(u, form.get("disabled") == "1")
    if "mfa_present" in form:
        wanted = form.get("mfa_required") == "1"
        if wanted != bool(u.mfa_required or u.mfa_enabled):
            _set_two_factor(u, wanted)
    if "reset_allowed_present" in form:
        allowed = form.get("password_reset_allowed") == "1"
        if u.password_reset_allowed and not allowed:
            password_links.cancel(u, kinds=("forgot",))
        u.password_reset_allowed = allowed


@bp.route("/users/<int:uid>/update", methods=["POST"])
@login_required
def users_update(uid):
    if not current_user.is_admin():
        return redirect(url_for("main.index"))
    u = db.session.get(User, uid)
    if not u:
        flash("User not found", "danger")
        return _users_page()
    problem = _rename(u)
    if not problem and request.form.get("disabled") == "1" and u.id == current_user.id:
        problem = "You can't disable your own account"
    if problem:
        db.session.rollback()
        flash(problem, "danger")
        return _users_page()
    role = request.form.get("role")
    if role in ROLES:
        # A new admin has to use 2FA, as one created as admin does.
        if role == "admin" and u.role != "admin":
            u.mfa_required = True
        u.role = role
    # A field that isn't in the form stays as it is; an empty one is cleared.
    if "name" in request.form:
        u.name = (request.form.get("name") or "").strip()[:120] or None
    if "phone" in request.form:
        u.phone = (request.form.get("phone") or "").strip() or None
    _set_switches(u)
    db.session.commit()
    from .. import activity

    said = f"Updated user {u.username} (role={u.role})"
    activity.log("user.update", entity_type="user", entity_id=u.id, summary=said)
    flash("User updated", "success")
    return _users_page()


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
