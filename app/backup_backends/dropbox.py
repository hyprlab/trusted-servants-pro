# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Dropbox destination (the Dropbox HTTP SDK, imported when used)."""

import os

from .common import BackendError, RemoteFile, _is_export_name, _prefer_ipv4

# ─────────────────────────────────────────────────────────────────────
# Dropbox
# ─────────────────────────────────────────────────────────────────────


class DropboxBackend:
    """Uses the Dropbox HTTP SDK.

    Auth: prefers the refresh-token path
    (``app_key`` + ``app_secret`` + ``refresh_token``) so the SDK can mint
    a short-lived access token on every call. Falls back to a raw
    ``oauth_token`` for legacy targets created before Dropbox flipped to
    short-lived-only tokens in Sept 2021; those targets will expire every
    4 hours and the operator needs to upgrade via the Edit page.

    We always normalize the remote path to start with "/" because
    Dropbox rejects relative paths. The 150 MB chunked-upload threshold
    is the SDK's documented cutoff where ``files_upload`` stops being
    safe; below it we use the simple one-shot call, above it
    ``files_upload_session_*``.
    """

    CHUNK = 8 * 1024 * 1024
    SIMPLE_UPLOAD_LIMIT = 150 * 1024 * 1024

    def __init__(self, oauth_token=None, app_key=None, app_secret=None, refresh_token=None, remote_path="/"):
        self.token = oauth_token or None
        self.app_key = app_key or None
        self.app_secret = app_secret or None
        self.refresh_token = refresh_token or None
        self.remote_path = self._normalize(remote_path)
        self._dbx = None

    @staticmethod
    def _normalize(p):
        p = (p or "/").strip()
        if not p.startswith("/"):
            p = "/" + p
        # Dropbox does not want a trailing slash on a folder when joining;
        # collapse "//foo" -> "/foo" and strip trailing "/" (except root).
        while "//" in p:
            p = p.replace("//", "/")
        if len(p) > 1 and p.endswith("/"):
            p = p[:-1]
        return p

    def open(self):
        try:
            import dropbox
        except ImportError as e:
            raise BackendError("Dropbox backend requires the 'dropbox' package") from e
        try:
            # Patch urllib3's family selector while the SDK constructs its
            # HTTP pool — that pool gets reused for all subsequent calls
            # on this client, so v4-only resolution sticks.
            with _prefer_ipv4():
                # Refresh-token path (new targets): SDK auto-mints a
                # fresh short-lived access token on every call using the
                # app credentials + refresh token. No 4-hour expiry pain.
                if self.refresh_token and self.app_key and self.app_secret:
                    self._dbx = dropbox.Dropbox(
                        oauth2_refresh_token=self.refresh_token,
                        app_key=self.app_key,
                        app_secret=self.app_secret,
                        timeout=60,
                    )
                elif self.token:
                    # Legacy raw-token path — kept for pre-2.1.11 targets.
                    self._dbx = dropbox.Dropbox(self.token, timeout=60)
                else:
                    raise BackendError(
                        "Dropbox target is missing credentials. Edit the "
                        "target and supply App key + App secret + an OAuth "
                        "authorization code to upgrade to a refresh-token "
                        "configuration."
                    )
                # check_user is the cheapest authenticated call — fails fast
                # if the token was revoked. Also forces the pool to open
                # its first connection while the patch is active.
                self._dbx.users_get_current_account()
        except dropbox.exceptions.AuthError as e:
            raise BackendError(f"Dropbox auth failed: {e}") from e
        except Exception as e:
            raise BackendError(f"Dropbox connect failed: {e}") from e

    def _full(self, name):
        return f"{self.remote_path}/{name}" if self.remote_path != "/" else f"/{name}"

    def put(self, local_path, remote_name):
        import dropbox
        from dropbox.files import CommitInfo, UploadSessionCursor, WriteMode

        full = self._full(remote_name)
        size = os.path.getsize(local_path)
        try:
            with _prefer_ipv4(), open(local_path, "rb") as f:
                if size <= self.SIMPLE_UPLOAD_LIMIT:
                    self._dbx.files_upload(f.read(), full, mode=WriteMode.overwrite)
                    return
                # Chunked session for large archives.
                session = self._dbx.files_upload_session_start(f.read(self.CHUNK))
                cursor = UploadSessionCursor(session_id=session.session_id, offset=f.tell())
                commit = CommitInfo(path=full, mode=WriteMode.overwrite)
                while f.tell() < size - self.CHUNK:
                    self._dbx.files_upload_session_append_v2(f.read(self.CHUNK), cursor)
                    cursor.offset = f.tell()
                self._dbx.files_upload_session_finish(f.read(self.CHUNK), cursor, commit)
        except dropbox.exceptions.ApiError as e:
            raise BackendError(f"Dropbox upload failed: {e}") from e
        except Exception as e:
            raise BackendError(f"Dropbox upload failed: {e}") from e

    def list(self) -> list[RemoteFile]:
        import dropbox

        out: list[RemoteFile] = []
        path = "" if self.remote_path == "/" else self.remote_path
        try:
            with _prefer_ipv4():
                res = self._dbx.files_list_folder(path)
                while True:
                    for entry in res.entries:
                        if not hasattr(entry, "size"):
                            continue  # folder
                        if not _is_export_name(entry.name):
                            continue
                        mtime = entry.client_modified.timestamp() if entry.client_modified else 0
                        out.append(RemoteFile(name=entry.name, size=entry.size, mtime=mtime))
                    if not res.has_more:
                        break
                    res = self._dbx.files_list_folder_continue(res.cursor)
        except dropbox.exceptions.ApiError as e:
            # If the folder doesn't exist yet, that's not an error —
            # just return empty. The first upload will create it.
            from dropbox.files import ListFolderError

            err = getattr(e, "error", None)
            if isinstance(err, ListFolderError) and err.is_path() and err.get_path().is_not_found():
                return []
            raise BackendError(f"Dropbox list failed: {e}") from e
        except Exception as e:
            raise BackendError(f"Dropbox list failed: {e}") from e
        out.sort(key=lambda r: r.name, reverse=True)
        return out

    def delete(self, remote_name):
        import dropbox

        if not _is_export_name(remote_name):
            raise BackendError(f"refusing to delete non-export file {remote_name!r}")
        try:
            with _prefer_ipv4():
                self._dbx.files_delete_v2(self._full(remote_name))
        except dropbox.exceptions.ApiError as e:
            raise BackendError(f"Dropbox delete failed: {e}") from e

    def fetch(self, remote_name, local_path):
        import dropbox

        try:
            with _prefer_ipv4():
                self._dbx.files_download_to_file(local_path, self._full(remote_name))
        except dropbox.exceptions.ApiError as e:
            raise BackendError(f"Dropbox fetch failed: {e}") from e

    def close(self):
        if self._dbx is not None:
            try:
                self._dbx.close()
            except Exception:
                pass
            self._dbx = None
