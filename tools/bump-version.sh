#!/usr/bin/env bash
# Set the version and turn both Unreleased sections into that version's.
#
#   tools/bump-version.sh 2.20.0
#
# CHANGELOG.md's "## [Unreleased]" becomes "## [X.Y.Z] — date"; RELEASE_NOTES.md's
# "## Unreleased" becomes "## X.Y.Z — date (latest)", and the previous heading
# loses its "(latest)". It edits __version__ in app/version.py and runs
# check-docs. It does not commit, tag or push: docs/RELEASING.md is the
# procedure around it. On an edition's branch it does the same to the files in
# app/edition/, for a version like 2.20.0-name.1.
set -euo pipefail
cd "$(dirname "$0")/.."

. tools/edition.sh
CURRENT=$(version_of "")
VERSION="${1:-}"
if [ -z "$VERSION" ]; then
    echo "usage: tools/bump-version.sh X.Y.Z   (current: $CURRENT)" >&2
    exit 1
fi

python3 - "$CURRENT" "$VERSION" "$LOG" "$NOTES" "$EDITION" <<'PY'
import re, sys, datetime, pathlib
current, version, log, notes, edition = sys.argv[1:]
shape = "X.Y.Z" + (f"-{edition}.N" if edition else "")
number = r"(0|[1-9]\d*)"
SEMVER = re.compile(rf"^{number}\.{number}\.{number}" + (rf"-{edition}\.[1-9]\d*" if edition else "") + "$")
if not SEMVER.match(version):
    sys.exit(f"'{version}' is not a release version ({shape}, https://semver.org/).")

import importlib.util
spec = importlib.util.spec_from_file_location("check_docs", "tools/check-docs.py")
cd = importlib.util.module_from_spec(spec); spec.loader.exec_module(cd)
if cd.sort_key(version) <= cd.sort_key(current):
    sys.exit(f"{version} is not newer than {current}. A version never counts backwards.")
today = datetime.date.today().isoformat()

def unreleased(path, heading):
    text = path.read_text(encoding="utf-8")
    m = re.search(r"^" + re.escape(heading) + r"[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        sys.exit(f"{path} has no '{heading}' section.")
    if not m.group(1).strip():
        sys.exit(f"{path}'s {heading} section is empty. Write the entries before bumping.")
    return text, m

cl = pathlib.Path(log)
rn = pathlib.Path(notes)
cl_text, cl_m = unreleased(cl, "## [Unreleased]")
rn_text, rn_m = unreleased(rn, "## Unreleased")

new = f"## [Unreleased]\n\n## [{version}] — {today}\n\n{cl_m.group(1).strip()}\n\n"
cl.write_text(cl_text[:cl_m.start()] + new + cl_text[cl_m.end():], encoding="utf-8")

rest = re.sub(r"^(##\s+\S+.*?)\s*\(latest\)", r"\1", rn_text[rn_m.end():], count=1, flags=re.M)
new = f"## Unreleased\n\n## {version} — {today} (latest)\n\n{rn_m.group(1).strip()}\n\n"
rn.write_text(rn_text[:rn_m.start()] + new + rest, encoding="utf-8")
PY

if [ -n "$EDITION" ]; then
    echo "$VERSION" > "$VERSION_FILE"
else
    sed -i "s/^__version__ = \".*\"/__version__ = \"$VERSION\"/" "$VERSION_FILE"
fi
echo "$CURRENT -> $VERSION ($VERSION_FILE, $LOG, $NOTES)"
python3 tools/check-docs.py
