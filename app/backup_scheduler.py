# SPDX-License-Identifier: AGPL-3.0-or-later
"""Off-site backup scheduler.

A single daemon thread checks ``BackupTarget.next_run_at`` once a
minute and fires due jobs. Because gunicorn runs multiple workers,
the loop is gated by an exclusive flock on a file in the data
directory — only one worker actually drives the scheduler at a time;
the others sleep harmlessly. If the worker holding the lock dies,
the OS releases the flock and a sibling picks it up on its next tick.

This module owns three responsibilities:

  1. ``run_target(app, target_id, triggered_by)`` — synchronous full
     run: build archive, encrypt if configured, upload, prune remote,
     write BackupRun, update target's status mirror, fire SMTP alert
     on ok→failed transition. Used by the scheduler and by the
     manual "Run now" route.

  2. ``compute_next_run(cron_expr, base)`` — pure helper around
     croniter so the route handlers can compute next_run_at after a
     schedule edit without depending on scheduler state.

  3. ``start_scheduler(app)`` — boot-time entry; spawns the daemon
     thread (no-op if the lock is held). Safe to call multiple times.

Failures during a run are caught and recorded; they never raise out
of run_target. The scheduler itself logs and continues — one busted
target can't stop the others.
"""

import contextlib
import errno
import logging
import os
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

# Tick interval. One minute matches the resolution of standard cron
# expressions; shorter would burn CPU for no benefit.
TICK_SECONDS = 60

# Shortest wait before a target whose run failed or was cut short is tried
# again, for whatever stopped it to clear.
RETRY_COOLDOWN_SECONDS = 10 * 60

# Stored on a run whose process died; two in a row stop the retries.
INTERRUPTED = "Interrupted — the server restarted while this backup was in progress."


def _lock_path(app):
    data_dir = app.config.get("DATA_DIR") or os.environ.get("TSP_DATA_DIR", "/data")
    return Path(data_dir) / ".backup-scheduler.lock"


def _try_acquire_lock(path):
    """Open + non-blocking flock. Returns the open file handle on
    success, None if another process already holds the lock.

    The handle must be kept open for the lifetime of the holder — when
    it's garbage-collected the lock releases. We stash it on the thread
    so it survives.
    """
    import fcntl

    fh = open(path, "w")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        fh.close()
        if e.errno in (errno.EAGAIN, errno.EWOULDBLOCK):
            return None
        raise
    fh.write(f"{os.getpid()}\n")
    fh.flush()
    return fh


def compute_next_run(cron_expr, base=None):
    """Return the next datetime ``cron_expr`` fires after ``base`` (UTC).

    Falls back to base+1d if the expression is unparseable so a bad
    schedule never wedges the scheduler — the row will still appear in
    the UI as failing-to-parse via the wizard's validator.

    Cron is interpreted in the **site's configured timezone**, not
    UTC, so the operator who types ``0 3 * * *`` gets 3 AM local
    (matching what they see in the UI and the wall clock), not 3 AM
    UTC. We attach the site's zone to the base, hand the aware
    datetime to croniter, then strip the tz so the returned value
    stays naive-UTC — the storage convention every other backup
    column uses. Falls back to UTC interpretation when the site row
    can't be loaded (test fixtures, scheduler-before-app-context, etc.)
    so a missing SiteSetting never breaks the scheduler.
    """

    base = base or datetime.utcnow()
    try:
        from flask import has_app_context

        from .models import SiteSetting as _SS
        from .timezone import site_timezone as _stz

        local_tz = UTC
        if has_app_context():
            try:
                local_tz = _stz(_SS.query.first())
            except Exception:  # noqa: BLE001 — DB hiccup → fall back to UTC
                local_tz = UTC
        base_aware = base.replace(tzinfo=UTC).astimezone(local_tz)
        from croniter import croniter

        it = croniter(cron_expr, base_aware)
        nxt_local = it.get_next(datetime)
        # croniter preserves the tzinfo it was given; convert back to
        # UTC and strip so the stored next_run_at is naive-UTC.
        if nxt_local.tzinfo is None:
            nxt_local = nxt_local.replace(tzinfo=local_tz)
        return nxt_local.astimezone(UTC).replace(tzinfo=None)
    except Exception:  # noqa: BLE001
        logger.warning("compute_next_run: bad cron %r — defaulting to +1d", cron_expr)
        return base + timedelta(days=1)


