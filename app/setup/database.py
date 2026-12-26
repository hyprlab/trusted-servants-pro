# SPDX-License-Identifier: AGPL-3.0-or-later
"""How SQLite is opened. With a write-ahead log (WAL) readers and the one
writer don't wait for each other, and a save doesn't wait for the disk: after
a power cut the last few saves may be missing, but the file is sound.

A write-ahead log needs memory that every worker shares, which a folder on a
network share or passed in from another system can't promise. There SQLite
keeps its older way."""

import fcntl
import os
import sqlite3
from contextlib import contextmanager

from sqlalchemy import event

WAIT = 15  # seconds a save waits for the one before it
# File systems, by how their names start, that may not share memory.
_REMOTE = ("nfs", "cifs", "smb", "9p", "fuse", "virtiofs", "fakeowner", "ceph", "gluster", "vboxsf", "prl_fs")


def _file_system(path):
    """The kind of file system a folder is on, or "" when the system doesn't
    say (it isn't Linux)."""
    path, best, kind = os.path.realpath(path), "", ""
    try:
        with open("/proc/self/mountinfo") as mounts:
            for line in mounts:
                before, _, after = line.partition(" - ")
                at = before.split()[4].replace("\\040", " ")
                if len(at) >= len(best) and os.path.commonpath([at, path]) == at:
                    best, kind = at, after.split()[0]
    except (OSError, IndexError, ValueError):
        return ""
    return kind


def set_up(app, engine):
    """Open every connection the way the data folder allows."""
    remote = _file_system(app.config["DATA_DIR"]).startswith(_REMOTE)
    wanted = "delete" if remote else "wal"

    @event.listens_for(engine, "connect")
    def _opened(connection, _record):
        try:
            mode = connection.execute(f"PRAGMA journal_mode={wanted}").fetchone()[0]
        except sqlite3.OperationalError:
            return  # in use by an older worker: a later connection changes it
        if mode == "wal":
            connection.execute("PRAGMA synchronous=NORMAL")


@contextmanager
def one_at_a_time(app):
    """Workers start together. What they do to the database then, one does
    after the other."""
    with open(os.path.join(app.config["DATA_DIR"], ".start.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
