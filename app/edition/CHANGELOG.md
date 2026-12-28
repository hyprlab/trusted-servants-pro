# Changelog of the marathon edition

What changed in the Marathon website. The rest of TS Pro is in the changelog at
the root of the repository. Versions are the TS Pro release, `marathon` and a
number ([RELEASING.md](../../docs/RELEASING.md#editions)).

## [Unreleased]

### Added

- The admin search finds marathons and groups by the words of the public search, places included.
- The File Browser lists the artwork of every marathon and the logo of every group, those uploaded before too, and says where each is shown. Deleting one that is in use warns first and names the marathon or group. The deleted picture comes off there, and restoring it from the Delete Log within 30 days puts it back.
- The overview has two more cards, Backups and What's new, which came from the dashboard.

### Changed

- The admin is made for the Marathon website alone. Its screens are in the main sidebar, with File Browser and external links, and the second menu beside the page is gone. The yellow save bar sits in the sidebar, above the account card.
- `/tspro/` opens the marathon overview. An account that isn't an admin gets a page that says who to ask.
- Watchtower, the sign-in page, the guided tour, Need help?, the first-run setup and the list of Settings are cut to what this edition has.
- Sign out in the sidebar asks first, in a small box above the account card, as it sits next to the Settings button.
- The question before a delete is a small pop-up on every screen. On the website's screens it was a drawer.
- Settings → Users makes admins only. Accounts with another role keep it until it is changed.
- "Send access requests to" is now "Send notices to": it is where new accounts and claims are emailed when no other address is set.

### Removed

- The other modules: meetings, libraries, Zoom accounts, posts, stories, blog, Intergroup, contacts, forms, popups, page templates, access requests, the WordPress importer and the MCP server. Their addresses answer "not found" (`app/edition/closed.py`), and their switches go off at each start and after a restore. Their data stays in the database.

### Fixed

- A sidebar link that is added, changed or deleted in Settings shows in the sidebar and in the list without a reload, and answering no to "Delete this link?" keeps it.

## [6.2.0-marathon.1] — 2026-12-27

### Changed

- The Marathon website ships from the `marathon` branch, as TS Pro 6.2.0 with the module. Up to 6.1.3 it was part of TS Pro itself.

