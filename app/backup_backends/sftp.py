# SPDX-License-Identifier: AGPL-3.0-or-later
"""The SFTP destination (asyncssh): host key checks, post-quantum key
exchange, and the host key fingerprint the admin compares."""

import base64
import hashlib

from .common import BackendError, RemoteFile, _is_export_name

# ─────────────────────────────────────────────────────────────────────
# SFTP (SSH)
# ─────────────────────────────────────────────────────────────────────


def ssh_host_key_fingerprint(host_key):
    """OpenSSH-style SHA256 fingerprint of a stored ``<type> <base64>`` host
    key, the same text ``ssh-keygen -lf`` prints on the server."""
    try:
        blob = base64.b64decode((host_key or "").split()[1], validate=True)
    except (IndexError, ValueError):
        return ""
    digest = base64.b64encode(hashlib.sha256(blob).digest()).decode("ascii")
    return "SHA256:" + digest.rstrip("=")


# Key exchange offered to an SFTP server, best first. The first three are
# hybrids of ML-KEM with a classical exchange, safe against a recorded
# session being decrypted later by a quantum computer; OpenSSH offers
# mlkem768x25519-sha256 from 9.9 and prefers it from 10.0. The rest are
# classical, for servers that have none of those.
SFTP_PQ_KEX = ("mlkem768x25519-sha256", "mlkem1024nistp384-sha384", "mlkem768nistp256-sha256")
SFTP_CLASSICAL_KEX = (
    "curve25519-sha256",
    "curve25519-sha256@libssh.org",
    "curve448-sha512",
    "ecdh-sha2-nistp521",
    "ecdh-sha2-nistp384",
    "ecdh-sha2-nistp256",
    "diffie-hellman-group18-sha512",
    "diffie-hellman-group16-sha512",
    "diffie-hellman-group-exchange-sha256",
    "diffie-hellman-group14-sha256",
)
# Which of a server's host keys to ask for when none is saved yet.
_SFTP_HOST_KEY_ALGS = (
    "ssh-ed25519",
    "ecdsa-sha2-nistp256",
    "ecdsa-sha2-nistp384",
    "ecdsa-sha2-nistp521",
    "rsa-sha2-512",
    "rsa-sha2-256",
)


def _asyncssh():
    """Import asyncssh without the deprecation notices its own imports raise
    for key types this app never uses."""
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        import asyncssh
    return asyncssh


