# SPDX-License-Identifier: AGPL-3.0-or-later
"""What was downloaded for the icons, kept in the data folder, and the
downloads themselves."""

import json
import os
import threading
import time
from urllib.parse import urlsplit

import requests
from flask import current_app

TIMEOUT = 5  # seconds: a worker waits for it
LARGEST = 4 * 1024 * 1024
MOST_DRAWN = 6000  # drawings kept, a few KB each


class Unreachable(Exception):
    """The answer didn't come, or was no use."""


class Store:
    """The folder. It is handed to threads, which have no app to ask."""

    def __init__(self, folder):
        self.folder = folder

    def path(self, *parts):
        return os.path.join(self.folder, *parts)

    def read(self, *parts):
        """What was kept under a name, or None."""
        try:
            with open(self.path(*parts), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def write(self, data, *parts):
        path = self.path(*parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Two requests may want the same one in the same moment.
        part = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(part, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(part, path)

    def age(self, *parts):
        """How many seconds ago it was kept, or None."""
        try:
            return time.time() - os.path.getmtime(self.path(*parts))
        except OSError:
            return None

    def prune(self, folder):
        """Drop the oldest once there are too many."""
        try:
            kept = sorted(os.scandir(self.path(folder)), key=lambda entry: entry.stat().st_mtime)
            for entry in kept[: -MOST_DRAWN if len(kept) > MOST_DRAWN else 0]:
                os.remove(entry.path)
        except OSError:
            pass  # another worker is at it, or there is no folder yet

    # ———— Downloading ————

    def _rests(self, host):
        until = (self.read("rests.json") or {}).get(host, 0)
        return time.time() < until

    def _rest(self, host, answer):
        """It asked to be left alone for a while."""
        wait = answer.headers.get("Retry-After", "")
        seconds = min(max(int(wait), 30), 3600) if wait.isdigit() else 300
        self.write({**(self.read("rests.json") or {}), host: time.time() + seconds}, "rests.json")

    def download(self, url, **params):
        """What is at an address, as bytes."""
        host = urlsplit(url).netloc
        if self._rests(host):
            raise Unreachable(host)
        try:
            with requests.get(url, params=params, timeout=TIMEOUT, stream=True) as answer:
                if answer.status_code == 429:
                    self._rest(host, answer)
                if answer.status_code != 200:
                    raise Unreachable(f"{host}: {answer.status_code}")
                data = answer.raw.read(LARGEST + 1, decode_content=True)
        except (requests.RequestException, OSError) as error:
            raise Unreachable(str(error)) from error
        if len(data) > LARGEST:
            raise Unreachable(f"{host}: too large")
        return data

    def download_json(self, url, **params):
        try:
            return json.loads(self.download(url, **params))
        except ValueError as error:
            raise Unreachable(str(error)) from error


def store():
    return Store(os.path.join(current_app.config["DATA_DIR"], "icon-library"))
