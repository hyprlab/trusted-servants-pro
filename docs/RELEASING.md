# Releasing

How versions are numbered, when releases happen, and the exact steps.
tspro has one channel: stable releases from `main`, plus urgent patches. One
[edition](#editions) ships from its own branch.

## Versions: strict SemVer

Every release follows [Semantic Versioning 2.0.0](https://semver.org/). For an
app, the "public API" is whatever an existing install and its users depend on:
the data volume, the configuration, the URLs, and the features.

| Bump | When | Examples |
| --- | --- | --- |
| **MAJOR** `3.0.0` | Anything an existing install can't take without help | A migration an older version can't read back; a removed feature or setting; a renamed or removed environment variable; a changed URL other things link to (`/pub/…`, `/tspro/…`, public pages); a changed volume path or port; an export bundle an older version can't import |
| **MINOR** `2.20.0` | New, backward-compatible functionality, or a deprecation | A new feature, setting, module, page, block or widget; a new optional environment variable |
| **PATCH** `2.19.11` | Backward-compatible fixes only | A bug fix, a performance fix, a security fix with no behavior change |

`tools/next-version.sh` reads the Conventional Commit types since the last
release and says which bump they call for: `!` or a `BREAKING CHANGE:` footer
is major, `feat` is minor, `fix`, `perf` and `revert` are patch.
`tools/prepare-release.sh` refuses a version that disagrees unless told
`FORCE_VERSION=1`. The tool cannot see everything, so read the commits too:
a `fix` that changes the schema irreversibly is still MAJOR.

**Before any release, say plainly if the requested version does not fit** what
the commits since the last tag contain, and what SemVer calls for instead. The
maintainer decides; a mismatch has to be a decision, not an accident. A batch
with no features is a patch; a batch with a feature is a minor, even a small
one inside an existing module.

A version never counts backwards, and a released version is never reused. The
version lives in one place, `__version__` in `app/version.py`, and the newest
section of `RELEASE_NOTES.md` and `CHANGELOG.md` must match it
(`tools/check-docs.py`).

Commits up to 2.19.10 predate these rules and are not Conventional Commits;
the tools only read commits since the last tag, so that doesn't matter.

## Channels and cadence

| | Branch | Version | Docker tags | GitHub release |
| --- | --- | --- | --- | --- |
| Development | `main` | the last release, plus the Unreleased sections | none | none |
| Stable | `main` | `X.Y.Z` | `:X.Y.Z`, `:X.Y`, `:latest` | release |
| Urgent patch | `stable-X.Y` | `X.Y.Z+1` | as stable | release |
| Edition | `marathon` | `X.Y.Z-marathon.N` | `:X.Y.Z-marathon.N`, `:marathon` | release, never the latest |

The `demo` branch carries the public demo instance. It is not a release
branch and nothing here touches it.

1. **Work lands on `main`.** Commits stay local until the maintainer says to
   push or ship. Every user-visible change adds entries under both Unreleased
   sections.
2. **Releases happen only on request** ("ship it"), and batch whatever `main`
   has gathered. `__version__` changes only in a release.
3. **Patches between releases are for urgent fixes only:** a crash, data loss,
   a security hole, a TS Pro install that can't start or can't sign anyone in, when
   `main` holds unreleased work that isn't ready. See
   [Urgent patches](#urgent-patches). Otherwise a fix waits for the next
   release, which is a patch release if it carries no features.

Installs made by `install.sh` run Watchtower against `:latest`, so every
published release reaches them within a day.

## Before any release

- `python3 tools/check-docs.py` passes. A release does not go out while it fails.
- Both Unreleased sections are written in the project's prose style
  ([CONTRIBUTING.md](CONTRIBUTING.md#prose-style)). `RELEASE_NOTES.md`: short
  entries under `New features:`, `Changes:`, `Fixes:` and `Translations:`, no
  title, no bold
  ([the format](CONTRIBUTING.md#release-notes-and-the-changelog)).
- Every contributor in the release is in `CONTRIBUTORS` **before** the notes
  are generated, or `tools/release-notes.sh` strips their @.
- `git log origin/main..main --format=%B | grep -iE 'anthropic|claude'` prints
  nothing. The `pre-push` hook checks the same thing.

## Prepare

On `main`, with both Unreleased sections written:

```sh
tools/prepare-release.sh               # version from next-version.sh
```

That runs the docs check, dates both Unreleased sections as `X.Y.Z`, moves the
`(latest)` marker in `RELEASE_NOTES.md`, sets `__version__`, commits
`chore(release): X.Y.Z`, tags it, and stops. Nothing is pushed.

## Publish

```sh
git push origin main vX.Y.Z
tools/release-notes.sh X.Y.Z > /tmp/notes-X.Y.Z.md
gh release create vX.Y.Z --title "vX.Y.Z" --notes-file /tmp/notes-X.Y.Z.md
tools/publish-image.sh X.Y.Z
tools/redeploy.sh                              # the maintainer's own instance on :8090
```

The release title is the version and nothing else: no name, no tagline. The
body is that version's `RELEASE_NOTES.md` section and a `Full changelog:`
compare link from the previous release commit, with no list of commits; never
hand either file itself to `gh release create`.

Then reply to and close every issue the release fixes, and delete the
superseded release, if any (below).

## Urgent patches

Only for a crash, data loss, a security hole, or a TS Pro install that can't start or
can't sign anyone in, while `main` holds work that can't ship yet.

1. Fix it on `main` first, in its own commit, so it cherry-picks cleanly.
2. Cut the branch lazily, from the last release tag, never from main:
   `git branch stable-X.Y vX.Y.Z` (skip if it exists).
3. `git checkout stable-X.Y && git cherry-pick <sha>`, add the entries under
   both Unreleased sections, then `tools/prepare-release.sh X.Y.Z+1`.
4. Publish as above, pushing `stable-X.Y` instead of `main`.
5. Merge `stable-X.Y` back into `main`, so the notes survive.
6. Never delete a `stable-X.Y` branch: patch commits may exist only there.

## Editions

An edition is TS Pro with a module that `main` doesn't have, on a branch that
stays. There is one: `marathon`, with the Marathon website, a public listing of
the marathon meetings of many fellowships.

- Its version is the TS Pro release it holds, its name, and a number that
  starts over at 1 with each such release: `6.2.0-marathon.1`.
- `app/edition/` exists only on its branch and holds `VERSION`,
  `RELEASE_NOTES.md` and `CHANGELOG.md`. The files of the same names from `main`
  are never changed there, so merging `main` doesn't conflict in them. The
  release tools use the edition's files when the folder is there.
- The edition closes TS Pro's other modules. Their code stays, so that merging
  a release doesn't conflict in it, but `app/edition/closed.py` lists the route
  files whose addresses answer "not found". When a merge brings a new module,
  add its route files there and its switch to `app/edition/__init__.py`.
- The edition has its own sidebar, landing page, search and Settings list. When
  a merge conflicts in those, keep the edition's side and add only what the
  Marathon website needs.
- Work that isn't about the module lands on `main` and reaches the edition with
  the next merge. Work on the module lands on its branch, and never goes to
  `main`. If the module needs something new from the shared code, add the
  question to `app/websites/base.py` on `main` first.
- An install follows it with the image `hyprlab/tspro:marathon`. An install
  that moves from there to `:latest` keeps the module's data, but its website
  goes off the air.

To release it, on its branch and after the TS Pro release is tagged:

```sh
git merge vX.Y.Z
# write the entries under both Unreleased sections in app/edition/
tools/prepare-release.sh
git push origin marathon vX.Y.Z-marathon.N
tools/release-notes.sh X.Y.Z-marathon.N > /tmp/notes-X.Y.Z-marathon.N.md
gh release create vX.Y.Z-marathon.N --latest=false --title "vX.Y.Z-marathon.N" --notes-file /tmp/notes-X.Y.Z-marathon.N.md
tools/publish-image.sh X.Y.Z-marathon.N
```

`--latest=false` keeps `releases/latest` on TS Pro itself. The Releases page
keeps the edition's newest release only.

## The Releases page

Keep it short: the newest release of each `X.Y` line. When a patch supersedes
`X.Y.Z`, delete the superseded release and its tag, but only after the new one
is published, `releases/latest` points at it, and its notes were generated
(the notes diff against the previous tag). Before deleting a tag, check its
commit is reachable from a branch that stays.

Docker image tags are never deleted: someone may have pinned one. (Docker Hub
was trimmed once, on 2026-09-24, to the newest image of each line; from then
on every published tag stays.)

## Docker images

`tools/publish-image.sh` builds from the tag with `git archive`, not from the
working tree, so the image is exactly what was released. It pushes
`hyprlab/tspro` for `linux/amd64` only, built on this machine; arm64 is never
built or emulated here, only on GitHub's ARM runners (a workflow like Tiles'
`arm-image.yml`).
