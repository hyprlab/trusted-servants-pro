# SPDX-License-Identifier: AGPL-3.0-or-later
"""Daily SQLite snapshot.

Runs once per day at app boot:

  - Source: ``app.config["DB_PATH"]`` (the live SQLite file).
  - Destination: ``<DATA_DIR>/backups/tsp-YYYYMMDD.db``.
  - Method: SQLite's online ``.backup()`` API — produces a consistent
    file even while the live DB is being written to (handles WAL etc.).
  - Retention: keeps the most recent ``RETAIN_DAYS`` (default 14)
    snapshots; older ones are pruned.

If today's snapshot already exists, the function is a no-op so multiple
boots in a single day don't pile up duplicates. Any error is swallowed
so a backup failure never blocks the app from coming up — the failure
is logged and the next boot will retry.
"""

import json
import logging
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

RETAIN_DAYS = 14
SNAPSHOT_PREFIX = "tsp-"
SNAPSHOT_SUFFIX = ".db"

# Prefix used for full off-site backup archives. Distinct from the daily
# .db snapshot prefix so the two never collide in listings.
EXPORT_PREFIX = "tsp-export-"
EXPORT_SUFFIX = ".zip"


def _backup_dir(app):
    data_dir = app.config.get("DATA_DIR") or os.environ.get("TSP_DATA_DIR", "/data")
    backups = Path(data_dir) / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    return backups


def _today_key():
    return datetime.utcnow().strftime("%Y%m%d")


def daily_snapshot(app, retain_days=RETAIN_DAYS):
    """Create today's snapshot if it doesn't yet exist; prune old ones.

    Returns the snapshot Path on success, or None if a snapshot already
    existed (or on failure, which is logged but not raised)."""
    db_path = app.config.get("DB_PATH")
    if not db_path or not os.path.exists(db_path):
        logger.warning("daily_snapshot: source DB %r missing — skipping", db_path)
        return None

    backups = _backup_dir(app)
    target = backups / f"{SNAPSHOT_PREFIX}{_today_key()}{SNAPSHOT_SUFFIX}"

    if target.exists():
        # Prune anyway so an admin who reduces RETAIN_DAYS sees the
        # change apply on the next boot.
        _prune(backups, retain_days)
        return None

    # Use SQLite's online backup API — copies the DB safely even if a
    # concurrent worker is writing. shutil.copy would race with the WAL.
    src_conn = None
    dst_conn = None
    try:
        src_conn = sqlite3.connect(db_path)
        dst_conn = sqlite3.connect(str(target))
        src_conn.backup(dst_conn)
        logger.info(
            "daily_snapshot: wrote %s (%d bytes)", target, target.stat().st_size if target.exists() else 0
        )
    except Exception as e:  # noqa: BLE001
        logger.error("daily_snapshot: backup failed: %s", e, exc_info=True)
        # Don't leave a partial / corrupt file behind
        try:
            if target.exists():
                target.unlink()
        except OSError:
            pass
        return None
    finally:
        if dst_conn is not None:
            try:
                dst_conn.close()
            except Exception:
                pass
        if src_conn is not None:
            try:
                src_conn.close()
            except Exception:
                pass

    _prune(backups, retain_days)
    return target


def _prune(backups, retain_days):
    """Delete snapshots older than retain_days. Filenames carry their
    date so the cutoff is computed on filename, not file mtime
    (resilient to manual touch/restore of older files)."""
    cutoff = (datetime.utcnow() - timedelta(days=retain_days)).strftime("%Y%m%d")
    for f in backups.glob(f"{SNAPSHOT_PREFIX}*{SNAPSHOT_SUFFIX}"):
        # Pull the YYYYMMDD chunk between prefix and suffix.
        stem = f.name[len(SNAPSHOT_PREFIX) : -len(SNAPSHOT_SUFFIX)]
        if not stem.isdigit() or len(stem) != 8:
            continue
        if stem < cutoff:
            try:
                f.unlink()
                logger.info("daily_snapshot: pruned %s", f.name)
            except OSError as e:
                logger.warning("daily_snapshot: could not prune %s: %s", f.name, e)


