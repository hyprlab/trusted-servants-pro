# SPDX-License-Identifier: AGPL-3.0-or-later
"""Work done at each boot: bring the database schema and data up to date,
seed what a new install needs, take the daily snapshot and start the
off-site backup scheduler."""

from .. import demo  # TSP demo overlay
from ..migrate_sqlite import _migrate_sqlite
from ..models import db
from ..runbook.starters import add_included as _add_runbook_procedures
from .data_migrations import (
    _backfill_media,
    _migrate_trusted_servant_user_id_nullable,
    _migrate_unique_post_slugs,
)
from .seed import (
    _seed_admin,
    _seed_custom_layouts,
    _seed_footer_layouts,
    _seed_homepage_page,
    _seed_page_layouts,
    _seed_website,
)


def _rename_phone_list_table():
    # Pre-create_all: rename the legacy ``phone_list_entry`` table to
    # ``recovery_contact`` BEFORE create_all runs, so create_all never
    # makes an empty ``recovery_contact`` that would then need dropping
    # (dropping it is a data-loss hazard under the two-worker boot
    # race). Rename only — never drop — and tolerate the race (the
    # loser sees "no such table" / "already exists"). No-op once
    # migrated and on fresh installs.
    from sqlalchemy import text as _text
    from sqlalchemy.exc import OperationalError

    try:
        with db.engine.begin() as _c:
            _names = {r[0] for r in _c.execute(_text("SELECT name FROM sqlite_master WHERE type='table'"))}
            if "phone_list_entry" in _names and "recovery_contact" not in _names:
                _c.execute(_text("ALTER TABLE phone_list_entry RENAME TO recovery_contact"))
    except OperationalError:
        pass


def _create_tables():
    from sqlalchemy.exc import OperationalError

    # Race-safe: two gunicorn workers can both run create_all at boot.
    # The loser sees "table already exists" — tolerate it rather than
    # crashing.
    # On a fresh install two gunicorn workers run this concurrently.
    # create_all() reflects the DB, then issues CREATE TABLE per missing
    # table — so the loser can have its reflection go stale mid-run and
    # abort on "table already exists" with only *part* of the schema
    # built. Swallowing that (as this did) left the worker to continue
    # into _migrate_sqlite and the seeders against a half-built DB.
    # Retrying re-reflects and creates whatever is still missing; if the
    # winner races us again the second attempt is a no-op, and by the
    # third the winner has committed everything.
    for _attempt in range(3):
        try:
            db.create_all()
            break
        except OperationalError as e:
            if "already exists" not in str(e).lower():
                raise


def prepare_database(app):
    with app.app_context():
        _rename_phone_list_table()
        _create_tables()
        _migrate_sqlite(app)
        _seed_admin(app)
        _seed_custom_layouts(app)
        _seed_footer_layouts(app)
        _seed_page_layouts(app)
        # Seed the public `/` homepage Page after page layouts so
        # we can default to the 'page-blank' preset key on the new
        # row without it dangling.
        _seed_homepage_page(app)
        # >>> TSP demo overlay (branch: demo, keep on merge, not on main) >>>
        if demo.enabled():
            demo.seed(app)
        # <<< TSP demo overlay <<<
        _seed_website(app)
        _add_runbook_procedures()
        _backfill_media(app)
        _migrate_unique_post_slugs(app)
        _migrate_trusted_servant_user_id_nullable(app)
        # Secrets stored before 4.0 are Fernet tokens: rewrite them as
        # AES-256-GCM, after copying the database once. It also catches a
        # database restored or imported from an older version.
        from ..crypto import reencrypt_legacy_secrets

        reencrypt_legacy_secrets(app)
        # Boot-time recycle-bin sweep. The Delete Log page also runs
        # this lazily on every visit; the boot sweep covers installs
        # whose admin doesn't routinely open the page.
        try:
            from .. import trash as _trash

            _trash.expire_old()
        except Exception:
            db.session.rollback()


def start_background_jobs(app):
    # Daily SQLite snapshot. Runs every boot; no-op when today's
    # snapshot already exists. Pruned to the most recent 14 days.
    # Defensive — any failure is logged, never raised, so a backup
    # hiccup can't block the app from coming up.
    try:
        from ..backup import daily_snapshot, sweep_orphan_temp_files
        from ..backup import list_snapshots as _list_snapshots

        # Reclaim any off-site backup archives orphaned by an interrupted run
        # (restart/OOM/crash mid-upload) before they pile up on the data volume.
        # TSP demo overlay: no snapshots of an ephemeral demo, which has no
        # off-site backups to leave temp files either.
        if not demo.enabled():
            sweep_orphan_temp_files(app)
            daily_snapshot(app)

        def _snapshots_for_template():
            try:
                return _list_snapshots(app)
            except Exception:  # noqa: BLE001
                return []

        app.jinja_env.globals["db_snapshots"] = _snapshots_for_template
    except Exception:  # noqa: BLE001
        app.logger.exception("daily_snapshot crashed during boot")
        app.jinja_env.globals["db_snapshots"] = lambda: []

    # Off-site backup scheduler — file-locked so only one gunicorn
    # worker drives the loop; the others see the lock and idle.
    try:
        from ..backup_scheduler import start_scheduler

        if not demo.enabled():  # TSP demo overlay
            start_scheduler(app)
    except Exception:  # noqa: BLE001
        app.logger.exception("backup scheduler failed to start")
