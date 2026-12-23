# SPDX-License-Identifier: AGPL-3.0-or-later
"""The TS Pro Backup destination: an end-to-end encrypted HTTP server
(``/api/v1``), every archive encrypted to its public key before upload."""

import os

from .common import BackendError, RemoteFile
from .multipart import MultipartFile

# ─────────────────────────────────────────────────────────────────────
# TS Pro Backup (off-site, end-to-end encrypted HTTP destination)
# ─────────────────────────────────────────────────────────────────────

# Sent on every request to a TS Pro Backup server: the public-key envelopes
# this portal can produce. A server whose site has a post-quantum key hands
# it out only to a client that names TSPEPK02; one that sends nothing is
# taken for a TS Pro older than 4.0.
TSPRO_BACKUP_E2EE_HEADERS = {"X-TSPro-E2EE": "TSPEPK01, TSPEPK02"}


class TSProBackupBackend:
    """Push backups to a TS Pro Backup server over its ``/api/v1`` API.

    Unlike the other backends this one is **end-to-end encrypted**: the
    destination issues this site a keypair and we encrypt every archive to
    the server's *public* key (``app.pubkey``) before upload, so the server
    only ever stores ciphertext it cannot read. A current key is a hybrid of
    X25519 and ML-KEM-1024 and gives a ``TSPEPK02`` envelope; a key the
    server issued before its 2.0 is X25519 only and gives ``TSPEPK01``. Only the operator's private key — entered at restore time, never
    sent here — can decrypt. ``fetch`` therefore returns ciphertext; the
    restore flow decrypts it with the private key.

    The server identifies backups by integer id, not filename, so ``list``
    caches a name→id map that ``delete`` reuses. Retention is primarily the
    server's job (its per-site GFS policy); the scheduler's ``retain_count``
    acts as a secondary cap via ``delete``.
    """

    def __init__(
        self,
        api_base_url,
        api_key,
        public_key,
        scope="full",
        timeout=120,
        callback_url="",
        restore_token="",
        restore_enabled=False,
    ):
        self.base = (api_base_url or "").rstrip("/")
        self.api_key = api_key or ""
        self.public_key = public_key or ""
        self.scope = scope or "full"
        self.timeout = timeout
        # Remote-restore pairing: published to the server in open() so it
        # knows how to push a backup back to us and how to authenticate it.
        self.callback_url = (callback_url or "").rstrip("/")
        self.restore_token = restore_token or ""
        self.restore_enabled = bool(restore_enabled)
        self._sess = None
        self._ids = {}  # remote_name -> backup id, populated by list()
        # Chunked-upload capability, learned from /ping in open(). When the
        # encrypted archive exceeds one chunk we split it so a body-size-
        # limited proxy (e.g. Cloudflare's 100 MiB cap) can't reject it.
        self._chunked = False
        self._chunk_mb = 90

    # ── helpers ────────────────────────────────────────────────────
    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}", **TSPRO_BACKUP_E2EE_HEADERS}

    def _url(self, path):
        return f"{self.base}{path}"

    def _check(self, resp, what):
        if resp.status_code in (200, 201):
            return
        try:
            msg = resp.json().get("error") or resp.text
        except Exception:  # noqa: BLE001
            msg = resp.text
        if resp.status_code in (401, 403):
            raise BackendError(f"TS Pro Backup auth failed: {msg}")
        raise BackendError(f"TS Pro Backup {what} failed (HTTP {resp.status_code}): {msg}")

    # ── lifecycle ──────────────────────────────────────────────────
    def open(self):
        import requests

        if not self.base:
            raise BackendError("TS Pro Backup: no API URL configured")
        self._sess = requests.Session()
        try:
            r = self._sess.get(self._url("/ping"), headers=self._headers(), timeout=self.timeout)
        except requests.RequestException as e:
            raise BackendError(f"TS Pro Backup connect failed: {e}") from e
        self._check(r, "ping")
        caps = r.json()
        self._chunked = bool(caps.get("chunked_upload"))
        try:
            self._chunk_mb = max(1, int(caps.get("max_chunk_mb") or 90))
        except (TypeError, ValueError):
            self._chunk_mb = 90
        server_pub = caps.get("e2ee_public_key")
        # Adopt the server's key if we don't have one yet; refuse to upload
        # to a *different* key than the admin confirmed (a silent server-side
        # rotation would make backups undecryptable with the stored private
        # key) — the admin must re-confirm via "Test connection".
        if server_pub:
            from .. import pubkey

            if not self.public_key:
                self.public_key = server_pub
            elif pubkey.is_post_quantum(self.public_key) and not pubkey.is_post_quantum(server_pub):
                # Never step down from a post-quantum key, even on a re-test.
                raise BackendError(
                    "TS Pro Backup: the server now offers an older key that is not "
                    "post-quantum, for a target that has a post-quantum one. Nothing "
                    "was sent. Rotate the site's keypair in the backup server's "
                    "console, then test the connection."
                )
            elif server_pub != self.public_key:
                raise BackendError(
                    "TS Pro Backup: the server's encryption key changed since this "
                    "target was configured. Re-test the connection to adopt the new "
                    "key — and keep the old private key to restore existing backups."
                )
        if not self.public_key:
            raise BackendError(
                "TS Pro Backup: server provided no encryption key. Rotate the site's "
                "keypair in the backup server console, then re-test the connection."
            )

        # Publish (or clear) our remote-restore pairing if the server supports
        # it. Best-effort: a registration failure must never block a backup —
        # remote restore is a recovery convenience, not part of the upload.
        if caps.get("remote_restore"):
            payload = {
                "restore_enabled": bool(self.restore_enabled and self.callback_url and self.restore_token)
            }
            if payload["restore_enabled"]:
                payload["callback_url"] = self.callback_url
                payload["restore_token"] = self.restore_token
            try:
                self._sess.post(
                    self._url("/register"), headers=self._headers(), json=payload, timeout=self.timeout
                )
            except requests.RequestException:
                pass

    def put(self, local_path, remote_name):
        import os as _os
        import tempfile

        from .. import pubkey

        enc_path = None
        try:
            # Encrypt alongside the source zip (on the data volume), not
            # /tmp — the ciphertext is ~the size of the full archive and
            # /tmp is often a small tmpfs / constrained overlay.
            _scratch = (
                _os.environ.get("TSP_TMP_DIR") or _os.path.dirname(_os.path.abspath(local_path)) or None
            )
            fd, enc_path = tempfile.mkstemp(prefix="tsp-e2ee-", suffix=pubkey.EXT, dir=_scratch)
            _os.close(fd)
            try:
                pubkey.encrypt_to_pubkey(local_path, enc_path, self.public_key)
            except pubkey.E2EEKeyError as e:
                raise BackendError(f"TS Pro Backup: bad encryption key — {e}") from e
            upload_name = remote_name + pubkey.EXT
            chunk_bytes = self._chunk_mb * 1024 * 1024
            # Chunk when the server supports it and the ciphertext exceeds a
            # single chunk; otherwise one request is simpler.
            if self._chunked and _os.path.getsize(enc_path) > chunk_bytes:
                self._put_chunked(enc_path, upload_name, chunk_bytes)
            else:
                self._put_single(enc_path, upload_name)
        finally:
            if enc_path and _os.path.exists(enc_path):
                try:
                    _os.unlink(enc_path)
                except OSError:
                    pass

    def _post_part(self, path, fields, name, filename, fh, start, length):
        """POST ``fields`` and one stretch of an open file, streamed from
        disk so that memory use doesn't depend on its size."""
        body = MultipartFile(fields, name, filename, fh, start, length)
        return self._sess.post(
            self._url(path),
            headers={**self._headers(), "Content-Type": body.content_type},
            data=body,
            timeout=None,  # large archives; no read timeout
        )

    def _put_single(self, enc_path, upload_name):
        try:
            with open(enc_path, "rb") as fh:
                size = os.path.getsize(enc_path)
                r = self._post_part("/backups", {"scope": self.scope}, "file", upload_name, fh, 0, size)
        except Exception as e:  # noqa: BLE001
            raise BackendError(f"TS Pro Backup upload failed: {e}") from e
        self._check(r, "upload")

    def _put_chunked(self, enc_path, upload_name, chunk_bytes):
        """Split the ciphertext into <=chunk_bytes parts, POST each to
        /backups/chunk, then /backups/finalize to reassemble + ingest.
        Each request stays under the fronting proxy's body limit."""
        import math
        import uuid

        total = os.path.getsize(enc_path)
        n = max(1, math.ceil(total / chunk_bytes))
        upload_id = str(uuid.uuid4())
        try:
            with open(enc_path, "rb") as fh:
                for index in range(n):
                    start = index * chunk_bytes
                    r = self._post_part(
                        "/backups/chunk",
                        {"upload_id": upload_id, "chunk_index": str(index), "total_chunks": str(n)},
                        "chunk",
                        f"{index:08d}.bin",
                        fh,
                        start,
                        min(chunk_bytes, total - start),
                    )
                    self._check(r, f"chunk {index + 1}/{n}")
            r = self._sess.post(
                self._url("/backups/finalize"),
                headers=self._headers(),
                data={
                    "upload_id": upload_id,
                    "scope": self.scope,
                    "filename": upload_name,
                    "total_chunks": n,
                },
                timeout=None,
            )
        except BackendError:
            raise
        except Exception as e:  # noqa: BLE001
            raise BackendError(f"TS Pro Backup chunked upload failed: {e}") from e
        self._check(r, "finalize")

    def list(self) -> list[RemoteFile]:
        import requests

        try:
            r = self._sess.get(
                self._url("/backups"),
                headers=self._headers(),
                params={"scope": self.scope},
                timeout=self.timeout,
            )
        except requests.RequestException as e:
            raise BackendError(f"TS Pro Backup list failed: {e}") from e
        self._check(r, "list")
        out, self._ids = [], {}
        for b in r.json().get("backups", []):
            name = b.get("name") or f"backup-{b['id']}"
            self._ids[name] = b["id"]
            out.append(RemoteFile(name=name, size=b.get("stored_size") or b.get("size") or 0, mtime=0))
        out.sort(key=lambda rf: rf.name, reverse=True)
        return out

    def _backup_id(self, remote_name):
        if remote_name not in self._ids:
            # Refresh the map once, for a call without a list() before it.
            self.list()
        bid = self._ids.get(remote_name)
        if bid is None:
            raise BackendError(f"TS Pro Backup: no stored backup named {remote_name!r}")
        return bid

    def delete(self, remote_name):
        import requests

        bid = self._backup_id(remote_name)
        try:
            r = self._sess.delete(self._url(f"/backups/{bid}"), headers=self._headers(), timeout=self.timeout)
        except requests.RequestException as e:
            raise BackendError(f"TS Pro Backup delete failed: {e}") from e
        self._check(r, "delete")

    def fetch(self, remote_name, local_path):
        """Download the stored (still-encrypted) archive. The restore flow
        decrypts it with the operator's private key."""
        import requests

        bid = self._backup_id(remote_name)
        try:
            with self._sess.get(
                self._url(f"/backups/{bid}/download"), headers=self._headers(), stream=True, timeout=None
            ) as r:
                self._check(r, "fetch")
                with open(local_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            f.write(chunk)
        except requests.RequestException as e:
            raise BackendError(f"TS Pro Backup fetch failed: {e}") from e

    def close(self):
        if self._sess is not None:
            try:
                self._sess.close()
            except Exception:
                pass
            self._sess = None
