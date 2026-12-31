# SPDX-License-Identifier: AGPL-3.0-or-later
"""Bring an existing SQLite database up to the current models at each boot:
add the columns that are missing, rename retired ones, and fill in what new
columns need. The steps run in the order they were added; keep that order,
and add a new column's migration at the end of the step for its table."""

from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from . import websites
from .migrate_sqlite_columns import (
    PAGE_PARTICLE_COLUMNS,
    PASSWORD_LINK_COLUMNS,
    SITE_SETTING_COLUMNS,
    SITE_SETTING_LATER_COLUMNS,
    USER_COLUMNS,
)
from .models import db
from .runbook.factors import read_text


def _migrate_sqlite(app):
    """Add new columns to existing tables if missing (SQLite).

    Worker-safe in both directions on a *fresh* install, where two gunicorn
    workers race through create_app together:

    • Column already added — both workers see it missing via PRAGMA and race
      on ALTER TABLE; the loser catches the duplicate-column error.
    • Table not created yet — the loser's ``db.create_all()`` aborted early
      with "table already exists" (swallowed in create_app), so it arrives
      here with a partial schema while the winner is still creating the rest.
      PRAGMA on a missing table returns *no rows*, which used to read as
      "column absent" and drive an ALTER TABLE straight into
      "no such table", killing the worker. An empty PRAGMA now means "not
      my table to migrate" and is skipped: whoever does create it builds it
      from the current models, so it already has the column.
    """
    newly_added = set()  # (table, col) tuples added in this boot
    with db.engine.begin() as conn:
        add = _column_adder(conn, newly_added)
        _rename_phone_list_columns(conn)
        _meeting_and_library_columns(conn, add, newly_added)
        _rename_retired_roles(conn)
        _meeting_detail_columns(add)
        _site_setting_columns(add)
        _reading_and_user_columns(conn, add, newly_added)
        _names_from_usernames(conn)
        _nav_backup_font_and_officer_columns(add)
        _post_story_and_blog_columns(add)
        _request_and_form_columns(add)
        _later_site_setting_columns(add)
        _recovery_contact_and_nav_link_columns(add)
        _runbook_columns(conn, add, newly_added)
        _page_and_other_columns(add)
        _event_sync_and_blast_columns(add)
        _password_link_columns(add)
        for website in websites.every():
            website.migrate(conn, add, newly_added)
        _site_setting_backfills(conn, newly_added)
        _seed_utility_bar(app, conn)


def _column_adder(conn, newly_added):
    """The add(table, col, ddl) the steps share: adds a missing column and
    notes it in newly_added."""

    def add(table, col, ddl):
        cols = {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))}
        # No rows at all = the table doesn't exist yet (every real table
        # has at least one column). Nothing to patch — see the docstring.
        if not cols:
            return
        if col in cols:
            return
        try:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}"))
            newly_added.add((table, col))
        except OperationalError as e:
            msg = str(e).lower()
            # "no such table" covers the narrow window where the winning
            # worker drops in between our PRAGMA and our ALTER.
            if "duplicate column" not in msg and "no such table" not in msg:
                raise

    return add


def rename_column(conn, table, old, new):
    """Rename a column that still has its old name. When two workers boot at
    once, the second one finds it done."""
    cols = {r[1] for r in conn.execute(text(f"PRAGMA table_info({table})"))}
    if old in cols and new not in cols:
        try:
            conn.execute(text(f"ALTER TABLE {table} RENAME COLUMN {old} TO {new}"))
        except OperationalError:
            pass


def _rename_phone_list_columns(conn):
    # ── Recovery Contacts rename (dev-era) ───────────────────────
    # The module shipped as "Phone List": ``site_setting.phone_list_*``
    # columns (and table ``phone_list_entry``, renamed to
    # ``recovery_contact`` pre-create_all in create_app). Rename the
    # columns to ``recovery_contacts_*`` in place. Race-tolerant: with
    # two workers booting, the loser's RENAME raises "no such column" /
    # "duplicate" after the winner committed — caught and treated as
    # already-done (RENAME COLUMN never loses data). No-op once
    # migrated and on fresh installs.
    for _old, _new in (
        ("phone_list_enabled", "recovery_contacts_enabled"),
        ("phone_list_required_role", "recovery_contacts_required_role"),
        ("phone_list_heading", "recovery_contacts_heading"),
        ("phone_list_subheading", "recovery_contacts_subheading"),
        ("phone_list_intro", "recovery_contacts_intro"),
        ("phone_list_success_message", "recovery_contacts_success_message"),
        ("phone_list_submit_label", "recovery_contacts_submit_label"),
        ("phone_list_to", "recovery_contacts_to"),
        ("phone_list_width_mode", "recovery_contacts_width_mode"),
        ("phone_list_max_width", "recovery_contacts_max_width"),
        ("phone_list_padding_pct", "recovery_contacts_padding_pct"),
    ):
        rename_column(conn, "site_setting", _old, _new)


