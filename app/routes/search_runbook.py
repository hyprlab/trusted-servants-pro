# SPDX-License-Identifier: AGPL-3.0-or-later
"""The run book in the main search."""

from flask import url_for

from ..models import RunbookAccount, RunbookPage, RunbookPerson, RunbookRenewal


def _entry(row, label, snippet, url, icon):
    snippet = " ".join((snippet or "").split())[:140]
    return {"label": label, "snippet": snippet, "url": url, "icon": icon, "_ts": row.updated_at.timestamp()}


def runbook_section(match, most):
    """Procedures, accounts, renewals and people that ``match(columns)``
    lets through, or None."""

    def found(model, *names):
        return model.query.filter(match([getattr(model, n) for n in names])).order_by(model.id).limit(most)

    pages = found(RunbookPage, "title", "section", "body")
    accounts = found(RunbookAccount, "name", "purpose", "login", "kept_in", "notes")
    renewals = found(RunbookRenewal, "name", "notes")
    people = found(RunbookPerson, "name", "role", "phone", "email", "notes")
    items = [
        *(_entry(p, p.title, p.body, url_for("main.runbook_page", page_id=p.id), "clipboard") for p in pages),
        *(
            _entry(a, a.name, a.purpose, url_for("main.runbook_account", account_id=a.id), "key")
            for a in accounts
        ),
        *(
            _entry(r, r.name, f"Due {r.due_on}", url_for("main.runbook_renewals", q=r.name), "calendar-clock")
            for r in renewals
        ),
        *(_entry(p, p.name, p.role, url_for("main.runbook_person", person_id=p.id), "user") for p in people),
    ]
    return (
        {"type": "runbook", "label": "Run book", "icon": "clipboard", "items": items[:most]}
        if items
        else None
    )
