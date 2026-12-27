# Contributing

The conventions anyone editing this repository follows, human or AI. Bug
reports, ideas and pull requests are all welcome, and a clear bug report is
often as useful as a patch.

## Setting up

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
git config core.hooksPath tools/git-hooks     # once per clone or worktree
echo 'TSP_DEBUG=1' >> .env                    # local only: HTTP cookies, an admin seed with password admin
.venv/bin/python run.py                       # http://localhost:8000
```

The hooks enforce the commit rules below and run ruff, the code checker and
the documentation check; `tools/check.sh` runs everything CI runs.
Without `core.hooksPath` they silently do nothing, so set it in every clone
and every worktree.

To try a change the way it will run in production, rebuild the container:
`tools/redeploy.sh` (host port 8090). `docker-compose.yml` has no bind-mount
for `app/`, so an edit is invisible there until it is rebuilt.

## Commits

**The history is the maintainer's.** Commits carry no AI tool attribution: no
`Co-Authored-By:` line for Claude or any other assistant, no "Generated with"
footer, no session line, in a commit, a tag message, a pull request body or a
release body. The [AI notice](../README.md#ai-notice) declares how the project
is built, once, for the whole repository. One stray trailer puts the tool on
GitHub's Contributors panel, and removing it again means rewriting history
(this repository's was rewritten for exactly this on 2026-09-24).

A `Co-Authored-By:` trailer is still how a **person** is credited, with the
GitHub noreply address that resolves to their profile (see
[Credit](#credit)).

Subjects follow [Conventional Commits](https://www.conventionalcommits.org):
`type(area): summary`, lower case after the colon, imperative, no full stop,
72 characters at most and ideally nearer 50.

- Types: `feat`, `fix`, `perf`, `refactor`, `docs`, `build`, `ci`, `test`,
  `style`, `chore`, `revert`. A `!` after the type (`feat(backup)!:`) marks a
  breaking change. The type is not decoration: `tools/next-version.sh` reads
  it to decide the next version ([RELEASING.md](RELEASING.md)).
- The area is where the change lives: `meetings`, `libraries`, `files`,
  `zoom`, `access`, `auth`, `users`, `settings`, `dashboard`, `frontend`,
  `pages`, `blocks`, `blog`, `stories`, `announcements`, `search`,
  `watchtower`, `backup`, `sync`, `email`, `themes`, `db`, `ui`, `docker`,
  `install`, `release`. Leave it out only when there is no single place.
- An issue number goes at the end: `fix(meetings): keep the schedule order (#12)`.
- Releases: `chore(release): 2.20.0`.

The body is optional and short: why the change exists, never what the diff
already says. Past 100 words the detail belongs in `docs/` or the changelog,
or the commit wants splitting. **Each body paragraph is one line, not
wrapped:** GitHub keeps every line break in a body, so text wrapped at 72
breaks a second time on a phone. Write it with `git commit -F -` and a heredoc.

No em dashes in commit messages: a colon, a comma or a full stop replaces
them.

`tools/git-hooks/commit-msg` refuses the attribution lines, em dashes, a
subject without a type, and an overlong subject or body. `pre-push` refuses to
publish any commit or tag carrying attribution. CI runs the same check on every
commit in a pull request.

## CLAUDE.md and .claude/

Both are local only: listed in `.git/info/exclude`, not `.gitignore`, so the
repository never names the tool. Never `git add -f` them. A new worktree does
not get them: symlink `CLAUDE.md` into it before working there.

## Prose style

Documentation, release notes, the changelog, UI text and issue replies:

- Factual, plain language. Say what the app does, not what it enables you to
  do. No marketing, no superlatives, no "finally", no emoji.
- American spelling in anything the app shows: color, behavior, canceled.
- Comments in code explain *why*, not *what*.

## Release notes and the changelog

tspro keeps two records. The dashboard's What's new widget shows the newest
release notes, and Settings > About links to the releases on GitHub:

- **`RELEASE_NOTES.md`** is for the people running a TS Pro install. Each version is
  `## X.Y.Z — date`, then its entries in groups, as below. The GitHub release
  body is this section and a `Full changelog:` compare link.
- **`CHANGELOG.md`** is the technical log, in
  [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) shape: `### Added`,
  `### Changed`, `### Fixed` under `## [X.Y.Z] — date`.

A version's release notes look like this:

```markdown
## X.Y.Z — YYYY-MM-DD

New features:

- Add user opens as its own page - (#12)
- Role cards in Add user and Edit user

Fixes:

- city, state and zip running past the location form - (#14)

Translations:

- Polish by [Name](https://github.com/login)
```

- Groups, in this order, each only when it has entries: `New features:`,
  `Changes:` (for a change that is neither), `Fixes:`, `Translations:`. A
  group's name is a plain line ending in a colon, not a heading.
- An entry is a short phrase, a few words, not a sentence: no explanation, no
  full stop, no bold. A feature names the thing; a fix names what was wrong,
  starting lower case. ` - (#N)` follows when there is an issue.
- A translation names its language and links its translator, without an `@`.
- No list of commits: the release adds `Full changelog:` and the compare link,
  which is that list.

Every user-visible change adds a line under `## Unreleased` in
`RELEASE_NOTES.md` and an entry under `## [Unreleased]` in `CHANGELOG.md`.
Every release, patches included, gets a section in both.
`tools/bump-version.sh` dates both and moves the `(latest)` marker.

## Documentation

The README is the front door and has a 200-line ceiling. Before writing a word
of documentation, decide where it goes: the table in
[docs/README.md](README.md) says. After touching any `.md`, run:

```sh
python3 tools/check-docs.py
```

It checks every relative link and anchor, that every `docs/*.md` is indexed,
that `docs/` holds Markdown only, the README's length, and the shape and
version of both release records.

## Code

- Match what is there: the `create_app` factory, the `auth` and `main`
  blueprints, the existing template partials and CSS tokens.
- **Code shape** (`tools/check-code.py`, budgets in `pyproject.toml` under
  `[tool.tspro.checks]`): no file over 1000 lines, no function over 50 lines
  or complexity 10, no block of 6 lines repeated in two places, and every
  JavaScript import names something its module exports. Python is formatted
  and linted with ruff. Code that predates the checks is listed as an
  exception; the list only shrinks: when a change touches one, bring it
  within budget and drop its line. A file near its budget is split by
  concern, never by line number.
- **Schema changes:** a new column on a model also needs a matching entry in
  the startup migration, `_migrate_sqlite()` in `app/migrate_sqlite.py` (the
  longest column lists are in `app/migrate_sqlite_columns.py`), or existing
  installs break.
  `db.create_all()` only covers fresh installs. A change an older version
  can't read back is a MAJOR release.
- **Websites from modules:** a public website besides the Fellowship website is
  a package in `app/` with a `website.py`, found by that file
  (`app/websites/`). Shared code never names a module. It asks the website
  that is on, `site.website` (`website` in templates), and
  `app/websites/base.py` lists what can be asked, with the Fellowship
  website's answers. A module's models, admin routes and builder elements are
  files of its own in those packages, which load every file they hold. A
  module that few installs need lives on an edition's branch instead of `main`
  ([RELEASING.md](RELEASING.md#editions)).
- Edit routes gate on `current_user.can_edit()`; user management on
  `is_admin()`. Roles are `admin`, `editor`, `viewer`.
- User HTML goes through the `safe_html` filter (bleach allowlist), never
  `|safe` on raw input.
- Public pages render only what their data and page settings declare. CSS must
  not add a background, border, shadow, radius, margin or alignment that an
  admin can't see or change from the edit modal.
- In the page builder, content is grouped with `container` blocks, never with
  section titles.
- Block settings can differ by device without per-control code: on Tablet or
  Phone a form edits `data.responsive` through `static/js/responsive.js`, and
  `app/responsive.py` turns the inline styles that change into media queries.
  A new setting that is content or markup (text, links, records, a different
  element or class) belongs in that file's `SHARED` list. Style that should
  vary by device belongs in an inline style, not a class. Content keys are
  also in its `CONTENT` list, so they get no revert button; a setting's
  default is its value in `blankBlock()`.
- The local SQLite database is real data. Tests and checks never delete user
  rows or reset settings to defaults.
- Rebuild and run the app (`tools/redeploy.sh`) before saying something works.

## Credit

Outside pull requests land as commits on `main` made by the maintainer,
crediting the author with a trailer that uses their GitHub noreply address:

```
Co-Authored-By: Jane Doe <12345678+janedoe@users.noreply.github.com>
```

Get the id with `gh api users/<login> --jq .id`. An address taken from their
own commit may not be linked to their account, and then they never appear as a
contributor; that can't be fixed after a tagged release without rewriting
history.

Add them to `CONTRIBUTORS` (their name and `@login`) and describe the work in
[CREDITS.md](CREDITS.md). How the pull request is closed is under [Issue
replies](#issue-replies).

In release notes an `@` is for people whose code, art or translation is in the
release. Reporters and requesters are named without the `@`: an @ notifies
someone and reads as authorship. `tools/release-notes.sh` strips the @ from any
handle not in `CONTRIBUTORS`.

## Issue replies

This covers comments on issues and on pull requests, the one that closes a
pull request included. People and agents follow different rules.

### People

Write in your own words: what changed, a screenshot, which build it will be
in. There is no set line, and `*Bot reply:*` is not for you: it only marks a
comment an agent wrote.

### Agents

Every comment an agent posts, on an issue or a pull request, starts with
`*Bot reply:*` in italics on its own line and a blank line, so it never reads
as the maintainer's own words. An agent only announces that a build carrying
the change is out, once that build is published, with exactly one of these
lines:

- An issue: `X.Y.Z stable has been released with this feature.` (or
  `with this fix.`), then close the issue.
- A pull request: `This PR has shipped in <version>`. Only a translation's
  reply says more: the release it is in, what was changed and which strings
  are still untranslated.

```
*Bot reply:*

1.4.0 stable has been released with this fix.
```

Nothing else: no description of the change, no update command, no code block,
no thanks, no em dash. An agent writes any other reply only when the
maintainer asks for it, and then keeps it brief, with anything the user has to
do as a numbered list.