def _send_failure_email(app, target, error):
    """Email whoever gets the backup alert, if email is set up.

    Fires on ok→failed transition only (caller checks). Best-effort —
    swallow exceptions so a broken SMTP doesn't compound the backup
    failure into an outage.
    """
    try:
        from . import alerts, mail
        from .models import SiteSetting

        ss = SiteSetting.query.first()
        if not ss or not (ss.mail_ready() if hasattr(ss, "mail_ready") else getattr(ss, "smtp_host", None)):
            return
        recipients = alerts.recipients(ss, "backups")
        if not recipients:
            return
        subject = f"[TSP] Backup failed: {target.name}"
        body = (
            f"The scheduled backup target '{target.name}' ({target.kind}) "
            f"failed at {datetime.utcnow().isoformat()}Z.\n\n"
            f"Error: {error}\n\n"
            f"Open Settings → Data → Backups in the app for details."
        )
        ok, err = mail.send_mail(ss, recipients, subject, body)
        if not ok:
            logger.warning("failure email not sent: %s", err)
    except Exception:
        logger.exception("failure-email path errored")


def _start_run(target, triggered_by):
    """Record a run as started, and commit it.

    A scheduled run gives up its slot here, before the work. A worker killed
    partway (out of memory, a redeploy) records nothing more, and a target
    still due would be started again by the next worker at once, and be
    killed again, for as long as the cause lasts."""
    from .models import BackupRun, db

    run = BackupRun(
        target_id=target.id,
        started_at=datetime.utcnow(),
        status="running",
        triggered_by=triggered_by,
    )
    db.session.add(run)
    target.last_status = "running"
    if triggered_by == "schedule":
        target.next_run_at = compute_next_run(target.schedule_cron)
    db.session.commit()
    return run


def _upload(target, local_path, remote_name):
    from .backup_backends import BackendError, make_backend

    backend = make_backend(target)
    backend.open()
    try:
        backend.put(local_path, remote_name)
        # Prune remote retention only after a successful put so
        # a botched upload can't take out the prior good copy.
        remotes = backend.list()
        for rf in remotes[target.retain_count :] if target.retain_count else []:
            try:
                backend.delete(rf.name)
            except BackendError as e:
                logger.warning("prune failed for %s: %s", rf.name, e)
    finally:
        backend.close()


def _build_and_upload(app, target):
    """Build the archive, encrypt it if the target asks, upload it and
    remove the local copies. Returns ``(archive name, bytes uploaded)``."""
    from .backup import build_export_archive, encrypt_archive_file
    from .crypto import decrypt

    local = []
    try:
        path, archive_name, _size = build_export_archive(app)
        local.append(path)
        # TS Pro Backup encrypts to the site's public key inside the
        # backend's put(), so never apply the passphrase layer on top of
        # it — that would double-wrap and the server expects the
        # public-key (TSPEPK02) envelope as the outermost layer.
        if target.encrypt_archive and target.archive_passphrase_enc and target.kind != "tspro_backup":
            passphrase = decrypt(target.archive_passphrase_enc)
            if not passphrase:
                raise RuntimeError("archive encryption configured but passphrase is unreadable")
            path = encrypt_archive_file(path, passphrase)
            local.append(path)
            archive_name = archive_name + ".enc"
        _upload(target, path, archive_name)
        return archive_name, os.path.getsize(path)
    finally:
        for p in local:
            with contextlib.suppress(OSError):
                os.unlink(p)


def _finish_ok(run, target, archive_name, size):
    from .models import db

    run.status = "ok"
    run.archive_name = archive_name
    run.bytes_uploaded = size
    run.finished_at = datetime.utcnow()
    target.last_status = "ok"
    target.last_error = None
    target.last_run_at = run.finished_at
    target.next_run_at = compute_next_run(target.schedule_cron, run.finished_at)
    db.session.commit()
    logger.info("backup target %d (%s) ok: %s (%d bytes)", target.id, target.name, archive_name, size)