def _meeting_and_library_columns(conn, add, newly_added):
    for col, ddl in (
        ("zoom_meeting_id", "VARCHAR(64)"),
        ("zoom_passcode", "VARCHAR(128)"),
        ("zoom_opens_time", "VARCHAR(16)"),
        ("meeting_type", "VARCHAR(16) NOT NULL DEFAULT 'in_person'"),
        ("logo_filename", "VARCHAR(500)"),
        ("zoom_account_id", "INTEGER REFERENCES zoom_account(id)"),
        ("zoom_link", "VARCHAR(1000)"),
        ("alert_message", "TEXT"),
        ("public_alert_message", "TEXT"),
        ("public_alert_expires_at", "DATETIME"),
        ("slug", "VARCHAR(255)"),
        ("archived_at", "DATETIME"),
        ("show_otp", "BOOLEAN NOT NULL DEFAULT 1"),
        ("location_notes", "TEXT"),
        ("extended_content_enabled", "BOOLEAN NOT NULL DEFAULT 0"),
        ("extended_blocks_json", "TEXT"),
        ("zoom_enabled", "BOOLEAN NOT NULL DEFAULT 1"),
        ("gmeet_enabled", "BOOLEAN NOT NULL DEFAULT 0"),
        ("gmeet_link", "VARCHAR(1000)"),
        ("gmeet_meeting_id", "VARCHAR(64)"),
        ("gmeet_passcode", "VARCHAR(128)"),
        ("teams_enabled", "BOOLEAN NOT NULL DEFAULT 0"),
        ("teams_link", "VARCHAR(1000)"),
        ("teams_meeting_id", "VARCHAR(64)"),
        ("teams_passcode", "VARCHAR(128)"),
    ):
        add("meeting", col, ddl)
    for col, ddl in (
        ("alert_message", "TEXT"),
        ("is_intergroup", "BOOLEAN NOT NULL DEFAULT 0"),
        ("categories_required", "BOOLEAN NOT NULL DEFAULT 1"),
        ("public_visible", "BOOLEAN NOT NULL DEFAULT 0"),
        ("archived_at", "DATETIME"),
    ):
        add("library", col, ddl)
    # On the boot that first added is_intergroup, flag the two
    # pre-existing default Intergroup libraries so the permission
    # gate (now keyed on the column) keeps working for upgraded
    # installs that already had those rows.
    if ("library", "is_intergroup") in newly_added:
        from .models import INTERGROUP_LIBRARY_NAMES

        placeholders = ",".join(f":n{i}" for i in range(len(INTERGROUP_LIBRARY_NAMES)))
        params = {f"n{i}": n for i, n in enumerate(INTERGROUP_LIBRARY_NAMES)}
        conn.execute(text(f"UPDATE library SET is_intergroup = 1 WHERE name IN ({placeholders})"), params)


def _rename_retired_roles(conn):
    # The frontend_editor role was retired in favor of admin-only
    # Website access. Demote any pre-existing frontend_editor
    # user to editor (they keep their broad editor authority — the
    # only thing they lose is the website module, which is now
    # admin-only). Run on every boot rather than guarded on a column
    # add: there's no schema flag indicating "FE users have been
    # migrated", so we let the UPDATE be a cheap no-op when the
    # role doesn't appear in the table.
    conn.execute(text("UPDATE user SET role = 'editor' WHERE role = 'frontend_editor'"))
    # Same idea on SiteSetting.frontend_module_required_role — flip
    # any lingering 'frontend_editor' value to 'admin' so the module
    # gate resolves cleanly under the new role set. Guarded by a
    # column-existence check because the column itself is only added
    # later in this migration block — on a DB that predates the
    # column, this UPDATE would otherwise crash _migrate_sqlite before
    # any of the later ALTER TABLE statements got a chance to run.
    _ss_cols = {r[1] for r in conn.execute(text("PRAGMA table_info(site_setting)"))}
    if "frontend_module_required_role" in _ss_cols:
        conn.execute(
            text(
                "UPDATE site_setting SET frontend_module_required_role = 'admin' "
                "WHERE frontend_module_required_role = 'frontend_editor'"
            )
        )


