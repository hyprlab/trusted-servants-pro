# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the admin search looks through, one function per kind of result:
marathons, groups, pages, files, users and the panes of Settings. Each takes
the words of a search and how many results fit, and gives a section or None."""

import html
import re

from flask import url_for
from flask_login import current_user
from sqlalchemy import and_, func, or_

from ..marathons import search as marathon_search
from ..models import MediaItem, Page, User
from ..models.marathons import Marathon, MarathonAccount
from .core import _get_site_setting
from .search_website import website_section

# (key, name, more words, for everyone), as in base/_settings_modal.html.
SETTINGS_TABS = [
    ("appearance", "Appearance", "theme light dark mode", True),
    ("your-access", "Your Access", "role permissions access two-factor", True),
    ("users", "Users", "manage user accounts roles passwords disable", False),
    ("branding", "Branding", "logo open graph link preview home screen icon", False),
    ("login-screen", "Login Screen", "sign in background image photo gradient transition logo", False),
    ("sidebar", "Sidebar links", "external links navigation order", False),
    (
        "email",
        "Domain / Email",
        "smtp email domain relay sending",
        False,
    ),
    (
        "email-alerts",
        "Email Alerts",
        "email alerts notifications recipients groups technical contact claims storage disk full backup failed",
        False,
    ),
    ("timezone", "Timezone", "server timezone clock", False),
    ("alert", "Alert Bar", "announcement banner notice", False),
    ("security", "Security", "login security turnstile captcha", False),
    ("data", "Data", "export import backup restore website bundle staging sync snapshots", False),
    ("about", "About", "version release notes updates", True),
]


def _having(tokens, *columns):
    """Every word is somewhere in one of the columns."""
    return and_(*(or_(*(func.lower(c).like(f"%{word.lower()}%") for c in columns)) for word in tokens))


def _touched(row):
    """When a row was last changed, for the results page's sort."""
    when = getattr(row, "updated_at", None) or getattr(row, "created_at", None)
    return when.timestamp() if when else 0.0


def _plain(text):
    """A snippet without markup, a tag the cut went through included."""
    text = re.sub(r"<[^>]*$", "", re.sub(r"<[^>]*>", " ", text or ""))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _section(kind, label, icon, items):
    if not items:
        return None
    rows = [
        {"icon": icon, "_ts": 0.0, **item, "snippet": _plain(item["snippet"])}
        for item in items
        if item["label"]
    ]
    return {"type": kind, "label": label, "icon": icon, "items": rows}


def _marathons(tokens, limit):
    if not current_user.is_admin():
        return None
    query = Marathon.query.join(MarathonAccount)
    found = marathon_search.marathons(query, " ".join(tokens)).order_by(Marathon.starts_at.desc())
    items = [
        {
            "label": m.title,
            "snippet": m.account.group_name + (" · Draft" if m.status == "draft" else ""),
            "date": m.starts_at.strftime("%b %-d, %Y") if m.starts_at else "",
            "url": url_for("main.marathon_desk_edit_marathon", marathon_id=m.id),
            "_ts": _touched(m),
        }
        for m in found.limit(limit)
    ]
    return _section("marathon", "Marathons", "calendar", items)


def _groups(tokens, limit):
    if not current_user.is_admin():
        return None
    found = marathon_search.groups(MarathonAccount.query, " ".join(tokens), MarathonAccount.email)
    items = [
        {
            "label": account.group_name,
            "snippet": f"{account.email or 'No email address'} · {account.status}",
            "url": url_for("main.marathon_group", slug=account.slug),
            "_ts": _touched(account),
        }
        for account in found.order_by(MarathonAccount.group_name).limit(limit)
    ]
    return _section("group", "Groups", "users", items)


def _page_state(page):
    state = "Published" if page.is_published else "Unpublished"
    return state + (" · Private" if page.is_private else "") + (f" · /{page.slug}" if page.slug else "")


def _pages(tokens, limit):
    if not current_user.can_edit_frontend():
        return None
    found = Page.for_site(_get_site_setting()).filter(_having(tokens, Page.title, Page.slug))
    items = [
        {
            "label": page.title or page.slug or "(untitled page)",
            "snippet": _page_state(page),
            "url": url_for("main.frontend_page_edit", page_id=page.id),
            "_ts": _touched(page),
        }
        for page in found.order_by(Page.updated_at.desc()).limit(limit)
    ]
    return _section("page", "Pages", "file", items)


def _files(tokens, limit):
    if not current_user.is_admin():
        return None
    found = MediaItem.query.filter(_having(tokens, MediaItem.original_filename))
    items = [
        {
            "label": item.original_filename or item.stored_filename,
            "snippet": item.mime_type or "File",
            "url": url_for("main.media_file", mid=item.id),
            "_ts": _touched(item),
        }
        for item in found.order_by(MediaItem.created_at.desc()).limit(limit)
    ]
    return _section("media", "Files", "folder", items)


def _users(tokens, limit):
    if not current_user.is_admin():
        return None
    found = User.query.filter(_having(tokens, User.name, User.email, User.username))
    items = [
        {
            "label": user.display_name,
            "snippet": f"{user.email or ''} · {user.role.replace('_', ' ')}",
            "url": url_for("main.watchtower_access", user_id=user.id),
            "_ts": _touched(user),
        }
        for user in found.order_by(func.lower(User.display_name)).limit(limit)
    ]
    return _section("user", "Users", "user", items)


def _said_in(tokens):
    """A test for screens, which have no table: is every word in these texts?"""

    def match(*texts):
        said = " ".join(text for text in texts if text).lower()
        return all(word.lower() in said for word in tokens)

    return match


def _settings(tokens, limit):
    match, admin = _said_in(tokens), current_user.is_admin()
    items = [
        {"label": f"Settings · {name}", "snippet": f"Open Settings → {name}", "settings_tab": key}
        for key, name, words, everyone in SETTINGS_TABS
        if (everyone or admin) and match("settings", name, words)
    ]
    return _section("settings", "Settings", "settings", items[:limit])


def _screens(tokens, limit):
    return website_section(_said_in(tokens), limit)


def sections(tokens, limit):
    """Everything that matches, what people look for most first."""
    finders = (_marathons, _groups, _pages, _files, _users, _settings, _screens)
    return [section for find in finders if (section := find(tokens, limit))]
