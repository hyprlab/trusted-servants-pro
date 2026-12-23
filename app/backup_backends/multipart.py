# SPDX-License-Identifier: AGPL-3.0-or-later
"""A multipart/form-data body read from disk while it is being sent.

``requests`` builds a ``files=`` upload in memory, several copies of it at
once: a 90 MB part cost 270 MB, enough for the kernel to kill the worker on
a 1 GB server. Passed as ``data=``, this body costs one block.
"""

from urllib3.filepost import encode_multipart_formdata

_BLOCK = 1024 * 1024


class MultipartFile:
    """Form ``fields`` plus one file part: ``length`` bytes of the open
    binary file ``fh`` from ``start``. The length is known up front, so
    ``requests`` sends a Content-Length and not a chunked request, which
    WSGI servers and proxies may refuse."""

    def __init__(self, fields, name, filename, fh, start, length):
        # Encoded around an empty file, so names are quoted as usual; the
        # file's bytes belong just before the closing boundary.
        shell, self.content_type = encode_multipart_formdata(
            {**fields, name: (filename, b"", "application/octet-stream")}
        )
        boundary = self.content_type.partition("boundary=")[2]
        self._tail = f"\r\n--{boundary}--\r\n".encode()
        self._head = shell.removesuffix(self._tail)
        self._fh = fh
        self._start = start
        self._length = length

    def __len__(self):
        return len(self._head) + self._length + len(self._tail)

    def __iter__(self):
        yield self._head
        self._fh.seek(self._start)
        remaining = self._length
        while remaining:
            block = self._fh.read(min(_BLOCK, remaining))
            if not block:
                raise OSError("the archive became shorter while it was being uploaded")
            remaining -= len(block)
            yield block
        yield self._tail