def _meeting_detail_columns(add):
    for col, ddl in (
        ("mode", "VARCHAR(16) NOT NULL DEFAULT 'all'"),
        ("public_visible", "BOOLEAN NOT NULL DEFAULT 0"),
    ):
        add("meeting_libraries", col, ddl)
    for col, ddl in (
        ("position", "INTEGER NOT NULL DEFAULT 0"),
        ("public_visible", "BOOLEAN NOT NULL DEFAULT 0"),
    ):
        add("meeting_file", col, ddl)
    for col, ddl in (("opens_time", "VARCHAR(8)"),):
        add("meeting_schedule", col, ddl)
    for col, ddl in (
        ("imap_host", "VARCHAR(255)"),
        ("imap_port", "INTEGER DEFAULT 993"),
        ("imap_ssl", "BOOLEAN NOT NULL DEFAULT 1"),
        ("imap_username", "VARCHAR(255)"),
        ("imap_password_enc", "BLOB"),
        ("imap_mailbox", "VARCHAR(128) DEFAULT 'INBOX'"),
    ):
        add("zoom_otp_email", col, ddl)
    for col, ddl in (
        ("location_type", "VARCHAR(16) NOT NULL DEFAULT 'in_person'"),
        ("address", "VARCHAR(500)"),
        ("maps_url", "VARCHAR(1000)"),
        ("street", "VARCHAR(255)"),
        ("city", "VARCHAR(120)"),
        ("state", "VARCHAR(64)"),
        ("zip_code", "VARCHAR(20)"),
        ("website_url", "VARCHAR(1000)"),
        ("notes", "TEXT"),
    ):
        add("location", col, ddl)


def _site_setting_columns(add):
    for col, ddl in SITE_SETTING_COLUMNS:
        add("site_setting", col, ddl)


def _reading_and_user_columns(conn, add, newly_added):
    for col, ddl in (
        ("url", "VARCHAR(1000)"),
        ("stored_filename", "VARCHAR(500)"),
        ("original_filename", "VARCHAR(500)"),
        ("thumbnail_filename", "VARCHAR(500)"),
        ("position", "INTEGER NOT NULL DEFAULT 0"),
        ("created_by", "INTEGER REFERENCES user(id)"),
        ("public_visible", "BOOLEAN NOT NULL DEFAULT 1"),
        ("summary", "TEXT"),
    ):
        add("reading", col, ddl)
    for col, ddl in USER_COLUMNS:
        add("user", col, ddl)
    # 2.14.0 shipped before mfa_required existed and gated the login
    # challenge on mfa_enabled alone. Under the new master-gate model
    # (mfa_active = required AND enabled), anyone already enrolled must
    # have the requirement turned on or their live 2FA would silently
    # stop challenging. Run only on the boot that first adds the column.
    if ("user", "mfa_required") in newly_added:
        conn.execute(text("UPDATE user SET mfa_required = 1 WHERE mfa_enabled = 1"))


def _names_from_usernames(conn):
    """People were shown by their username when they had no name, and for
    many it is their name: keep it as that. Only for a name never filled in
    (NULL): one that an admin cleared is "" (auth/users.py)."""
    conn.execute(
        text(
            "UPDATE user SET name = substr(username, 1, 120) WHERE name IS NULL "
            "AND lower(username) != lower(email) AND instr(username, '@') = 0"
        )
    )


