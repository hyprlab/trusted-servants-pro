# SPDX-License-Identifier: AGPL-3.0-or-later
"""Backup targets and their runs, and the peers the public website syncs to."""

from datetime import datetime

from .base import db

BACKUP_KINDS = ("ftp", "sftp", "dropbox", "tspro_backup")


BACKUP_STATUS = ("ok", "failed", "running", "never_run")


class BackupTarget(db.Model):
    """An off-site destination for full app backups.

    The archive being uploaded is the same `tsp-export-<stamp>.zip` the
    Data tab's manual export produces (DB + uploads/ + zoom.key). Each
    target has its own schedule + retention; multiple targets can coexist
    so an admin can mirror to e.g. an FTP server daily and Dropbox weekly.
    """

    __tablename__ = "backup_target"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    kind = db.Column(db.String(16), nullable=False)  # ftp | sftp | dropbox | tspro_backup
    enabled = db.Column(db.Boolean, nullable=False, default=False)

    # Connection — FTP/SFTP use host/port/username/password_enc; SFTP can
    # alternatively use private_key_enc.
    #
    # Dropbox: ``oauth_token_enc`` holds a legacy short-lived access
    # token (4-hour lifetime since Dropbox's Sept-2021 auth change) and
    # is kept only for backward compat with pre-2.1.11 targets. New
    # targets store a long-lived OAuth refresh token in
    # ``refresh_token_enc`` plus the app's ``app_key`` (plaintext —
    # half of a public OAuth client id) and ``app_secret_enc``
    # (encrypted) so the SDK can mint a fresh access token on every
    # call. ``DropboxBackend`` prefers the refresh-token path and
    # falls back to the legacy token when the refresh trio is empty.
    host = db.Column(db.String(255))
    port = db.Column(db.Integer)
    username = db.Column(db.String(255))
    password_enc = db.Column(db.LargeBinary)
    private_key_enc = db.Column(db.LargeBinary)
    # SFTP only: the server's public host key as ``<type> <base64>``, saved on
    # the first successful connection and required to match after that. Empty
    # until then, and cleared when the host or port changes.
    sftp_host_key = db.Column(db.Text)
    # SFTP only: refuse to connect unless the server offers post-quantum key
    # exchange. Off by default: post-quantum is used when offered either way.
    sftp_require_pq = db.Column(db.Boolean, nullable=False, default=False)
    oauth_token_enc = db.Column(db.LargeBinary)
    app_key = db.Column(db.String(64))
    app_secret_enc = db.Column(db.LargeBinary)
    refresh_token_enc = db.Column(db.LargeBinary)

    # TS Pro Backup: an off-site, end-to-end-encrypted destination running
    # the tspro-backup server. ``api_base_url`` is its ``/api/v1`` endpoint,
    # ``api_key_enc`` the per-site bearer key (encrypted), and
    # ``e2ee_public_key`` the site's recipient public key that
    # ``TSProBackupBackend`` encrypts every archive to before upload: a
    # ``tsppk2_…`` string of about 2,100 characters (X25519 with ML-KEM-1024),
    # or a short ``tsppk_…`` one from a server older than 2.0. The matching
    # private key is held by the operator out-of-band and is only needed at
    # restore — it is never stored here. (SQLite does not enforce a VARCHAR's
    # length, so the column older installs created as VARCHAR(80) holds it.)
    api_base_url = db.Column(db.String(500))
    api_key_enc = db.Column(db.LargeBinary)
    e2ee_public_key = db.Column(db.Text)

    # Remote restore (TS Pro Backup only). When the admin opts in, the
    # backup server may push a stored backup back to *this* portal — an
    # out-of-band recovery path for when the data is corrupted or the admin
    # is locked out. We mint a shared ``restore_token`` and publish it (plus
    # ``public_url`` — where our inbound /api/v1/restore lives) to the backup
    # server on every backend ``open()``. The token authenticates the push;
    # it is encrypted at rest and is a high-value secret. Off by
    # default — a destructive inbound endpoint must be deliberately enabled.
    allow_remote_restore = db.Column(db.Boolean, nullable=False, default=False)
    restore_token_enc = db.Column(db.LargeBinary)
    public_url = db.Column(db.String(500))
    last_remote_restore_at = db.Column(db.DateTime)

    # FTPS toggle (FTP only). When false, plain FTP — surface a warning
    # in the wizard so the admin opts in deliberately.
    use_tls = db.Column(db.Boolean, nullable=False, default=True)

    # Remote target path. For FTP/SFTP this is a directory; for Dropbox
    # it's an app-folder-relative path that always starts with "/".
    remote_path = db.Column(db.String(500), default="/")

    # Schedule. Stored as a 5-field cron expression so we can present
    # presets in the wizard but accept custom values too.
    schedule_cron = db.Column(db.String(64), nullable=False, default="0 3 * * *")
    retain_count = db.Column(db.Integer, nullable=False, default=14)

    # Optional client-side archive encryption with a passphrase. When on,
    # we derive a key from the passphrase (scrypt) and wrap the
    # zip before upload. Passphrase itself is stored encrypted so
    # the scheduler can use it unattended; losing the zoom.key means the
    # remote archives are unrecoverable, which is exactly what we want.
    encrypt_archive = db.Column(db.Boolean, nullable=False, default=False)
    archive_passphrase_enc = db.Column(db.LargeBinary)

    # Last-run status mirror for fast UI rendering without a join.
    last_run_at = db.Column(db.DateTime)
    last_status = db.Column(db.String(16), default="never_run")
    last_error = db.Column(db.Text)
    next_run_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    runs = db.relationship(
        "BackupRun",
        backref="target",
        cascade="all, delete-orphan",
        order_by="BackupRun.started_at.desc()",
    )

    # ── Remote-restore token helpers ───────────────────────────────
    def ensure_restore_token(self) -> str:
        """Return the plaintext restore token, minting + storing one
        (encrypted) on first use. Stable across calls so the value
        published to the backup server keeps matching what we verify."""
        from ..crypto import decrypt, encrypt

        if self.restore_token_enc:
            existing = decrypt(self.restore_token_enc)
            if existing:
                return existing
        import secrets

        raw = "tsprt_" + secrets.token_urlsafe(32)
        self.restore_token_enc = encrypt(raw)
        return raw

    @property
    def restore_token(self) -> str:
        from ..crypto import decrypt

        return decrypt(self.restore_token_enc) if self.restore_token_enc else ""

    def clear_restore_token(self):
        self.restore_token_enc = None

    def verify_restore_token(self, raw: str) -> bool:
        """Constant-time check of a presented token against the stored one.
        Only valid when remote restore is enabled and a token exists."""
        import hmac

        if not (self.allow_remote_restore and self.restore_token_enc):
            return False
        mine = self.restore_token
        if not mine or not raw:
            return False
        return hmac.compare_digest(mine, raw)


