# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lightweight disk-space watchdog.

Surfaces an admin warning (banner + a throttled log line) when the
filesystem holding the data volume — or the host root — crosses a usage
threshold, so an operator gets runway to act *before* backups, uploads,
or image pulls start failing with "no space left on device".

The check is a couple of ``statvfs`` syscalls; results are cached briefly
so the per-request context processor that calls it stays cheap, and the
log warning is rate-limited so a full disk doesn't flood the log.
"""

import logging
import os
import shutil
import time

logger = logging.getLogger(__name__)

WARN_THRESHOLD = 0.85  # fraction used at or above which we warn
_CACHE_TTL = 300  # seconds a computed result is reused
_LOG_INTERVAL = 3600  # min seconds between repeated log warnings
_GIB = 1024**3

# Module-level cache. Each gunicorn worker keeps its own — fine; the cost
# is at most one log line per worker per _LOG_INTERVAL.
_cache = {"at": 0.0, "result": None}
_last_log_at = 0.0


def filesystems(data_dir):
    """The data volume and the host root as ``{label, used, percent, free_gb,
    total_gb}``, ``used`` a fraction. De-duplicated by device id: on most
    installs they're the same physical disk."""
    found = []
    seen_devs = set()
    for label, path in (("data volume", data_dir), ("server disk", "/")):
        if not path:
            continue
        try:
            dev = os.stat(path).st_dev
            usage = shutil.disk_usage(path)
        except OSError:
            continue
        if dev in seen_devs or not usage.total:
            continue
        seen_devs.add(dev)
        used = usage.used / usage.total
        found.append(
            {
                "label": label,
                "used": used,
                "percent": int(round(used * 100)),
                "free_gb": round(usage.free / _GIB, 1),
                "total_gb": round(usage.total / _GIB, 1),
            }
        )
    return found


def _probe(data_dir, threshold):
    """The fullest filesystem at or over ``threshold``, or None."""
    full = [d for d in filesystems(data_dir) if d["used"] >= threshold]
    return max(full, key=lambda d: d["used"], default=None)


def disk_warning(data_dir, threshold=WARN_THRESHOLD, _now=None):
    """Cached, log-throttled disk check for the request context processor.

    Returns the fullest of ``filesystems`` at/over ``threshold``, else
    ``None``. Safe to call on every request: the underlying probe runs at
    most once per ``_CACHE_TTL`` seconds.
    """
    global _last_log_at
    now = _now if _now is not None else time.time()
    if _cache["at"] and now - _cache["at"] < _CACHE_TTL:
        # Reuse within the TTL. A live warning is re-probed once the TTL
        # lapses, so the banner clears promptly after space is freed.
        return _cache["result"]
    result = _probe(data_dir, threshold)
    _cache["at"] = now
    _cache["result"] = result
    if result is not None and now - _last_log_at >= _LOG_INTERVAL:
        _last_log_at = now
        logger.warning(
            "disk space low: %s is %d%% full (%.1f GB free of %.1f GB) — "
            "free space before backups, uploads, or updates fail",
            result["label"],
            result["percent"],
            result["free_gb"],
            result["total_gb"],
        )
    return result