def _nav_backup_font_and_officer_columns(add):
    for col, ddl in (
        ("open_in_new_tab", "BOOLEAN NOT NULL DEFAULT 0"),
        ("form_trigger", "VARCHAR(64)"),
        # The mega menu made in the builder.
        ("megamenu_tree_json", "TEXT"),
    ):
        add("frontend_nav_item", col, ddl)
    # Dropbox OAuth refresh-token columns. The legacy
    # ``oauth_token_enc`` column already exists from earlier migrations
    # (it shipped with the original Dropbox backend); these add the
    # app credentials + refresh token so the SDK can mint short-lived
    # access tokens on every call instead of failing every 4 hours.
    for col, ddl in (
        ("app_key", "VARCHAR(64)"),
        ("app_secret_enc", "BLOB"),
        ("refresh_token_enc", "BLOB"),
        # TS Pro Backup target (end-to-end encrypted HTTP
        # destination): API endpoint, encrypted API
        # key, and the site's tsppk_ recipient public key.
        ("api_base_url", "VARCHAR(500)"),
        ("api_key_enc", "BLOB"),
        ("e2ee_public_key", "VARCHAR(80)"),
        # Remote restore (push a stored backup back to this
        # portal): opt-in flag, shared token, our public URL.
        ("allow_remote_restore", "BOOLEAN NOT NULL DEFAULT 0"),
        ("restore_token_enc", "BLOB"),
        ("public_url", "VARCHAR(500)"),
        ("last_remote_restore_at", "DATETIME"),
        # SFTP server host key, saved on first connection.
        ("sftp_host_key", "TEXT"),
        # SFTP: refuse a server without post-quantum key exchange.
        ("sftp_require_pq", "BOOLEAN NOT NULL DEFAULT 0"),
    ):
        add("backup_target", col, ddl)
    for col, ddl in (("asset_files_json", "TEXT"),):
        add("custom_font", col, ddl)
    # The officer that mirrored the Public Information Chair card.
    add("intergroup_officer", "is_pic", "BOOLEAN NOT NULL DEFAULT 0")


def _post_story_and_blog_columns(add):
    for col, ddl in (
        ("is_draft", "BOOLEAN NOT NULL DEFAULT 0"),
        ("slug", "VARCHAR(255)"),
        ("is_pending_review", "BOOLEAN NOT NULL DEFAULT 0"),
        ("submitter_name", "VARCHAR(120)"),
        ("submitter_email", "VARCHAR(255)"),
        ("submitter_phone", "VARCHAR(64)"),
        ("submitter_notes", "TEXT"),
        ("submitted_at", "DATETIME"),
        ("published_at", "DATETIME"),
        ("announcement_auto_archive_at", "DATETIME"),
        ("links_json", "TEXT"),
        ("gallery_json", "TEXT"),
        # Per-post public-visibility override, independent
        # of the draft / archived flags. Existing rows take
        # the DEFAULT ('auto'), i.e. the behaviour they had
        # before the column existed.
        ("public_visibility", "VARCHAR(16) NOT NULL DEFAULT 'auto'"),
        ("duplicated_from_id", "INTEGER"),
        ("published_at_manual", "BOOLEAN NOT NULL DEFAULT 0"),
    ):
        add("post", col, ddl)
    for col, ddl in (
        ("published_at", "DATETIME"),
        ("is_pending_review", "BOOLEAN NOT NULL DEFAULT 0"),
        ("submitter_name", "VARCHAR(120)"),
        ("submitter_email", "VARCHAR(255)"),
        ("submitter_phone", "VARCHAR(64)"),
        ("submitter_notes", "TEXT"),
        ("submitted_at", "DATETIME"),
        ("submission_attachment_filename", "VARCHAR(500)"),
        ("submission_attachment_original", "VARCHAR(500)"),
    ):
        add("story", col, ddl)
    # Blog post body block editor: stores the visual drag-and-drop
    # payload as a JSON list. NULL means "fall back to the legacy
    # markdown `body` column" so upgrades don't blank existing posts.
    # body_blocks_backup_json: the block version of a post converted
    # to Markdown (blog_convert), kept so the conversion can be undone.
    for col, ddl in (("body_blocks_json", "TEXT"), ("body_blocks_backup_json", "TEXT")):
        add("blog_post", col, ddl)


def _request_and_form_columns(add):
    for col, ddl in (
        ("is_archived", "BOOLEAN NOT NULL DEFAULT 0"),
        ("archived_at", "DATETIME"),
        ("ip_address", "VARCHAR(64)"),
        ("message", "TEXT"),
        ("existing_user_id", "INTEGER"),
    ):
        add("access_request", col, ddl)
    for col, ddl in (
        ("is_archived", "BOOLEAN NOT NULL DEFAULT 0"),
        ("archived_at", "DATETIME"),
        ("is_seen", "BOOLEAN NOT NULL DEFAULT 0"),
        ("seen_at", "DATETIME"),
    ):
        add("form_submission", col, ddl)
    for col, ddl in (
        ("submission_roles_csv", "VARCHAR(200)"),
        ("bg_dynamic_key", "VARCHAR(64)"),
        ("bg_dynbg_config_json", "TEXT"),
        ("og_image_filename", "VARCHAR(500)"),
    ):
        add("custom_form", col, ddl)


