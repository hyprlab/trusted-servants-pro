# SPDX-License-Identifier: AGPL-3.0-or-later
"""Off-site backup destinations.

Each backend implements the same minimal interface so the scheduler in
``app.backup_scheduler`` can treat FTP, SFTP, and Dropbox uniformly:

    open()                              — context-manager-ish; raises on auth failure
    put(local_path, remote_name)        — upload one file
    list() -> list[(name, size, mtime)] — list export archives at remote_path
    delete(remote_name)                 — delete one file by name
    fetch(remote_name, local_path)      — download one file
    close()

Backends never delete-then-upload; they upload first and only prune
older files after a successful put, so a transient failure can never
leave the remote without a recent backup.

Heavy imports (asyncssh, dropbox) are deferred inside each class so the
app boots cleanly even if one of those wheels is missing — only the
backend the user actually picks needs its dep installed.
"""

import logging

from .common import BackendError, RemoteFile
from .dropbox import DropboxBackend
from .ftp import FTPBackend
from .sftp import SFTP_CLASSICAL_KEX, SFTP_PQ_KEX, SFTPBackend, ssh_host_key_fingerprint
from .tspro_backup import TSPRO_BACKUP_E2EE_HEADERS, TSProBackupBackend

__all__ = [
    "TSPRO_BACKUP_E2EE_HEADERS",
    "SFTP_CLASSICAL_KEX",
    "SFTP_PQ_KEX",
    "BackendError",
    "DropboxBackend",
    "FTPBackend",
    "RemoteFile",
    "SFTPBackend",
    "TSProBackupBackend",
    "make_backend",
    "ssh_host_key_fingerprint",
]

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────
# Factory
# ─────────────────────────────────────────────────────────────────────


def make_backend(target):
    """Build a backend instance from a BackupTarget row.

    Decrypts credentials with the app's key at call time — we
    deliberately don't cache the plaintext on the model so a credential
    rotation takes effect the next time the scheduler picks the target up.
    """
    from ..crypto import decrypt
    from ..models import db

    kind = target.kind
    if kind == "ftp":
        return FTPBackend(
            host=target.host,
            port=target.port or (21 if not target.use_tls else 21),
            username=target.username or "",
            password=decrypt(target.password_enc) if target.password_enc else "",
            remote_path=target.remote_path or "/",
            use_tls=bool(target.use_tls),
        )
    if kind == "sftp":

        def remember_host_key(host_key):
            # Committed at once: a run that fails later rolls its session back.
            target.sftp_host_key = host_key
            db.session.commit()

        return SFTPBackend(
            host=target.host,
            port=target.port or 22,
            username=target.username or "",
            password=decrypt(target.password_enc) if target.password_enc else None,
            private_key=decrypt(target.private_key_enc) if target.private_key_enc else None,
            remote_path=target.remote_path or "/",
            host_key=target.sftp_host_key,
            on_host_key=remember_host_key,
            require_pq=bool(target.sftp_require_pq),
        )
    if kind == "dropbox":
        return DropboxBackend(
            oauth_token=decrypt(target.oauth_token_enc) if target.oauth_token_enc else "",
            app_key=target.app_key or None,
            app_secret=decrypt(target.app_secret_enc) if target.app_secret_enc else None,
            refresh_token=decrypt(target.refresh_token_enc) if target.refresh_token_enc else None,
            remote_path=target.remote_path or "/",
        )
    if kind == "tspro_backup":
        return TSProBackupBackend(
            api_base_url=target.api_base_url or "",
            api_key=decrypt(target.api_key_enc) if target.api_key_enc else "",
            public_key=target.e2ee_public_key or "",
            callback_url=target.public_url or "",
            restore_token=target.restore_token if target.allow_remote_restore else "",
            restore_enabled=bool(target.allow_remote_restore),
        )
    raise BackendError(f"unknown backup kind {kind!r}")
