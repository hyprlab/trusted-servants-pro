# Changelog of the marathon edition

What changed in the Marathon website. The rest of TS Pro is in the changelog at
the root of the repository. Versions are the TS Pro release, `marathon` and a
number ([RELEASING.md](../../docs/RELEASING.md#editions)).

## [Unreleased]

## [6.21.1-marathon.1] — 2027-01-02

### Fixed

- TS Pro 6.21.1, with `Pillow` 13.1.0. Artwork and logos that groups upload go
  through it.

## [6.21.0-marathon.1] — 2027-01-02

### Changed

- The `mx_daily` section is drawn before `mx_live` and `mx_featured` while both
  are empty (`lead_with_daily`). The saved page keeps its order.
- `mx_featured` draws nothing without marathons, as `mx_live` and `mx_daily` do.
- TS Pro 6.21.0. Its access request screens stay closed here, the new address
  for a reply included.

## [6.20.1-marathon.1] — 2027-01-01

### Changed

- TS Pro 6.20.1. Of its list sidebars, the edition only shows the one in Files.

## [6.20.0-marathon.1] — 2026-12-31

### Added

- Reset two-factor, from TS Pro, in Settings > Your Access and in a user's menu.

### Changed

- TS Pro 6.20.0. Its help contacts aren't part of the edition: `main.help_contact_save` is closed, first-run setup doesn't ask for one and Need help? doesn't show one.

## [6.19.1-marathon.1] — 2026-12-31

### Changed

- TS Pro 6.19.1.

### Fixed

- A scrolled page no longer creeps up and down in Firefox while a meeting is on. Firefox held the scroll position to the turning ticks of the time ring, and corrected it at each second of the countdown; `.mx-ring` is now left out of scroll anchoring.

## [6.19.0-marathon.1] — 2026-12-31

### Changed

- TS Pro 6.19.0.

### Security

- The two-factor secret a group is setting up is encrypted in the session cookie, which is signed but readable, at sign-in and from its profile (`marathons/second_factor.py`).

## [6.18.0-marathon.1] — 2026-12-31

### Changed

- Merge TS Pro 6.18.0. Every route file of the Run Book is closed by its name, new ones like `runbook_icons` too, and its procedures aren't added here.
- The save bar uses TS Pro's one style, `.fe-save-bar`, in the corner of the window. Undo in the marathon editor is a small outlined button beside Save.

## [6.14.0-marathon.1] — 2026-12-30

### Added

- "Generate and assign" in a group's Reset password, from TS Pro: a generated password the group has at once, shown to the admin for a group that can't open a link (`accounts.assign_password`). It ends the old password, its link and its sessions, and clears a lockout.

### Changed

- Merge TS Pro 6.14.0: an image behind the login screen, the Warp transition, and no transition where the graphics are too slow. The Run Book's payment methods and search are closed with the rest of it.

### Fixed

- On phones the yellow save bar covered the end of a page and, with the menu open, the account card (from TS Pro).

## [6.13.0-marathon.1] — 2026-12-30

### Added

- The page of a group's password link shows a generated password (`auth.policy.generate_password`), which the group types back to finish. Until then the old one works. Its hash waits in `marathon_account.reset_password_hash`.
- **Stop the old password now** and **Get a link** in a group's Reset password, from TS Pro.

### Changed

- Merge TS Pro 6.13.0: passwords are never emailed, and TS Pro users sign in with their email.
- Groups no longer choose passwords, at sign-up, by link or on their profile, and an admin can't set one. The links work for 1 hour (asked for by the group), 24 hours (sent by an admin) or 7 days (a first password), like TS Pro's.
- When an email with a link can't be sent, the group's page opens Reset password to make one, in place of a link in the page's address.
- Emails with a password link greet the contact by name.

### Fixed

- The link for a new password kept working after a group changed its email address on its profile.

## [6.12.1-marathon.1] — 2026-12-30

### Changed

- Merge TS Pro 6.12.1.

### Fixed

- Saving a side pane that posts its form asked "Leave without saving?" since 6.11.0-marathon.1, and Cancel there saved nothing (`admin/unsaved.js`, from TS Pro).

## [6.12.0-marathon.1] — 2026-12-30

### Changed

- Merge TS Pro 6.12.0. Its new parts are in the Run Book, which is closed in this edition. The Actions menus share the new code that places them (`admin/ui-helpers.js`) and look the same.

## [6.11.0-marathon.1] — 2026-12-30

### Added

- Settings > Email Alerts, from TS Pro: who gets each email, by recipient group and address. The website's own alerts are Groups to approve, New groups and Claimed marathons (`app/marathons/alerts.py`), stored in its settings (`notify`, `signup_tell`, `claims_to`). Claims go to the people for groups to approve until someone is chosen. A bundle or sync carries none of them.
- The question before leaving unsaved changes, from TS Pro 6.11.0, in the marathon editor and on a group's page. Save there stores a group's form in the background and then goes on; with something to correct, the page stays with the site's notes.

### Changed

- Merge TS Pro 6.11.0. The Run Book is closed in this edition: its addresses answer "not found" and its switch is off (`app/edition/`).
- A group's and a marathon's form follow `admin/form-state.js`, so the yellow save bar leaves once their changes are undone. The schedule's bar stays until it is saved.
- "Send notices to" in Domain / Email, and the address and switch for new groups in the sign-up settings, are gone. An install that only had the first gets its address in `notify` once, at the update.
- The status strips on Groups and Claims name the recipients and open Email Alerts.

## [6.9.0-marathon.1] — 2026-12-30

### Added

- A search in the header, before the menu. Its button opens a field toward the left, and `/pub/marathon-search` gives the marathons and groups under it as a visitor types. These requests aren't counted as visits or kept in the page cache. In the page builder it is the "Search button" element; a header already made in the builder doesn't have it until it is added.
- Search in Settings, from TS Pro 6.9.0. Its related words leave out the parts this edition doesn't have, and it lists the screens of the Marathon website.

### Changed

- Groups and Accounts are one place. **Groups** has the tabs, the search, the sign-up settings and the bulk delete of Accounts, and a group's page (`/tspro/marathons/groups/<address>`) is a studio like the website's others: its marathons at the left, and Group, Page, Place, Sign-in and Status at the right. Status comes first for a group that waits. The form's fields are shared with the group's own profile (`marathons/account/_profile_fields.html`). Old `/tspro/marathons/accounts` links redirect. The pane Edit account is Edit sign-in, with the email address, the password and two-factor.
- In TS Pro admin, a group's page and the marathon editor use the yellow save bar above the account card (`static/marathons/js/savebar.js`). It shows once something changed, with Save, and Undo in the schedule. The floating Save button is gone there, and stays on the groups' own pages.
- The marathon editor in TS Pro admin is one page (`marathon_admin/marathon.html`), a studio like a group's page: the schedule at the left, and Details, About, Where, When, Artwork and Publish at the right, which stay in view beside a long schedule. Save stores the schedule and every changed form (`static/marathons/js/studio.js`), and opens the tab with the first problem. Links to the old tabs redirect. A meeting's kind is under its ⋯ button there. The editor in a group's account keeps its tabs, and both share their fields (`marathons/account/_editor_fields.html`).
- Add a group works without an email address, for a group that only admins post for.
- The marathons of one fellowship type open from its number under Fellowship types.
- Drawers are side panes, from TS Pro 6.9.0: a column at the right that the page makes room for, with no backdrop. Reset password slides in over Edit sign-in in the same pane, with a Back button. The pickers and galleries on the website's screens are wider panes, and pop-ups in the page builder.
- Import a schedule and Copy to new dates are the same kind of pane (`static/marathons/js/pane.js`), on a group's pages and in TS Pro admin. The editor's rail makes way for it. Up to 1080px wide it covers the page.
- The question before a group deletes a marathon is a small pop-up (`.ac-ask`).

## [6.8.0-marathon.2] — 2026-12-29

### Added

- Pull from Live also replaces the marathons, meetings, artwork and groups of a staging install with those of the live site (`app/bundle/marathon_listings.py`). Groups arrive without contact, email address, phone, password and two-factor sign-in. Only an install set up as the staging copy takes them: a push, or a bundle imported on the live site, never changes listings there. The rollback snapshot of a pull holds them too. Both installs need this version.

### Changed

- The message after a sync counts the marathons and groups, or says that they stayed.

- In a marathon's schedule, an upcoming meeting with its own link has a Join button in its row, in the accent color once it is on. It replaces the small link in the text below the name, which keeps the meeting ID and passcode. Meetings that use the marathon's link still get the button only while they are on.

## [6.8.0-marathon.1] — 2026-12-29

### Added

- Phone and Computer in the preview of Website > Email style, from TS Pro 6.8.0.

### Changed

- Updated to TS Pro 6.8.0.

## [6.7.1-marathon.1] — 2026-12-29

### Changed

- Updated to TS Pro 6.7.1.
- The emails of the Marathon website fit phone screens in all its themes, from the shared template of TS Pro.

## [6.7.0-marathon.3] — 2026-12-29

### Added

- A marathon's page shows its group's website, and its own as well when that is another one (`Marathon.web_addresses`).
- Website in the Add and Edit account drawers, and "Its website" for a new group on the new marathon form.
- "Edit profile" on an account, in the list of accounts and in the list of groups: a group's whole profile in TS Pro admin, with the form of its own account, plus the address of its page. Admins can leave out the contact name, the type and the place.
- The old address of a group's page redirects to the new one (`app/marathons/addresses.py`, which does the same for marathons).

### Changed

- A new marathon no longer starts with a copy of its group's website. Copies that are the same as the group's are cleared by the update and on saving.
- "Website" on a marathon's Details tab is now "Website of this marathon".

## [6.7.0-marathon.2] — 2026-12-29

### Added

- "Every day" under "How often is it held?" on the form for a new marathon and on the Schedule tab, with "24 hours a day" or a start and an end (`marathon.daily_minutes`). Such a marathon has no meetings and no end date.
- `mx_daily`, the "Every day" builder element. The update adds it after Coming up on an existing homepage and in its unpublished draft.
- "Every day" (`when=daily`) in the filters of the list and of the marathon elements.
- The calendar file of a marathon held every day at set hours repeats daily, in the marathon's time zone.

### Changed

- Coming up (`mx_featured`) leaves out marathons held every day unless they are featured. Lists show them after all the others, and the calendar links to them below the days.

## [6.7.0-marathon.1] — 2026-12-29

### Added

- Storage alert, from TS Pro 6.7.0: an email to every active admin when the data volume or the host root reaches 85%, with a switch in Settings > Domain / Email.

### Changed

- Updated to TS Pro 6.7.0.

## [6.6.2-marathon.1] — 2026-12-28

### Changed

- `static/img/apple-touch-icon_tspro.png`, TS Pro admin's default home screen icon, is redrawn for the current iOS corner shape: no lettering, more room around the cards and a pale iridescent sweep (180x180 as before).
- Updated to TS Pro 6.6.2.

## [6.6.1-marathon.1] — 2026-12-28

### Changed

- Updated to TS Pro 6.6.1.

## [6.6.0-marathon.1] — 2026-12-28

### Changed

- Updated to TS Pro 6.6.0.

## [6.5.0-marathon.1] — 2026-12-28

### Added

- A Claims screen in the sidebar: the claims to answer, with the badge that was on Marathons, and those handed over or declined, with the group the marathon was listed for and the one that has it now. The Overview still lists the ones to answer; the Marathons screen no longer does.
- An Unclaimed tab on the Claims screen: every marathon of a group that has no account, with a search and the same Actions menu as the Marathons screen. The screen opens on it when there is no claim to answer.
- An Approval switch on the Claims screen. Off, a claim is accepted automatically: at once for a group that is signed in, and right after the emailed code for a new one while sign-up is open. The admins still get an email, and a notification for two weeks. A group they posted for that has no marathon left is put on hold, not deleted. The switch is on by default and doesn't travel with a staging sync.
- Change group in the Actions menu of every marathon, and next to an answered claim. It moves the marathon to another account, to a group without one, or to a new group, and can email the group that gets it.

### Changed

- The lists of groups in the marathon editor show the email address of each account, or "no account".
- Updated to TS Pro 6.5.0.

## [6.4.0-marathon.1] — 2026-12-27

### Added

- The admin search finds marathons and groups by the words of the public search, places included.
- The File Browser lists the artwork of every marathon and the logo of every group, those uploaded before too, and says where each is shown. Deleting one that is in use warns first and names the marathon or group. The deleted picture comes off there, and restoring it from the Delete Log within 30 days puts it back.
- The overview has two more cards, Backups and What's new, which came from the dashboard.

### Changed

- The admin is made for the Marathon website alone. Its screens are in the main sidebar, with File Browser and external links, and the second menu beside the page is gone. The yellow save bar sits in the sidebar, above the account card.
- `/tspro/` opens the marathon overview. An account that isn't an admin gets a page that says who to ask.
- Watchtower, the sign-in page, the guided tour, Need help?, the first-run setup and the list of Settings are cut to what this edition has.
- The question before a delete is a small pop-up on every screen. On the website's screens it was a drawer.
- Settings → Users makes admins only. Accounts with another role keep it until it is changed.
- "Send access requests to" is now "Send notices to": it is where new accounts and claims are emailed when no other address is set.
- Updated to TS Pro 6.4.0.

### Removed

- The other modules: meetings, libraries, Zoom accounts, posts, stories, blog, Intergroup, contacts, forms, popups, page templates, access requests, the WordPress importer and the MCP server. Their addresses answer "not found" (`app/edition/closed.py`), and their switches go off at each start and after a restore. Their data stays in the database.

### Fixed

- A sidebar link that is added, changed or deleted in Settings shows in the sidebar and in the list without a reload, and answering no to "Delete this link?" keeps it.

## [6.2.0-marathon.1] — 2026-12-27

### Changed

- The Marathon website ships from the `marathon` branch, as TS Pro 6.2.0 with the module. Up to 6.1.3 it was part of TS Pro itself.

