# SPDX-License-Identifier: AGPL-3.0-or-later
"""Encryption of secrets stored in the database.

Zoom, SMTP, IMAP and backup-target credentials, API keys, tokens and MFA
secrets are stored in ``*_enc`` columns, encrypted with AES-256-GCM. A
stored value is::

    b'TSPS2:' + base64url(nonce (12 bytes) || ciphertext || tag (16 bytes))

The AES key is derived with HKDF-SHA512 from the install's key: the
``TSP_FERNET_KEY`` environment variable, or ``zoom.key`` in the data
directory, generated on first boot. Both names date from when the values
were Fernet tokens; the key is the same one, and still has to travel with
the database.

Before 4.0 the values were Fernet tokens (AES-128-CBC with HMAC-SHA256)
under that key. Those are still read, so a database or an export from an
older version opens as it is, and ``reencrypt_legacy_secrets`` rewrites
them at boot.
"""

import base64
import logging
import os
import sqlite3
import time

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from flask import current_app

logger = logging.getLogger(__name__)

PREFIX = b"TSPS2:"
_NONCE_LEN = 12
_HKDF_INFO = b"tspro stored secrets v2 aes-256-gcm"
# The database as it was before its secrets were re-encrypted, kept beside
# the daily snapshots. It is what a return to 3.x would restore.
PRE_UPGRADE_SNAPSHOT = "tsp-before-4.0.db"


def _key_path(app):
    return os.path.join(
        os.path.dirname(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", "")), "zoom.key"
    )


def _aes_key(fernet_key: bytes) -> bytes:
    """The 256-bit AES key for an install key (a Fernet key: 32 random
    bytes, base64url)."""
    raw = base64.urlsafe_b64decode(fernet_key)
    return HKDF(algorithm=hashes.SHA512(), length=32, salt=None, info=_HKDF_INFO).derive(raw)


def init_fernet(app):
    key = os.environ.get("TSP_FERNET_KEY")
    if not key:
        data_dir = os.path.dirname(app.config["SQLALCHEMY_DATABASE_URI"].replace("sqlite:///", ""))
        path = os.path.join(data_dir, "zoom.key")
        if os.path.exists(path):
            with open(path, "rb") as f:
                key = f.read().decode()
        else:
            key = Fernet.generate_key().decode()
            # O_EXCL + mode 0600 at creation: the key file is never
            # world-readable, not even for the instant before a separate
            # chmod would land. If another worker won the creation race,
            # read the key it wrote instead.
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "wb") as f:
                    f.write(key.encode())
            except FileExistsError:
                with open(path, "rb") as f:
                    key = f.read().decode()
    key = key.strip().encode() if isinstance(key, str) else key.strip()
    # Fernet reads values stored before 4.0; AES-256-GCM is what is written.
    app.config["FERNET"] = Fernet(key)
    app.config["SECRETS_AEAD"] = AESGCM(_aes_key(key))


def _as_bytes(token) -> bytes:
    if isinstance(token, str):
        return token.encode()
    return bytes(token)


def is_legacy(token) -> bool:
    """True for a stored value that is not in the current format."""
    return bool(token) and not _as_bytes(token).startswith(PREFIX)


def _seal(aead, value: str) -> bytes:
    nonce = os.urandom(_NONCE_LEN)
    sealed = aead.encrypt(nonce, (value or "").encode(), PREFIX)
    return PREFIX + base64.urlsafe_b64encode(nonce + sealed)


def encrypt(value: str) -> bytes:
    return _seal(current_app.config["SECRETS_AEAD"], value)


def decrypt(token: bytes) -> str:
    if not token:
        return ""
    try:
        token = _as_bytes(token)
        if token.startswith(PREFIX):
            blob = base64.urlsafe_b64decode(token[len(PREFIX) :])
            return (
                current_app.config["SECRETS_AEAD"]
                .decrypt(blob[:_NONCE_LEN], blob[_NONCE_LEN:], PREFIX)
                .decode()
            )
        return current_app.config["FERNET"].decrypt(token).decode()
    except Exception:
        # Decryption fails when (a) the value was stored under a different
        # key (TSP_FERNET_KEY changed or zoom.key replaced), or (b) the
        # value is corrupted. Returning "" silently means
        # the admin sees a previously-set Zoom / OTP password just
        # vanish from the UI with no clue why. Log a warning so the
        # mismatch surfaces in container logs and admins can diagnose.
        # We deliberately do not log the token bytes (could include
        # short-prefix hints about which row failed) — just enough to
        # know the failure happened. Never raise: callers expect a
        # string and a partial DB read would otherwise crash the
        # request.
        try:
            current_app.logger.warning(
                "Stored secret could not be decrypted — encrypted column unreadable. "
                "Most likely cause: TSP_FERNET_KEY or zoom.key was changed "
                "after this value was stored. Re-enter the affected "
                "credential to re-encrypt under the current key."
            )
        except Exception:
            pass
        return ""