def _finish_failed(run_id, target_id, triggered_by, error):
    """Write the failure in a clean session. Returns ``(run, target)``."""
    from .models import BackupRun, BackupTarget, db

    db.session.rollback()
    target = db.session.get(BackupTarget, target_id)
    run = db.session.get(BackupRun, run_id)
    if run is None:
        run = BackupRun(target_id=target_id, started_at=datetime.utcnow(), triggered_by=triggered_by)
        db.session.add(run)
    run.status = "failed"
    run.error_message = str(error)
    run.finished_at = datetime.utcnow()
    target.last_status = "failed"
    target.last_error = str(error)
    target.last_run_at = run.finished_at
    # Push next attempt out so we don't tight-loop on a broken target.
    target.next_run_at = max(
        compute_next_run(target.schedule_cron),
        datetime.utcnow() + timedelta(seconds=RETRY_COOLDOWN_SECONDS),
    )
    db.session.commit()
    logger.error("backup target %d (%s) failed: %s", target.id, target.name, error)
    return run, target


def run_target(app, target_id, triggered_by="schedule"):
    """Execute one backup. Returns the BackupRun row (committed)."""
    from .backup import sweep_orphan_temp_files
    from .models import BackupTarget, db

    with app.app_context():
        target = db.session.get(BackupTarget, target_id)
        if target is None:
            logger.warning("run_target: target %d disappeared", target_id)
            return None

        # Reclaim archives orphaned by a prior interrupted run before we add
        # another. Age-guarded, so a concurrent run's in-flight file is safe.
        try:
            sweep_orphan_temp_files(app)
        except Exception:  # noqa: BLE001 — cleanup must never block a backup
            logger.exception("run_target: orphan sweep failed (continuing)")

        previous_status = target.last_status
        run = _start_run(target, triggered_by)
        run_id = run.id
        try:
            _finish_ok(run, target, *_build_and_upload(app, target))
        except Exception as e:  # noqa: BLE001
            run, target = _finish_failed(run_id, target_id, triggered_by, e)
            if previous_status == "ok":
                _send_failure_email(app, target, e)

        # Detach the row with its columns loaded before this app context
        # (and its session) tears down on ``with`` exit. Otherwise the
        # synchronous callers (run-now, the wizard's first run) read
        # ``run.status`` on a detached instance whose attributes were
        # expired by commit, raising DetachedInstanceError → a 500 that
        # masks the real outcome. refresh() repopulates, expunge() keeps
        # those values readable after detach.
        try:
            db.session.refresh(run)
        except Exception:  # noqa: BLE001 — never let cleanup mask the result
            pass
        db.session.expunge(run)
        return run


def _retry_interrupted(run, now):
    """Give a scheduled run that was cut short one more try, after the
    cooldown. If the run before it was cut short too, the cause is not a
    passing one: leave the target to its schedule."""
    from .models import BackupRun

    target = run.target
    if run.triggered_by != "schedule" or target is None or not target.enabled:
        return
    before = (
        BackupRun.query.filter(BackupRun.target_id == run.target_id, BackupRun.id < run.id)
        .order_by(BackupRun.id.desc())
        .first()
    )
    if before is not None and before.error_message == INTERRUPTED:
        logger.warning("backup target %d interrupted twice in a row; waiting for its schedule", target.id)
        # Already so, unless an older version started the run and left it due.
        target.next_run_at = compute_next_run(target.schedule_cron, now)
        return
    target.next_run_at = now + timedelta(seconds=RETRY_COOLDOWN_SECONDS)