class SFTPBackend:
    """SFTP destination that checks the server's identity.

    ``host_key`` is the ``<type> <base64>`` key saved for this target. It is
    compared before any credential is sent, and a different key refuses the
    connection. With none saved, the first connection that authenticates
    hands its key to ``on_host_key`` to be saved, like OpenSSH's
    ``StrictHostKeyChecking=accept-new``.

    Post-quantum key exchange is used whenever the server offers it. With
    ``require_pq`` the connection is refused, before any credential is sent,
    when it does not.

    asyncssh is asynchronous; each backend keeps a private event loop and
    runs one call at a time on it, so the methods here block like those of
    the other backends and work from any thread.
    """

    def __init__(
        self,
        host,
        port,
        username,
        password=None,
        private_key=None,
        remote_path="/",
        host_key=None,
        on_host_key=None,
        require_pq=False,
    ):
        self.host = host
        self.port = int(port or 22)
        self.username = username
        self.password = password or None
        self.private_key = private_key or None
        self.remote_path = remote_path or "/"
        self.host_key = host_key or None
        self.on_host_key = on_host_key
        self.require_pq = bool(require_pq)
        self._sftp = None
        self._conn = None
        self._loop = None

    def _run(self, coro):
        return self._loop.run_until_complete(coro)

    @staticmethod
    def _saved_form(key):
        """A server key as ``<type> <base64>``, the form saved on a target."""
        return " ".join(key.export_public_key("openssh").decode("ascii").split()[:2])

    def _probe(self, asyncssh, **algs):
        """The server's host key from a connection that stops after key
        exchange: nothing is authenticated or sent."""
        import asyncio

        return self._run(
            asyncio.wait_for(asyncssh.get_server_host_key(self.host, self.port, config=None, **algs), 30)
        )

    def _seen_host_key(self, asyncssh):
        """The key the server presents now, of the saved key's type, for the
        'does not match' message. Best effort: '' when it can't be read."""
        key_type = self.host_key.split()[0]
        algs = ["rsa-sha2-512", "rsa-sha2-256"] if key_type == "ssh-rsa" else [key_type]
        try:
            key = self._probe(asyncssh, server_host_key_algs=algs)
            return self._saved_form(key) if key else ""
        except Exception:  # noqa: BLE001
            return ""

    def open(self):
        try:
            asyncssh = _asyncssh()
        except ImportError as e:
            raise BackendError("SFTP backend requires the 'asyncssh' package") from e
        import asyncio

        self._loop = asyncio.new_event_loop()
        try:
            opts = dict(
                port=self.port,
                username=self.username,
                kex_algs=list(SFTP_PQ_KEX if self.require_pq else SFTP_PQ_KEX + SFTP_CLASSICAL_KEX),
                # Nothing from the machine's own SSH setup: no config file,
                # agent, default keys or Kerberos.
                config=None,
                agent_path=None,
                client_keys=None,
                gss_host=None,
                connect_timeout=30,
                login_timeout=60,
                keepalive_interval=30,
            )
            if self.host_key:
                try:
                    pinned = asyncssh.import_public_key(self.host_key)
                except Exception as e:  # noqa: BLE001
                    raise BackendError(
                        "The saved SFTP server key is unreadable. Forget it on this "
                        "target's edit page and connect again."
                    ) from e
                # Trusting only the saved key also makes asyncssh ask for a
                # key of that type. A server holds one key per type, so
                # negotiating another would look like a changed key.
                opts["known_hosts"] = ([pinned], [], [])
            else:
                opts["known_hosts"] = None
                opts["server_host_key_algs"] = list(_SFTP_HOST_KEY_ALGS)
            methods = []
            if self.private_key:
                try:
                    opts["client_keys"] = [asyncssh.import_private_key(self.private_key)]
                except Exception as e:  # noqa: BLE001
                    raise BackendError(
                        "unrecognized private key format (Ed25519, ECDSA and RSA keys "
                        "are accepted, without a passphrase)"
                    ) from e
                methods.append("publickey")
            if self.password is not None:
                opts["password"] = self.password
                methods += ["password", "keyboard-interactive"]
            opts["preferred_auth"] = ",".join(methods) or "none"

            try:
                self._conn = self._run(asyncssh.connect(self.host, **opts))
            except asyncssh.HostKeyNotVerifiable as e:
                seen = self._seen_host_key(asyncssh)
                got = (
                    f"got {ssh_host_key_fingerprint(seen)}"
                    if seen
                    else "the server presented a different one"
                )
                raise BackendError(
                    f"SFTP server key for {self.host}:{self.port} does not match the saved key "
                    f"(expected {ssh_host_key_fingerprint(self.host_key)}, {got}). "
                    "Nothing was sent. If the server's "
                    "key was changed on purpose, forget the saved key on this target's edit "
                    "page; otherwise someone may be intercepting the connection."
                ) from e
            except asyncssh.KeyExchangeFailed as e:
                what = str(e)
                if "host key" in what and self.host_key:
                    raise BackendError(
                        f"SFTP server at {self.host}:{self.port} no longer offers a "
                        f"{self.host_key.split()[0]} key, the type of the saved key. Nothing was "
                        "sent. If the server's keys were changed on purpose, forget the saved key "
                        "on this target's edit page; otherwise someone may be intercepting the "
                        "connection."
                    ) from e
                if "key exchange" in what and self.require_pq:
                    raise BackendError(
                        f"SFTP server at {self.host}:{self.port} does not offer post-quantum "
                        "key exchange, which this target requires. Nothing was sent. OpenSSH "
                        "9.9 and newer offer it: update the server, or turn off Require "
                        "post-quantum key exchange on this target's edit page."
                    ) from e
                raise
            if not self.host_key:
                seen = self._saved_form(self._conn.get_server_host_key())
            self._sftp = self._run(self._conn.start_sftp_client())
            if not self.host_key:
                self.host_key = seen
                if self.on_host_key:
                    self.on_host_key(seen)
            self._mkdir_p(asyncssh, self.remote_path)
            self._run(self._sftp.chdir(self.remote_path))
        except BackendError:
            self.close()
            raise
        except Exception as e:
            self.close()
            raise BackendError(f"SFTP connect failed: {e}") from e

    def offers_post_quantum(self):
        """Whether the server offers post-quantum key exchange: True, False,
        or None when it can't be told. Since those exchanges are offered
        first, True means this connection used one. It is asked on a second,
        unauthenticated connection, so only a connection test calls it."""
        asyncssh = _asyncssh()
        try:
            key = self._probe(asyncssh, kex_algs=list(SFTP_PQ_KEX))
            return True if key is not None else None
        except asyncssh.KeyExchangeFailed:
            return False
        except Exception:  # noqa: BLE001
            return None

    def _mkdir_p(self, asyncssh, path):
        if not path or path == "/":
            return
        parts = [p for p in path.strip("/").split("/") if p]
        cur = ""
        for p in parts:
            cur = cur + "/" + p
            try:
                self._run(self._sftp.stat(cur))
            except asyncssh.SFTPNoSuchFile:
                try:
                    self._run(self._sftp.mkdir(cur))
                except Exception as e:
                    raise BackendError(f"cannot create remote directory {cur!r}: {e}") from e

    def put(self, local_path, remote_name):
        try:
            self._run(self._sftp.put(local_path, remote_name))
        except Exception as e:
            raise BackendError(f"SFTP upload failed: {e}") from e

    def list(self) -> list[RemoteFile]:
        try:
            out: list[RemoteFile] = []
            for entry in self._run(self._sftp.readdir(".")):
                name = entry.filename
                if isinstance(name, bytes):
                    name = name.decode("utf-8", "replace")
                if not _is_export_name(name):
                    continue
                out.append(
                    RemoteFile(name=name, size=entry.attrs.size or 0, mtime=float(entry.attrs.mtime or 0))
                )
            out.sort(key=lambda r: r.name, reverse=True)
            return out
        except Exception as e:
            raise BackendError(f"SFTP list failed: {e}") from e

    def delete(self, remote_name):
        if not _is_export_name(remote_name):
            raise BackendError(f"refusing to delete non-export file {remote_name!r}")
        try:
            self._run(self._sftp.remove(remote_name))
        except Exception as e:
            raise BackendError(f"SFTP delete failed: {e}") from e

    def fetch(self, remote_name, local_path):
        try:
            self._run(self._sftp.get(remote_name, local_path))
        except Exception as e:
            raise BackendError(f"SFTP fetch failed: {e}") from e

    def close(self):
        if self._sftp is not None:
            try:
                self._sftp.exit()
            except Exception:
                pass
            self._sftp = None
        if self._conn is not None:
            try:
                self._conn.close()
                self._run(self._conn.wait_closed())
            except Exception:
                pass
            self._conn = None
        if self._loop is not None:
            try:
                self._loop.close()
            except Exception:
                pass
            self._loop = None
