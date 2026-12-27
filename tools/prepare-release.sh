#!/usr/bin/env bash
# Prepare a release commit and tag, locally. Pushes nothing.
#
#   tools/prepare-release.sh [VERSION]     # on main, on stable-X.Y for a patch,
#                                          # or on an edition's branch
#
# VERSION defaults to what tools/next-version.sh says SemVer calls for. If one
# is given and it disagrees, the script stops and says why: the version is the
# maintainer's call, but a mismatch has to be a decision, not an accident.
# Set FORCE_VERSION=1 to go ahead with a version that disagrees.
#
# Afterwards: review, then the publish steps in docs/RELEASING.md.
set -euo pipefail
cd "$(dirname "$0")/.."

WANT="${1:-}"
. tools/edition.sh

[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "The working tree has uncommitted changes." >&2; exit 1; }
[ "$(git config core.hooksPath)" = "tools/git-hooks" ] || { echo "Run: git config core.hooksPath tools/git-hooks" >&2; exit 1; }

branch=$(git symbolic-ref --short HEAD)
if [ -n "$EDITION" ]; then
    [ "$branch" = "$EDITION" ] || { echo "The $EDITION edition ships from the $EDITION branch (you are on $branch)." >&2; exit 1; }
    # It names the TS Pro release it holds, so it holds nothing newer.
    if awk '/^## /{on = /^## Unreleased/; next} on && NF {found = 1} END {exit !found}' RELEASE_NOTES.md; then
        echo "This branch holds unreleased work from main. Release main first, then merge the release." >&2
        exit 1
    fi
else
    [[ "$branch" = main || "$branch" == stable-* ]] || { echo "A release ships from main or stable-X.Y (you are on $branch)." >&2; exit 1; }
fi

SUGGESTED=$(tools/next-version.sh) || exit 1
VERSION="${WANT:-$SUGGESTED}"
if [ "$VERSION" != "$SUGGESTED" ] && [ "${FORCE_VERSION:-0}" != 1 ]; then
    echo "SemVer calls for $SUGGESTED, not $VERSION. The commits that decide it:" >&2
    tools/next-version.sh --why >/dev/null || true
    echo "Rerun with FORCE_VERSION=1 if $VERSION is deliberate." >&2
    exit 1
fi
if git rev-parse -q --verify "refs/tags/v$VERSION" >/dev/null; then
    echo "v$VERSION already exists." >&2
    exit 1
fi

echo "==> docs and tests"
python3 tools/check-docs.py
python3 tools/check-crypto.py
if [ -d tests ]; then
    if [ -x .venv/bin/python ]; then .venv/bin/python -m pytest -q; else python3 -m pytest -q; fi
fi

tools/bump-version.sh "$VERSION"

git add "$LOG" "$NOTES" "$VERSION_FILE"
git commit -q -m "chore(release): $VERSION"
git tag -a "v$VERSION" -m "$VERSION"
echo
echo "==> v$VERSION committed and tagged on $branch. Nothing is pushed."
echo "    Review: git show --stat HEAD && tools/release-notes.sh $VERSION"
echo "    Then follow docs/RELEASING.md from \"Publish\"."
