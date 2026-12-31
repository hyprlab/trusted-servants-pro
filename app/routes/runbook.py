# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's procedures: the list, one to read, its editor and its
earlier versions. Accounts are in runbook_accounts.py, people in
runbook_people.py, payment methods in runbook_payments.py and services in
runbook_records.py."""

from datetime import datetime, timedelta
from functools import wraps

from flask import abort, flash, get_flashed_messages, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .. import activity
from ..models import (
    RunbookAccount,
    RunbookPage,
    RunbookPayment,
    RunbookPerson,
    RunbookService,
    RunbookVersion,
    db,
)
from ..runbook import due, forms, offline
from ..runbook.starters import BY_KEY, STARTERS
from .core import _get_site_setting, bp
from .editor_save import _editor_save_failed, _post_save_wants_json

VERSIONS_KEPT = 50
SAME_SITTING = timedelta(minutes=10)  # saves this close together are one version
NOT_HERE = "That looks like a password or a card number. Keep it in your password manager and write here where it is."


def runbook_required(view):
    """For admins, while the module is on. Anyone else gets "not found"."""

    @wraps(view)
    @login_required
    def wrapper(*args, **kwargs):
        if not current_user.is_admin() or not _get_site_setting().runbook_enabled:
            abort(404)
        return view(*args, **kwargs)

    return wrapper


def me():
    return (current_user.display_name)[:120]


def render(name, part, /, **more):
    """A page of the run book: ``part`` is the entry of its side list it is under."""
    site = _get_site_setting()
    return render_template(
        f"runbook/{name}.html",
        part=part,
        now=due.today(site),
        due=due,
        to_do=due.to_do(site),
        totals={
            "pages": RunbookPage.query.count(),
            "accounts": RunbookAccount.query.count(),
            "services": RunbookService.query.filter_by(is_done=False).count(),
            "payments": RunbookPayment.query.count(),
            "people": RunbookPerson.query.count(),
        },
        **more,
    )


def saved_json():
    """The answer the yellow save bar expects (content_editor.js)."""
    said = [{"category": c, "message": m} for c, m in get_flashed_messages(with_categories=True)]
    return jsonify({"ok": True, "flashes": said})


def in_order(rows, columns, first=""):
    """The rows by the column whose heading was clicked, and that column:
    ``name``, or ``-name`` the other way around. ``columns`` has what to go by
    for each; a row that has nothing there comes last either way."""
    sort = request.args.get("sort", "")
    if sort.removeprefix("-") not in columns:
        sort = first
    value = columns.get(sort.removeprefix("-"))
    if not value:
        return rows, ""
    blank = [r for r in rows if value(r) in (None, "")]
    filled = [r for r in rows if value(r) not in (None, "")]
    return [*sorted(filled, key=value, reverse=sort.startswith("-")), *blank], sort


def matching(rows, query, *names):
    """The rows with every word of the search in one of these fields."""
    words = query.lower().split()
    texts = ((row, " ".join(str(getattr(row, name) or "") for name in names).lower()) for row in rows)
    return [row for row, text in texts if all(word in text for word in words)]


# ———— Reading ————


COLUMNS = {
    "name": lambda p: p.title.lower(),
    "section": lambda p: (p.section or "").lower(),
    "checked": lambda p: p.checked_on,
}


@bp.route("/runbook")
@runbook_required
def runbook():
    q = request.args.get("q", "").strip()
    pages = offline.in_order(RunbookPage.query.all())
    shown, sort = in_order(matching(pages, q, "title", "section", "body"), COLUMNS)
    shown.sort(key=lambda p: not p.is_pinned)  # those stay at the top
    return render("pages", "pages", pages=shown, q=q, sort=sort, starters=STARTERS)


@bp.route("/runbook/attention")
@runbook_required
def runbook_attention():
    return render("attention", "attention")


@bp.route("/runbook/pages/<int:page_id>")
@runbook_required
def runbook_page(page_id):
    page = db.session.get(RunbookPage, page_id) or abort(404)
    wanted = request.args.get("version", type=int)
    version = next((v for v in page.versions if v.id == wanted), None)
    return render("page", "pages", page=page, version=version)


@bp.route("/runbook/pages/<int:page_id>/checked", methods=["POST"])
@runbook_required
def runbook_page_checked(page_id):
    page = db.session.get(RunbookPage, page_id) or abort(404)
    page.checked_on, page.checked_by = due.today(_get_site_setting()), me()
    db.session.commit()
    flash("Marked as checked today", "success")
    return redirect(url_for("main.runbook_page", page_id=page.id))


# ———— Writing ————


def _keep_version(page):
    """Note what the page says now, in one version for each sitting."""
    now, last = datetime.utcnow(), page.versions[0] if page.versions else None
    if last and (last.title, last.body) == (page.title, page.body):
        return
    if not last or last.saved_by != me() or now - last.saved_at > SAME_SITTING:
        last = RunbookVersion(saved_by=me())
        page.versions.insert(0, last)
    last.title, last.body, last.saved_at = page.title, page.body, now
    del page.versions[VERSIONS_KEPT:]


@bp.route("/runbook/pages/new")
@runbook_required
def runbook_page_new():
    starter = BY_KEY.get(request.args.get("start", ""))
    return render("page_edit", "pages", page=None, starter=starter, sections=_sections())


@bp.route("/runbook/pages/<int:page_id>/edit")
@runbook_required
def runbook_page_edit(page_id):
    page = db.session.get(RunbookPage, page_id) or abort(404)
    return render("page_edit", "pages", page=page, starter=None, sections=_sections())


def _sections():
    return sorted({p.section for p in RunbookPage.query if p.section}, key=str.lower)


@bp.route("/runbook/pages/save", methods=["POST"])
@bp.route("/runbook/pages/<int:page_id>/save", methods=["POST"])
@runbook_required
def runbook_page_save(page_id=None):
    page = db.session.get(RunbookPage, page_id) or abort(404) if page_id else RunbookPage()
    title = forms.text(request.form, "title", 200)
    if not title or forms.slips(request.form, page):
        flash(NOT_HERE if title else "Give the procedure a title.", "danger")
        return _editor_save_failed() if _post_save_wants_json() else redirect(url_for("main.runbook"))
    page.title, page.section = title, forms.text(request.form, "section", 80)
    page.body = forms.long_text(request.form, "body")
    page.is_pinned = request.form.get("is_pinned") == "1"
    page.check_months = forms.number(request.form, "check_months", 12, 60)
    if page.id is None:
        page.checked_on, page.checked_by = due.today(_get_site_setting()), me()
        db.session.add(page)
    _keep_version(page)
    db.session.commit()
    flash("Procedure saved", "success")
    if _post_save_wants_json():
        return saved_json()
    return redirect(url_for("main.runbook_page", page_id=page.id))


@bp.route("/runbook/pages/<int:page_id>/delete", methods=["POST"])
@runbook_required
def runbook_page_delete(page_id):
    page = db.session.get(RunbookPage, page_id) or abort(404)
    activity.log("runbook.delete", summary=f"Deleted the procedure {page.title}", commit=False)
    db.session.delete(page)
    db.session.commit()
    flash(f"{page.title} deleted", "success")
    return redirect(url_for("main.runbook"))


@bp.route("/runbook/pages/<int:page_id>/versions/<int:version_id>/<what>", methods=["POST"])
@runbook_required
def runbook_version(page_id, version_id, what):
    """Put an earlier version back, or delete it for good."""
    page = db.session.get(RunbookPage, page_id) or abort(404)
    version = next((v for v in page.versions[1:] if v.id == version_id), None) or abort(404)
    if what == "restore":
        page.title, page.body = version.title, version.body
        page.versions.insert(0, RunbookVersion(title=page.title, body=page.body, saved_by=me()))
        flash("That version is back", "success")
    elif what == "delete":
        page.versions.remove(version)
        flash("Version deleted", "success")
    else:
        abort(404)
    db.session.commit()
    return redirect(url_for("main.runbook_page", page_id=page.id))


# ———— For every form of the run book ————


def saved_row(form):
    """What a form changes, as it is stored now: its ``row`` field names it."""
    kind, _, row_id = form.get("row", "").partition(":")
    model = {"pages": RunbookPage, **{k: v[0] for k, v in forms.KINDS.items()}}.get(kind)
    return db.session.get(model, int(row_id)) if model and row_id.isdigit() else None


@bp.route("/runbook/check-text", methods=["POST"])
@runbook_required
def runbook_check_text():
    """The lines that look like a password, before a form is saved."""
    return jsonify({"found": forms.slips(request.form, saved_row(request.form))[:5]})


@bp.route("/runbook/offline")
@runbook_required
def runbook_offline():
    """The whole run book on one page, to print or to download as a file."""
    as_file = request.args.get("download") == "1"
    site, now = _get_site_setting(), due.today(_get_site_setting())
    body = render_template(
        "runbook/offline.html",
        as_file=as_file,
        now=now,
        due=due,
        by=me(),
        site=site,
        **offline.everything(now),
    )
    if not as_file:
        return body
    activity.log("runbook.export", summary="Downloaded the run book")
    headers = {"Content-Disposition": f'attachment; filename="run-book-{now.isoformat()}.html"'}
    return offline.with_pictures(body), 200, headers
