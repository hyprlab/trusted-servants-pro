# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book's own search, over all of its parts, and the run book in the
main search."""

from flask import redirect, request, url_for

from ..models import RunbookAccount, RunbookPage, RunbookPayment, RunbookPerson, RunbookService, db
from ..runbook import icons
from ..runbook.due import service_url
from .core import bp
from .runbook import render, runbook_required
from .runbook_records import by_name, payments

# ———— Its own search ————

LISTS = {
    "pages": "main.runbook",
    "attention": "main.runbook_attention",
    "accounts": "main.runbook_accounts",
    "services": "main.runbook_services",
    "payments": "main.runbook_payments",
    "people": "main.runbook_people",
}
# What is searched, part by part: what one is called, its icon, the rows, the
# fields that show under the name, and the others that are searched too.
SEARCHED = (
    (
        ("Procedure", "clipboard", lambda: RunbookPage.query.order_by(db.func.lower(RunbookPage.title))),
        ("section",),
        ("body",),
    ),
    (
        ("Account", "key", lambda: by_name(RunbookAccount)),
        ("purpose", "login"),
        ("kept_in", "support", "notes", "who", "two_factor"),
    ),
    (("Service", "calendar-clock", lambda: by_name(RunbookService)), ("under", "cost"), ("notes",)),
    (
        ("Payment method", "credit-card", payments),
        ("holder",),
        ("label", "handle", "address", "notes", "pays_for"),
    ),
    (("Person", "user", lambda: by_name(RunbookPerson)), ("role", "phone", "email"), ("notes",)),
)
AROUND = 60  # characters shown on either side of a word that was found


def _text(row, name):
    return " ".join(str(getattr(row, name) or "").split())


def _address(row):
    match row:
        case RunbookPage():
            return url_for("main.runbook_page", page_id=row.id)
        case RunbookAccount():
            return url_for("main.runbook_account", account_id=row.id)
        case RunbookService():
            return service_url(row)
        case RunbookPayment():
            return url_for("main.runbook_payment", payment_id=row.id)
    return url_for("main.runbook_person", person_id=row.id)


def _excerpt(text, word):
    """The text around a word in it, without the marks of its formatting."""
    at = text.lower().index(word)
    start, end = max(0, at - AROUND), at + len(word) + AROUND
    part = "".join(c for c in text[start:end] if c not in "*`#").strip()
    return f"{'…' if start else ''}{part}{'…' if end < len(text) else ''}"


def _found(row, words, shown, others):
    """The title of a row that has every word somewhere, and what to show
    under it: also where a word is that wouldn't be seen. None without them."""
    title = _text(row, "title" if isinstance(row, RunbookPage) else "name")
    under = [text for text in (_text(row, name) for name in shown) if text]
    seen = " ".join([title, *under]).lower()
    rest = [_text(row, name) for name in others]
    if not all(word in " ".join([seen, *rest]).lower() for word in words):
        return None
    for word in words:
        hidden = next((text for text in rest if word in text.lower()), None)
        if word not in seen and hidden:
            under.append(_excerpt(hidden, word))
            break
    return {"title": title, "under": under}


def _plate(row):
    """The icon of its own that an account or a service has, if any."""
    kind = {RunbookAccount: "account", RunbookService: "service"}.get(type(row))
    ref = icons.of(row) if kind else ""
    return icons.plate(ref, kind) if ref else ""


def _search(query):
    words = query.lower().split()
    for (kind, icon, rows), shown, others in SEARCHED:
        for row in rows():
            if found := _found(row, words, shown, others):
                yield {**found, "kind": kind, "icon": icon, "url": _address(row), "plate": _plate(row)}


@bp.route("/runbook/search")
@runbook_required
def runbook_search():
    """What was found, or without a search the list it was started from."""
    q = request.args.get("q", "").strip()
    back, sort = request.args.get("part", ""), request.args.get("sort", "")
    if back not in LISTS:
        back = "pages"
    if not q:
        return redirect(url_for(LISTS[back], sort=sort or None))
    return render("search", "", found=list(_search(q)), q=q, back=back, sort=sort)


# ———— In the main search ————


def _entry(row, label, snippet, url, icon):
    snippet = " ".join((snippet or "").split())[:140]
    return {"label": label, "snippet": snippet, "url": url, "icon": icon, "_ts": row.updated_at.timestamp()}


def runbook_section(match, most):
    """Procedures, accounts, services, payment methods and people that
    ``match(columns)`` lets through, or None."""

    def found(model, *names):
        return model.query.filter(match([getattr(model, n) for n in names])).order_by(model.id).limit(most)

    pages = found(RunbookPage, "title", "section", "body")
    accounts = found(RunbookAccount, "name", "purpose", "login", "kept_in", "notes")
    services = found(RunbookService, "name", "notes")
    payments = found(RunbookPayment, "kind", "last4", "holder", "handle", "notes")
    people = found(RunbookPerson, "name", "role", "phone", "email", "notes")
    items = [
        *(_entry(p, p.title, p.body, url_for("main.runbook_page", page_id=p.id), "clipboard") for p in pages),
        *(
            _entry(a, a.name, a.purpose, url_for("main.runbook_account", account_id=a.id), "key")
            for a in accounts
        ),
        *(_entry(r, r.name, r.account.name, service_url(r), "calendar-clock") for r in services),
        *(
            _entry(p, p.name, p.holder, url_for("main.runbook_payment", payment_id=p.id), "credit-card")
            for p in payments
        ),
        *(_entry(p, p.name, p.role, url_for("main.runbook_person", person_id=p.id), "user") for p in people),
    ]
    return (
        {"type": "runbook", "label": "Run book", "icon": "clipboard", "items": items[:most]}
        if items
        else None
    )