# Dedicated subdir of the data volume for the off-site backup path's
# transient files. Keeping them out of the data-volume root means the live
# data files (``tsp.db``, ``zoom.key``, ``uploads/``, the ``backups/``
# snapshot dir) never share a directory with throwaway archives, and the
# orphan sweep operates on a directory that, by construction, holds ONLY
# disposable files.
TEMP_SUBDIR = "temp"

# Temp-file prefixes written to the temp dir by the off-site backup path.
# Each is normally removed in a ``finally`` once its upload completes — but
# an interrupted run (container restart mid deploy, OOM, crash during a slow
# chunked upload) never reaches that cleanup, orphaning a full-size archive.
# These two prefixes are the ONLY things the sweep touches: ``tsp-export-*``
# is the plaintext export archive (and its VACUUM'd DB copy), ``tsp-e2ee-*``
# is the TS Pro Backup public-key ciphertext. Both are exclusively transient,
# and the sweep only ever runs inside ``<DATA_DIR>/temp`` — so it can never
# reach a live data file even by accident.
ORPHAN_TEMP_PREFIXES = ("tsp-export-", "tsp-e2ee-")

# Only sweep temp files older than this. A backup that is *currently* being
# written (a concurrent run, or one that started moments ago) has a fresh
# mtime and is left untouched; only genuinely-abandoned orphans are removed.
ORPHAN_MIN_AGE_SECONDS = 60 * 60  # 1 hour


def _data_dir(app):
    """The data volume root — the parent of the uploads dir, matching how
    ``build_export_archive`` derives it, with config/env fallbacks."""
    upload_dir = app.config.get("UPLOAD_FOLDER") or ""
    if upload_dir:
        return os.path.dirname(upload_dir.rstrip("/"))
    return app.config.get("DATA_DIR") or os.environ.get("TSP_DATA_DIR", "/data")


def _temp_dir(app):
    """The dedicated scratch dir for transient backup files: ``<DATA_DIR>/temp``.

    ``TSP_TMP_DIR`` still overrides the location wholesale for installs that
    mount a dedicated scratch volume. Created on demand. Returns None only if
    the directory can't be created — callers then fall back to the system
    temp dir (``tempfile`` default) or skip the sweep."""
    override = os.environ.get("TSP_TMP_DIR")
    base = override if override else os.path.join(_data_dir(app), TEMP_SUBDIR)
    try:
        os.makedirs(base, exist_ok=True)
        return base
    except OSError:
        return None


def sweep_orphan_temp_files(app, min_age_seconds=ORPHAN_MIN_AGE_SECONDS):
    """Delete abandoned off-site backup temp files from ``<DATA_DIR>/temp``.

    Removes files whose name starts with one of ``ORPHAN_TEMP_PREFIXES`` and
    whose mtime is older than ``min_age_seconds`` (so a backup in flight is
    never touched). Returns the number of bytes reclaimed. Never raises —
    a cleanup failure must never block boot or a backup run."""
    scratch = _temp_dir(app)
    reclaimed = 0
    if not scratch:
        return 0
    try:
        entries = os.listdir(scratch)
    except OSError:
        return 0
    now = datetime.utcnow().timestamp()
    for name in entries:
        if not name.startswith(ORPHAN_TEMP_PREFIXES):
            continue
        path = os.path.join(scratch, name)
        try:
            st = os.stat(path)
            if not os.path.isfile(path):
                continue
            if (now - st.st_mtime) < min_age_seconds:
                continue  # fresh — could be an in-flight backup
            size = st.st_size
            os.unlink(path)
            reclaimed += size
            logger.info("sweep_orphan_temp_files: removed %s (%d bytes)", name, size)
        except OSError as e:
            logger.warning("sweep_orphan_temp_files: could not remove %s: %s", name, e)
    if reclaimed:
        logger.info("sweep_orphan_temp_files: reclaimed %d bytes from %s", reclaimed, scratch)
    return reclaimed