def _later_site_setting_columns(add):
    for col, ddl in SITE_SETTING_LATER_COLUMNS:
        add("site_setting", col, ddl)


def _recovery_contact_and_nav_link_columns(add):
    # Recovery Contacts entries — columns added after the table shipped, so
    # existing installs need them patched on (fresh installs get them
    # from db.create_all()). matched_entry_id is a self-referential FK
    # used by the public "update my entry" flow.
    for col, ddl in (
        ("available_to_sponsor", "BOOLEAN NOT NULL DEFAULT 0"),
        ("wants_update", "BOOLEAN NOT NULL DEFAULT 0"),
        ("wants_removal", "BOOLEAN NOT NULL DEFAULT 0"),
        ("removal_token", "VARCHAR(64)"),
        ("removal_confirmed_at", "DATETIME"),
        ("contact_enabled", "BOOLEAN NOT NULL DEFAULT 0"),
        ("contact_count", "INTEGER NOT NULL DEFAULT 0"),
        ("matched_entry_id", "INTEGER REFERENCES recovery_contact(id) ON DELETE SET NULL"),
        # Anti-abuse on the self-service update/removal flow
        # (24 h update rate-limit + 7-day disavow lock).
        ("last_update_request_at", "DATETIME"),
        ("requests_locked_until", "DATETIME"),
    ):
        add("recovery_contact", col, ddl)
    for col, ddl in (
        ("kind", "VARCHAR(16) NOT NULL DEFAULT 'link'"),
        ("button_style", "VARCHAR(16) NOT NULL DEFAULT 'pill'"),
        ("open_in_new_tab", "BOOLEAN NOT NULL DEFAULT 0"),
        ("icon_before_color", "VARCHAR(16)"),
        ("icon_after_color", "VARCHAR(16)"),
        ("icon_before_size", "INTEGER"),
        ("icon_after_size", "INTEGER"),
        ("link_size", "VARCHAR(16)"),
        ("link_size_pct", "INTEGER"),
        ("override_color", "BOOLEAN NOT NULL DEFAULT 0"),
        ("custom_color", "VARCHAR(16)"),
        ("form_trigger", "VARCHAR(64)"),
    ):
        add("frontend_nav_link", col, ddl)


def _runbook_columns(conn, add, newly_added):
    add("runbook_people", "keeps_user", "BOOLEAN NOT NULL DEFAULT 0")
    add("runbook_renewal", "payment_id", "INTEGER REFERENCES runbook_payment(id) ON DELETE SET NULL")
    for col, ddl in (
        ("billing_city", "VARCHAR(120) NOT NULL DEFAULT ''"),
        ("billing_state", "VARCHAR(80) NOT NULL DEFAULT ''"),
        ("billing_zip", "VARCHAR(20) NOT NULL DEFAULT ''"),
        ("expires_on", "DATE"),
        ("remind_days", "INTEGER NOT NULL DEFAULT 30"),
        ("reminded_on", "DATE"),
    ):
        add("runbook_payment", col, ddl)
    add("runbook_account", "has_two_factor", "BOOLEAN NOT NULL DEFAULT 0")
    if ("runbook_account", "has_two_factor") in newly_added:
        conn.execute(text("UPDATE runbook_account SET has_two_factor = 1 WHERE second_factor != ''"))
    for table in ("runbook_account", "runbook_renewal"):
        add(table, "icon", "VARCHAR(200) NOT NULL DEFAULT ''")
    _split_second_factors(conn)


def _split_second_factors(conn):
    """Where the codes go was one text until 6.14, and is a row for each way
    to get one since."""
    if not conn.execute(text("PRAGMA table_info(runbook_factor)")).first():
        return
    written = text("SELECT id, second_factor FROM runbook_account WHERE second_factor != ''")
    for account_id, said in conn.execute(written).all():
        for kind, detail in read_text(said):
            conn.execute(
                text(
                    "INSERT INTO runbook_factor (account_id, kind, detail) VALUES (:account, :kind, :detail)"
                ),
                {"account": account_id, "kind": kind, "detail": detail},
            )
        conn.execute(text("UPDATE runbook_account SET second_factor = '' WHERE id = :id"), {"id": account_id})