def _claim(partial) -> bool:
    """Create ``partial`` exclusively, so that of the workers booting at the
    same moment only one makes the copy. A partial older than five minutes
    was left by a boot that died mid-copy and is replaced."""
    for _ in range(2):
        try:
            os.close(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            return True
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(partial) < 300:
                    return False
                os.unlink(partial)
            except OSError:
                return False
    return False


def _snapshot_before_upgrade(app) -> bool:
    """Copy the database, once, before any stored secret is rewritten. True
    when the copy exists afterwards; False when it could not be made, or
    another worker is making it right now (that worker does the rewrite)."""
    from .backup import _backup_dir

    target = _backup_dir(app) / PRE_UPGRADE_SNAPSHOT
    partial = str(target) + ".partial"
    if target.exists():
        return True
    if not _claim(partial):
        return False
    src = dst = None
    try:
        if target.exists():  # finished by another worker since the check above
            return True
        src = sqlite3.connect(app.config.get("DB_PATH"))
        dst = sqlite3.connect(partial)
        src.backup(dst)
        dst.close()
        dst = None
        os.replace(partial, target)
        logger.warning("wrote %s before re-encrypting stored secrets", target)
        return True
    except Exception as e:  # noqa: BLE001
        logger.error("could not copy the database before re-encrypting stored secrets: %s", e)
        return False
    finally:
        for conn in (dst, src):
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
        try:
            os.unlink(partial)
        except OSError:
            pass


def reencrypt_legacy_secrets(app):
    """Rewrite every stored secret still in the pre-4.0 Fernet format as
    AES-256-GCM. Runs at each boot and does nothing once none are left, so
    a database restored or imported from an older version is brought up to
    date on the restart that follows.

    A value that the current key cannot open (the key was changed since)
    is left as it is. Before the first rewrite the database is copied to
    ``backups/tsp-before-4.0.db``: an older version cannot read the new
    format, so that copy is the way back. No copy, no rewrite.

    Returns ``(rewritten, unreadable)``. Never raises."""
    from sqlalchemy import LargeBinary, select, update

    from .models import db

    try:
        fernet, aead = app.config["FERNET"], app.config["SECRETS_AEAD"]
        pending = []
        for table in db.metadata.sorted_tables:
            cols = [c for c in table.columns if c.name.endswith("_enc") and isinstance(c.type, LargeBinary)]
            keys = list(table.primary_key.columns)
            if not cols or len(keys) != 1:
                continue
            for row in db.session.execute(select(keys[0], *cols)):
                for col, value in zip(cols, row[1:]):
                    if is_legacy(value):
                        pending.append((table, keys[0], row[0], col, bytes(value)))
        db.session.rollback()
        if not pending:
            return 0, 0
        if not _snapshot_before_upgrade(app):
            return 0, 0
        rewritten = unreadable = 0
        for table, key, row_id, col, old in pending:
            try:
                plain = fernet.decrypt(old).decode()
            except Exception:  # noqa: BLE001
                unreadable += 1
                continue
            # Only if the value is still the one read: another worker
            # booting at the same moment may have rewritten it already.
            done = db.session.execute(
                update(table).where(key == row_id, col == old).values({col.name: _seal(aead, plain)})
            )
            rewritten += done.rowcount or 0
        db.session.commit()
        if rewritten:
            logger.warning("re-encrypted %d stored secret(s) with AES-256-GCM", rewritten)
        if unreadable:
            logger.warning(
                "%d stored secret(s) could not be read with the current key and were "
                "left as they are; re-enter them in the app",
                unreadable,
            )
        return rewritten, unreadable
    except Exception:  # noqa: BLE001
        db.session.rollback()
        logger.exception("re-encrypting stored secrets failed; they stay readable as they are")
        return 0, 0