def _reconcile_orphaned_runs(app):
    """Clear backups stuck at 'running' after an interrupted process.

    ``run_target`` is synchronous: it flips ``last_status`` to 'running',
    does the upload, then flips to 'ok'/'failed'. If the process is killed
    mid-run (a deploy/restart, OOM, or a long upload that overran a worker
    timeout — a scheduled 3 AM run is a prime candidate) the final flip
    never happens, so both the BackupRun row and the target's status mirror
    stay 'running' indefinitely and the pill reads "Running…" forever.

    Nothing survives a process restart, so any 'running' row we see at boot
    is necessarily dead. Mark those runs failed-interrupted, plan the retry
    (``_retry_interrupted``) and resync each affected target's status mirror
    to its most recent resolved run.
    """
    from .models import BackupRun, BackupTarget, db

    with app.app_context():
        now = datetime.utcnow()
        orphans = BackupRun.query.filter_by(status="running").order_by(BackupRun.id).all()
        for r in orphans:
            r.status = "failed"
            r.finished_at = r.finished_at or now
            if not r.error_message:
                r.error_message = INTERRUPTED
            _retry_interrupted(r, now)
        stuck_targets = BackupTarget.query.filter_by(last_status="running").all()
        for t in stuck_targets:
            last_done = (
                BackupRun.query.filter(BackupRun.target_id == t.id)
                .filter(BackupRun.status.in_(("ok", "failed")))
                .order_by(BackupRun.started_at.desc())
                .first()
            )
            t.last_status = last_done.status if last_done else "never_run"
        if orphans or stuck_targets:
            db.session.commit()
            logger.info(
                "reconciled %d orphaned 'running' backup run(s), %d stuck target(s)",
                len(orphans),
                len(stuck_targets),
            )


def _tidy_visits(app):
    """Once a day, and at the first tick: old visits become daily totals."""
    from . import visitor_history

    today = datetime.utcnow().date()
    if app.config.get("_VISITS_TIDIED") == today:
        return
    app.config["_VISITS_TIDIED"] = today
    try:
        with app.app_context():
            visitor_history.tidy()
    except Exception:
        logger.exception("scheduler: could not tidy the visits")


def _scheduler_loop(app, lock_handle):
    """Tick loop. Hold the lock for the life of the loop."""
    from . import storage_alert
    from .models import BackupTarget
    from .runbook import reminders

    logger.info("backup scheduler started (pid=%d)", os.getpid())
    while True:
        _tidy_visits(app)
        try:
            with app.app_context():
                now = datetime.utcnow()
                due = (
                    BackupTarget.query.filter(BackupTarget.enabled.is_(True))
                    .filter(BackupTarget.next_run_at.isnot(None))
                    .filter(BackupTarget.next_run_at <= now)
                    .all()
                )
                for t in due:
                    try:
                        run_target(app, t.id, triggered_by="schedule")
                    except Exception:
                        logger.exception("scheduler: unhandled error running target %d", t.id)
        except Exception:
            logger.exception("scheduler tick errored — continuing")
        time.sleep(TICK_SECONDS)
        # After the wait: at the first tick the app is still being set up, and
        # the email needs its template globals.
        storage_alert.check(app)
        reminders.check(app)


def start_scheduler(app):
    """Spawn the scheduler thread if we win the flock.

    Idempotent: re-entering returns the same thread (or None if another
    worker holds the lock). Sets ``next_run_at`` for any target that
    has none yet so newly-created targets land in the next tick.
    """
    if app.config.get("_BACKUP_SCHEDULER_STARTED"):
        return None
    lock_path = _lock_path(app)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = _try_acquire_lock(lock_path)
    if handle is None:
        logger.info("backup scheduler: lock held by another worker, idle")
        app.config["_BACKUP_SCHEDULER_STARTED"] = True
        return None

    # Clear any backups left stuck at 'running' by a previous process that
    # died mid-run — only the lock winner does this so workers don't race.
    try:
        _reconcile_orphaned_runs(app)
    except Exception:
        logger.exception("backup scheduler: failed to reconcile orphaned runs")

    # Seed next_run_at for targets that have none (rows just created,
    # or rows from an upgrade prior to this feature).
    try:
        from .models import BackupTarget, db

        with app.app_context():
            dirty = False
            for t in BackupTarget.query.filter_by(enabled=True).all():
                if t.next_run_at is None:
                    t.next_run_at = compute_next_run(t.schedule_cron)
                    dirty = True
            if dirty:
                db.session.commit()
    except Exception:
        logger.exception("backup scheduler: failed to seed next_run_at")

    t = threading.Thread(target=_scheduler_loop, args=(app, handle), name="backup-scheduler", daemon=True)
    t.start()
    app.config["_BACKUP_SCHEDULER_STARTED"] = True
    app.config["_BACKUP_SCHEDULER_LOCK"] = handle  # keep it alive
    return t