def _page_and_other_columns(add):
    for col, ddl in (
        ("bg_image_filename", "VARCHAR(500)"),
        ("bg_mode", "VARCHAR(16) NOT NULL DEFAULT 'cover'"),
        ("bg_tile_scale", "INTEGER NOT NULL DEFAULT 100"),
        ("heading_color", "VARCHAR(16)"),
        ("heading_align", "VARCHAR(16) NOT NULL DEFAULT 'auto'"),
        ("heading_font", "VARCHAR(64)"),
        ("subheading_color", "VARCHAR(16)"),
        ("subheading_font", "VARCHAR(64)"),
        ("layout_key", "VARCHAR(64) NOT NULL DEFAULT 'custom'"),
        ("width_mode", "VARCHAR(16) NOT NULL DEFAULT 'boxed'"),
        ("max_width", "INTEGER NOT NULL DEFAULT 1160"),
        ("full_padding_pct", "INTEGER NOT NULL DEFAULT 4"),
        ("pad_top", "INTEGER NOT NULL DEFAULT 80"),
        ("pad_bottom", "INTEGER NOT NULL DEFAULT 96"),
        ("pad_x", "INTEGER NOT NULL DEFAULT 16"),
        ("section_gap", "INTEGER NOT NULL DEFAULT 32"),
        ("block_margin_y", "INTEGER NOT NULL DEFAULT 12"),
        ("bg_dynamic_key", "VARCHAR(64)"),
        ("bg_dynbg_config_json", "TEXT"),
        ("bg_color", "VARCHAR(16)"),
        ("bg_color_dark", "VARCHAR(16)"),
        ("bg_color_dark_mode", "VARCHAR(16) NOT NULL DEFAULT 'same'"),
        *PAGE_PARTICLE_COLUMNS,
        ("is_private", "BOOLEAN NOT NULL DEFAULT 0"),
        ("og_title", "VARCHAR(200)"),
        ("og_description", "TEXT"),
        ("og_image_filename", "VARCHAR(500)"),
        ("draft_json", "TEXT"),
        ("draft_saved_at", "DATETIME"),
        # Which website the page belongs to (SiteSetting.site_kind).
        ("site_kind", "VARCHAR(16) NOT NULL DEFAULT 'fellowship'"),
    ):
        add("page", col, ddl)


def _password_link_columns(add):
    for col, ddl in PASSWORD_LINK_COLUMNS:
        add("password_reset_token", col, ddl)


def _event_sync_and_blast_columns(add):
    # NotFoundEvent — added in 2.8.1. Captures the source IP on
    # public 404s so the Watchtower 404s tab can show "who's hitting
    # this URL" and offer a one-click block. Existing rows get NULL
    # IPs (the column was added after the fact); new 404s carry IPs.
    add("not_found_event", "ip", "VARCHAR(45)")

    # FrontendSyncPeer.self_role — added in 2.12.1. The 2.12.0 table was
    # created without it, so existing paired installs need the column
    # back-filled. "" means "role not chosen yet"; the setup wizard sets
    # it to 'live' or 'staging'.
    add("frontend_sync_peer", "self_role", "VARCHAR(16) NOT NULL DEFAULT ''")
    # Email List updates kept in full: the rendered message, the
    # audience and each recipient's result.
    for col in ("body_html", "audience_json", "recipients_json"):
        add("trusted_servant_blast", col, "TEXT")


def _chair_to_officers(conn):
    """The Public Information Chair had a card of their own, which Need help?
    and the Contact page showed. They are an officer like any other now: move
    the details to their row, and choose them for both."""
    card = conn.execute(text("SELECT pic_title, pic_name, pic_phone, pic_email FROM site_setting")).first()
    title, *details = [(value or "").strip() or None for value in card or [None] * 4]
    if not any(details):
        return
    role = title or "Public Information Chair"
    officer = conn.execute(
        text(
            "SELECT id FROM intergroup_officer WHERE is_pic = 1 "
            "OR lower(trim(role)) IN (lower(:role), 'public information chair') "
            "ORDER BY is_pic DESC, sort_order, id"
        ),
        {"role": role},
    ).scalar()
    values = dict(zip(("name", "phone", "email"), details, strict=True), role=role, now=datetime.utcnow())
    if officer:
        sql = "UPDATE intergroup_officer SET role = :role, name = :name, phone = :phone, email = :email, is_pic = 0 WHERE id = :id"
        conn.execute(text(sql), {**values, "id": officer})
    else:
        sql = (
            "INSERT INTO intergroup_officer (role, name, phone, email, sort_order, is_pic, created_at, updated_at) "
            "VALUES (:role, :name, :phone, :email, 0, 0, :now, :now)"
        )
        officer = conn.execute(text(sql), values).lastrowid
    conn.execute(
        text("UPDATE site_setting SET help_contact = :who, contact_form_contact = :who"),
        {"who": f"officer:{officer}"},
    )