class BackupRun(db.Model):
    """One execution attempt of a BackupTarget — success or failure."""

    __tablename__ = "backup_run"
    id = db.Column(db.Integer, primary_key=True)
    target_id = db.Column(db.Integer, db.ForeignKey("backup_target.id", ondelete="CASCADE"), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    finished_at = db.Column(db.DateTime)
    status = db.Column(db.String(16), nullable=False, default="running")  # running|ok|failed
    archive_name = db.Column(db.String(255))
    bytes_uploaded = db.Column(db.BigInteger)
    error_message = db.Column(db.Text)
    triggered_by = db.Column(db.String(16), default="schedule")  # schedule|manual


class FrontendSyncPeer(db.Model):
    """A paired sibling install for frontend staging sync.

    Lets a developer iterate on the public site on a *dev* copy of the
    portal and then push the result to *prod* (or pull prod's current
    frontend down to dev to start from live state). Only the scoped
    "frontend bundle" moves — settings/theme/nav/layouts/fonts/icons +
    page-builder Pages + referenced assets — never users, meetings,
    libraries, Zoom accounts, or backups. Stories are deliberately left
    alone on the receiving side (they're often submitted/edited on prod).

    Pairing is a single shared secret: the *same* ``token`` lives on both
    installs and authenticates traffic in both directions (each side also
    stores the peer's ``base_url``). It is encrypted at rest and is
    a high-value secret — it gates writes to the public site. The config
    lives in its own table rather than on ``SiteSetting`` on purpose: a
    ``frontend_*`` column would be swept into the synced bundle itself by
    ``app.bundle.fellowship.setting_keys()`` and leak the token to the peer.

    ``allow_inbound`` gates whether this install will serve a pull or
    accept a push *from* the peer; off by default so a destructive inbound
    path is opt-in (the same posture as remote restore). The outbound
    direction — this admin clicking Pull/Push — is always available once a
    peer + token are configured.
    """

    __tablename__ = "frontend_sync_peer"
    id = db.Column(db.Integer, primary_key=True)
    label = db.Column(db.String(128), nullable=False, default="")
    base_url = db.Column(db.String(500), nullable=False, default="")
    token_enc = db.Column(db.LargeBinary)
    allow_inbound = db.Column(db.Boolean, nullable=False, default=False)
    # Which install THIS one is in the pair: "live" (production source of
    # truth — mints the token, serves pulls, accepts pushes) or "staging"
    # (the dev copy that pulls/pushes). Drives the setup wizard's role-scoped
    # fields; "" until the admin picks one. allow_inbound is derived from it
    # (live ⇒ inbound on, staging ⇒ off), so the two stay consistent.
    self_role = db.Column(db.String(16), nullable=False, default="")

    last_pulled_at = db.Column(db.DateTime)  # we pulled FROM the peer
    last_pushed_at = db.Column(db.DateTime)  # we pushed TO the peer
    last_inbound_at = db.Column(db.DateTime)  # the peer pulled/pushed against us

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ── Shared-secret token helpers (mirror BackupTarget) ───────────
    def ensure_token(self) -> str:
        """Return the plaintext token, minting + storing one (
        encrypted) on first use. Stable across calls so the value the
        admin copies to the peer keeps matching what we verify."""
        from ..crypto import decrypt, encrypt

        if self.token_enc:
            existing = decrypt(self.token_enc)
            if existing:
                return existing
        import secrets

        raw = "fesync_" + secrets.token_urlsafe(32)
        self.token_enc = encrypt(raw)
        return raw

    @property
    def token(self) -> str:
        from ..crypto import decrypt

        return decrypt(self.token_enc) if self.token_enc else ""

    def set_token(self, raw: str):
        """Store a token the admin pasted in from the peer (or clear it)."""
        from ..crypto import encrypt

        raw = (raw or "").strip()
        self.token_enc = encrypt(raw) if raw else None

    def clear_token(self):
        self.token_enc = None

    def verify_token(self, raw: str) -> bool:
        """Constant-time check of a presented token against the stored one.
        Only valid when inbound sync is enabled and a token exists."""
        import hmac

        if not (self.allow_inbound and self.token_enc):
            return False
        mine = self.token
        if not mine or not raw:
            return False
        return hmac.compare_digest(mine, raw)
