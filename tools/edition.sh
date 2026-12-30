# Sourced by the release tools. An edition is a branch that ships TS Pro with a
# module main doesn't have; app/edition/ exists only there, and holds its
# version, release notes and changelog (docs/RELEASING.md, "Editions").
# EDITION is its name, or empty. NOTES and LOG are the files a release dates,
# VERSION_FILE the one it sets.
EDITION=""
NOTES=RELEASE_NOTES.md
LOG=CHANGELOG.md
VERSION_FILE=app/version.py
if [ -f app/edition/VERSION ]; then
    EDITION=$(sed -nE 's/^[0-9.]+-([a-z]+)\.[0-9]+$/\1/p' app/edition/VERSION)
    [ -n "$EDITION" ] || { echo "app/edition/VERSION doesn't read X.Y.Z-name.N" >&2; exit 1; }
    NOTES=app/edition/RELEASE_NOTES.md
    LOG=app/edition/CHANGELOG.md
    VERSION_FILE=app/edition/VERSION
fi

# The version a tree carries: tools/publish-image.sh asks it of a tag.
version_of() {
    git show "$1:app/edition/VERSION" 2>/dev/null ||
        git show "$1:app/version.py" | sed -n 's/^__version__ = "\(.*\)"/\1/p'
}
