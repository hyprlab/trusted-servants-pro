# SPDX-License-Identifier: AGPL-3.0-or-later
"""What every backup destination shares: the ``RemoteFile`` a listing
returns, ``BackendError``, the check that a remote file is one of our
export archives, and forcing IPv4 for the Dropbox SDK."""

import contextlib
import posixpath
import socket
from dataclasses import dataclass

from ..backup import EXPORT_PREFIX


@contextlib.contextmanager
def _prefer_ipv4():
    """Force urllib3 connections opened inside this block to use IPv4.

    Docker's default bridge network is IPv4-only; getaddrinfo can still
    return AAAA records that the kernel then can't route ("Network is
    unreachable", errno 101). Patching urllib3's family selector for the
    Dropbox SDK call window avoids that without affecting other HTTP
    consumers (e.g. the WordPress importer pulling from a v6-only site)
    that may genuinely want IPv6.
    """
    try:
        from urllib3.util import connection as _uc
    except ImportError:
        yield
        return
    original = getattr(_uc, "allowed_gai_family", None)
    _uc.allowed_gai_family = lambda: socket.AF_INET
    try:
        yield
    finally:
        if original is not None:
            _uc.allowed_gai_family = original


@dataclass
class RemoteFile:
    name: str
    size: int
    mtime: float  # unix epoch; 0 if backend doesn't expose it


class BackendError(Exception):
    """Raised for any backend-layer failure (auth, network, IO).

    The wizard's "Test connection" handler and the scheduler both catch
    this and surface ``str(e)`` to the admin — keep messages user-readable.
    """


def _is_export_name(name: str) -> bool:
    """Only act on files we know we wrote.

    Guards every list/delete operation: even though ``remote_path`` is
    set by the admin, we still refuse to enumerate or prune anything
    outside our prefix so a misconfigured target pointing at /home or
    Dropbox root can't sweep the user's other files.
    """
    base = posixpath.basename(name)
    return base.startswith(EXPORT_PREFIX) and (base.endswith(".zip") or base.endswith(".zip.enc"))
