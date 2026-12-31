# SPDX-License-Identifier: AGPL-3.0-or-later
"""The icon of an account and of a service. Until someone chooses one it
follows the name and the sign-in page, and a service that nothing is found
for has the icon of its account."""

from markupsafe import Markup

from ..icon_library import drawing, names
from ..icons import icon

NONE = "none"  # someone chose to have none
BLANK = {"account": "key", "service": "calendar-clock"}


def chosen(raw):
    """What a form sent as the icon: "" to have it picked by itself."""
    raw = raw.strip().lower()
    return raw if raw == NONE or drawing.is_ref(raw) else ""


def match(name, url=None):
    """By its name; an account has a sign-in page too (``url``), and a service
    None: it has its account's icon unless its name is clear."""
    return names.match(name, url or "", loose=url is not None)


def found(row):
    """The icon of its own: chosen, or found by its name."""
    if not row or row.icon == NONE:
        return ""
    return row.icon or match(row.name, None if hasattr(row, "account") else row.url)


def of(row):
    """The icon to show for an account or a service, or ""."""
    if row and not row.icon and hasattr(row, "account"):
        return found(row) or found(row.account)
    return found(row)


def plate(ref, kind):
    """An icon on its plate. One that has to be downloaded first is drawn by
    the page once it is here (js/admin/runbook-icons.js)."""
    drawn = drawing.kept(ref) if ref else None
    wait = Markup(' data-draw="{}"').format(ref) if ref and not drawn else ""
    return Markup('<span class="icon-plate"{} data-shade="{}" aria-hidden="true">{}</span>').format(
        wait, drawn["shade"] if drawn else "", Markup(drawn["html"]) if drawn else icon(BLANK[kind])
    )
