# SPDX-License-Identifier: AGPL-3.0-or-later
"""How the off-site backups are doing, for the overview's Backups card."""

from .models import BackupRun, BackupTarget

RECENT = 4


def summary():
    """The counts of targets by state, the last good run, the next one, and
    the latest few runs."""
    targets = BackupTarget.query.all()
    states = [target.last_status or "never_run" for target in targets]
    ahead = [target.next_run_at for target in targets if target.enabled and target.next_run_at]
    last_ok = BackupRun.query.filter_by(status="ok").order_by(BackupRun.finished_at.desc()).first()
    return {
        "backup_summary": {
            "total": len(targets),
            "ok": states.count("ok"),
            "failed": states.count("failed"),
            "never": states.count("never_run"),
            "paused": sum(not target.enabled for target in targets),
            "next_run_at": min(ahead, default=None),
            "last_ok_at": last_ok.finished_at if last_ok else None,
            "last_ok_target": last_ok.target.name if last_ok and last_ok.target else None,
        },
        "backup_recent_runs": BackupRun.query.order_by(BackupRun.started_at.desc()).limit(RECENT).all(),
    }
