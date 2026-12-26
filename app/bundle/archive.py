# SPDX-License-Identifier: AGPL-3.0-or-later
"""The zip of a bundle: ``manifest.json``, a file for each website in it, and
the files they use under ``assets/``.

A bundle with only the Marathon website is of another kind. Versions before
it don't know the kind and refuse it, instead of putting an empty Fellowship
website in place of theirs."""

import json
import os
import shutil
import tempfile
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime

from flask import current_app, send_file

from .. import imgcache
from ..models import SiteSetting, db
from . import FORMAT, fellowship, marathon

FILES = {"fellowship": "frontend.json", "marathon": "marathon.json"}
KINDS = {"fellowship": "frontend", "marathon": "marathon"}
STORE = {"fellowship": fellowship.store, "marathon": marathon.store}
NOTE = (
    "Website bundle of Trusted Servants Pro: the settings, menu, pages, fonts and icons of the public "
    "website and every file they use. Import it under Settings > Data. It leaves users, meetings, "
    "libraries, marathons and fellowship accounts alone."
)


class BundleError(Exception):
    """The file can't be used; the message is for an admin."""


def data_dir():
    """The data folder, for files too large for the container's own /tmp."""
    return os.path.dirname(current_app.config["UPLOAD_FOLDER"].rstrip("/"))


@contextmanager
def spare_file():
    """A path under the data folder that is gone after the ``with`` block."""
    handle, path = tempfile.mkstemp(prefix="tsp-bundle-", suffix=".zip", dir=data_dir())
    os.close(handle)
    try:
        yield path
    finally:
        remove(path)


def remove(path):
    if os.path.exists(path):
        os.unlink(path)


def send(websites=None, *, stories=True, name):
    """Answer a request with a bundle; the file goes when it is sent."""
    path = os.path.join(data_dir(), f"tsp-bundle-{uuid.uuid4().hex}.zip")
    stamp = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    try:
        write(path, websites, stories=stories)
        response = send_file(
            path, mimetype="application/zip", as_attachment=True, download_name=f"{name}-{stamp}.zip"
        )
    except Exception:
        remove(path)
        raise
    response.call_on_close(lambda: remove(path))
    return response


def write(path, websites=None, *, stories=True):
    """Write a bundle with these websites, or with all this install has."""
    site = SiteSetting.query.first()
    websites = websites or ("fellowship", *(["marathon"] if marathon.is_made(site) else []))
    content = {}
    if "fellowship" in websites:
        content["fellowship"] = fellowship.collect(site, stories=stories)
    if "marathon" in websites:
        content["marathon"] = marathon.collect(site)
    first = next(iter(content))
    manifest = {
        "app": "trusted-servants-pro",
        "kind": KINDS[first],
        "format_version": FORMAT,
        "sync_scope": "full" if stories else "presentation_pages",
        "exported_at": datetime.utcnow().isoformat() + "Z",
        "content_filename": FILES[first],
        "assets_dir": "assets/",
        "note": NOTE,
    }
    uploads = current_app.config["UPLOAD_FOLDER"]
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        for kind, data in content.items():
            head = {"kind": KINDS[kind], "format_version": FORMAT}
            z.writestr(FILES[kind], json.dumps({**head, **data}, indent=2))
        for name in sorted({name for data in content.values() for name in data["assets"]}):
            if os.path.isfile(os.path.join(uploads, name)):
                z.write(os.path.join(uploads, name), arcname=f"assets/{name}")
    return path


# ———— Applying one ————


def _json(z, name):
    try:
        return json.loads(z.read(name).decode("utf-8"))
    except (KeyError, ValueError) as exc:
        raise BundleError(f"The bundle's {name} is missing or can't be read.") from exc


def _checked(z):
    """The manifest, and the data of each website in the bundle."""
    names = z.namelist()
    unsafe = next((n for n in names if n.startswith("/") or ".." in n.split("/")), None)
    if unsafe:
        raise BundleError(f"Archive contains unsafe path: {unsafe}")
    if "manifest.json" not in names:
        raise BundleError("This isn't a website bundle: it has no manifest.json.")
    manifest = _json(z, "manifest.json")
    if manifest.get("app") not in ("trusted-servants-pro", "trusted-servants-portal"):
        raise BundleError("This isn't a website bundle of Trusted Servants Pro.")
    kind = next((k for k, name in KINDS.items() if name == manifest.get("kind")), None)
    if kind is None:
        raise BundleError("This looks like a full export, not a website bundle.")
    held = [k for k, name in FILES.items() if k == kind or name in names]
    return manifest, {k: _json(z, FILES[k]) for k in held}


def _unpack_files(z, uploads):
    """Put the bundle's files with the uploads; returns how many. Their names
    are random, so one that exists is the same file."""
    os.makedirs(uploads, exist_ok=True)
    names = [n for n in z.namelist() if os.path.dirname(n) == "assets" and os.path.basename(n)]
    for name in names:
        with z.open(name) as src, open(os.path.join(uploads, os.path.basename(name)), "wb") as out:
            shutil.copyfileobj(src, out)
    return len(names)


def _apply(z):
    manifest, content = _checked(z)
    uploads = current_app.config["UPLOAD_FOLDER"]
    copied = _unpack_files(z, uploads)
    site = SiteSetting.query.first()
    if site is None:
        site = SiteSetting()
        db.session.add(site)
        db.session.flush()
    counts = {kind: STORE[kind](site, data, uploads) for kind, data in content.items()}
    imgcache.note_image_change()  # an icon or font may have another one's id
    db.session.commit()
    first = next(iter(counts))
    scope = "full" if "stories" in content[first] else "presentation_pages"
    return {
        **counts[first],
        "websites": list(counts),
        "sync_scope": manifest.get("sync_scope") or scope,
        "assets": copied,
    }


def apply(path):
    """Put the websites in the bundle at ``path`` in place of the ones here.
    Returns ``(True, what was applied)`` or ``(False, what is wrong)``. One of
    a bundle with only pages and design leaves the stories alone."""
    from .. import _backfill_media

    try:
        with zipfile.ZipFile(path) as z:
            result = _apply(z)
        _backfill_media(current_app)
        return True, result
    except zipfile.BadZipFile:
        return False, "File is not a valid zip archive"
    except BundleError as exc:
        return False, str(exc)
    except Exception as exc:  # noqa: BLE001
        db.session.rollback()
        current_app.logger.exception("website bundle import failed")
        return False, f"Import failed: {exc}"
