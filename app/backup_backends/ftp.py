# SPDX-License-Identifier: AGPL-3.0-or-later
"""The FTP and FTPS destination (stdlib ``ftplib``)."""

from .common import BackendError, RemoteFile, _is_export_name

# ─────────────────────────────────────────────────────────────────────
# FTP / FTPS
# ─────────────────────────────────────────────────────────────────────


class FTPBackend:
    def __init__(self, host, port, username, password, remote_path, use_tls=True):
        self.host = host
        self.port = int(port or (21 if not use_tls else 21))
        self.username = username
        self.password = password
        self.remote_path = remote_path or "/"
        self.use_tls = use_tls
        self._ftp = None

    def open(self):
        import ftplib

        try:
            if self.use_tls:
                ftp = ftplib.FTP_TLS()
                ftp.connect(self.host, self.port, timeout=30)
                ftp.login(self.username, self.password)
                ftp.prot_p()  # encrypt the data channel too
            else:
                ftp = ftplib.FTP()
                ftp.connect(self.host, self.port, timeout=30)
                ftp.login(self.username, self.password)
            self._cd(ftp, self.remote_path)
            self._ftp = ftp
        except ftplib.all_errors as e:
            raise BackendError(f"FTP connect failed: {e}") from e

    def _cd(self, ftp, path):
        """cd into path, creating directories along the way if needed."""
        import ftplib

        if not path or path == "/":
            ftp.cwd("/")
            return
        # Always start absolute so we don't accumulate relative chdirs
        # across reconnects to the same target.
        ftp.cwd("/")
        for part in [p for p in path.strip("/").split("/") if p]:
            try:
                ftp.cwd(part)
            except ftplib.error_perm:
                try:
                    ftp.mkd(part)
                    ftp.cwd(part)
                except ftplib.error_perm as e:
                    raise BackendError(f"cannot create FTP directory {part!r}: {e}") from e

    def put(self, local_path, remote_name):
        import ftplib

        try:
            with open(local_path, "rb") as f:
                self._ftp.storbinary(f"STOR {remote_name}", f)
        except ftplib.all_errors as e:
            raise BackendError(f"FTP upload failed: {e}") from e

    def list(self) -> list[RemoteFile]:
        import ftplib

        out: list[RemoteFile] = []
        try:
            # MLSD is the modern, parseable listing; fall back to NLST.
            try:
                for name, facts in self._ftp.mlsd():
                    if not _is_export_name(name):
                        continue
                    size = int(facts.get("size") or 0)
                    out.append(RemoteFile(name=name, size=size, mtime=0))
            except (ftplib.error_perm, AttributeError):
                for name in self._ftp.nlst():
                    if not _is_export_name(name):
                        continue
                    try:
                        size = self._ftp.size(name) or 0
                    except ftplib.error_perm:
                        size = 0
                    out.append(RemoteFile(name=name, size=size, mtime=0))
        except ftplib.all_errors as e:
            raise BackendError(f"FTP list failed: {e}") from e
        # No reliable mtime on every server — sort by embedded timestamp
        # in the filename (tsp-export-YYYYMMDD-HHMMSS.zip[.enc]).
        out.sort(key=lambda r: r.name, reverse=True)
        return out

    def delete(self, remote_name):
        import ftplib

        if not _is_export_name(remote_name):
            raise BackendError(f"refusing to delete non-export file {remote_name!r}")
        try:
            self._ftp.delete(remote_name)
        except ftplib.all_errors as e:
            raise BackendError(f"FTP delete failed: {e}") from e

    def fetch(self, remote_name, local_path):
        import ftplib

        try:
            with open(local_path, "wb") as f:
                self._ftp.retrbinary(f"RETR {remote_name}", f.write)
        except ftplib.all_errors as e:
            raise BackendError(f"FTP fetch failed: {e}") from e

    def close(self):
        if self._ftp is not None:
            try:
                self._ftp.quit()
            except Exception:
                try:
                    self._ftp.close()
                except Exception:
                    pass
            self._ftp = None
