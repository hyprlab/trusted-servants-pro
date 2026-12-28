# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Marathon website's tables and columns in an existing database
(app/migrate_sqlite.py)."""

from sqlalchemy import text

from ..migrate_sqlite import rename_column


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
    # Where groups and marathons are, and how groups meet (models Placed).
    for table in ("marathon_account", "marathon"):
        add(table, "country", "VARCHAR(2)")
        add(table, "city", "VARCHAR(120)")
        add(table, "postal_code", "VARCHAR(20)")
        add(table, "place_terms", "TEXT")
    add("marathon_account", "meets_online", "BOOLEAN NOT NULL DEFAULT 1")
    add("marathon_account", "meets_in_person", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "password_reset_allowed", "BOOLEAN NOT NULL DEFAULT 1")
    add("marathon_account", "mfa_required", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "mfa_enabled", "BOOLEAN NOT NULL DEFAULT 0")
    add("marathon_account", "mfa_secret_enc", "BLOB")
    add("marathon_account", "mfa_recovery_codes_json", "TEXT")
    add("marathon", "slot_minutes", "INTEGER NOT NULL DEFAULT 60")
    add("marathon", "slot_every", "INTEGER NOT NULL DEFAULT 0")
    add("marathon_claim", "listed_for", "VARCHAR(160)")
    add("marathon_claim", "is_automatic", "BOOLEAN NOT NULL DEFAULT 0")
    for name, ddl in (
        ("marathon_settings_json", "TEXT"),
        ("marathon_parts_json", "TEXT"),
        ("marathon_homepage_page_id", "INTEGER"),
    ):
        add("site_setting", name, ddl)
    add("user", "marathon_dash_json", "TEXT")