def _site_setting_backfills(conn, newly_added):
    if ("site_setting", "contact_form_contact") in newly_added:
        _chair_to_officers(conn)
    # One-shot data migration: when the new frontend_og_* columns are
    # added on an existing deployment, seed them from the legacy og_*
    # columns. The frontend Branding admin page used to write to og_*,
    # so existing public-site link previews would otherwise vanish on
    # upgrade.
    if ("site_setting", "frontend_og_enabled") in newly_added:
        conn.execute(
            text(
                "UPDATE site_setting SET "
                "frontend_og_enabled = og_enabled, "
                "frontend_og_title = og_title, "
                "frontend_og_description = og_description, "
                "frontend_og_image_filename = og_image_filename"
            )
        )

    # Internal theme key was renamed dccma → recovery-blue. Sweep
    # any stored keys forward each boot — idempotent (no-op once
    # nothing references the old key) and cheap.
    conn.execute(
        text(
            "UPDATE site_setting SET "
            "frontend_theme            = CASE WHEN frontend_theme            = 'dccma' THEN 'recovery-blue' ELSE frontend_theme            END, "
            "frontend_header_template  = CASE WHEN frontend_header_template  = 'dccma' THEN 'recovery-blue' ELSE frontend_header_template  END, "
            "frontend_footer_template  = CASE WHEN frontend_footer_template  = 'dccma' THEN 'recovery-blue' ELSE frontend_footer_template  END, "
            "frontend_homepage_template = CASE WHEN frontend_homepage_template = 'dccma' THEN 'recovery-blue' ELSE frontend_homepage_template END, "
            "frontend_megamenu_template = CASE WHEN frontend_megamenu_template = 'dccma' THEN 'recovery-blue' ELSE frontend_megamenu_template END"
        )
    )


def _utility_bar_seed_items():
    import json as _ub_json

    _ub_left = _ub_json.dumps(
        [
            {
                "kind": "link",
                "label": "Hyperlist (beta)",
                "url": "#",
                "icon": "",
                "open_in_new_tab": False,
            },
        ]
    )
    _ub_right = _ub_json.dumps(
        [
            {
                "kind": "text",
                "label": "CMA 24-Hour Helpline",
                "url": "",
                "icon": "phone",
                "open_in_new_tab": False,
            },
            {
                "kind": "button",
                "label": "855-METH-FREE",
                "url": "tel:+18556384373",
                "icon": "",
                "open_in_new_tab": False,
            },
        ]
    )
    return _ub_left, _ub_right


def _seed_utility_bar(app, conn):
    # Seed the dynamic utility-bar columns from the Recovery Blue
    # header's hardcoded content (Hyperlist beta link on the left,
    # 24-hour helpline on the right, blue-on-white palette). The
    # update runs only on Recovery Blue installs whose utility-bar
    # fields are still entirely null — so once an admin saves their
    # own bar config, this stops touching anything. Safe to re-run
    # every boot: the WHERE clause makes it a no-op past the first
    # successful seed.
    _ub_left, _ub_right = _utility_bar_seed_items()
    # "Empty" matches both NULL and the literal '[]' the save route
    # writes for an empty list — so the seed runs whether the install
    # never touched the form or saved a blank one before the seed
    # was wired up.
    _ub_res = conn.execute(
        text(
            "UPDATE site_setting "
            "SET utility_bar_bg_color    = '#0B5CFF', "
            "    utility_bar_text_color  = '#ffffff', "
            "    utility_bar_left_json   = :left, "
            "    utility_bar_right_json  = :right "
            "WHERE frontend_header_template = 'recovery-blue' "
            "  AND COALESCE(utility_bar_left_json, '[]')  = '[]' "
            "  AND COALESCE(utility_bar_right_json, '[]') = '[]'"
        ),
        {"left": _ub_left, "right": _ub_right},
    )
    app.logger.info("utility_bar seed rowcount=%s", _ub_res.rowcount)
