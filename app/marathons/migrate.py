# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's tables and columns in an existing database
(app/migrate_sqlite.py)."""

import json

from sqlalchemy import text

from ..migrate_sqlite import rename_column
from ..models.marathons import load_settings


def _add_every_day(tree_json):
    """A page's content with the section of the marathons held every day under
    its featured ones, which leave those out. None when nothing changes."""
    from ..builder.elements.marathon_parts import DEFAULTS
    from ..builder.render import new_id

    if '"mx_daily"' in tree_json or '"mx_featured"' not in tree_json:
        return None

    def put(node):
        inside = node.get("children") or []
        for i, child in enumerate(inside):
            if child.get("type") == "mx_featured":
                content = {"content": {"mx": DEFAULTS["mx_daily"]}}
                inside.insert(i + 1, {"id": new_id(), "type": "mx_daily", "props": content, "children": []})
                return True
            if put(child):
                return True
        return False

    tree = json.loads(tree_json)
    return json.dumps(tree) if isinstance(tree, dict) and put(tree) else None


def _homepage(conn):
    """Give the homepage that section, and its draft when there is one."""
    found = conn.execute(
        text(
            "SELECT id, blocks_json, draft_json FROM page "
            "WHERE id = (SELECT marathon_homepage_page_id FROM site_setting LIMIT 1)"
        )
    ).first()
    if found is None:
        return
    page_id, content, draft = found
    changed = _add_every_day(content or "")
    if changed:
        conn.execute(text("UPDATE page SET blocks_json = :c WHERE id = :i"), {"c": changed, "i": page_id})
    held = json.loads(draft) if draft else {}
    changed = _add_every_day(held.get("blocks_json") or "")
    if changed:
        draft = json.dumps({**held, "blocks_json": changed})
        conn.execute(text("UPDATE page SET draft_json = :c WHERE id = :i"), {"c": draft, "i": page_id})


def _notices(conn):
    """New groups and claims were emailed to the address for access requests
    when they had none of their own. That address had a field in Settings."""
    found = conn.execute(text("SELECT id, access_request_to, marathon_settings_json FROM site_setting")).all()
    for site_id, address, stored in found:
        values = load_settings(stored)
        if address and not values.get("notify"):
            stored = json.dumps({**values, "notify": address})
            conn.execute(
                text("UPDATE site_setting SET marathon_settings_json = :s WHERE id = :i"),
                {"s": stored, "i": site_id},
            )


def _groups(add):
    # Where groups and marathons are, and how groups meet (models Placed).
    for table in ("marathon_account", "marathon"):
        add(table, "country", "VARCHAR(2)")
        add(table, "city", "VARCHAR(120)")
        add(table, "postal_code", "VARCHAR(20)")
        add(table, "place_terms", "TEXT")
    add("marathon_account", "meets_online", "BOOLEAN NOT NULL DEFAULT 1")
    add("marathon_account", "meets_in_person", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "password_reset_allowed", "BOOLEAN NOT NULL DEFAULT 1")
    add("marathon_account", "reset_password_hash", "VARCHAR(255)")
    add("marathon_account", "mfa_required", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "mfa_enabled", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "mfa_secret_enc", "BLOB")
    add("marathon_account", "mfa_recovery_codes_json", "TEXT")


def columns(conn, add, newly_added):
    # Zoom was the only platform before Marathon.platform.
    for table, names in (
        ("marathon", ("url", "id", "passcode", "phone")),
        ("marathon_meeting", ("url", "id", "passcode")),
    ):
        for name in names:
            rename_column(conn, table, f"zoom_{name}", f"online_{name}")
    add("marathon", "platform", "VARCHAR(16)")
    if ("marathon", "platform") in newly_added:
        conn.execute(
            text(
                "UPDATE marathon SET platform = 'zoom' "
                "WHERE coalesce(online_url, '') || coalesce(online_id, '') || coalesce(online_phone, '') <> ''"
            )
        )
    _groups(add)
    add("marathon", "slot_minutes", "INTEGER NOT NULL DEFAULT 60")
    add("marathon", "slot_every", "INTEGER NOT NULL DEFAULT 0")
    add("marathon", "daily_minutes", "INTEGER NOT NULL DEFAULT 0")
    add("marathon_claim", "listed_for", "VARCHAR(160)")
    add("marathon_claim", "is_automatic", "BOOLEAN NOT NULL DEFAULT 0")
    for name, ddl in (
        ("marathon_settings_json", "TEXT"),
        ("marathon_parts_json", "TEXT"),
        ("marathon_homepage_page_id", "INTEGER"),
    ):
        add("site_setting", name, ddl)
    add("user", "marathon_dash_json", "TEXT")
    # A marathon used to start with a copy of its group's web address.
    conn.execute(
        text(
            "UPDATE marathon SET website = '' WHERE website <> '' "
            "AND website = (SELECT a.website FROM marathon_account a WHERE a.id = marathon.account_id)"
        )
    )
    if ("marathon", "daily_minutes") in newly_added:
        _homepage(conn)
    if ("site_setting", "alerts_off") in newly_added:
        _notices(conn)
