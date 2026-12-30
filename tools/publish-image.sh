#!/usr/bin/env bash
# Build the Docker image for a tagged version and push it to Docker Hub.
#
#   tools/publish-image.sh 2.20.0          # pushes :2.20.0, :2.20 and :latest
#   tools/publish-image.sh 2.20.0-name.1   # an edition: :2.20.0-name.1 and :name
#
# Builds from the tag, not the working tree, so what is pushed is exactly what
# was released. linux/amd64 only, built on this machine. arm64 is never built
# or emulated here (no linux/arm64 in PLATFORMS): an image that needs it gets
# a workflow on GitHub's ARM runners, as Tiles has.
#
# Installs made by install.sh run Watchtower against :latest, so pushing
# :latest is what updates them.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?usage: tools/publish-image.sh X.Y.Z}"
TAG="v$VERSION"
IMAGE="${IMAGE:-hyprlab/tspro}"
PLATFORMS="${PLATFORMS:-linux/amd64}"

git rev-parse -q --verify "refs/tags/$TAG" >/dev/null || { echo "no tag $TAG" >&2; exit 1; }
. tools/edition.sh
tagged=$(version_of "$TAG")
[ "$tagged" = "$VERSION" ] || { echo "$TAG carries version $tagged, not $VERSION" >&2; exit 1; }

# An edition never touches :latest or :X.Y, which other installs follow.
if [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    tags=(-t "$IMAGE:$VERSION" -t "$IMAGE:${VERSION%.*}" -t "$IMAGE:latest")
elif [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+-([a-z]+)\.[0-9]+$ ]]; then
    tags=(-t "$IMAGE:$VERSION" -t "$IMAGE:${BASH_REMATCH[1]}")
else
    echo "$VERSION is not a release version." >&2
    exit 1
fi

src=$(mktemp -d)
trap 'rm -rf "$src"' EXIT
git archive "$TAG" | tar -x -C "$src"

echo "Building $IMAGE for $VERSION ($PLATFORMS) from $TAG"
docker buildx build --platform "$PLATFORMS" \
    --label "org.opencontainers.image.version=$VERSION" \
    --label "org.opencontainers.image.revision=$(git rev-parse "$TAG^{commit}")" \
    --label "org.opencontainers.image.source=https://github.com/hyprlab/trusted-servants-pro" \
    "${tags[@]}" --push "$src"

echo "Pushed: ${tags[*]//-t /}"
