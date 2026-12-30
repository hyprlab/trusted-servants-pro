# SPDX-License-Identifier: AGPL-3.0-or-later
"""How the web server runs. Gunicorn reads this file by itself; what its
command line says goes before it."""

import os

MB_EACH = 400  # what a worker may grow to, with room for a backup and the system
MOST = 8


def _number(path):
    """The first number in a file of the container's limits, or None."""
    try:
        with open(path) as f:
            return int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return None  # no such file, or "max": no limit


def _memory():
    machine = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    return min(machine, _number("/sys/fs/cgroup/memory.max") or machine) // 1024**2


def _processors():
    here = len(os.sched_getaffinity(0))
    quota = _number("/sys/fs/cgroup/cpu.max")  # microseconds in each 100,000
    return min(here, max(1, quota // 100_000)) if quota else here


def _workers():
    """Two for each processor, as many as the memory has room for."""
    asked = os.environ.get("TSP_WORKERS", "")
    if asked.isdigit() and int(asked) > 0:
        return int(asked)
    return max(2, min(MOST, _processors() * 2, _memory() // MB_EACH))


bind = "0.0.0.0:8000"
workers = _workers()
timeout = 120
accesslog = "-"


def post_worker_init(worker):
    """Read the page builder's elements before the first visitor comes: it
    takes a second or two."""
    from app.builder import registry

    registry.definitions()