def build_export_archive(app):
    """Produce a full app backup archive at a temp path.

    Mirrors the Data tab's manual export: a zip containing tsp.db (via
    SQLite ``VACUUM INTO`` for a consistent snapshot), the uploads/
    directory, the zoom.key encryption key (required to decrypt stored
    credentials post-restore), and a manifest.json describing format.

    Returns ``(zip_path: str, archive_name: str, size_bytes: int)``. The
    caller owns the temp file and is responsible for unlinking it. We
    name the file with a UTC timestamp so the same scheduler firing twice
    in a minute still produces distinct names.
    """
    upload_dir = app.config["UPLOAD_FOLDER"]
    data_dir = os.path.dirname(upload_dir.rstrip("/"))
    db_path = app.config.get("DB_PATH") or os.path.join(data_dir, "tsp.db")

    # VACUUM INTO writes a fully-formed copy of the DB regardless of WAL
    # state — same guarantee as the daily .backup() snapshot, but
    # invoked via the SQLAlchemy engine so it works in any request /
    # background context without needing a raw sqlite3 connect.
    # Scratch files (the VACUUM copy and the in-progress zip) go in a
    # dedicated ``<DATA_DIR>/temp`` subdir on the data volume, NOT the system
    # temp dir. /tmp is frequently a small tmpfs or a space-constrained
    # container overlay; VACUUM INTO needs roughly the full DB size in free
    # space and fails with "database or disk is full" there. The data volume
    # already holds tsp.db + uploads, so it's guaranteed to have room. Using a
    # ``temp`` subdir (rather than the volume root) keeps live data files and
    # throwaway archives in separate directories. ``_temp_dir`` honours the
    # TSP_TMP_DIR override and returns None if the dir can't be created, in
    # which case we fall back to the system temp dir.
    scratch_dir = _temp_dir(app)

    from .models import db as _db

    tmp_db = tempfile.NamedTemporaryFile(prefix="tsp-export-", suffix=".db", dir=scratch_dir, delete=False)
    tmp_db.close()
    os.unlink(tmp_db.name)
    with _db.engine.connect() as conn:
        conn.exec_driver_sql(f"VACUUM INTO '{tmp_db.name}'")

    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    archive_name = f"{EXPORT_PREFIX}{stamp}{EXPORT_SUFFIX}"
    tmp_zip = tempfile.NamedTemporaryFile(prefix="tsp-export-", suffix=".zip", dir=scratch_dir, delete=False)
    tmp_zip.close()

    # Capture context the importer uses to decide whether to scrub
    # domain-bound settings (currently Turnstile) post-restore. ``source_host``
    # is best-effort: only available when the export runs inside a request
    # (manual export from the Data tab); scheduled background exports leave
    # it None and the importer treats missing as "host unknown → scrub".
    src_host = None
    try:
        from flask import has_request_context
        from flask import request as _req

        if has_request_context():
            src_host = _req.host
    except Exception:  # noqa: BLE001 — manifest field is best-effort context
        src_host = None
    try:
        from .models import SiteSetting as _SS

        _ss = _SS.query.first()
        _turnstile_was_on = bool(_ss and _ss.turnstile_enabled)
    except Exception:  # noqa: BLE001 — same; missing manifest hint is fine
        _turnstile_was_on = False

    manifest = {
        "app": "trusted-servants-pro",
        "format_version": 2,
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "source_host": src_host,
        "turnstile_enabled_at_export": _turnstile_was_on,
        "db_filename": "tsp.db",
        "uploads_dir": "uploads/",
        "fernet_key_filename": "zoom.key",
        "note": (
            "Restore by importing through the Data tab, or extract into "
            "the target's data directory (replacing tsp.db, uploads/, and "
            "zoom.key) before first boot. zoom.key is required to decrypt "
            "Zoom credentials. On import to a different host, Turnstile is "
            "auto-disabled — the sitekey is domain-bound and would lock the "
            "admin out at login."
        ),
    }
    zoom_key_path = os.path.join(data_dir, "zoom.key")
    try:
        with zipfile.ZipFile(tmp_zip.name, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            z.write(tmp_db.name, arcname="tsp.db")
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
            if os.path.isfile(zoom_key_path):
                z.write(zoom_key_path, arcname="zoom.key")
            if os.path.isdir(upload_dir):
                for root, _, files in os.walk(upload_dir):
                    for fname in files:
                        full = os.path.join(root, fname)
                        rel = os.path.relpath(full, upload_dir)
                        z.write(full, arcname=os.path.join("uploads", rel))
    finally:
        try:
            os.unlink(tmp_db.name)
        except OSError:
            pass

    size = os.path.getsize(tmp_zip.name)
    return tmp_zip.name, archive_name, size


# Plaintext chunk size for streamed archive encryption. Each chunk is
# sealed and authenticated on its own, so peak memory is a few MB
# regardless of total archive size — a 4 GB backup encrypts in the same
# footprint as a 4 MB one.
_ENC_CHUNK = 4 * 1024 * 1024
_ENC_MAGIC = b"TSPB"
_ENC_TAG = 16
# scrypt cost for the passphrase: N = 2**17, r = 8, p = 1 (about 128 MB for
# a moment, once per archive). The exponent is stored in the header, so it
# can be raised later without orphaning older archives.
_ENC_SCRYPT_LOG_N = 17


def _archive_key(passphrase: str, salt: bytes, log_n: int) -> bytes:
    import hashlib

    n = 1 << log_n
    return hashlib.scrypt(
        passphrase.encode(), salt=salt, n=n, r=8, p=1, maxmem=128 * n * 8 + (1 << 20), dklen=32
    )


def _archive_nonce(counter: int, last: bool) -> bytes:
    return counter.to_bytes(11, "big") + (b"\x01" if last else b"\x00")


def encrypt_archive_file(src_path: str, passphrase: str) -> str:
    """Wrap a zip with passphrase-based AES-256-GCM encryption, streamed in
    chunks so memory stays flat on multi-hundred-MB / multi-GB archives.

    Derives a 256-bit key from the passphrase with scrypt and a fresh
    16-byte salt, then writes ``<src>.enc``: a header followed by the
    archive in sealed chunks. Returns the new path. Caller unlinks both src
    and result.

    Format:
        offset 0  : 4 bytes  magic   b"TSPB"
        offset 4  : 1 byte   version 0x03
        offset 5  : 16 bytes salt
        offset 21 : 1 byte   scrypt cost exponent (N = 2**value)
        offset 22 : chunks until EOF, each up to 4 MiB of plaintext sealed
                    with AES-256-GCM (ciphertext || 16-byte tag), the 22
                    header bytes as associated data
                      nonce = chunk counter (11 bytes, big endian)
                              || last flag (1 byte)

    There is always at least one chunk and only the final one carries last
    flag 1, so an archive cut off at a chunk boundary fails to verify.

    Versions 0x02 (length-prefixed Fernet tokens, PBKDF2) and 0x01 (one
    Fernet token), written before 4.0, are still read by
    ``decrypt_archive_file`` so older backups restore.
    """
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    if not passphrase:
        raise ValueError("passphrase required for archive encryption")

    salt = os.urandom(16)
    header = _ENC_MAGIC + bytes([3]) + salt + bytes([_ENC_SCRYPT_LOG_N])
    aead = AESGCM(_archive_key(passphrase, salt, _ENC_SCRYPT_LOG_N))

    dst_path = src_path + ".enc"
    with open(src_path, "rb") as src, open(dst_path, "wb") as dst:
        dst.write(header)
        counter = 0
        chunk = src.read(_ENC_CHUNK)
        while True:
            following = src.read(_ENC_CHUNK)
            dst.write(aead.encrypt(_archive_nonce(counter, not following), chunk, header))
            if not following:
                break
            chunk, counter = following, counter + 1
    return dst_path


def decrypt_archive_file(src_path: str, passphrase: str) -> str:
    """Inverse of ``encrypt_archive_file``. Returns the decrypted temp path.

    Handles the current v0x03 format (AES-256-GCM chunks) and the two
    written before 4.0: the streamed v0x02 Fernet frames and the v0x01
    single token, so older archives still restore. A v0x03 chunk is
    written out only after its tag has verified."""
    import base64
    import struct

    from cryptography.exceptions import InvalidTag
    from cryptography.fernet import Fernet, InvalidToken
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    # Stage the decrypted zip next to the source (on the data volume),
    # not /tmp — a full-portal archive can be large and /tmp is often
    # space-constrained. os.environ override mirrors build_export_archive.
    scratch_dir = os.environ.get("TSP_TMP_DIR") or os.path.dirname(os.path.abspath(src_path)) or None

    with open(src_path, "rb") as src:
        magic = src.read(4)
        if magic != _ENC_MAGIC:
            raise ValueError("not a TSP encrypted archive (bad magic)")
        version = src.read(1)
        salt = src.read(16)
        if version == bytes([3]):
            cost = src.read(1)
            # The stored cost is bounded: a tampered header must not be able
            # to ask for an absurd amount of memory.
            if len(salt) != 16 or len(cost) != 1 or not 14 <= cost[0] <= 20:
                raise ValueError("truncated or damaged encrypted archive (header)")
            header = magic + version + salt + cost
            aead = AESGCM(_archive_key(passphrase, salt, cost[0]))
        elif version in (bytes([1]), bytes([2])):
            kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=480_000)
            key = base64.urlsafe_b64encode(kdf.derive(passphrase.encode()))
            f = Fernet(key)
        else:
            raise ValueError(f"unsupported archive version {version!r}")

        tmp = tempfile.NamedTemporaryFile(prefix="tsp-restore-", suffix=".zip", dir=scratch_dir, delete=False)
        try:
            if version == bytes([3]):
                sealed = _ENC_CHUNK + _ENC_TAG
                counter = 0
                chunk = src.read(sealed)
                while True:
                    following = src.read(sealed)
                    tmp.write(aead.decrypt(_archive_nonce(counter, not following), chunk, header))
                    if not following:
                        break
                    chunk, counter = following, counter + 1
            elif version == bytes([2]):
                # Streamed frames: [uint32 len][token] until EOF.
                while True:
                    hdr = src.read(4)
                    if not hdr:
                        break
                    if len(hdr) != 4:
                        raise ValueError("truncated encrypted archive (frame header)")
                    (length,) = struct.unpack(">I", hdr)
                    token = src.read(length)
                    if len(token) != length:
                        raise ValueError("truncated encrypted archive (frame body)")
                    tmp.write(f.decrypt(token))
            elif version == bytes([1]):
                # Legacy single token covering the whole file.
                tmp.write(f.decrypt(src.read()))
            else:
                raise ValueError(f"unsupported archive version {version!r}")
        except (InvalidToken, InvalidTag) as e:
            tmp.close()
            os.unlink(tmp.name)
            raise ValueError("wrong passphrase or corrupt archive") from e
        except Exception:
            tmp.close()
            try:
                os.unlink(tmp.name)
            except OSError:
                pass
            raise
        tmp.close()
    return tmp.name


def list_snapshots(app):
    """Return a list of (Path, datetime, size_bytes) tuples for the
    snapshots currently on disk, newest first."""
    backups = _backup_dir(app)
    out = []
    for f in backups.glob(f"{SNAPSHOT_PREFIX}*{SNAPSHOT_SUFFIX}"):
        stem = f.name[len(SNAPSHOT_PREFIX) : -len(SNAPSHOT_SUFFIX)]
        if not stem.isdigit() or len(stem) != 8:
            continue
        try:
            dt = datetime.strptime(stem, "%Y%m%d")
        except ValueError:
            continue
        try:
            size = f.stat().st_size
        except OSError:
            size = 0
        out.append((f, dt, size))
    out.sort(key=lambda x: x[1], reverse=True)
    return out
