# Changelog

All notable changes to this project will be documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [6.21.1] — 2027-01-02

### Fixed

- `Pillow` 13.0.0 to 13.1.0, a security release. pip-audit reported CVE-2026-137940 (ImageMath, which TS Pro doesn't use), but it also fixes flaws in resizing and in reading JPEG, WebP, TIFF and EXIF data. Its new default for reducing colors touches no call here.

## [6.21.0] — 2027-01-01

### Changed

- An access request's actions are in its card, not the top bar, and the list's menu has the same ones (`watchtower/_request_actions.html`): **Approve & create user**, **Reply** and **Delete**.
- **Reply** marks a pending request `replied` (`main.watchtower_request_replied`), which takes it out of the pending counts; it stays open. Creating the account marks it `approved` and closes it. The list's tabs are **Open** and **Closed**, with pending requests first.

### Removed

- Mark handled, Reopen, Archive and Restore on access requests, with `main.watchtower_request_handled`, `_archive` and `_unarchive`. Requests archived earlier are under Closed.

### Fixed

- The last section of a split page's side column (`.st-controls`) no longer draws a divider under itself.

## [6.20.1] — 2027-01-01

### Changed

- The filter sidebar of the list pages (`.fb-side`) tints one current row: the first group's, or Activity log when that is open. The groups after it (`.fb-side-filter`) have a radio button in place of each icon, filled on the choice in use, and the sort and the day in use are outlined without the brand color.

## [6.20.0] — 2026-12-31

### Added

- **Reset two-factor** in Settings > Your Access, for every role: after the password, `mfa_begin` holds a replacement secret under its own session key (`setup_secret.REPLACEMENT`), and the old authenticator and recovery codes work until `mfa_enable` has confirmed the new one. Admins had no way to change theirs.
- **Reset two-factor** in a user's menu (`auth.users_reset_mfa`), which drops the authenticator and recovery codes but keeps two-factor required, so the setup page comes at their next sign-in. It works for other admins; for yourself, use Your Access.
- `DOCUMENTATION.md` has a section on two-factor sign-in, with what the only admin can do when locked out.
- **Help contacts** (`app/help_contact.py`, `site_setting.help_contact` and `help_*`, and the same ending in `_2`): the one or two people Need help? shows, chosen in Settings > Global from the officers and the admins, or typed in. Officers and admins are looked up each time.
- `contact_form_contact` says whom the website's Contact page and contact block show: the help contacts, an officer or nobody. Without recipients, the contact form's messages go to them.

### Changed

- The Public Information Chair's card in Settings > Global is gone, with `main.pic_save` and the `pic_*` settings. On the first start, `_chair_to_officers` moves its details to the chair's row among the officers, which is no longer locked, and chooses that officer for Need help? and the Contact page, so both stay as they were.
- The setup wizard's second step sets the first help contact.
- The contact form's default subheading, the tour and the reply signature's placeholder no longer assume a public information committee or chair.

## [6.19.1] — 2026-12-31

### Fixed

- The Markdown editor numbers a list again after an item is added, removed, moved or pasted, as one step to undo (`md_live/lists.js`, split from `editor.js`). A list keeps the number it began with, lists in code are left alone, and so is a number while it is typed.
- In Firefox, typing over whole lines in the Markdown editor also took the line break after them.

## [6.19.0] — 2026-12-31

### Added

- An editor that shows Markdown as it will look, in place of the two panes everywhere: procedures, announcements and events, stories, blog posts, readings, meetings, Zoom Tech Training, Email List updates and the Alert Bar (`app/static/js/md_live/`, macro `md_live` in `_md_live.html`, CodeMirror 6 in `app/static/vendor/codemirror-6.44.5/`). The marks show only where the caret is, tables are edited in their cells, Tab moves a list item in or out and numbers follow, Ctrl+F finds and replaces, and the Markdown button shows the plain text. The textarea stays the form's field, so saving, the save bar and the password check are as before.

- `admin/markdown-live.js` loads the editor once one is on screen, so pages without one don't fetch CodeMirror.
- `app/html_as_markdown.py` opens a field of HTML as Markdown, a block at a time and only where the rendered page stays the same. The field keeps its HTML until the text is edited. The rest shows as it looks, through `/tspro/markdown-preview`, and as code while the caret is in it.
- `{event_*}` tags show the date they stand for.

### Changed

- The Markdown toolbar writes in a textarea or in an "area" an editor provides (`tspMdRun` and `tspInsertText` in `admin/ui-helpers.js`).

### Removed

- The two-pane editor (`_md_toolbar.html`, `tspInitMdEditors`, `.md-editor-live`) and the event dates of `/tspro/markdown-preview`.

### Security

- `/mfa-setup` no longer signs an account in on `action=finish` unless that session enrolled. An admin's password alone got past the required two-factor setup.
- A session waiting at `/mfa-setup` goes on to the code (`begin_sign_in`) when the account was enrolled meanwhile from elsewhere. It was signed in without one for up to ten minutes.
- The secret being set up is encrypted in the session cookie, which is signed but readable (`app/auth/setup_secret.py`), at sign-in and in Settings > Your Access.

## [6.18.0] — 2026-12-31

### Added

- Six Run Book outlines in the section TS Pro: update, auto-updates, containers, backups, relay and tspro-backup.
- Those and Restore from a backup are added to every Run Book as procedures, once: when it is turned on, or at the first start where it already is (`starters.add_included`, `SiteSetting.runbook_seeded`). A procedure with the same title is left alone, and a deleted one stays deleted.

### Changed

- The text of each Run Book outline is a Markdown file in `app/runbook/outlines/`, named after its key; `starters.py` has the titles and sections. The Procedures list shows them grouped by section.
- A procedure's text is a block instead of a grid, so its margins collapse, and its tables have ruled rows.

### Fixed

- The Run Book outline Restore from a backup follows the real steps: Restore on a backup target only downloads the archive, and Settings > Data > Import puts it back.
- The offline copy underlines emphasized text, as the embedded Inter has no italics, and keeps a procedure's title with its text.

## [6.17.0] — 2026-12-31

### Added

- The Run Book's offline copy has Download PDF (`/runbook/offline.pdf`, `runbook/offline.py`) in place of the download as an HTML file: Letter paper, page numbers, and the pictures and the Inter typeface inside it.

### Fixed

- The tables of the Run Book's offline copy have set column widths. A long note under an account took the room of Who can sign in, whose email addresses broke every few letters.

## [6.16.0] — 2026-12-31

### Added

- The Run Book's accounts and services have a Website column (`RunbookAccount.site`, `site_link` in `runbook/_parts.html`): the address of the sign-in page, opened in a new tab. A service has that of its account. In a narrow list it is under the name.

### Changed

- Edit is the first choice of a row's … menu in the Run Book's accounts, services, payment methods and people, as in its procedures, in place of a button beside it.
- The Run Book's lists fold their columns under the name by the width of the list, so they no longer run out of the card on a small window or beside a side pane.

## [6.15.0] — 2026-12-31

### Added

- An account or a service of the Run Book has an icon (`icon` on `runbook_account` and `runbook_renewal`). Left empty, it follows the name and the sign-in page (`runbook/icons.py`), and a service without a match has that of its account. It shows in the lists, the search and beside the name while editing, where it changes as the name is typed.
- `app/icon_library/`, from Tiles: the names of Dashboard Icons and of Iconify's logo sets are kept in the data folder for a week and matched there, and drawings are downloaded by the server, cleaned and kept (`icon-library/`). The browser asks no other site.
- The icon chooser (`runbook/_icon_chooser.html`, `js/admin/icon-chooser.js`): search app logos, Material, Font Awesome, Iconify and uploads, with a color for icons of one color.
- An account has a row for each two-factor method (`runbook_factor`): its kind, with an icon, and where the code comes from. What was written under "Where its two-factor codes go" becomes rows (`runbook/factors.py`), and the Run Book's search finds them.

### Changed

- The yellow save bar is one flat bar in the bottom right corner of the window on every edit page, the size of the update banner, which moves up while both show, as toasts do. It replaces the ones in the sidebar and the website's menu (`.fe-save-bar-side` is gone), and stays beside an open side pane. Settings has its own in that corner of its window. A dialog covers the bar instead of holding it.

## [6.14.0] — 2026-12-30

### Added

- Run Book > Payment methods (`runbook_payment`, `routes/runbook_payments.py`): a card with its type, last four digits, expiration date, name and billing address, or a PayPal, Venmo, Cash App or Zelle account. A service has one under Paid with, and the page of a payment method ticks the services it pays for. They are in the search and in the offline copy too.
- A card that expires is in Needs attention, notifications and the renewals email, as many days ahead as its Remind says (`due.expires_soon`).
- A Run Book account has a switch for two-factor authentication (`runbook_account.has_two_factor`), and asks where the codes go when it is on. It starts on where that was filled in. Turning it off clears the answer.
- Remind has an Off choice for a service of the Run Book: no email, notification or Needs attention. One that repeats goes on to its next date by itself (`due.renews_on`).
- The Run Book asks before it saves the whole number of a card or its security code, as it does for a password.
- "Generate and assign" in the Reset password pane gives an account a generated password at once and shows it to the admin, for people who can't open a link. It ends the old password, every link and every session, clears a lockout, and is logged as `password.assign`. It is not offered on the admin's own account.

- Settings > Login Screen has an Image background in Wave's place: an upload or a pick from the File Browser, shown in the preview before it is saved (`site_setting.login_bg_image_filename`, `/site-branding/login-image`). The sign-in page gets it fitted into 1920 px, and the panel's text turns white or near-black by how light the picture is where the text stands.
- The Warp login transition (`scene_warp.js`): a second among nearly still stars, which then stretch into streaks and dust that turns into a tunnel, in other colors and places each time.

### Changed

- The Run Book's Renewals are called Services, and their list says what each is paid with. `/runbook/renewals` goes to `/runbook/services`; the table is still `runbook_renewal`.
- The Spectrum login transition is a WebGL scene (`scene_spectrum.js`): the same soft bands of color, now along straight lines, arcs, rings or saddles, with random bends, turns, widths and colors. A scene gets a new seed each time it plays.
- Strata, Basalt and Stream are drawn from the seed too: the shape, twist and spacing of Strata's openings; the stones, size, layout and turning of Basalt's cubes and the lean of its fields; Stream's passage (round, flat walls, ribbons or rings), waves and threads; and the colors of all three. The random numbers and the color wheel are shared by the scenes (`T.RANDOM` in `engine.js`).
- A login transition plays only where the graphics keep up: a few frames are timed while the password is typed (`Player.pace`), and without WebGL, or below 0.6 of the full size, signing in goes straight to the dashboard. It used to play a simpler one there.
- New installs start with the Warp login transition instead of Stream.
- Login screens saved with Wave show a gradient in the same colors.
- `login_appearance.js` is split: text contrast is in `login_ink.js`, the picture in `login_image.js`.
- The Run Book's accounts, people, payment methods and procedures open beside its sidebar (`runbook/_layout.html`, block `main`).
- The search beside the Run Book looks in all of its parts (`/runbook/search`, `routes/search_runbook.py`) in place of one search per list. It follows the typing on a list and runs on Enter beside an entry.
- The save bar of every edit page is in the sidebar above the account card (`.fe-save-bar-side`). `.fe-save-bar-content`, which floated over the page, is gone.

### Removed

- The particle layer of the login screen, with `login_hero.js`. The `login_particle_*` columns stay, unused.
- The Lattice and Veil login transitions. Saved ones play Strata and Spectrum.

### Fixed

- A page has room at its end while a save bar lies over it, so nothing stays behind the bar. While the menu lies over the page (a phone, or Hide main sidebar), the bar moves above the account card, and the menu's last links scroll clear of it.

## [6.13.0] — 2026-12-30

### Added

- An account's password comes from a single-use link (`auth/password_links.py`): the page it opens shows a generated password once, and the account gets it when it has been typed back. New accounts have no password until then, and are labeled "No password" in Users.
- "Get a link" in the Reset password pane, for people without email and installs that can't send any. "Stop the old password now" ends an account's password and sessions at once.
- Watchtower > Access requests lists every password link of the last 30 days: why it was sent, by whom, and whether it was used.

### Changed

- Everyone signs in with their email; there are no usernames any more. Accounts that have one can still sign in with it (`User.by_sign_in`), until an admin turns it off in Edit user. New accounts have none, and a changed email is what they sign in with next (`User.set_email`).
- People are shown by name, or by email when they have none (`User.display_name`), where TS Pro showed usernames. Accounts without a name get their old username as their name, once. Emails about passwords greet them by name.
- `TSP_ADMIN_USERNAME` isn't needed any more: the first admin signs in with `TSP_ADMIN_EMAIL`. An address in it still counts when no email is set.
- No password is emailed any more, neither for a new account nor after an admin's reset, and admins neither see nor choose one. The password fields and generator in Add user and Reset password are gone, with `/users/generate-password`.
- The email of a new account names its role, without the list of what the role can do (`ROLE_PERMISSIONS` is gone).
- Run Book: **Link existing user** on an account lists the people in the run book first, in a section of their own.
- Generated passwords are four groups of four letters and digits, without look-alikes (about 93 bits).
- The setup wizard asks for all four kinds of characters in the first admin's password, as elsewhere.
- The sidebar, heading and cards come in one by one after every sign-in, also with the login transition off (`login_transitions/sign_in.js`). Devices that ask for less motion still skip it.

### Security

- A reset link no longer gets around two-factor sign-in: accounts with it still need their code.
- Changing an account's email ends the password links sent to the old one.
- Failed sign-ins with an old username and with the email count together.
- A new password signs the account out everywhere else, remembered browsers included (`User.get_id`).
- Links don't work for disabled accounts, and the page they open stays out of caches and referrers.

### Fixed

- Password links are sent by installs that use the email relay.
- The page that edits the Recovery contacts form failed to open since the email alerts were added.

## [6.12.1] — 2026-12-30

### Changed

- Run Book: fields no longer show made-up examples, such as "Domain registrar" for an account's name. Hints that say what to enter stay.

### Fixed

- Saving an edit dialog or side pane that posts its form, such as Edit user, asked "Leave without saving?" since 6.11.0, and Cancel there saved nothing. The form being sent no longer counts as unsaved (`dialogEdited(sending)` in `admin/unsaved.js`); a save bar or another open dialog still asks.

## [6.12.0] — 2026-12-30

### Added

- Run Book: "Link existing user" on the Add a person page fills in the name, position, email address and phone number of someone who isn't in the run book yet (`data-fill` in `runbook.js`), then shows "Linked to TS Pro user" with a Remove button, or "Intergroup Member" and their name for an officer who isn't a user. The link is the email address, so typing a user's address shows it too, and changing it takes it away.
- Run Book: the same menu on an account's page was called "Choose someone". Both list the Intergroup officers and the Public Information Chair besides the TS Pro users, by name (`runbook/known.py`), with a search field above them; Enter chooses the first match. Intergroup members are labeled. The menu has an arrow that points to its button (`row_menu(cls="row-menu--arrow")`). Whoever is both is listed once, with the officer's name. Positions without a name, or marked vacant, are left out.
- Run Book: "TS Pro user" beside the names of those who are, in the list of people, on an account's page and in the menu.

## [6.11.1] — 2026-12-30

### Fixed

- Run Book: 6.11.0 took "Add a person" off the list of people. It is back, with `/runbook/people/new`, so someone can be in the run book before they go with an account. Renewals are still added on an account's page.

## [6.11.0] — 2026-12-30

### Added

- Run Book: "Choose someone" on an account's page, a menu of the TS Pro users and of the people in the run book who aren't on the account. A user who is chosen becomes a `RunbookPerson` with the same name, email address and phone number when the account is saved (`forms.other_users`, `forms._new_people`).
- `row_menu(cls=...)`; `row-menu--start` opens the menu from the left edge of its button.
- `admin/leaving.js`: while a yellow save bar shows or a side pane has edits, a link, a swapped page (`tspSwapPage` links and Back) or a form other than the one being edited asks first: Cancel, Don't save, or the bar's own Save. It saves with the bar's button and stays when that fails. Closing the tab, Reload and Back to another document get the browser's question; `fe_studio.js` no longer has its own.
- `tspConfirm({otherLabel})`: a third button, which resolves `"other"`.

### Changed

- Run Book: people and renewals are added on an account's page only. `/runbook/people/new` and `/runbook/renewals/add` are gone, with their buttons on the lists.
- Run Book: someone is taken off an account with a Remove button, and is in "Choose someone" from then on. The checkbox that is posted is hidden.

## [6.10.0] — 2026-12-30

### Added

- Settings > Email Alerts (`routes/email_alerts.py`, `app/alerts.py`): every email TS Pro sends to the people who run it, with its recipients and a switch. Recipients are groups, addresses or both, stored as text in the columns that held addresses (`admins`, `group:<id>`, an address), so what was set before still counts. `admins` is every admin whose account isn't disabled.
- `AlertGroup` (`alert_group`, `alert_group_user`): users and other addresses. Deleting a group takes it out of every alert.
- `SiteSetting.backup_alert_to`, `storage_alert_to` and `alerts_off`. Backup and storage alerts still go to every admin until someone is chosen.
- `Website.alerts()`: a website adds or replaces the alerts of its own forms.
- Run Book module (`app/runbook/`, `routes/runbook.py`, `routes/runbook_accounts.py`, `routes/runbook_people.py`, `routes/runbook_records.py`, `models/runbook.py`), off by default and always admins only: anyone else, and everyone while it is off, gets a 404. Procedures keep up to 50 versions, one per sitting. Accounts hold where a password is kept, never the password.
- `runbook/secrets.py` finds text that looks like a password or a key. The browser asks before saving it, and the server refuses it unless someone said it isn't one. A line that was already stored isn't asked about again.
- `runbook/due.py`: what needs attention, for the list, the sidebar badge and the notifications. It includes the enabled TS Pro account of someone who has left, found by email address, unless `RunbookPerson.keeps_user`. `runbook/reminders.py` emails about renewals from the backup scheduler's thread, after 8:00 site time, with the `renewals` alert (`SiteSetting.runbook_alert_to`).
- `RunbookPerson`: someone is in the run book once, with a phone number, an email address and what they do, and goes with any number of accounts (`runbook_account_people`), chosen on either. They have nothing to do with TS Pro users. Someone new can be typed in on an account; a name or address that is known already is that person. Marked as left, they stay on an account until its password is changed. `RunbookPasswordChange` keeps what a changed password did (`runbook/handover.py`): who no longer knows it, so it stays listed and can be undone, and who still needs the new one (`runbook_change_news`).
- `RunbookRenewal` belongs to an account and is deleted with it. Renewals are rows of `renewal_` fields on the page of their account (`forms.renewals`); the list of all of them adds one to the account that is chosen.
- The offline copy is one page, and one HTML file with its pictures inside when downloaded (`runbook/offline.py`).

### Changed

- The yellow save bars leave when the last edit is undone. `admin/form-state.js` compares the fields a form would post with what was saved; an edit that shows in none of them (blocks, queued schedule changes) keeps the bar until a save.
- Every sender asks `alerts.recipients()`, so the addresses an alert falls back on are declared in one place. An address that gets an alert twice is sent it once.
- The Delivery tab in the form studio uses the same picker (`_recipients.html`).
- `.fb-side-keep` groups in a list's sidebar no longer count as filters on a phone.
- While a side pane has moved the sidebar out (901 to 1499px), the top bar has the menu button of a phone, which shows the sidebar over the page. Escape closes the Sign out question, a pop-up, the sidebar and the pane, one at a time.
- "Send access requests to" and the Storage Alert card left Domain / Email. A test email goes to the sending address unless another is typed.

### Fixed

- The email about a recovery contact request reported as not theirs was only sent with an SMTP server set, not through TS Pro Relay.
- The update banner and toasts moved to the left of an open side pane. They stay in their corner over the pane now.
- Reload now in the update banner lost what was typed in a side pane or dialog without asking (`js/admin/unsaved.js`).

## [6.9.0] — 2026-12-30

### Added

- Search in Settings (`js/admin/settings_search/`): results as you type in place of the section list, best match first. A result opens its section, scrolls to the setting and outlines it. The index is read from the dialog, so a new card or field is found by its name and help text. `data-find` in a template adds related words, `words.js` holds the words that mean the same everywhere, and misspellings are corrected. The website's screens are listed too, and Search all of TS Pro passes the words on to the main search.

### Changed

- The main search finds Agent access and Visitor metrics by related words (`search_website.py`).
- Dialogs that edit or add something are side panes (`.modal--drawer`, `js/admin/side-pane.js`): a column at the right that the page makes room for, with no backdrop, so the page stays usable. Between 901 and 1499px the sidebar moves out to give the page its room; up to 900px the pane covers the page. A pane opened from a pane slides in over it with a Back button, one opened from the page replaces it. In Settings they are still Settings pages. Confirmations, pickers and wizards are still pop-ups.
- Escape closes open pop-ups first, then the pane in view, not all of them at once.

### Removed

- The unused `.fe-block-drawer` rules and `--drawer-w`.

## [6.8.0] — 2026-12-29

### Added

- Phone and Computer in the preview of Website > Email style (`fe_email_style.js`): the example email at 390px, as in the other previews, or at its full width.

## [6.7.1] — 2026-12-29

### Changed

- Notification emails (`templates/email/branded.html`) fit the screen up to 600px instead of a fixed 600px width. On phones the field labels sit above their values, the buttons take the full width and the text is larger. Long links, addresses and file names wrap. Mail apps that drop `<style>` still get the fitted width.

## [6.7.0] — 2026-12-29

### Added

- Storage alert (`app/storage_alert.py`): an email to every active admin when the data volume or the host root reaches 85% (`diskcheck.WARN_THRESHOLD`, as for the banner), checked every 15 minutes from the backup scheduler's thread. Each disk is reported once, and again only after it has been below 80%. The switch is in Settings > Domain / Email (`POST /tspro/settings/storage-alert`). New columns `site_setting.storage_alert_enabled` (on by default, for existing installs too) and `storage_alert_sent`.

## [6.6.2] — 2026-12-28

### Changed

- `static/img/apple-touch-icon_tspro.png`, TS Pro admin's default home screen icon, is redrawn for the current iOS corner shape: no lettering, more room around the cards and a pale iridescent sweep (180x180 as before).

## [6.6.1] — 2026-12-28

### Changed

- The table in Settings > Your Access shows only the signed-in role and only what it allows (`_settings_your_access.html`); it compared every role. The footnotes are now a line under the item they apply to.

### Removed

- The dashboard's Your role widget, shown to everyone but admins, and its Customize toggle. What a role can do is in Settings > Your Access. Admins keep the Server widget, and its setting now saves for admins only.

### Fixed

- A closed dialog in the page no longer takes a turn when the page comes in part by part after a login transition (`js/admin/entrance.js`), which held up the first card.
- The headings in Settings > Your Access keep their height; the pane squeezed them to nothing once it scrolled.

## [6.6.0] — 2026-12-28

### Added

- Three login transitions: Strata (`scene_strata.js`), a flight through sheets of glass with lit openings; Lattice (`scene_lattice.js`), into an endless frame of thin beams; and Basalt (`scene_basalt.js`), between two fields of floating crystal cubes, with refraction traced apart for red, green and blue.

### Changed

- A new install starts with the login transition Stream (`login_bg.NEW_INSTALL`); it was Spectrum. An existing install keeps its choice.
- After a login transition, the first page comes in part by part instead of fading in whole: the sidebar's rows from the top down and, at the same time, the heading and the cards, each fading in and rising into place (`js/admin/entrance.js`, `html.login-enter`). It takes about 1.3 seconds and starts once the page has loaded. With two-factor sign-in it plays after the code. With the transition off, or with reduced motion, the page opens as before.
- The login transitions Veil and Stream move at about 40% of their earlier speed. They still take 2.8 seconds: the flight covers less distance, waves and pulses run slower, and the way out opens earlier and more slowly.
- The preview in Settings > Login Screen (`.la-preview`) scrolls with the settings; it was sticky.

### Fixed

- Reloading with Settings open brings back the section it was on, with the page opened from it (`initModalReopenMemory`); it always came back on Appearance. Its embedded pages no longer overwrite or clear that memory.

### Removed

- The login transition Prism. A site that has it chosen gets Strata (`login_bg.REPLACED`). `engine.js` no longer has the multisampled target only Prism drew on.

## [6.5.0] — 2026-12-28

### Added

- Settings > Login Screen has a choice of login transitions in place of the on/off switch: None, Spectrum (the one there was) and three new flights into the app, Prism, Veil and Stream. The screen swings open like doors in all of them. The cards play them live, and Play full screen shows the chosen one with the background as it is set, saved or not. An install keeps what it had.
- The new transitions are drawn in 3D with WebGL 2 (`static/js/login_transitions/`), with the colors parted by speed, and end on the color of the page that follows. They run in any browser with WebGL 2, Firefox and Chrome among them, with or without HTTPS; without a graphics card Spectrum plays. A slow computer gets a smaller picture, and reduced motion still skips the transition.

### Fixed

- `install.sh` and `uninstall.sh` no longer stop at `/dev/tty: No such device or address` when run without a terminal, as over plain SSH or from cron. They checked that the device was readable, which it is even when it can't be opened. The installer then uses its environment variables, and the uninstaller says to use `--yes`.

## [6.4.0] — 2026-12-27

### Changed

- The box that asks before signing out fades and slides in and out like the save bar. With reduced motion set, it does neither.

## [6.3.0] — 2026-12-27

### Changed

- Sign out in the sidebar asks first, in a small box above the account card, as it sits next to the Settings button.

## [6.2.0] — 2026-12-27

### Changed

- The Marathon website is a module that the shared code no longer names. `app/websites/` finds it by its `website.py`, and routes, templates, bundles, emails, the page builder and the startup migration ask `site.website` where they used to check `is_marathon`. An install without the module's files has the Fellowship website alone. One whose website is missing goes off the air and keeps its data.
- A branch can ship an edition of TS Pro: `app/edition/` holds its version (`X.Y.Z-name.N`), release notes and changelog. The version, What's new, Check for updates and the release tools use them when the folder is there.

### Removed

- The Marathon website, with its accounts, themes, page builder elements and scripts. It lives on the `marathon` branch, released as `X.Y.Z-marathon.N` with the image `hyprlab/tspro:marathon`. An install that had it on starts with the Fellowship website, off the air. The Marathon website's data stays in the database and is used again with that image.

### Fixed

- The dashboard's server gauges and online users stop asking the server for numbers once another page takes the dashboard's place.

## [6.1.3] — 2026-12-27

### Fixed

- A signed-in account that waits for approval can claim a marathon at `/account/claim/<slug>` instead of being sent to its waiting page without a word. The answer to the claim settles the account too. The sign-in page of a claim points those without a password yet to the claim form, which adds the claim to their waiting account.

## [6.1.2] — 2026-12-27

### Changed

- Coming up, the marathon lists and TS Pro admin's lists are ordered by what is on now, then by the next meeting (`queries.soonest`).
- A marathon's hours are worded by its schedule: "3 PM to 4 PM daily", "most days", "Times vary by day", or "7 AM to 8 AM the next day" for one of 24 hours or more.
- The calendar's week and month draw a bar for each time a marathon is on, not one from its first start to its last end. The date filters leave out marathons without a meeting on those dates.
- "Add to calendar" gives one entry for each day of a marathon with nights or days off.

### Fixed

- "Live now", the ring, the hours left and the "Happening now" filter follow a marathon's meetings (`app/marathons/timetable.py`). A break of 15 minutes or less doesn't interrupt it. Cards and list rows change by themselves when a meeting starts or ends.

## [6.1.1] — 2026-12-26

### Fixed

- `/account/claim/<slug>` shows the sign-up form, with the marathon on it and the group's known details filled in, to someone without an account. The claim is kept with the form until the emailed code is typed. The account waits for the answer to its claim in every sign-up mode: handing over approves it and sends the password link, declining turns it down. Such accounts are left out of the count of accounts to approve.

## [6.1.0] — 2026-12-26

### Added

- Claims on marathons of groups without an email address (`app/marathons/claims.py`, table `marathon_claim`): asked for at `/account/claim/<slug>`, answered on the Overview and Marathons screens (`app/routes/marathon_claims.py`). Handing over moves the marathon, optionally the group's others, declines rival claims and removes an emptied stand-in group.

### Fixed

- The logo of a Marathon website's header no longer grows on phones, where it ran into the account button.

## [6.0.3] — 2026-12-26

### Fixed

- `_dial.html` lights every hour, at the lengths of `resting`, when the next 24 hours hold no meeting. On other days the hours without one take a tint of the accent: `currentcolor` was the link color there and hardly showed.

## [6.0.2] — 2026-12-26

### Fixed

- `/fellowships` on a Marathon website passes `_frontend_gate`: `before_fellowship` called the view directly, past its blueprint's own check, so the page answered while the site was off.
- Both website blueprints count a visit before `dispatch.py` hands the request over, which had skipped it.

## [6.0.1] — 2026-12-26

### Fixed

- `login.html` leaves out Request Access and its form until `SiteSetting.setup_complete` is set.
- The sign-in page drops `#request-access` from its address once it has read it: the script compared addresses with it and took a refused sign-in for a successful one.
- The TS Pro icon in the sign-in animation keeps its colors, at half the size (`.login-warp-logo--app`). A logo of the install's own is still white.

## [6.0.0] — 2026-12-26

### Added

- Marathon website (`app/marathons/`, `app/routes/marathon_admin.py`, `marathon_settings.py`): a second public website beside the fellowship one, with its own templates, styles, page templates and builder elements (`app/builder/elements/marathon_parts.py`). Public addresses are `/marathons`, `/fellowships` and `/account`.
- Tables for fellowship types, fellowship accounts, marathons and their meetings (`app/models/marathons.py`). Accounts are separate from `User` and have their own session, sign-in limits and one-use password links.
- `SiteSetting.site_kind` holds which website is on, and `app/site_kind.py` switches it. `Page.site_kind` keeps the pages of the two apart; existing pages belong to the fellowship website.
- Themes for the Marathon website (`app/marathons/themes.py`, `static/marathons/css/themes/`, templates `heroes/` and `cards/`): Daybreak, Transit, Playbill, Evergreen, Night Shift, Patchwork, Noticeboard, Lava Lamp, Accordion and Lights On. `marathon_settings_json` stores only what differs from the theme, and the changes to each theme under `looks`.
- A new Marathon website starts with Night Shift (`themes.DEFAULT`), light pages, and the logos, icon and link preview image in `app/marathons/starter/`, which `seed.py` copies to the uploads under the setting each is named for.
- Design panels for the `mx_*` builder elements (`app/builder/elements/_marathon_design.py`, `_marathon.css`).
- The marathon editor (`app/marathons/editor.py`) is open at two desks (`desk.py`): a fellowship's account, and TS Pro admin (`app/routes/marathon_editor.py`). An account made for a group with no email address gets a stand-in address ending in `@no-email.invalid`, which no mail goes to. Its Artwork tab takes the marathon's artwork and the group's logo; a marathon without artwork shows the logo at the top, or the fellowship's letters.
- Marathon artwork (`app/marathons/artwork.py`) is stored only as WebP, at most 2048 px on its long side, in sRGB. `/pub/marathon-art/<name>.jpg` is its JPEG version (`thumbnails.ensure_jpeg`, quality 80), made when first asked for and deleted with the artwork. `og:image` points to it, and a request whose `Accept` doesn't name WebP is redirected to it. A picture can be 10 MB (`MAX_MB`), checked in the browser (`drop.js`), by the views, and as the most a request to the Marathon website may hold (`MAX_REQUEST`, set before CSRF reads the form).
- A group logo with see-through parts is stored as PNG (`artwork.store_logo`). `static/marathons/js/header.js` puts white or near black behind it only where it would be hard to see.
- Segmented controls and day tabs on marathon pages have one shape that slides to the chosen part (`static/marathons/js/segments.js`). The clock choice on a marathon's page changes the times in place.
- A marathon's schedule states the usual length and language once (`schedule.usual`), and a meeting only what differs from them.
- The marathon filter bar shows the search, the format and a Filters button. What is chosen stays visible as labels that remove it (`Filters.applied`). Results follow while typing, and `static/marathons/js/morph.js` updates the bar without replacing it.
- Marathon lists grow on scrolling (`static/marathons/js/grow.js`, `app/marathons/paging.py`): the results, the Fellowships page and a group's past marathons. `?show=` is how far down a list goes, so Back finds the place again. Without JavaScript a Show more link does the same.
- Marathon search by place (`app/marathons/search.py`, `places.py`, `fold.py`): names of regions, counties and countries from `places.db`, built from GeoNames files by `scripts/build_places.py`. Groups and marathons store `country`, `city`, `postal_code` and `place_terms` (`models/marathons.py`, `Placed`), and `region` is the label made from them. Places typed before are worked out at boot (`places.fill`).
- The marathon schedule editor saves the start, end, time zone and slot length (`marathon.slot_minutes`) with the meetings, and lists the open slots between them (`static/marathons/js/span.js`). Open slots aren't stored.
- Platforms for online marathons (`app/marathons/platforms.py`): Zoom, Google Meet, Microsoft Teams, Discord, Room and others, told from the link, else by the group's choice (`marathon.platform`). `zoom_url`, `zoom_id`, `zoom_passcode` and `zoom_phone` of `marathon` and `marathon_meeting` are now `online_*`; `_marathon_columns()` renames them.
- The marathon editor's tabs and saves load in place (`static/marathons/js/tabs.js`): the page is fetched as before and its `data-part` elements take the place of the old ones. Back and Forward work, unsaved changes are asked about, and without JavaScript the links and forms still do the same.
- Schedule import for marathons (`app/marathons/importing/`, `static/marathons/js/importer.js`): free text or CSV up to 100 KB, column matching, and a look at the meetings before they join the editor. The site keeps nothing between the steps.
- Self-service sign-up for fellowship accounts: `signup` (`open`, `approval`, `closed`), `signup_check` and `signup_tell` in the Marathon website's settings. A sent form waits in the table `marathon_signup` until the six-digit code from the email is typed (`app/marathons/join_code.py`, `/account/join/code`), and only then becomes an account. Sign-up needs email; without it the form is closed.
- `marathon.slot_every`: the minutes from one slot's start to the next one's, for a break between them; 0 for none. Offered for slots shorter than an hour.
- Admin tools for fellowship accounts (`app/routes/marathon_accounts.py`): edit, reset password, unlock and `marathon_account.password_reset_allowed`. They share the Reset password dialog (`_pwreset_modal.html`, `pwreset_action`) and the password generator (`users/_pwgen_fields.html`) with the Users screen, and are in the activity log.
- Two-factor sign-in for fellowship accounts (`app/marathons/second_factor.py`). The columns and methods are a mixin shared with `User` (`app/models/second_factor.py`), and wrong codes have their own limit (`mx_code`).
- `require_2fa` in the Marathon website's settings asks every fellowship account for two-factor sign-in. While it is on, setup can't be skipped and a group can't turn it off.
- Favicon, home screen icon and link preview settings for the Marathon website (`app/marathons/icons.py`; `tab_icon`, `home_icon`, `home_name`, `og_enabled` and `og_title` in its settings), with built-in icons in `static/marathons/img/`. The screen shares its previews with the Fellowship website's Branding (`_branding_parts.html`, `js/fe_branding.js`). `website_face()` names the website that is on for the page editor's search result.
- `logo` and `logo_dark` in the Marathon website's settings (`app/marathons/logos.py`): SVG or a picture, kept as PNG. A page carries both with the brightness of their parts, and `static/marathons/js/header.js` shows the one made for the background, or the other when its faintest parts have clearly more contrast there. `logo_name` shows the name beside them. Emails get theirs from `/pub/marathon-logo/<light|dark>.png`, a PNG of at most 1320 by 192 pixels, six times the size it shows at, chosen by the color at the top of the email.
- `mode_switch` in the Marathon website's settings: off takes away the visitors' light and dark button and ignores what they chose before.
- The Marathon website's header and footer have the Fellowship website's Header and Footer screens and page builder. `app/marathons/parts.py` gives those screens the fields of the website that is on: the Marathon website's are in `site_setting.marathon_parts_json`, and its menu in the table `marathon_nav_item`. Its header and footer are always drawn from builder trees, the default ones in `app/builder/marathon_convert.py`.
- Donations for the Marathon website (`app/marathons/donations.py`, `/tspro/marathons/donations`, builder element `mx_donations`): costs, amounts received and who gets the rest, kept in cents in the website's settings.
- Builder elements `mx_points` (titled points) and `mx_person` (photo, text, links and the button of the Donations screen) for the Marathon website. The About page template uses the first, and the page is seeded at `/about` and in the menu.
- `/tspro/marathons/groups` lists the approved groups with their fellowship types, `/tspro/marathons/groups/<slug>` the marathons of one group and `/tspro/marathons/fellowships/<slug>` those of one type.
- The Marathon website's overview is a widget grid with a Customize drawer. `user.marathon_dash_json` holds the order and the hidden widgets. Both overviews take their numbers from `app/website_overview.py` and their shared widgets and drawer from `_website_widgets.html`.
- Dialogs on the Marathon website's admin screens are drawers (`.modal--drawer`). Those it shares with other screens become drawers there (`admin/page-swap.js`, `data-drawers` on the section menu).
- `POST /tspro/marathons/accounts/bulk` deletes the accounts checked in the list, through the shared bulk selection of `admin/controls.js`.
- Web addresses in marathon forms are completed and checked in the browser and on the server (`app/marathons/links.py`, `static/marathons/js/links.js`).
- `marathon_account.meets_online` and `meets_in_person`, set by the sign-up form and the group's profile.
- Each theme's hero moves and follows the pointer (`static/marathons/js/heroes/`, one module per hero, loaded by `site.js` only where there is a hero). It runs only while the hero is in view, never for visitors who ask for less motion, and the hero's "Keep the picture still" switch turns it off.
- Marathon pages fill the window up to 2400px (`--mx-page` in `static/marathons/css/base.css`), with more columns as there is room. Builder sections take that width through `--site-section-width` and `--site-section-gutter`, unless Global styles set their own.
- `scripts/marathon_demo.py` fills a development install with made-up groups and marathons, and takes them out again.
- Email styles (`app/email_styles.py`): a look for `email/branded.html` made from each theme of the website that is on, plus `standard`, today's look. The choice is `site_setting.frontend_email_style` or `email_style` in the Marathon website's settings, empty to follow the website's theme. The screen is `/tspro/frontend/email-style` (`app/routes/email_style.py`). With no website on, emails keep the standard look.
- `app/marathons/theme_css.py` reads the colors, fonts and corners of a Marathon theme from its stylesheet, with `var()` and `color-mix()` worked out.
- Bricolage Grotesque, Anton, Anybody, Bevan, Shrikhand and Young Serif fonts, self-hosted.
- Maintenance page (`app/maintenance.py`, `SiteSetting.maintenance_on` and `maintenance_json`, Site > Maintenance): every public address of the website that is on answers 503 with `Retry-After` and a page in the look of its theme. Signed-in admins and website editors still see the site, and files, `/tspro` and the API stay open. The page asks every minute whether the site is back.
- Staging sync for the Marathon website: `app/bundle/marathon.py` carries its settings, header, footer, menu, fellowship types and pages with the fonts, icons and files they use. Marathons, accounts, sign-up settings and received donations stay with each install. `ping` answers with the website that is on, `pull` takes `?site=marathon`, and a sync to a version that doesn't know the Marathon website is refused before anything is sent.

### Changed

- The Header and Footer screens no longer say beside **Open page builder** which layout the public site shows.
- The Customize panels of the Dashboard (`#dashboard-customize-modal`) and of the Fellowship website's overview are drawers (`.modal--drawer`).
- The footer of `email/branded.html` says Trusted Servants Pro beside the icon, not only when there is no icon.
- `/static/fonts/` and `css/admin/00-fonts.css` are open to other origins, so that mail apps can load the fonts of an email.
- The test email in Settings has an HTML part in the site's email style.
- `send_mail` puts the logos of a branded email inside it (`app/mail_pictures.py`): as related parts with a content ID over SMTP, and as `inline_images` in the relay's payload, which TS Pro Relay reads from 2.2.0. An earlier relay ignores the field and the logos stay links to the site.
- The page builder is called "page builder (alpha)" on every screen (`NAME` and `TITLE` in `app/builder/__init__.py`, `builder_name` and `builder_title` in templates). A popover (`_builder_alpha.html`), opened by "Why alpha?" on the edit screens and by the name in the builder's top bar, says why and how to work with it safely.
- "Web Frontend" is "Fellowship website" on every screen. Addresses and setting names are the same as before.
- The admin and the Marathon website share one stylesheet of `@font-face` rules, `css/admin/00-fonts.css`.
- `image_lightbox.js` also opens the picture behind a link marked `[data-lightbox]`, and its styles are in `css/image_lightbox.css`, for both TS Pro admin and the Marathon website. Its buttons stay on the right when there's one photo.
- The counts behind the sidebar badges moved to `app/attention.py`, and the website part of the admin search to `app/routes/search_website.py`.
- The website export, import and staging sync moved from `app/routes/frontend_export.py` and `frontend_import.py` to the package `app/bundle/` (format 6). Bundles of older versions still import, and older versions can still sync the Fellowship website with this one.
- An import updates pages with the same address in place, updates fonts and icons by their file, and keeps those the other website uses. A Fellowship bundle leaves `frontend_enabled` and `frontend_module_enabled` alone while the Marathon website is on.
- `.br-card`, the link preview on the branding screens, has the same thin border on every side.
- SQLite runs with a write-ahead log and `synchronous=NORMAL` (`app/setup/database.py`), except where the data folder is on a network or shared file system. A save waits up to 15 seconds for the one before it.
- Workers do their start-up work on the database one after the other (`one_at_a_time`).
- Finished pages of the Marathon website are kept for up to 30 seconds in each worker (`app/page_cache.py`), for visitors who aren't signed in. A kept page ends at the next full minute and at any save of something a page shows.
- `gunicorn.conf.py` holds the server's settings. It starts two workers for each processor, one for each 400 MB of memory at most, from 2 to 8, or what `TSP_WORKERS` says. It was always 2.
- Visits past 366 days or 500,000 rows become daily totals in the new table `visitor_day` (`app/visitor_history.py`), once a day by the backup scheduler's thread. `summary` and `daily_series` count both.
- An open marathon page asks for what changed within 3 seconds of a meeting's start or end. This and the next part of a long list no longer count as visits.
- Inter comes in one file for each alphabet (`scripts/subset_inter.py`, rules in `css/admin/00-fonts.css`), and a browser loads only what a page uses: 107 KB for English instead of 352 KB. No character was dropped. The page builder uses the same rules.
- Browsers may show a public page of either website again as it was left when the visitor goes back (`Cache-Control: private, no-cache` instead of `no-store`). `js/site/back.js` loads it again when a setting of the visitor changed or its `data-page-sign` is not the site's any more, and on the Marathon website also when a meeting on it started or ended or the calendar's present line moved. The Marathon website's sign (`app/marathons/freshness.py`) follows saves and meeting times. The Fellowship website's (`app/page_sign.py`) is a hash of the finished page. Pages for people who are signed in, pages with forms and lists of members stay `no-store`.
- The random choices of a page's dynamic background follow from one seed (`app/chance.py`), which the page carries.
- The live meeting bar's script is `js/site/live-bar.js`. It gets the seconds until a meeting opens or ends (`live_turn` in `app/utility_bar.py`, `turn` in `/api/live-meeting`) and asks again within 2 seconds of that. It used to notice within 30 seconds.
- The first visit to the Marathon website loads the page a second time only when the visitor's time zone differs from the one used, and counts as one visit.

### Fixed

- References to custom fonts and icons (`custom:<id>`) are corrected on import when the ids differ between two installs.
- `call_on_close` functions run for files Werkzeug passes through (`_finish_downloads` in `app/setup/request_hooks.py`), so temporary exports, decrypted backups and sync bundles are deleted after the download.
- Page builder: the rich text input (now `controls-rich.js`) styles links and shows the one at the caret in a bar with its address, a page chooser, Open in new tab and Remove. The link button opened a prompt that ignored a link already there. Typed domains get `https://`, email addresses `mailto:`.
- Page builder: an element the server draws stays as it was until the new HTML arrives, and then only what differs changes (`ssr.js`, `patch.js`). It used to be a placeholder until typing paused, which also moved everything below it.
- Thumbnails are written under a passing name and moved into place (`_save_thumb` in `app/thumbnails.py`). A second request could be sent a half-written file, which browsers then kept for a month.
- The website admin's save bar (`static/js/admin/save-bar.js`, out of `fe-admin.js`) comes back for an edit made after a save whose reload was called off; it stayed faded out with its button disabled. An edit made while a save runs keeps the page from reloading over it, and the browser no longer puts unsaved text back into the fields on Back.
- **Reload now** on the update notice (`static/js/admin/update-banner.js`, out of `dashboard.js`) is a link to a fresh address instead of a call to `location.reload()`, which could do nothing. Over unsaved edits, the page builder's included, the notice itself asks first, and an open builder opens again after the reload. The dashboard's polls no longer stop when a page is about to unload but stays.
- The live meeting bar and the hyperlist keep a meeting that runs past midnight until its end, and show one that starts after midnight once it opens the evening before (`_spans` in `app/utility_bar.py`).
- Zoom account overlaps count across midnight and from Sunday into Monday (`app/schedule_times.py`, also used by the live meeting bar): in the marks on the Zoom Accounts screens and in the check when a meeting is saved. The weekly calendar shows a meeting that runs past midnight on both days.
- `.lst-bulkbar` is a flex row again: its `display` was missing.
- Global styles' tablet and phone values apply again (`resolve` in `app/builder/styles.py`). Its defaults, and styles saved from them, used Hyprweb's breakpoint ids, which wrote no media query. Where nothing else is set, section padding goes from 96px to 72px on tablets and 56px on phones, and on phones the sides from 32px to 20px, the gap between columns from 32px to 24px, and Icon Box and Image Box titles from 28px to 23px. The `hw-h1` to `hw-h4` and `hw-text-lead` sizes follow too.

## [5.3.1] — 2026-12-23

### Fixed

- Each worker uses about 30 MB less memory once it has drawn a page. The builder's elements repeat the same controls, and `definitions()` in `app/builder/registry.py` now keeps one copy of each equal part (`_shared`) in place of 736,000 parts of which 21,000 differ. The definitions sent to the builder are unchanged.

## [5.3.0] — 2026-12-23

### Added

- The backups page and the first step of the backup setup warn when the server has less than 1.5 GB of memory and swap together, and recommend a swap file or 2 GB of memory (`low_memory` in `app/metrics.py`). The installation guide shows how to add a swap file.

### Fixed

- Uploads to TS Pro Backup are read from disk as they are sent (`app/backup_backends/multipart.py`). A 90 MB part used to be held in memory three times over, which could get the worker killed on a 1 GB server. A 350 MB archive now adds about 10 MB instead of 276 MB.
- A scheduled backup whose process was killed no longer starts again at once, over and over. It gives up its slot when it starts, gets one retry after 10 minutes, and after a second interruption in a row waits for its schedule.

## [5.2.1] — 2026-12-20

### Changed

- The builder's design colors open in a searchable popover with each color's swatch, name and hex, under the Design screen's groups (`design-colors.js`). It replaces the plain menus in `TsSwatch` and in `ColorInput`'s dark-mode color.

### Fixed

- Pattern tile backgrounds no longer stall the browser. Each ink was a masked layer on a square of twice the surface's longer edge, so a long page had up to four layers of 10,000px and more a side. The motif is now one inline SVG the size of its box (`pattern_svg` in `app/dynbg/patterns.py`, `previewPatternSvg` in the picker), rotated and scaled in the `<pattern>` itself. It costs about what a page without a background does.

## [5.2.0] — 2026-12-20

### Added

- A live search result preview on a page's Featured image and sharing tab, from the title and description the public page sends. Branding's search result uses the same macro (`_search_result.html`).

### Changed

- The Search and link previews tab is named Featured image and sharing on a page's edit screen, with the `image` icon, and Image and sharing on Branding, where the longer name didn't fit and Icons already has that icon, so it has `share`. Their Preview image field is named Featured image, and on a page's edit screen it sits above Title and Description. The panel key is still `sharing`.
- Plain admin buttons (`.btn`, `.icon-btn`, the icon picker's and the library block's Show more) are raised: `--btn-bg`, white in the light theme, with the `--btn-edge` border and `--shadow-btn`. On hover they tint to `--btn-bg-hover` with a darker edge in place of the blue fill. Primary and danger buttons and the flat ones (row menus, the sidebar dock) have no shadow. A segmented control's chosen part draws the same shadow through `--shadow-chip`.
- Admin buttons have 7px corners, from a new `--r-btn` token; they ranged from 6px to pills. The builder's buttons match (`builder-tspro.css`). Segmented controls, the sidebar dock and round buttons keep their own.
- The sidebar's Dashboard row uses the nav link styles; its own `.side-item` rules are gone.
- The Web Frontend menu no longer repeats the title "Web Frontend Admin" (`.fe-subnav-title` is gone).

### Fixed

- A page named like the site (a homepage, usually) has the name once in its `<title>`, not "Name · Name".

## [5.1.2] — 2026-12-20

### Changed

- The info icons beside labels and headings show their help on hover with a mouse; a click or a tap keeps it open. The code moved from `shell.js` to `js/admin/help-tips.js`.
- The Sharing tab of a page's edit screen and of Branding is named Search and link previews. Its panel key stays `sharing`, so `#sharing` links work.

### Fixed

- Both tabs of a page's edit screen had their fields with nothing between them: the `.form-grid` in each is now a grid with a `--gap-5xl` row gap. The help under Layout and under Width, spacing and background is gone, and Address is named Page URL, with its help behind the info icon. The preview image's fields sit together under one label.
- On a phone an info icon's help could run off the screen: an overflowing tooltip widens `window.innerWidth`, so `help-tips.js` measures `documentElement.clientWidth`.

## [5.1.1] — 2026-12-20

### Fixed

- `normalize_mode()`, `resolve_colors()` and `colors_to_css_vars()` dropped a dynamic background's blank color slots, so the colors after one moved up a slot on the site, and a page's edit screen saved them that way. A blank slot now keeps its place and takes the recipe's own color, as in the picker's preview.
- The builder kept unsaved work under the save time it was loaded with, so work done after a save in the same session was thrown away on the next visit. It now asks for the new time after each save (`GET /tspro/frontend/builder/<kind>/<id>/saved`, `noteSaved()` in `host.js`).

## [5.1.0] — 2026-12-20

### Added

- Particles on a page (`page.particle_effect` and its speed, size, opacity and color columns, with `_migrate_sqlite()` entries), edited in the Particles section of the builder's Page settings panel and carried by drafts, History, previews, the MCP form fields and the site export. `page.html` draws them with the hero's canvas effects in a layer one screen tall that stays in view (`.fe-pp-particles`), and `initLoginFX` takes a `host` whose pointer they follow. With no color they take the site's text colors (`page_look.particle_inks`).

### Changed

- A page's width, spacing and background are edited in the builder's Page settings panel (`static/builder/js/page-settings.js`, data in `page-look.js`), opened from the top bar, the "..." menu or the edit screen's Page part (`data-pb-open="page"`). The Width and Background tabs are gone; their fields stay in the form out of sight, with labels for the MCP tools (`frontend_page_edit/_look_fields.html`), and `tspBuilderHost.setPage` writes them. The canvas and the preview tab draw unsaved values (`POST /tspro/frontend/builder/page/<id>/look`, `/_preview/page/<id>`), the canvas starts from a page's draft, and the undo history and the browser's recovery copy hold the look beside the tree (`recovery.js`).
- `app/page_look.py` names a page's look fields, reads them from a form and lays a draft or unsaved values over a page without touching the row (`PageView`). `frontend_page_save` is split into a function per concern, with one set of values for a draft and a publish.
- `bg_image_media_id` sets a page's background image from the Media library (`none` removes it, blank keeps it). `bg_image` uploads and `clear_bg` are still accepted.
- The builder's labels say "Dynamic background" instead of "Animated" (Page settings, Container, Hero).
- A page's entry in the site export and import has its own function (`_page_entry`, `_page_from_bundle`).

### Fixed

- A draft recorded a new background or link-preview image only on the save that changed it, and Publish never read it back, so it was lost; restoring a revision lost its images the same way. Both now carry over (`_drafted_image` in `page_save.py`), unless the file is gone.
- A draft's or an unpublished page's background image was asked for at the public address, which serves only what is live. The builder and the previews use `/tspro/frontend/builder/page/<id>/bg/<file>` (`page_look.bg_image_url`).
- `_cleanup_retired_asset()` ran during staged previews, where the database change is rolled back but the deleted file is not, and it didn't count `Page.bg_image_filename` as a use.
- The dynamic background picker tinted the Pattern tile preview with the Saturation, Brightness and Pastel values of the preset selected before it, and saved them. Presets with `tone: False` now preview their colors as picked (`usesTone()` in `dynbg-controls.js`) and the picker leaves the hidden tone out of the config (`readTone()` in `dynbg-preview.js`). The stray tone leaves a surface's config the next time it is saved through the picker.
- `dynbg.css` swapped only color slots 1 to 3 between light and dark, so a Pattern tile's fourth ink, background and gradient end kept the light colors in dark mode. Slots 4 to 6 now swap too.
- `colors_to_css_vars()` forced a Pattern tile's first three inks to full saturation. It now takes the preset key, passed by every template, and stamps the colors of a `tone: False` preset as picked.

## [5.0.0] — 2026-12-17

### Added

- The page builder from Hyprweb replaces the old one for pages and popups: a Vue app (`app/static/builder/`) over the edit screen in a frame (`templates/builder/builder.html`, `app/builder_routes.py`, blueprint `builder` at `/tspro/frontend/builder`), with Hyprweb's element framework in `app/builder/` (registry, control trees, renderer, CSS compiler, design presets, display conditions) and its basic, blocks and advanced elements (about 90). Its post loops, dynamic data, forms and global blocks are left out, as TS Pro has its own; its Menu Builder and Header Builder are offered in the site header's and footer's builder only. It edits on the canvas, the public page itself (`builder_routes.canvas`, `frontend/base.html` and `page.html` in `builder_canvas` mode), and saves through the edit screen's form and yellow save bar (`static/js/page_builder_host.js`, `static/builder/js/host.js`), so drafts, publishing and History are unchanged.
- TS Pro's 22 block types are builder elements (`ts_<type>`, `app/builder/ts_schema.py`, `app/builder/elements/tspro.py`). A control's key is the block field it edits, so a block converts to an element and back without loss (`app/builder/legacy.py`); fields no control names ride in `props.legacy`. They render through the page's own macros, moved from `frontend/page.html` to `frontend/_pp_blocks.html` (popups: `_blocks.html`), with a `<!--tc:ID-->` marker in each child's place and the children rendered on their own (`app/builder/ts_render.py`); the output is byte for byte what it was. A grid container's `cell_lengths` become `ts_cell` elements, sections that held one untitled block become that block at the top of the tree (rendered in a section of its own as before), and per-device values map to the builder's breakpoints and back to `data.responsive` and the phone-only fields.
- Builder breakpoints are TS Pro's devices: Tablet at 1024px and Phone at 720px (`app/builder/breakpoints.py`); Hyprweb's five ids in element defaults and library sections read as these (`breakpoints.normalize`).
- Colors can carry a dark-mode twin, `{"value", "dark", "dark_mode"}`: `csstpl.color` marks it and `css.Sheet.add` splits the declaration into the light rule and the same selector under `html[data-theme="dark"]`, in `compiler.js` and `csstpl.js` alike; borders, shadows, backgrounds, typography and a twin printed straight from a CSS template all go through it. The builder's color input sets it (Same, Auto from the old builder's `deriveDark`, Custom) and offers the site's design colors as `var(--fe-<key>)`, with their current values (`builder_routes._pick_lists`).
- TS Pro controls in the builder (`static/builder/js/controls-tspro.js`): design-token colors with the dark-mode twin (same, auto, custom), media from the File Browser (`/tspro/frontend/builder/media`), the admin's own icon and dynamic background pickers (opened on the edit screen by the host), library item choice, and line lists.
- Display conditions (`app/builder/condition_rules.py`): signed-in status, role, URL parameter, cookie, browser, operating system, day, time, date, month and referrer, in the site's timezone.
- The site header and footer in the builder (Open builder in the Header and Footer screens' top actions and under their previews, as on a page's edit screen, `_site_part_builder.html`; documents `header` and `footer` with `doc_id` 0, `/tspro/frontend/builder/<kind>/0`). `app/builder/elements/site_parts.py` adds server-drawn `theme` elements for the parts: `site_header`, `site_header_row`, `site_logo`, `site_menu`, `site_menu_button`, `site_utility_bar`, and `site_footer`, `site_footer_group` (its `kind` the wrapper each layout draws) and twelve `site_footer_*` blocks with a `form` for each layout's way of drawing them, each shown only in its own document (`builder_routes.hidden_types`). The header and footer templates are rewritten onto shared macros (`frontend/headers/_parts.html`, `frontend/footers/_parts.html`) that the elements call too; the templates' output is byte for byte what it was. `app/builder/site_convert.py` turns the theme's header and the chosen footer layout, prebuilt or custom, into a tree, and `render_site_part` draws a saved one in `frontend/base.html`; for every theme, width, logo, footer layout and background, the converted tree renders the same HTML as the template. Saving (`POST /tspro/frontend/builder/<kind>/save`, through `page_builder_host.js` in direct mode) stores `SiteSetting.frontend_header_tree_json` / `frontend_footer_tree_json` and turns on `frontend_header_builder` / `frontend_footer_builder`; `/use` switches between the two and `/reset` deletes the tree. Migration in `_migrate_sqlite()`.
- Hyprweb's Menu Builder (`menu`, `menu_link`, `menu_dropdown`, `menu_custom_dropdown`, `menu_custom_area`, `menu_button`) and Header Builder (`header_builder`, sticky, overlay and hide-on-scroll) with their runtime (`static/site/components/menu.*`, `header_builder.*`), in the header's and footer's builders only (category "Menu builder"; `builder_routes.MENU_TYPES`). A new menu starts with Home, Meetings, Events and Announcements. Custom Area dropdowns drop Hyprweb's global-block source (TS Pro has none; `_menu.global_block` returns nothing). With a Header Builder in place of the theme's header, its runtime sets `--fe-header-full-h` from it, as `frontend/base.html` does from `#fe-header`.
- A menu item's mega menu in the builder: document kind `megamenu` with the item's id (`/tspro/frontend/builder/megamenu/<id>`, `/save`, `/reset`; `builder_routes.MEGAMENU`). `app/builder/elements/megamenu_parts.py` adds `mm_column` (top level only: `parent: ["root"]`, which `store.canContain` now allows) and `mm_link`, `mm_title`, `mm_button`, `mm_section`, `mm_search`, `mm_login` (in a column), their values under `content.mm` as `FrontendNavLink` names them and held to what the old editor could save (hex or token colors, sizes, pill or rounded, a form key). The three mega menu templates are rewritten onto macros (`mm_panel`, `mm_col`, `mm_block`) the elements call too, with output unchanged. `app/builder/megamenu.py` converts an item's columns (the first three) and blocks to a tree, renders a saved one inside the panel (`render_megamenu`) and leaves the panel's inner box to the canvas (`mm_canvas`, `#hw-canvas-root`); for all three templates, light and dark, desktop and phone, signed in and out, the converted tree renders the same HTML and pixels as the columns. `FrontendNavItem.megamenu_tree_json` (migration in `_migrate_sqlite()`), `megamenu_tree`, `shows_megamenu` and `megamenu_column_count`; the frontend export and import carry the tree. MCP: `read_screen` on an item's Header screen returns `mega_menu_tree`; actions `builder/megamenu/<id>/save` and `/reset`. The builder's select controls take `options_from: "forms"` (forms with a popup). In the header's builder the Site menu lists the mega menus (control `ts_megamenus`, boot `tspro.megamenus`, `builder_routes._megamenus`); **Edit** opens one in the same frame (`tspBuilderHost.openDocument` in `page_builder_host.js`, which keeps the documents it came from and returns to them on Exit).
- `SiteSetting.builder_settings_json` holds the builder's design presets and global styles (`app/builder/host.py`); migration in `_migrate_sqlite()`.
- Pages using the builder's own elements, animations or custom CSS get its global styles and their compiled CSS in the head, and the site runtime (`/_builder/runtime.css`, `/_builder/runtime.js`) when an element needs it (`ts_render.builder_assets`, moved up to the `<!--hw-head-->` mark in `frontend/base.html` by `ts_render.move_styles_to_head` after the page renders); others get nothing extra and come out byte for byte as before. The runtime's resets apply only under `.hw-el`, and its global stylesheet sets `--hw-*` variables (defaulting to the theme's `--fe-*`) and builder classes, never `body`, headings or links.

### Changed

- `Page.blocks_json` and `Popup.blocks_json` hold the old list of sections or the builder's tree; `frontend._render_page`, the popups partial, `_page_is_customized`, layout switching, `Popup.sections()` and the MCP tools read either through `legacy.load` / `legacy.View`. The edit forms carry the content as the list (`legacy.dump_sections`), where builder elements are `hw:<type>` blocks the MCP block check passes through; the builder saves the tree. An export holding a tree can't be imported by an older version.
- The builder screen sends its own Content-Security-Policy with `'unsafe-eval'` (Vue and Nunjucks compile templates in the browser); every other response keeps the app's policy. Its modules are served under the build id (`/tspro/frontend/builder/js/<build>/`).

- Heading, Text, Image, Button, Icon, Video and Lottie are the builder's own elements of those names: a block of those types converts on load (`app/builder/theme_convert.py`, from `legacy.node_from_block` and for stored `ts_` nodes in `legacy.load`), its responsive values, colors and their dark twins, design tokens, image radius and shadow presets, button styles and link carried over. These elements are flagged `theme` (`render.is_theme`): drawn with the block's own markup and classes so the site theme styles them, without `hw-el` or `hw-<type>`, their CSS raised to ID specificity (`:not(#_)`) as the blocks' inline styles were, and no web fonts loaded. Text, Heading and Button hold HTML (markdown is rendered once), cleaned by `safe_rich_html` on output. The `ts_` versions stay registered, hidden, and the popup palette offers the builder's elements in their place, Lottie left out as before. Heading anchors for the wiki sidebar and search read the new elements (`frontend._collect_page_headings`, `search._blocks_text`, which no longer reads element design values).

- Container, Divider, List, Callout, Code and FAQ blocks are the builder's Container, Divider, List, Alert, Code Block and FAQ elements (types `div`, `divider`, `basic_list`, `alert`, `code_block`, `faq`; `app/builder/merged.py`), Hyprweb's Div, Fancy Divider, Basic List and Frequently Asked Questions renamed. Each of these elements has a Style choice at `content.site.style`: `site` holds the block's fields, with its content and design sections renamed `ts_<section>` and its leftover fields in `content.site.legacy`, and renders through the hidden `ts_<type>` element, so the markup and inline styles are unchanged (`render.render_element`, `legacy.View`); the other choice shows the element's own controls. Blocks convert on load (`legacy.node_from_block`, `legacy._convert_nodes`), new elements start on the site style, and grid cells (`ts_cell`) sit under a Container. The choices are Site and Custom; Code Block's are Show code (the block) and Run code (the element). FAQ stays out of the popup palette, as FAQ blocks were.

- `static/img/apple-touch-icon_tspro.png`, TS Pro admin's default home screen icon, is redrawn flat (180x180 as before).
- Web Frontend is titled Web Frontend Admin, to tell it from the public site: the sidebar dock button's tooltip and accessible name (`base.html`), the section menu's title (`_frontend_subnav.html`) and the overview's heading (`frontend_dashboard.html`).

- Meeting and event/announcement detail pages, in every template, open their admin screen from the floating Edit button (`frontend/_edit_fab.html`, "Edit meeting", "Edit event" or "Edit announcement" for an announcement that isn't an event) instead of the inline `.fe-edit-shortcut` chip, as pages and blog posts do; the chip's CSS is removed and `.fe-edit-bar` holds only the back link.
- The Footer screen no longer edits a custom layout's rows: the Layout tab keeps the layout choice, and a part the footer doesn't show offers **Add it in the builder**. Its Shown and Not shown marks read the builder's footer when it is on.
- The Header screen's mega menu view shows the description and Open builder (`_site_part_builder.html` `mm_launch`, `mm_forms`) instead of the column and block editor; Open builder in the top actions opens the mega menu there. Its preview (`?__mm=<id>`) and the mega menu's canvas keep that panel open: `initMegaMenu` in `frontend/base.html` ignores closing and other items while `data-fe-open-megamenu` is set. Text made in a mega menu's builder takes the panel's text color unless its own is set (`frontend.css`).
- The builder's canvas runs what moves on the site (`HW.builder` in `static/site/hw.js` and its components): entrance animations (played again on a redraw only when the element's `data-hw-anim*` attributes changed), scrolling animations, sticky elements and headers, hover and scroll interactions (click and key triggers stay off), animated and dual headings, counters, circle counters, progress bars, marquees, the logo grid's marquee, hotspot pulses, Lottie, before/after autoplay, gallery and slider autoplay (a slider pauses under the pointer and doesn't loop in the canvas), background videos and background slideshows. The canvas rules that held entrance animations at their end state are removed (`hw.css`, `builder/canvas.css`). The hero's and footer's frosty blobs, video, particles and sinewave gradients start from `initBackgrounds(root)` in `frontend/base.html`, which the canvas calls for a redrawn element (`window.tspBuilderCanvasRefresh`); a particle layer a redraw removes stops its loop.
- The six tabbed Watchtower screens share one heading description (`watchtower/_heading_help.html`) instead of one per tab.
- The builder's canvas wraps top-level elements in a section on pages and popups only; the header's, footer's and mega menu's are drawn as the public site draws them. Structure names a mega menu block by its text.
- The builder's canvas caches a server-drawn element under its id as well as its content, so two alike elements each keep their own id; it drops elements into the header's and footer's containers; Structure names a footer group by its layout; closing or previewing without changes no longer hands the content to the edit screen.

- The code is split by concern to fit the shape budgets in `pyproject.toml` `[tool.tspro.checks]` (1000 lines a file; 50-line functions, complexity 10 and no 6-line repeats for new code, older code listed as exceptions), checked by `tools/check-code.py` in the pre-commit hook and CI, with ruff for formatting and lint. `app/routes.py`, `models.py`, `auth.py`, `frontend.py`, `blocks.py`, `design.py`, `dynbg.py` and `mcp.py` are packages; `create_app` runs the steps in `app/setup/`, and `_migrate_sqlite()` is in `app/migrate_sqlite.py`. `app.css`, `frontend.css`, each theme's stylesheet, `app.js`, `block_editor.js` and `post_body_editor.js` are folders of files loaded in order (`_admin_styles.html`, `frontend/_styles.html`, `_admin_scripts.html`). Pages render the same apart from the stylesheet and script tags.

### Fixed

- A mega menu held open (the Header screen's preview, `?__mm=`, and now the mega menu's builder) lost its hover transitions and opening animation: `body.fe-mm-instant` zeroed every transition and animation inside the panel. It is removed; the panel opens with its fade, drop and link reveal, and in the builder's canvas `fe-mm-revealed` (set once those finish) keeps a redrawn block from revealing again (`frontend/base.html`, `canvas-tspro.css`).
- A Video block with a YouTube or Vimeo address plays in the embedded player; it was drawn as a `<video>` the browser could not play.
- Opening a Pro Tip on the meetings page moved the tips beside it in the other column: the two columns were one CSS grid with shared rows. The tips are now two stacks, first half left, as in the FAQ block's two-column mode (`frontend/meetings_list/_protips_list.html`, shared by the centered and Sidebar layouts); phones show one list in the same order as before.

### Removed

- The old full-screen builder and structure navigator (`page_builder.js`, `page_navigator.js`, `_page_builder.html`, `_frontend_structure_card.html`) and the per-block hero, meetings, events, features and FAQ dialogs (`page_*_modal.js`, `_page_*_modal.html`, their route proxies). `block_editor.js` stays for the Zoom Tech and meeting editors and the MCP block reference.
- The mega menu column and block editor: `_nav_megacol.html`, `_nav_megalink.html`, the column and link routes (`/frontend/nav-item/<id>/column/new`, `/columns/reorder`, `/frontend/nav-column/<id>/...`, `/frontend/nav-link/<id>/...`, `/frontend/nav/<id>/megamenu/save-all`), their script and CSS in `app.js` and `app.css`, and the MCP column and block actions and `mega_menu_blocks`. `FrontendNavColumn` and `FrontendNavLink` rows stay, for mega menus not yet opened in the builder and for Start over.
- The footer row and column editor (`footer_builder.js`, `POST /tspro/frontend/footer/customize`, the `footer_layout_json` field, `FOOTER_PREBUILT_ROWS`, `FOOTER_BLOCK_CATALOG`); custom layouts still render through `footers/_custom.html`.

## [4.2.1] — 2026-12-14

### Fixed

- `/printlist.pdf` and `/contactlist.pdf` render with `base_url=request.url_root`, which follows the request's `Host` or `X-Forwarded-Host`, and used WeasyPrint's default fetcher, so a forged host made the server GET `http://<host>/site-branding/frontend-logo` and follow redirects. All three PDF renders now use `pdf_fetch.PdfUrlFetcher`, which never goes over the network: it answers `data:` URIs, `/pub/<name>` uploads and `/site-branding/frontend-logo` from the uploads folder and refuses everything else.
- The reading PDF (`main.reading_pdf`) returned a 500 whenever the body held an image: its fetcher was a plain function returning a dict, which WeasyPrint 70 no longer accepts. `PdfUrlFetcher` subclasses `weasyprint.urls.URLFetcher` and returns `URLFetcherResponse`.

## [4.2.0] — 2026-12-13

### Added

- Design > Footer offers a Dynamic background style beside Frosty, Solid, Gradient and Sinewave, using the shared dynbg picker (`footer-dynbg-trigger`). The key and config are stored in the footer JSON's `bg` dict (`dynamic_key`, `dynbg_config`, normalized in `blocks._normalize_footer_bg`, filled by `routes._save_footer_appearance`), so no schema change. `footer_bg_inner(bg, site)` renders it as a full-bleed `.fe-footer-dynbg` layer under the content and particles; an always-dark footer adds `fe-megamenu-force-dark` to that wrapper so the dark variant applies on a light page, with `--fe-color-bg` set to the footer's dark background.

## [4.1.1] — 2026-12-13

### Changed

- On a desktop the Settings modal's section head is a top bar styled like Hyprapp's settings header (`.settings-main-head`, 61px, level with `.settings-nav-head`): the section's name on the left (`--fs-lg`, weight 750), on the sections' `--bg` over a bottom rule, and a 34px close button with no face until hovered, then the section rows' hover tint (`color-mix(in srgb, var(--text) 6%, transparent)`) with `--text`. Sections no longer pad their tops to clear a floating close button, pages slid in over a section start below the bar, and the embed script's `.in-settings-float-close` class and its rules are gone. Phones are unchanged.

## [4.1.0] — 2026-12-13

### Added

- `SiteSetting.favicon_filename` (migrated in `_migrate_sqlite`): an uploaded favicon for TS Pro admin and the sign-in screen, set from Settings > Branding > Favicon (`main.favicon_save`, admin only) and served publicly from `/site-branding/favicon` (`public.site_favicon`, in `imgcache.IMAGE_ENDPOINTS` for cache-busting). Removing it deletes the file and `base.html` falls back to `static/img/favicon.png`. The file counts as an interface asset in `_cleanup_retired_asset`, `_interface_stored_filenames` and the trash reference count. The public site's favicon is unchanged and separate.

### Changed

- The default sidebar logo (`.brand-app`, shown without a fellowship logo) matches TS Pro Backup's: a 36px icon box (`object-fit: contain`, no longer `height: auto`) and a `--gap-md` (10px) gap before the name, up from 2px.

### Fixed

- The first `.side-dock` button's `.side-dock-tip` was centered under it (`left: 50%; translateX(-50%)`), so the Search tooltip ran past the left edge of the viewport. It now aligns to the button's left edge, as the last button's already aligns to its right.

## [4.0.3] — 2026-12-13

### Fixed

- `.fe-subnav-link:hover` painted `--hover`, which in light mode equals `--bg` (`#f2f3f8`), so the Web Frontend subnav's hover pill was invisible. It now shares the forms sidebar's `color-mix(in srgb, var(--text) 6%, transparent)` tint.

## [4.0.2] — 2026-12-13

### Added

- `login_bg.NEW_INSTALL`: the sign-in screen a new install starts with. It is the mesh-gradient dynamic background (random pastel palette in light mode, muted in dark, random positions), no particle layer, particle speed 30 and the fellowship logo recolored with the text in dark mode. The `SiteSetting` column defaults read it, and `login_bg.resolve(None)` paints it before the settings row exists. An install that already has a settings row is unchanged: `_migrate_sqlite` keeps its own column defaults, and a row with no saved background type still resolves to the wave.

### Changed

- `.backup-busy`, the cover shown while a backup run, a bundle import or an email-list send is in progress, has no background tint and no `backdrop-filter`. It still spans the frame, so nothing under it can be clicked twice; only the card is drawn. Used by `backups_list.html`, `backups_wizard_step5.html`, the Import card in `base.html` and `trusted_servants_blast.html`.

## [4.0.1] — 2026-12-13

### Changed

- Wording: the admin templates, flash and JSON messages, the access-request email, the role descriptions (`app/auth.py`), the tour (`tour.js`) and `install.sh` no longer call the app "the portal". They say "TS Pro admin" for the interface and "TS Pro" or "this install" for the software. Code identifiers are unchanged: the `account=portal` filter value, the `fe-recovery-nav-portal` class and the `trusted-servants-portal` manifest name still accepted on import. The sample tagline "A recovery fellowship portal." on the public site is unchanged.
- The Recovery Blue header's admin link is labeled "Dashboard" when signed in and "Sign in" otherwise (was "Portal" for both), as in the Classic and Themed headers.
- Example hostnames in `install.sh`, the backup target form and `docs/INSTALL.md` are `tspro.example.org` (was `portal.example.org`).

## [4.0.0] — 2026-12-12

### Added

- `TSPEPK02`, a hybrid post-quantum envelope for TS Pro Backup targets (`app/pubkey.py`, now byte-identical to tspro-backup's copy and covering both generations). Keys are `tsppk2_` / `tspsk2_`: X25519 with ML-KEM-1024, the private key a 32-byte seed. The AES-256-GCM key is SHA3-256 over both shared secrets, the whole header and the recipient key; the body is sealed in 1 MiB chunks, each verified before it is written, with a last-chunk flag against truncation, and the header carries an 8-byte key id. `encrypt_to_pubkey` picks the envelope from the key, so a target on an older `tsppk_` key keeps writing `TSPEPK01`; `decrypt_with_privkey`, `public_from_private`, `fingerprint` (40 hex digits for a new key) and `head_is_e2ee` take either generation, so imports, target restores and remote restore need no other change.
- The TS Pro Backup client sends `X-TSPro-E2EE: TSPEPK01, TSPEPK02` (`TSPRO_BACKUP_E2EE_HEADERS`), which a 2.0 server requires before handing out a post-quantum key. A target that has pinned a post-quantum key refuses an older one from the server, on Test connection (`_tspro_backup_pin_pubkey`) and on a backup run (`TSProBackupBackend.open`). `BackupTarget.e2ee_public_key` is `Text` (SQLite never enforced the old `VARCHAR(80)`). The `tspro_pq` template filter marks a target's key on its edit and wizard pages.
- `BackupTarget.sftp_require_pq` (migrated in `_migrate_sqlite`): an SFTP target offers only the ML-KEM hybrid key exchanges (`SFTP_PQ_KEX`) and fails, before authenticating, on a server with none. `SFTPBackend.offers_post_quantum()` probes with an unauthenticated key exchange for the Test connection message.

### Changed

- **Breaking: stored secrets are AES-256-GCM.** `app/crypto.py` writes `TSPS2:` + base64url(nonce || ciphertext || tag) under a key derived with HKDF-SHA512 from the install key (`zoom.key` / `TSP_FERNET_KEY`, unchanged), and still reads the Fernet tokens 3.x wrote. `reencrypt_legacy_secrets()` runs at every boot from `create_app`: it finds Fernet values in every `*_enc` `LargeBinary` column, copies the database once to `backups/tsp-before-4.0.db` (one worker makes the copy, claimed with an exclusive `.partial` file), then rewrites each value only if it is still the one read. Values the current key cannot open are left alone. A 3.x version cannot read the new values, hence the major version; a database restored or imported from 3.x is brought up to date on the restart that follows.
- Passphrase-encrypted off-site archives (`backup.encrypt_archive_file`) are `TSPB` version 0x03: AES-256-GCM in 4 MiB chunks with a last-chunk flag and the header as associated data, the key from scrypt (N = 2^17, the exponent stored in the header and bounded on read). Versions 0x02 and 0x01 (Fernet, PBKDF2) are still decrypted.
- The session cookie is signed with HMAC-SHA512 (`_Sha512Sessions`), and `itsdangerous.Signer.default_digest_method` is set to SHA-512 so Flask-WTF's CSRF tokens and the MCP server's are too. Sessions signed by 3.x no longer verify.
- SFTP backups use asyncssh 2.24.2 in place of paramiko 5.0.0, which has no post-quantum key exchange. `SFTPBackend` keeps its blocking interface by running each call on a private event loop, offers `SFTP_PQ_KEX` ahead of the classical exchanges, and ignores the machine's SSH config, agent and default keys. Saved host keys keep their `<type> <base64>` form and are still checked before any credential is sent; a first connection asks for an Ed25519 host key first, as before. A private key and a password can now both be set, the key tried first. Passphrase-protected private keys remain unsupported.

## [3.14.1] — 2026-12-12

### Changed

- The sidebar's Search, Notifications, Watchtower and Web Frontend rows become a tool dock under the logo (`.side-dock` in base.html), pinned outside the scroll area, in the account card's look (shared rule with `.user-card`). The buttons are `.icon-btn.side-dock-btn`, equal width (one flex share each, the pair two, no padding or border) with a light divider in each gap, and an immediate tooltip (`.side-dock-tip`, the `.help-tooltip` look). Web Frontend is a joined pair for admins only: its admin and the public site with the live dot. Other roles get only a link to the public site, while it is live (they previously saw a non-clickable Web Frontend row). Counts are corner pips; Watchtower's pip is the total (`data-live-chip-sum`, colored by the most urgent kind) and its tooltip lists each kind (`data-live-chip-label`). Dashboard stays a row.

- Sidebar dividers removed: the section headings' `border-top` and the rule under the Dashboard row; spacing alone sets sections apart. Section labels line up with the rows' icons (the heading buttons lose their default side padding).
- Sidebar sections slide open and shut (`slideSection` in app.js: a 220ms Web Animations height and opacity slide, `overflow-y: clip` so the current page's bar isn't cut, reversible mid-slide, instant with reduced motion).

### Fixed

- tspSwapPage now refreshes the top of the sidebar: its selector (`.sidebar > .side-top`) never matched, since the rows sit inside `.sidebar-scroll`. The Search button's click is delegated so a swapped-in button opens the search.

## [3.14.0] — 2026-12-12

### Added

- Login screen background types (`SiteSetting.login_bg_mode`): `wave` (the existing login_fx.js wave, now 2-5 colors), `gradient` (linear, radial or conic CSS gradient with angle, center, shape and repeat, `login_bg_gradient_json`), `solid` and `dynbg` (the shared dynamic-background picker, `login_bg_dynamic_key` + `login_bg_dynbg_config_json`). Each type keeps its own settings. A NULL mode reads the old `login_bg_colors` / `login_bg_color` as before.
- Login particle color and opacity (`login_particle_color`, `login_particle_opacity`), through login_fx.js's existing `color` / `opacity` options.
- The login panel's title and Request Access button turn near-black when the background is light (`login_bg.ink_class`, mirrored in the Settings preview): white is kept until its contrast falls below 3:1, a luminance of 0.30. Wave, gradient and solid use the mean luminance of their colors; a dynamic background is estimated per theme mode from the page color, its palette, the recipe's coverage and color fill, so it can flip with light and dark mode (`on-light-lt` / `on-light-dk`).
- Login Screen > Fellowship logo > Match the text color (`SiteSetting.login_logo_adapt`: `off`, `light`, `dark`, `both`): recolors the fellowship logo white or black with the panel's text in the chosen theme modes (`logo-adapt-light` / `logo-adapt-dark` on the panel, a CSS filter). Off by default, keeping the logo's own colors.

### Changed

- New app icon. `static/img/logo_tspro.svg` replaces `logo_tspro_about.svg`, `logo_tspro_white.svg` and `logo.svg` in the sidebar, About, setup, sign-in, MFA and password-reset pages; `favicon.png`, `apple-touch-icon_tspro.png` and the email footer's `logo_tspro_email.png` are redrawn. The sidebar shows the icon at 36px with "TS Pro" beside it (`.brand-name`).
- Settings > Login Screen rebuilt from the dynamic-background picker's pieces (cards, fieldsets, tone sliders, color rows), with a sticky live preview; its script moved from base.html to `static/js/login_appearance.js`. `app/login_bg.py` resolves the settings for the panel and for `templates/_login_hero.html`, the one left panel now shared by the sign-in, MFA challenge and MFA setup screens (`static/js/login_hero.js` paints it).
- The sidebar footer is an account card (`.user-card`): avatar, name and email (the full pair on hover), the light or dark button (`#theme-toggle`), Settings and Sign out. Need help? is the last item in the Settings list.
- Settings > Appearance holds only the per-account light, dark or follow system choice. The site-wide cards move to two admin panes under Administration: Branding (`data-pane="branding"`: Sidebar Footer Logo, Open Graph, Home Screen Icon) and Login Screen (`data-pane="login-screen"`). Settings search finds both.
- The fellowship logo (`footer_logo_*`, now labeled Sidebar Logo) moves from the sidebar footer to the top of the sidebar, replacing the app icon and "TS Pro" (`.brand-fellowship`), which still show when no logo is set. Its width runs 16 to 200px (was 150), default 120. Saving Branding swaps the two in place.
- The sidebar's scroll area (`.sidebar-scroll`) fades its bottom 40px with an eased mask so rows fade out above the account card; 28px of bottom padding lets the last row scroll clear of it. Its top fades the same way once it has scrolled: the sidebar scroll-memory script sets `--sidebar-fade-top` to the scroll offset, capped at 40px, on every scroll, so the fade tracks the list and is gone at the top.
- Settings > Branding > Open Graph / Link Previews says it covers only TS Pro admin (`/tspro`); with the Web Frontend module on, it links to Web Frontend > Branding, which holds the public site's own link previews.
- TS Pro admin's link preview falls back to a bundled 1200x630 card (`static/img/og_tspro.jpg`) when no Open Graph image is uploaded, so `og:image` and `twitter:image` are always emitted while previews are on and the Twitter card is always `summary_large_image`. The Branding card previews the default and its clear box reads "Remove custom image (use the default)".
- `static/img/apple-touch-icon_tspro.png`, TS Pro admin's default home screen icon, is redrawn to match the link preview card and is now 180x180, the size its `<link>` declares (was 1024x1024).
- Settings > Branding > Sidebar Logo previews a mock sidebar (`.sidebar-logo-mock`, 248px): the real `.brand` markup, showing the logo at its width or TS Pro without one, above four nav rows that share the sidebar's row rules (`:is(.sidebar, .sidebar-logo-mock) nav a`) and fade out. Choosing a file or saving swaps logo and TS Pro in place.
- The update available toast (`.version-update-banner`) is one row: the title with the new version beside it in muted text, then Later and Reload now. The blue left border and the explanatory line are gone; padding is 8px (14px on the left), radius `--r-lg`, and the width follows its content. At phone width it spans the screen with the buttons at the right.
- Settings > Sidebar rebuilt (`_sidebar_order_manual.html`, `feSidebarOrder` in app.js). The mode is a segmented control; the list always shows, with each row's sidebar icon (`_sidebar_icons.html`, shared with `_sidebar_nav.html`). Dragging is pointer-based: the row or section lifts onto `<body>`, a dashed slot opens and the others slide (FLIP), with edge auto-scroll; Escape cancels. Arrow keys, Home and End on a grip move it, announced to screen readers. A to Z and Z to A hide the grips and show the sorted order through CSS `order`, keeping the manual order. The Forms section is listed and can be moved (`sidebar.SECTION_KEYS`, `section_order()` shared with the live sidebar). External links save on drop and refresh the live sidebar.
- Settings > Modules and Settings > Data: each module's description, each Data card's lead paragraph and the Import / Export column descriptions move into the info popover (`chip`) beside their titles. The staging sync wizard's step instructions stay inline.
- Sign-in and two-step verification fields (`.login-form` text and password inputs) have a 2px border, up from 1px; their padding drops 1px so they keep the same size.
- The app icon and name at the foot of the sign-in panel (`.login-hero-app`) link to https://gettspro.com in a new tab.
- The Settings list (`.settings-nav`) takes the sidebar's width (`--sidebar-w`), side gutter and row padding.
- The Hyprlab icon is removed from the sign-in screen's footer, leaving the version; `static/img/icon_hyprlab.png` is deleted.
- The sign-in panel (`_login_hero.html`) swaps its logos: the fellowship logo from Settings > Branding sits in the middle above Request Access, up to 195 by 90px and no longer recolored white, and the app icon with "Trusted Servants Pro" runs in one line along the bottom. The Login Screen preview follows.

### Fixed

- `.form label { display: flex }` outranked the `hidden` attribute, so hidden labels in forms still showed: the Sidebar Logo, Open Graph and Home Screen Icon remove boxes with nothing to remove, and the footer copyright editor's start year outside "From a year to now". `.form label[hidden]` now hides them.
- A solid login background was never saved: its color field posted as `login_bg_c1`, the handler read `login_bg_color`.
- With particles off, the sign-in page returned before applying the saved background, so the stylesheet's blue gradient showed.
- The MFA screens loaded login_fx.js but never ran it, so they always showed the default blue.
- The "Type REPLACE to confirm" labels in Settings > Data broke into three lines: the label is a flex column, so the `<code>` became its own row. The text is now one span.

## [3.13.0] — 2026-12-10

### Added

- Settings > About has a Report an issue button, for every role, opening the GitHub issues page (`ISSUES_URL` in `app/updates.py`).

## [3.12.0] — 2026-12-10

### Added

- Settings > About has Check for updates, for admins. `GET /tspro/api/updates` (`app/updates.py`) compares `__version__` with the release tags on GitHub; GitHub is asked only when the button is pressed.

### Changed

- Settings > About is one plain column, matching Hyprapp's: logo, name, version, license and credit, the update check, and buttons to the releases and the source code on GitHub. The animated hero, the Built With tiles (`static/img/tech`), the tagline, the gettspro.com link and the release notes list are gone, with their CSS and JavaScript.
- The What's new widget's All notes link opens `RELEASE_NOTES.md` on GitHub instead of Settings > About. Its parser is now `app/release_notes.py` (was `about_docs.py`), without `load_release_notes_for_line()`.

### Fixed

- The bar beside the current row sits halfway between the row and the edge of its window, dialog or card in every sidebar (main, Settings, Web Frontend, and the list pages' filters) instead of 1px from the row. One rule in `app.css` replaces five copies; each sidebar sets its side padding as `--side-gutter`. The bar is 4px wide (was 3px) so it centers on whole pixels.

## [3.11.3] — 2026-12-09

### Fixed

- Approve & Publish and Approve to Drafts in the editor of a pending submission posted only the approval to a separate route (now removed), so edits made in the editor were dropped and the post went out as submitted. They now submit the editor form (`action=approve-publish` / `approve-draft` in `post_save`), saving the edits and approving in one request. The editor no longer offers Move to Drafts on a pending submission.
- An event that ends on a later day than it starts shows its date range everywhere its time is shown (all four event detail layouts, the events list layouts, the homepage events block and the admin posts list), instead of the start date with an end time that read as the same day. Formatting lives in `app/event_dates.py` (`event_when` Jinja global); an event that only runs past midnight for under 12 hours keeps the single-date form.
- The public events list (`/events`) orders events by start date, soonest first, instead of by publish date, in every layout: Overview (whose "Next up" hero was the newest-published event), Cards, Calendar (which opened on the newest-published event's month) and Timeline.

## [3.11.2] — 2026-12-07

### Fixed

- The new Recovery Contacts entry notification links to `/tspro/recovery-contacts?show=pending` (New submissions) instead of the default Published section, in both the HTML button and the plain-text body.
- The access request notification links to that request's page (`main.watchtower_request`) instead of the inbox, and the plain-text body now carries the link too.

## [3.11.1] — 2026-12-04

### Changed

- `install.sh` targets Ubuntu 26.04 LTS: its OS check expects `VERSION_ID` 26.04 (other releases still install, with a warning) and the Docker apt codename falls back to `resolute` instead of `noble`. Docker publishes `docker-ce`, `containerd.io` and the buildx and Compose plugins for `resolute`. `docs/INSTALL.md` names 26.04 throughout.
- The Currently online widget shows the account's name in bold with its email beneath (the username when no name is set), and the dashboard Online tile's tooltip does the same. `/api/online-users` returns `name` and `email`.

## [3.11.0] — 2026-11-26

### Added

- An "Edit page" button, fixed bottom-right, on every public page-builder page (homepage included) for signed-in users with `can_edit_frontend()`; it opens the page's edit screen. Not shown in the editor preview. The blog post "Edit post" button and this one share a new `frontend/_edit_fab.html` partial (class `fe-edit-fab`).

### Fixed

- The blog "Edit post" button's label took the site link color and underline from `.fe-page a`, which outranked its own rule; the button's selectors are now `a.fe-edit-fab`.

## [3.10.0] — 2026-11-26

### Added

- A revert button (accent, rotate-ccw) beside the heading of each block setting that differs from its default, in the page builder, the popup editor and the Zoom Tech editor, and in the hero, meetings, events, features and FAQ dialogs. It puts the setting back; on Tablet or Phone a per-device setting goes back to the larger screen's value. `block_editor.js` now tracks the keys each control reads in every editor (`responsive.js` is loaded there too): a key goes to the control it was read closest to, an option's reads to its select, and hidden inputs are skipped. Defaults are `blankBlock()` after one build of its form, cached per type. Dialog fields revert to their markup's value (`defaultValue`, `defaultChecked`, `defaultSelected`). Content keys (`CONTENT` in `responsive.js`) get none. Forms built after a fetch (library, officer, blog list category) are not tracked.

- Image and Lottie block width as any CSS length: a new `width` key (number and unit, `%`, `px`, `rem`, `em` or `vw`, with a slider over the unit's range; `lengthField()` in `block_editor.js`) renders as `width: <len>; max-width: 100%` on the figure, with the image at `width: 100%; height: auto`. Without it the older `max_width_pct` cap applies as before, and setting a width puts that back to 100. Stored values pass through a new `css_length` Jinja filter, which drops anything that isn't a number and unit.
- Lottie block: "Choose from File Browser", through a new `window.tspPickFile(kind, onPick)` in `app.js` that opens the shared picker on a Kind filter and hands back the picked item. The File Browser gains a Lottie kind (`.json` and `.lottie` files, `MEDIA_KINDS["lottie"]`), which no longer count under Other.

### Changed

- Device icons in the block settings use the same key matching as the revert buttons, and a label's wording in a span of its own carries them (a slider's icon was below the slider).
- Live previews (`fe_live_preview.js`) wash the stage only while their first render loads. Later renders already load in a hidden second frame and swap in once ready, so the shown page stays as it is meanwhile; the "Updating…" status remains. `FeLivePreview.quiet()`, which kept the wash off renders after a drag, is gone.

## [3.9.0] — 2026-11-26

### Added

- Pick a block in the page builder's canvas and the popup editor's live preview. In the editor's preview `pp_block` (`frontend/page.html`, when `preview_mode`) and `render_block` (`_blocks.html`, when the popup preview route sets `g.pb_marks`) bracket each block with `<!--pb:ID-->` and `<!--/pb-->`; comments change no layout or selector match, and public pages never carry them. `page_navigator.js` reads them on each `lp:load`, outlines the block under the pointer with its name (rows in the structure tree point at their block too), opens its settings or its own dialog on a click, and opens the row's menu on a right-click. Links and controls in the preview no longer act on a click. While the settings drawer is open its backdrop is cut away over the preview (`clip-path`, with the dialog box itself click-through), so the next block can be picked straight away, and the block being edited stays outlined across re-renders.
- Page editor, Sharing tab: "Choose from File Browser" next to the preview image upload. The pick posts `og_image_media_id`, resolved to the item's stored file (images only) in both the draft and publish branches of `frontend_page_save`; an upload on the same save wins. `_cleanup_retired_asset` now counts `Page.og_image_filename` and saved page drafts as references, so a library image shared by a page and a post is not deleted when either one drops it.
- Index screens for Pages, Popups, Forms and Page templates (`frontend_content_index.html`, items from `app/content_index.py`), in place of opening the last-edited item. Cards or List, kept per browser; a filter box; groups match the editors' selector menus. Each card previews its page through the new `main.frontend_thumb` route (the staged-preview renderer with nothing staged, overlays and the editor preview strip hidden), drawn at 1280px in a lazily loaded iframe scaled to the card, three at a time (`static/js/content_index.js`). Switched-off forms and modules show a placeholder. Each editor's selector menu gains an All link back to its index. `frontend_section_empty.html` is folded into the index.
- Full-screen page builder (`_page_builder.html`, `static/js/page_builder.js`), opened from "Open builder" on the page edit screen or with `#builder` in the address; a new page opens in it. It is a fixed layer over the edit screen and edits the same form, so going in and out keeps unsaved changes. Toolbar: Add and Structure panel toggles (remembered per browser), undo and redo, history, desktop / tablet (768px) / phone (390px) and light / dark for the canvas, refresh, preview in a tab, and Save draft / Publish / Publish draft, which press the yellow save bar's buttons and mirror its state; Cmd/Ctrl+S saves. The block library and the structure tree move into its left and right panels; a block's settings drawer docks on the left with a breadcrumb of the containers around it and duplicate / delete buttons. The edit screen's own preview is for looking only: no picking, dragging or link clicks there. A save from the builder no longer reloads the page (`feSaveBar` stays open while `body.pb-on`); a form submit, a reload, or Exit after saving returns to the same place.
- Canvas editing in the page previews (`page_navigator.js`): the selected block's tag is a toolbar (select the container around it, move up, move down, duplicate, delete), and blocks dragged from the library or the tree drop onto the page before or after the block under the pointer (beside it when its siblings sit in a row) or into the container under it, with a line or outline showing where.
- Moving blocks by dragging them on the page and popup previews (`page_navigator.js`), with pointer events rather than native drag and drop: a press on a block (or inside the selected block, which then moves whole, or on its tag's name) that travels 5px lifts it. The block fades in place while a scaled copy of it trails the pointer, the drop line glides between spots and is hidden where the page would not change, the page scrolls near its top and bottom edges, and the structure tree takes the drop when the pointer leaves the page over it. On release the block's elements move in the shown page at once and their neighbours slide into place (FLIP, Web Animations) before the re-render replaces it; the dropped block is selected. Escape puts it back. Reduced motion drops the trailing, tilt and slides. `FeLivePreview.hold(el, on)` keeps a preview from re-rendering during the drag and runs the deferred render on release; `FeLivePreview.quiet(el)` keeps the loading wash off the renders that follow a drop the page already shows, so the next block can be picked up at once.
- `live_preview(..., fill=True)` sizes the stage from CSS and renders desktop at the stage's width when it is wider than the render width; `FeLivePreview.setDevice`, `setMode` and `state`, and a `tablet` device (768px).
- "Hide main sidebar" switch in the Web Frontend subnav head (`_frontend_subnav.html`) for the per-user `fe_admin_autohide_sidebar` pref, which was only reachable from the overview's Customize modal. `app.js` toggles `body.fe-admin-autohide` in a view transition (sidebar slides, content pinned top left, skipped under reduced motion) and posts to `/frontend/autohide-sidebar-save`, which answers JSON to `X-Requested-With: fetch`; a failed save reverts it. Hidden below 900px, where the app sidebar is always folded away.
- Per-device block settings in the page builder. The toolbar's Desktop / Tablet / Phone switch, and a matching switch atop the settings panel, set the device every settings form edits. `static/js/responsive.js` gives each form a Proxy over the block data that reads through Phone, Tablet, Desktop and writes style keys to `data.responsive[device]`; content keys (text, links, records, backgrounds, markup choices) stay shared. The dedicated hero, meetings, events, features and FAQ dialogs read and write through the same helper. `app/responsive.py` renders a block with overrides again per device with its children stubbed, diffs its own elements' inline styles and emits `!important` rules under `@media (max-width: 1024px)` and `(max-width: 720px)`, scoped by a `data-rs` attribute; class, attribute, text or element differences are left alone and named in an `rs-skip` comment in the preview, which the settings panel reports. On Phone, the existing mobile fields (container padding and direction, hero height) are that device's value and no longer show as separate controls in the builder. The panel lists what each device sets, with a reset per setting. Each per-device setting's heading carries the device's icon (accent when that device sets its own value): the form's Proxy reports the keys each control reads as it is built, `el()` hands them to the next control created, and `tspResponsive.mark()` finds the row heading; the dedicated dialogs match by their `data-*-field` names.

### Changed

- The page edit screen keeps the page's settings and its preview; the Structure card and block library moved into the builder.
- Block settings show helper text as info chips beside their labels instead of paragraphs under the controls: `block_editor.js` gains `helpChip()` and `withHelp()`, which build the `_help_chip.html` markup, and every row and field hint goes through them (the `.be-container-row-hint` rules are gone). The FAQ and hero dialogs' remaining hints become chips too. Escape with a help tooltip open now closes only the tooltip, not the dialog or drawer around it.
- List block items are textareas instead of one-line inputs (`block_editor.js`): one line closed, grown to their text when open (`field-sizing: content`, with a JS fallback), up to 60vh. Focus opens an item; a chevron opens and closes it; Expand all / Collapse all sits beside "+ Add item". Open items are remembered per list across re-renders in a `WeakMap`, never saved. A new item opens with the cursor in it.

### Fixed

- Container padding controls (`block_editor.js` `paddingBox`, `.be-pad-box`): the generic `.be-body input / select` rules outranked the side chips, boxing each number and squeezing its unit select to an empty box, and `.be-root .be-container-row` kept a label column that pushed the diagram past narrow panels such as the builder's. The label now stacks above a compact box-model diagram (grid areas, no axis labels; each input is titled and labelled by its side).

## [3.8.1] — 2026-11-25

### Fixed

- The utility bar's swipe chevrons (`_utility_bar.html`) were `aria-hidden` spans with `pointer-events: none`, so a desktop zoomed in far enough to get the swipe strip (or any mouse or keyboard user at that width) could not reach the other items. They are now labelled buttons that step to the previous or next snap point (item, side or live message, centred as a swipe leaves it). The button holds still with a 28px hit area while the arrow inside pulses; hover and focus stop the pulse.

## [3.8.0] — 2026-11-25

### Added

- Structure navigator for the page and popup builders (`static/js/page_navigator.js`, `structure_navigator` in `_frontend_structure_card.html`), replacing the nested structure card. It draws the blocks as an indented ARIA tree from the same `sections` array the settings drawer's BlockEditor edits (lazy-mounted at load), so there is one copy of the page and no DOM-to-data rebuild. Rows open the block's settings (or its own dialog for hero, meetings, events, features and FAQ); drag shows a before/after line or highlights a container to drop inside, collapsed containers included; a right-click or ⋯ menu offers edit, rename, add inside, duplicate, copy, paste after or inside (clipboard in `localStorage`, so it works across pages and popups, filtered to a popup's allowed types), wrap in a container, unwrap, move up or down, move an unplaced block back, and delete. Keyboard: arrows, Home/End, Enter, F2, Delete, Alt+arrows, Shift+F10, and Ctrl/Cmd D, C, V, Z, Shift+Z / Y. Undo and redo cover structure changes and content edits (grouped per burst); delete shows an Undo toast instead of a confirm dialog. A filter box finds blocks, and expand/collapse state is remembered per page. The block library adds after the selected block, inside a selected container, or at the end.
- `tspShowToast(msg, kind, {action, ms})` takes an optional action button.
- `BlockEditor.blankBlock` is exported, so the navigator creates blocks with the editor's own defaults (the third hand-kept copy in `page_structure.js` is gone).

### Changed

- Data conventions are kept: top-level blocks stay one per untitled section, a legacy titled section shows as a heading row, the `_orphans` section shows as "Unplaced blocks", and a grid container with valid `cell_lengths` shows its columns, whose counts moves keep right.
- Removed `page_structure.js`, the `structure_page_tree` / `structure_orphans_card` / `page_pill` macros, the server's `_page_active_tree`, `_block_preview` and `_walk_blocks_by_id`, the page editor's structure-sync and remount hooks, and the CSS only the old tree used. A lazy BlockEditor mount no longer adds a titled "New Section" to an empty page.
- The page and popup block editor (`#page-layout-edit-modal`) is a drawer: new `.modal--drawer` modifier (full viewport height, slides in from the right, width from `--drawer-w`, 540px for one block or the whole layout). Focus mode now strips the borders and padding of every container on the way to the focused block.
- Block settings controls (`block_editor.js`): shared `segmented()` (the `.view-toggle` look), `switchify()` (checkbox labels become `.mode-toggle` switches) and `colorField()` (swatch, value, theme-color button, clear; a theme color shows by name with its real swatch). `colorPickerWithDarkMode` is Same / Auto / Custom on that field; Auto derives from a theme color's resolved hex too. Container `selectInput` renders a segmented control for up to five short options. Typography weight, alignment and heading level are segmented; settings groups are flat sections with a chevron. `attachTokenButton` and the old color CSS are gone.

### Fixed

- `el()` wrote `setAttribute(k, null)` as the string "null", so every checkbox built with `checked: x ? 'checked' : null` rendered ticked whatever the saved value. Null, undefined and false now skip the attribute.
- `[hidden]` lost to `.be-body label { display: flex }` and similar rules, so the dark-mode custom color row, the list marker style and other conditional fields showed when they should not; `.be-root [hidden]` now wins.
- A `token:` color showed a black swatch and the global palette enhancer added a second palette button and hex caption to block editor color inputs.
- Segmented controls inside a `<label>` were pressed by a click on the label text; they now sit in `.be-field`.
- Opening a block's settings built the editor for every block on the page and hid all but one with CSS (174 blocks, about 59,000 nodes on the Intergroup Elections page), and closing re-laid out the whole hidden tree. BlockEditor now has `focus(id)`: a focused render builds that block alone (no sections, ancestors, siblings or a focused container's children) and `lazy` mounting builds nothing until asked. The page and popup editors render on the click itself and do no editor work on close; the full tree renders only for `showAll()`. The `be-block-focused-path` hiding rules and the flash animation are gone.
- Idle admin pages kept repainting: the sidebar's live dot animated `box-shadow` (now a transform and opacity ring on `::after`), CSS animations ran inside closed dialogs such as the dynamic-background picker's blurred thumbnails (`.modal:not(.open) *` now pauses them), and the Settings login preview's canvas loop started on any Settings class change and never stopped (it now runs only while Settings is open on that pane).

## [3.7.0] — 2026-11-25

### Added

- "Intergroup Elections" page layout preset (`page-intergroup-elections`, built in `app/page_layout_presets.py`, seeded by `_seed_page_layouts`). Unlike the other presets it ships its copy, imported from the DC CMA WordPress election page: header, election date and Zoom card, open positions linked to each position card, the election procedure as numbered cards, and a card per position with duties, term and vote. Every word lands in block `data`, so the created page is edited in the page editor like any other. Colors are `token:` design tokens with dark values.

### Fixed

- Heading blocks with an id get `scroll-margin-top` from `--fe-header-full-h`, so jump links and the wiki sidebar no longer park the heading under the sticky header.

## [3.6.7] — 2026-11-25

### Changed

- On the meeting detail page, the OTP card's manual inbox login (email, password, login button) is folded into a closed `<details>` under "Or log in to the inbox manually" when auto-retrieval is configured. Without an IMAP host it stays open, since it is the only route. The summary style is shared with the Zoom accounts sidebar as `.otp-manual`.

## [3.6.6] — 2026-11-23

### Changed

- The public submission form's Announcement hint covers anything not tied to a specific dated event, and the Event hint tells visitors to tick both Event and Announcement to have the event added to the GSR summary (`frontend/_submission_form_body.html`).

## [3.6.5] — 2026-11-13

### Changed

- The event contact phone, in the post editor and the public submission form, accepts only digits, spaces and `+ ( ) - .` with at least one digit (`app/phone.py` `PHONE_PATTERN` for the input's `pattern`, `is_phone` on the server). The server rejects anything else with a flash, so a name typed into the phone box is no longer saved.

### Fixed

- `fe_studio.js` opens the tab holding a field that fails the browser's validation, so a native submit no longer stops silently on an invalid field in a hidden panel.
- Event detail contact details wrap long values (`overflow-wrap: anywhere`, `minmax(0, 1fr)` value column) in the classic, poster, timeline and minimal templates instead of running past the card edge.

## [3.6.4] — 2026-11-12

### Changed

- Watchtower → Requests lists access requests first, then pending and recent password resets. The reset tables fold the Email column into User (shown only when it differs from the username) and show `Self` as the actor of a self-service reset; on a phone each reset is a stacked card like the other Watchtower tables.
- The header of `email/branded.html` centers the site logo, with the submitted time under it instead of to its right.

### Fixed

- Watchtower → Requests: `.badge` pills inside `.tbl` no longer wrap (same rule as `.chip`), date cells are `nowrap`, and the contact email breaks only after its `@` (a `<wbr>`, with `overflow-wrap: break-word` instead of the shared `anywhere`). The requests table switches to its card layout from a container query on its card (below 1020px) instead of a 720px viewport query, so it no longer overflows beside the sidebar; between 600px and 1020px the card's fields sit in columns. "Has an account" omits the username when it is the request's email.

## [3.6.3] — 2026-11-11

### Fixed

- The granular readings list in the meeting editor's library picker (`.library-picker .library-readings`) no longer caps its height at 240px with its own scrollbar; the library card grows to show every reading.

## [3.6.2] — 2026-11-06

### Fixed

- The `docker-prune` janitor in `install.sh`'s generated compose and `docker-compose.deploy.yml` could delete a freshly pulled image while Watchtower was replacing its container, so the replacement failed with `No such image` and the service stayed gone (seen with `tspro-caddy`, which took a production site offline). On the containerd image store, `until` compares the tag record's creation date, which a pull onto an existing tag keeps, so the new image counted as old and, with its container stopped, as unused. The janitor now runs `docker image prune -f`, which never removes a tagged image. Images left behind by a tag moving are untagged and still swept; a tag no longer used stays until removed by hand. The build-cache prune is unchanged. Existing installs adopt this by re-running `install.sh`.
- SFTP backups never checked the server's host key, so anyone able to intercept the connection could pose as the server and collect the SFTP password and the archives. `SFTPBackend` now saves the key on the first connection that authenticates (the new `BackupTarget.sftp_host_key`, added by `_migrate_sqlite()`) and refuses a different key before sending credentials, for runs, tests and restores alike. Existing targets save theirs on their next connection, so whatever answers then is trusted, as with OpenSSH's `accept-new`. Changing the host or port clears the saved key, the edit page and wizard show its fingerprint and can forget it, and Test connection reports it. A connection that fails during `open()` now also closes its transport.

## [3.6.1] — 2026-11-01

### Changed

- The message page's top bar (`contact_message.html`) loses its Reply button: the reply box sits under the message, so the button only moved the cursor there. The inbox's Reply still opens the page at `#reply` with the cursor in the box.

## [3.6.0] — 2026-11-01

### Added

- Contact messages can be answered from their page (`contact_message.html`): a subject and message box send a plain-text email to the visitor through `send_mail`, quoting their message, with Reply-To set to the Contact form's recipient (first address of `contact_form_to`, `pic_email`, `access_request_to`, else the admin). Each reply is kept in the new `contact_reply` table (created by `db.create_all()` on existing installs) and listed under the message; one that fails to send keeps its error and a Send again button. The inbox marks answered messages Replied, its row menu's Reply opens the reply box, and replies are logged as `contact_submission.reply`.
- Settings, Account, Reply Signature (admins, who are the ones who can reply): `User.reply_signature`, added to existing installs by `_migrate_sqlite()` and saved by `main.reply_signature_save`. The reply box starts with the greeting, a blank line to write on and the signature, with the cursor on that line; a signature saved from the message's page fills in at once while the box is untouched. A reply left as only the greeting and signature is refused.

### Changed

- The Contact page's send button and the public site's Request access button show the frontend's `.fe-btn-spinner` and "Sending…" while the form posts; the spinner now keys off `[data-fe-submit-btn][aria-busy="true"]` rather than `.fe-custom-form.is-submitting`, so custom forms keep theirs. The sign-in page's Request Access button takes the admin `.btn.is-submitting` spinner, as Sign in does.

### Fixed

- A contact message notification linked to the Contact Form inbox (`main.contact_form`); it now opens the message (`main.contact_message`), which marks it read. The notification email's link goes there too.
- The contact form, the sign-in page's access request form and custom forms posted again on a second click while the first was in flight. They now ignore the repeat, and the server drops a contact message or access request identical to one from the same email in the last 10 minutes, without saving or emailing it.
- Contact form and contact list emails went through `_send_with_reply_to` and, if that reported a failure, a second send through `send_mail`. A failure raised after the server had taken the message (or a relay timeout) delivered it twice. Both now make one `send_mail` call, which sets Reply-To itself, and the duplicate helper is gone.

## [3.5.0] — 2026-10-27

### Added

- `Post.published_at_manual` records that the admin set Posted on by hand (typed or picked; Today clears it), sent by the editor as `published_at_set`. A draft keeps such a date when reopened and when published, through the form or the Publish button, so a post can go out back-dated. Other drafts still open at site-local now.

### Changed

- The More events cards on the events magazine layout have 2rem of padding around their text on desktop (18px from 720px down). The padding is `--fe-mag-card-pad`, which the cover's negative margin also reads, so the image stays edge to edge; the neobrutal theme's cover margin reads it too.

### Fixed

- Event cards (`events_list/_event_card.html`) showed the summary and then the body preview, which usually open with the same words. A card now shows the body, per the layout's "Text on each card" setting, and the summary only when there is no body.
- The year in the one-line date chip of the More events cards was drawn at 65% of the chip color, a leftover from the stacked date block; it now takes the chip color.
- Shortened card text on event and announcement cards sliced the raw body before rendering it, so a cut inside a link printed `<a href="…` as text. The new `truncate_html` filter renders the markdown first, shortens the visible text and closes any open tags.
- The Today buttons in the announcement and event editor (`post_edit.html`) set the date without firing a change event, so the save bar did not appear. They now dispatch `change`, which also runs the Starts to Ends sync.
- A duplicated post has no `published_at`, so its Posted on field fell back to `created_at`, which is UTC and reads hours ahead of site-local time; publishing it as filled scheduled it into the future. Drafts now open with site-local now in that field, like pending submissions, unless their stored date is in the future.

## [3.4.0] — 2026-10-27

### Added

- Built-in MCP server at `/tspro/mcp` (`app/mcp.py`, `app/mcp_forms.py`): JSON-RPC over Streamable HTTP with bearer tokens (`McpToken`, SHA-256 hashed, read / write / delete access), off by default (`SiteSetting.mcp_enabled`). Tools read a Web Frontend screen's forms as a browser would and post them with named fields changed, through an in-app test client signed in as the token's admin, so every change runs the admin's own route, validation and revisions. Scripted requests (reorders, mega menu blocks, themes, layouts, page status, popups) go through `call_action`. Page and popup `blocks_json` is checked against the editor's `BLOCK_TYPES`, and new blocks get `blankBlock` defaults read from `block_editor.js`. Each change is an `mcp.change` activity-log row. New screen Web Frontend → Agent access for the switch, tokens and the change list. Paths outside `/tspro/frontend`, form submissions, token routes and the module switch are refused.
- Page templates → Appearance has Headings and Text groups for every layout but the printable list: font, weight, letter spacing, case, hover underline on linked headings and page title size for headings; font, weight and line spacing for text. The new settings are `TPL_TYPE_CHOICES` keys in the per-template leaf, emitted by `frontend.template_type_vars` as `--tpl-*` variables and applied by generic `[style*="--tpl-…"]` rules in `frontend.css`. List pages now put the type variables on their outer element, so their font and size choices take effect.

### Fixed

- Linked headings on public pages inherit the heading's weight instead of the admin stylesheet's `a { font-weight: 500 }`, so titles such as the events magazine hero, archive cards and library items render at the weight their CSS sets.
- The events magazine hero title no longer underlines on hover; `.fe-page a:hover` was overriding the title link's `text-decoration: none`.

## [3.3.9] — 2026-10-25

### Fixed

- The notifications modal no longer lists pending access requests or locked accounts. Both already show as chips on the sidebar Watchtower button, so `app/notifications.py` drops those two sources and the count no longer doubles them.

## [3.3.8] — 2026-10-23

### Fixed
- `Pillow` 12.3.0 to 13.0.0 for the 35 advisories pip-audit reported against 12.3.0 (34 CVEs plus GHSA-78g4-xqwv-q3g8, all fixed in 13.0.0), which failed the pip-audit workflow. None of 13.0's breaking changes touch the calls in `app/thumbnails.py` or `app/routes.py`; WeasyPrint and CairoSVG accept it.

## [3.3.7] — 2026-10-23

### Changed
- Notification emails (`email/branded.html`): the uppercase eyebrow is gone, and the `eyebrow` argument of `_render_branded_email` with it; the inbox preview text is the intro, else the title. Solid 4px blue bar instead of the gradient, site logo left (linked to the Site URL when one is set) and submitted time right in the header, left-aligned title, fields as a two-column label/value table in sentence case, buttons after the fields without the arrow, 12px corners. The grey Powered by footer uses the TS Pro mark (`img/logo_tspro_email.png`, rasterized from `logo_tspro_about.svg`), replacing `logo_email.png`.
- Custom-form submission emails render through `_render_branded_email`; `email/form_submission.html` is removed.

## [3.3.6] — 2026-10-21

### Changed
- Admin segmented controls: `.st-seg` (studio and settings sections, Watchtower tabs, meeting files) drops its brand-filled chosen part for the shared `.ds-seg-btns` colors, a `--panel-2` track with a raised `--panel` chip and hairline ring, in light and dark. Its colors now come from the shared segmented-control rules; the tab count on the chosen part keeps its brand tint.

## [3.3.5] — 2026-10-21

### Changed
- Meeting page Zoom panel (`meeting_detail.html`): the guided wizard's "Use a computer to host" warning (`.zg-callout-warn`) also shows under the Launch Zoom Meeting (Guided) button, above the meeting ID and passcode.
- Launch Zoom Meeting (Guided) button (`.zoom-guide-btn`) spans the full width of the Zoom panel, label centered.

### Fixed
- Zoom Accounts filter sidebar: "Open the passcode inbox yourself" laid Email and Password out in two columns, so the address and the Reveal button ran past the 222px sidebar. `.za-otp-manual .zoom-info` now stacks each label above its value and lets the address wrap.

## [3.3.4] — 2026-10-16

### Fixed
- Announcements & Events list (`posts.html`, `.lst-tbl--posts`): columns dropped at viewport widths (1100px, 760px), but the nav and filter sidebar leave the card far narrower, so a 1280px window crushed titles to a few letters behind a horizontal scroll. The card is now an inline-size container: Where and Edited go below 1080px of card, below 820px only Title, Posted and Actions stay (headings included), with a type and date line under each title, and the title keeps 200px while the other columns show.

## [3.3.3] — 2026-10-16

### Changed
- Meeting page (`meeting_detail.html`): below 1000px the join column (`.mtg-side`) comes after the about and schedule cards and before the files instead of first. `.mtg-main` becomes `display: contents` there, so `.mtg-layout` is the inline-size container for the About/Schedule side-by-side query.

## [3.3.2] — 2026-10-11

### Changed
- Users > Create user: `PASSWORD_GEN_DEFAULT_LENGTH` is 16 instead of 20, so the length select and the generate endpoint start at 16.

### Fixed
- Button spinner (`.btn.is-submitting::after`, `.login-submit.is-loading::after`): `* { box-sizing: border-box }` does not reach pseudo-elements, so the 18px ring rendered 22px with its border and sat 2px low and right of center. The pseudo-element sets `box-sizing: border-box` itself.

## [3.3.1] — 2026-10-11

### Fixed
- Watchtower: login, session, block, password reset, request, 404 and deleted-file times called `strftime` on the naive UTC columns, so they read in UTC whatever the site timezone. They go through `fmt_site_local` now, which caches the zone on `g` for the request instead of querying `SiteSetting` per value.

## [3.3.0] — 2026-10-10

### Added
- Watchtower > Requests: each request opens on its own page (`/watchtower/requests/<id>`, `watchtower/request.html`), laid out like a Contact Form message: the full message, contact, roles, meeting, IP with Block or Unblock, the matched account, and the row actions. The name, the message preview and a new Open menu item lead there. The handled, archive and unarchive routes honor a `return_url`.

### Fixed
- Watchtower charts: the SVG scales its 900-unit viewBox to the card, so 11px tick labels rendered near 20px on a wide screen. app.js sets `--wtc-k` (viewBox units per pixel, capped at 1.6) and the tick and title font sizes multiply by it; label offsets are in em and strokes are non-scaling.
- Watchtower charts: the idle crosshair drew at x=0, because the UA stylesheet doesn't hide SVG elements with `hidden`.

## [3.2.1] — 2026-10-10

### Fixed
- `cairosvg` 2.9.0 to 2.9.1 for CVE-2026-107378: path data with many segments rendered in O(n²) time, so a crafted SVG logo could hold a worker for tens of seconds. Only SVGs an admin uploads are rendered (`app/svg_raster.py`).

## [3.2.0] — 2026-10-10

### Added
- Edit user: a Reset password button, shown when the user has an email, opening Reset password for that user.
- Users: Add user (`#user-new-modal`), opened from the All users card head, replaces the always-shown Add a user card and its Roles and permissions column.

### Changed
- Settings: a dialog opened while Settings is open, or from a page shown in a section (`html.in-settings`, now also set in frames inside such a page), gets `.settings-sub` and becomes a page beside the section, with a back button labeled with the page it returns to (`settingsSubpages` in `app.js`, `#settings-sub-tpl` in `base.html`). While open the dialog moves next to the surface (`.settings-main`, or `body` in a frame, a comment keeping its place), the surface takes `.settings-pushed` and moves a full width left as the page comes in, and a page beneath another takes `.settings-sub-under`; Back reverses both on the same timing. On a desktop the window's close button stays above the pages; on a phone the section head moves with the strip and the page brings its own close button, and the section head hides while its frame shows a page (`.settings-frame-sub`). Picking another section or closing Settings closes every page. The confirmation dialog and the media, icon and background pickers stay dialogs.
- Settings: the WordPress importer opens over Settings as a page instead of closing Settings first.
- Settings: forms inside a dialog in the Settings window are left out of the yellow save bar, keep their own button, and close their dialog after an AJAX save.
- Settings pages: the body spans the pane (`--content-px` padding, `--stack-gap` between sections) instead of a centered 720px card, with the foot a sticky frosted bar and a foot holding only a close button hidden. Sections are `.card.data-card.dlg-section`: a `.dlg-section-intro` (the card head and a line about it) beside `.dlg-section-fields` when the page's `subpage` container is at least 760px wide, above it otherwise; in a plain dialog they drop the card and part with a rule. `.dlg-fields-2`, `.dlg-choice` and `.dlg-section.is-danger` cover two-up fields, radio groups and the disable-account section.
- Edit user (Profile, Role, Sign-in, Account access), Reset password (Account, New password), the location dialogs (Location, Address, Details), the external-link dialogs, Need help and the rollback snapshots are laid out in those sections. The location and external-link dialogs are each one macro for New and Edit. Edit user's fields take the shared `.form` label and input styles.
- Users: the role in Add user and Edit user is a radio group of `.role-choice` cards (the `role_choices` macro in `users.html`), each with the role's badge and what it can reach, replacing the select and the `.perm-list` reference. Add user's fields are in Profile, Password, Role and Welcome sections, its two checkboxes now switches.
- `auth.users_create`: a create that fails redirects through `_back_to_new_user`, which reopens Add user (`new=1`) with the posted username, email, name, phone, role and access request id; the old `data-autofocus-new-user` scroll is gone.
- In a page shown in Settings the toast stack (`.flashes`) moves out of `.embed-content` to `body`, so a page sliding in doesn't take it out of view, and sits 72px from the top, clear of the page head and the window's close button.
- `[data-mirror]` (app.js): an element that shows a form field's value as it is typed, used for the external link's sidebar preview.

### Fixed
- A dialog inside the Settings window (the Sidebar section's link dialogs) no longer closes Settings with it: `[data-close]` binds only to its nearest `.modal`.
- Location dialogs: the City, State and ZIP grid uses `minmax(0, …)` columns, so the inputs' intrinsic width no longer pushes it past the form.

## [3.1.2] — 2026-10-08

### Changed
- Event and announcement detail (Classic layout): `.fe-event-detail-hero` bottom margin is 4rem, up from 28px.

## [3.1.1] — 2026-10-07

### Changed
- Users: the Create button gets `.is-submitting` on submit and shows the login button's spinner (the `.login-submit.is-loading` rule now also covers `.btn.is-submitting`); `pageshow` clears it.
- Settings: the floating close button keeps its panel background, border and shadow on desktop instead of showing them only on hover or focus.

## [3.1.0] — 2026-10-06

### Added
- Vendored fonts: JetBrains Mono (variable, upright and italic) and Space Grotesk (variable), latin and latin-ext subsets under `app/static/fonts/`, with `@font-face` in `app.css` and `FONTS` entries `jetbrains-mono` and `space-grotesk`. Lora Italic (variable) is vendored beside Lora, its `@font-face` in `themes/sanctuary.css`.
- `themes/classic.css`: Classic's own scoped stylesheet. `frontend/base.html` now loads `themes/<key>.css` for every theme but Recovery Blue, which still lives unscoped in `frontend.css`.

- `AccessRequest.existing_user_id` (added by `_migrate_sqlite`): the account whose email matched the request's, case-insensitive, when it came in. `request_access_submit` still saves the request, then calls `auth.send_existing_account_help`, which emails that account its username, a sign-in link and, when `password_reset_allowed`, a single-use `PasswordResetToken` link. It shares the forgot-password rate limit keyed on the email and logs `access_request.existing_account`. The visitor's reply and JSON are the same either way. The admin notification names the account; Watchtower's Requests row shows it (`.wt-req-account`) and offers Reset Password in place of Create User.

### Changed
- Usernames of new accounts are email addresses (`auth.is_email_username`: one `@`, a dot in the domain, no spaces, at most `USERNAME_MAX_LENGTH` 255). `users_create` refuses any other username and takes the email when the field is blank; `users_update` refuses a change to a non-email username, so existing usernames can stay. `User.username` is `String(255)` (was 64; SQLite doesn't enforce the length, so nothing to migrate) and the 64-character check is gone. On the Create user form the username is an email field that follows the Email field until it's typed into.
- `_seed_admin` uses `TSP_ADMIN_USERNAME` only when it is an email address, otherwise `TSP_ADMIN_EMAIL` (logging a warning when one was given). `install.sh` defaults the username to the admin email and swaps out a non-email one; `docker-compose.yml`, `docker-compose.deploy.yml`, the installer's compose file and the README default `TSP_ADMIN_USERNAME` to empty instead of `admin`. `.env.example`, `docs/INSTALL.md`, `docs/DOCUMENTATION.md` and `docs/CONTRIBUTING.md` follow.
- `themes/modern-dark.css`, `cyberpunk.css`, `sanctuary.css`, `terminal.css` and `neobrutal.css` rewritten, and `classic.css` written. Each has a light and dark token block that reads the design tokens, so Design page overrides still apply. Each re-resolves the `--fe-dm-*` dark variables on `body`, ending the Recovery Blue navy fallback. Each repoints the legacy `--fe-accent*` / `--fe-recovery-blue*` variables and replaces the hardcoded meeting-type badge colors. Each maps the palette variables of all 21 story and blog layout templates, and adds `:focus-visible` rings and `prefers-reduced-motion` handling. Page-builder blocks get typography and token colors only.
- `design.py` `THEME_DEFAULTS` for those six themes: new palettes, card, button and footer dark tokens. `fonts.py`: Terminal uses `jetbrains-mono` for headings and body, Neobrutal uses `space-grotesk` for body text. Recovery Blue's entries are unchanged.
- `frontend.py`: theme, header and mega menu descriptions for the six themes. `UTILITY_BAR_COLOR_MODES["modern-dark"]` is now `("light", "dark")`, as Modern Dark uses the admin's dark utility-bar colors when they are set.
- The access request reply reads "Watch your email for next steps." on the sign-in page and the public popup, true whether or not the email already has an account.

### Fixed
- Settings sections that are pages in an iframe (Users, Locations) had `padding-top: 46px` on the pane on wide screens, so the page scrolled out of sight below that line. The pane now has none, and the embedded page pads its `.embed-content` by the same `calc(46px + var(--content-px))` as the other sections when `html.in-settings-float-close` is set. `base.html` sets that class, and `.in-settings`, in an embedded page whose iframe is inside `#settings-modal`, following the Settings window's 721px breakpoint rather than the iframe's.
- Modals opened from Settings, in its window or in a section's page, get a clear `.modal-backdrop` (no dim, no `backdrop-filter`) that still closes them on click.
- `users.html`: the `@username` handle beside a name is left out when the username is the account's email, which the line below already shows.
- `frontend.css`: the themed header's mobile `.fe-th-nav` drops from `top: 100%` instead of `var(--fe-header-h)`, which left out the utility bar inside `.fe-header-themed` and opened the menu over the logo row.

## [3.0.3] — 2026-10-06

### Fixed
- `requirements.txt`: Werkzeug 3.1.8 to 3.1.9 for CVE-2026-102598 (GHSA-g6x2-hccm-hh4m), where `safe_join` let Windows device names with an empty ADS marker (`NUL:`) through `send_from_directory`. Windows and NTFS only; the scheduled pip-audit job failed on it.

## [3.0.2] — 2026-10-06

### Changed
- `frontend.css`: `.fe-meeting-detail-head` bottom margin raised from 32px to 4rem, widening the gap above the Classic meeting cards.

## [3.0.1] — 2026-10-06

### Changed
- `RELEASE_NOTES.md` 3.0.0: 230 entries condensed to 94 of at most two sentences, ordered by significance.
- `README.md`: Highlights rewritten as one short entry per area, ordered by significance, adding the public website, Watchtower, backups, two-factor sign-in, posts, the Email List and the alert bar.

### Fixed
- `file_type` filter: a name with no extension read `reading.url`, a name that doesn't exist there, and raised `NameError`; it reads the item's own `url`. A body-only library item hit it on `/library` and meeting pages.

## [3.0.0] — 2026-10-05

### Added
- In-place image zoom: `image_lightbox.js` now holds the zoom as `zoomer(stage, img, opts)` (fit, click or double-tap toward the pointer, wheel, pinch, drag, +/-/0), used by the photo lightbox and by any `[data-zoom-stage]` with its `[data-zoom]` buttons (a File Browser file's image, with the `.ilb-tools` / `.ilb-btn` / `.ilb-zoom` controls). Stages are set up on every page (`tspOnEachPage`) and follow their size with a `ResizeObserver`. The script loads on every admin page from `base.html` instead of `zoom_tech.html`, and builds the lightbox overlay on first use. The `.ilb-stage` / `.ilb-img` cursor and placement rules are shared with `[data-zoom-stage].is-zoomable`.
- `app.js`: `a[data-swap]` links load in place through `tspSwapPage`, which also swaps `main.embed-content` so it works in an embedded page (the picker). In a file's view Left, Right and Esc click its Previous, Next and Back links; back in the list, the file just seen is scrolled into view.
- `window.tspSwapPage(url, {push})` and `window.tspOnEachPage(fn)` in app.js: the page swap Settings used (heading, top actions, messages, `section.page`, sidebar pinned rows, title, history, inline scripts, then the page setups) moves out of the Settings block to be shared, and links inside a `[data-swap-nav]` use it on a plain click (falling back to a normal navigation if the fetch fails). Back and Forward after a swap swap again instead of reloading. Watchtower's tabs and the Requests Active / Archived switch are `data-swap-nav`.
- `AccessRequest.message` (added by `_migrate_sqlite`): the Request Access form's optional message, on the public popup and the sign-in page, saved by `request_access_submit` (up to 2,000 characters), included in the notification email's text and branded versions, and shown as `.wt-req-message` under the name in `watchtower/requests.html`.
- `auth.add_user_to_email_list(user)`, used by `users_create`, adds the new user to `TrustedServantSubscriber` (with `user_id`, name or username, email, phone) when the form's `add_to_email_list` box is ticked, its default; an entry already holding that email (case-insensitive) with no account gets the new `user_id` instead.
- `frontend/_request_access_modal.html`, included in `frontend/base.html` for signed-out visitors: the Request Access form as a `data-fe-form-modal="request-access"` popup, posted with `X-Requested-With: fetch` and answered in place. A Request access button in the same recipe as Login sits beside it, in an auth row (`.fe-megamenu-authrow--guest`, all three mega menus) and the footer's `.fe-footer-admin-login-row` (`footers/blocks/_admin_login.html`), opening it (the panel 400px wide, its footer stacked), falling back to `auth.login#request-access`, which opens the sign-in page's form. `ACCESS_ROLE_OPTIONS` is a template global (`_inject_access_roles`).
- `initSideFold` (app.js) and `#fb-side-fold-tpl` (base.html): at 760px and under, every `.fb-side` with filter groups gets a `.fb-side-bar` row (its `.fb-search` and a `.fb-side-fold` button with an in-use count) and `.fb-side-chips`; `.fb-side-group`s hide until the button opens the sidebar (`.is-open`), except `.fb-side-keep` (the Zoom passcode tools). A filter is in use when its group's current link isn't the group's first, and its chip links to that first link. Recounted on `live:updated`; wider screens are unchanged (`.fb-side-bar` is `display: contents`).
- `library_detail.html`: `.fb-side-back`, an arrow button left of the file count in `.fb-side-toprow`, linking to `main.libraries` (`show=archived` for an archived library); not shown for Intergroup libraries, which aren't on that list.
- The alert bar: `SiteSetting.alert_enabled`, `alert_message`, `alert_tone`, `alert_places`, `alert_dismissible`, `alert_until` and `alert_version` (added by `_migrate_sqlite`); `ALERT_PLACES` (dashboard, top, sidebar), `ALERT_TONES` and `_site_alert`, exposed as `site_alert` to signed-in pages; `alert_save` (`POST /settings/alert-save`, admins), which bumps the version when the message changes or the bar is turned on again. `_site_alert.html` renders each place (hidden where it doesn't show) in `base.html` and `index.html`; Close stores the version in `localStorage` (`tsp-alert-closed`) and a head script hides a closed alert before paint. The Settings pane previews through `/markdown-preview`, which takes `mode=inline`, and swaps the page's bars after a save. `--topbar-h` counts a bar above the top bar. With `alert_details_enabled`, `alert_title` and `alert_details` (Markdown; a change bumps the version), the bar gets `.has-details` and a Details button, and a click opens `#site-alert-modal` (`site_alert_modal()`), whose contents the Settings preview fills from the form and puts back on close. The message and details are `.md-editor-live` editors with `md_toolbar()` (the message previews in `mode=inline`), and `.site-alert-msg` styles headings, lists, quotes, rules and images at the bar's size. `SiteSetting.alert_posted_at` (site-local) and `alert_show_posted` (added by `_migrate_sqlite`): `alert_save` keeps a date the admin changed, otherwise sets now when the message changes, the bar is turned on or none is set; the window shows it as `[data-detail-posted]`.
- `TrustedServantBlast.body_html`, `audience_json` and `recipients_json` (added by `_migrate_sqlite`), with `audience()` and `recipients()`: `trusted_servants_blast_send` stores the rendered message, the audience (`mode`, `groups`, `picked`) and each recipient's `name`, `email`, `group`, `ok` and `error`, and lands on the update it sent. `trusted_servants_blast_compose` takes `reuse=<id>`.
- `library_readings_bulk` (`POST /libraries/<slug>/readings/bulk`: add_category, remove_category, replace_categories with `cat`, show, hide, delete), keeping each row's gate and skipping a removal that would leave a required-category file with none.
- Contact Form: `contact_message` (`GET /contact-form/<id>`, marks the message read) and `contact_message.html`; `contact_submissions_bulk` (`POST /contact-form/bulk`: read, unread, archive, unarchive, delete).
- Form submissions: `frontend_form_submissions_bulk` (`POST /frontend/forms/submissions/bulk`: archive, restore, read, unread, delete, skipping forms the user can't manage); `frontend_form_submission_seen` now sets read or, with `target=0`, unread.
- Email List: `trusted_servants_new` (`GET /email-list/new`), `trusted_servants_editor` (`GET /email-list/<id>`) and `trusted_servant_edit.html` (`.post-studio`, Account and Notes tabs, `content_editor.js`); `trusted_servants_bulk` (`POST /email-list/bulk`, `action=delete`). `trusted_servants_edit` answers the save bar with JSON.
- Recovery Contacts: `recovery_contacts_new`, `recovery_contacts_editor` (`GET /recovery-contacts/<id>`, with the entry's log by name and its abuse flags) and `recovery_contact_edit.html` (review card for waiting rows; Listing, Note and Activity tabs); `recovery_contacts_bulk` (`approve` for new submissions only, `unpublish`, `delete`). `recovery_contacts_update` answers the save bar with JSON and takes `then=approve` / `then=apply` to save first and then call the approve or apply-update route.
- `initials` Jinja filter (up to two letters for a person's avatar), `.lst-thumb--person`, `.post-chip-danger`, `.lst-email`, `.pe-facts`.
- `GET /tspro/zoom-tech/edit` (`zoom_tech_edit`, admins) and `zoom_tech_edit.html`: the Zoom Tech Training editor in the `.post-studio` layout with `content_editor.js` and `fe_studio.js` (Sections and Layout tabs, the settings sticky beside a block page). The Markdown version is a body (`.zt-md`) at the window height whose preview follows the editor section by section; the block version mounts `BlockEditor` in the page (`.zt-blocks`, `zoom_tech_doc.BLOCK_TYPES`). The Format group's buttons post the form with `then=convert` or `then=switch` after a neutral `tspConfirm`.
- `SiteSetting.zoom_tech_body` (Markdown) and `zoom_tech_format` (`markdown` / `blocks`, blank meaning Markdown once saved, else blocks), added by `_migrate_sqlite`, and `app/zoom_tech_doc.py`: `page_format`, `sections_to_markdown` and `markdown_notes` (blocks to Markdown, through `blog_convert`), `markdown_to_sections` (Markdown to blocks: `#`/`##` start sections; images, videos, quotes as callouts, `###`+ headings, fenced code and rules become blocks, other text paragraph blocks), and `render`, which renders like `markdown_block`, turns an image of a video file into a `<video>` and anchors each `h2` for the contents. `/markdown-preview` takes `mode=doc` for it.
- `SiteSetting.zoom_tech_design_json` (added by `_migrate_sqlite`) and the design in `zoom_tech_doc`: `DESIGN_COLORS` (each with `<key>_dark`), `DESIGN_CHOICES`, `DESIGN_SWITCHES`, `DESIGN_FONTS`, `clean_design` / `design_form` / `load_design`, and `design_css`, which writes `--zt-*` properties on `.zt-design` (colors scoped to the light or dark theme) and the content column's background; Jinja globals `zt_design_css` and `zt_design_fonts`, used by `_zt_design_head.html`. The editor's Design tab (`.zt-design-panel`, the `.ds-*` controls) posts `ztd_*` fields and sets the same properties on the Markdown preview as they change, `initial` for unset.
- `static/js/image_lightbox.js`: a full-screen photo viewer for every `img` in a `[data-lightbox-scope]` (not inside a link), with zoom toward the pointer (click, wheel, pinch, double-tap, +/-), pan, previous/next, swipe, a focus trap and an open-in-tab link. Used on `zoom_tech.html`.
- `BlockEditor.mount` takes `typographyFolded` to start the Typography panels closed. `tspConfirm` takes `tone: "neutral"` (info icon, primary button) for a question that isn't a deletion.
- `is_offsite(url)` template global (an http(s) URL on another host than the request's); file and library-item links in `meeting_detail.html`, `meeting_edit.html` and `library_detail.html` end with `icon('external-link', 'link-out')` and a screen-reader "(opens another site)" when it holds.
- `meeting_edit.html` and `static/js/meeting_editor.js`: the meeting editor page (`GET /meetings/new`, `GET /meetings/<slug>/edit`) in the `.post-studio` 60/40 layout with Meeting, Schedule, Online, Alerts, Libraries and Files tabs. The Files panel's own forms are rendered after the meeting form and moved into the settings column by script. `content_editor.js` gains `form.__editorBeforeSave` (scheduled changes sync before the meeting saves), an `editor:saved` event, `form_action` / `page_url` in the save answer, `[data-slug-source]`, and ignores edits owned by another form or inside `[data-editor-ignore]`.
- `stories` takes `q` (title, summary or author, case-insensitive) and `featured=1`; `stories.html` gets the `.list-filters` row, and its column sort links carry both.
- `media_list` filters by `kind` (`MEDIA_KINDS`: img, doc, vid, aud, other, from one SQL `type_case` now shared with the type sort) and `mine=1` (uploaded by the signed-in user), and passes `kind_counts`. In picker mode `media.html` puts search, upload, kind, uploader, sort and view in an `.fb-side` sidebar; every link goes through `_fb_url`, so filters, search and multi-select survive sorting, view changes and paging. `pointPicker` in `app.js` opens image pickers (featured image, gallery, Markdown image) on `kind=img`.
- `app/blog_convert.py`: `blocks_to_markdown` turns a blog post's block list into Markdown and counts what it simplifies (`describe_notes`); `block_breaks`, which the `markdown_block` filter now imports, keeps converted paragraphs reading as they did. `BlogPost.body_blocks_backup_json` (migrated in `_migrate_sqlite`) keeps the block version of a converted post.
- Blog conversion routes: `POST /blog/convert-preview` (Markdown, rendered HTML and notes for the editor's current blocks), `blog_save` with `convert_to_markdown=1`, `POST /blog/<id>/restore-blocks`, and the `markdown` action in `blog_bulk`. `_blog_convert_modal.html` is the editor's preview and confirm.
- `static/js/content_editor.js`: the title-to-slug sync and the fetch save bar, shared by `post_edit.html`, `story_edit.html` and `blog_edit.html` (form `[data-content-editor]`, bar `[data-editor-save-bar]`). Widgets that build their own fields mark themselves `data-editor-own-changes` and report edits with an `editor:changed` event (`post_body_editor.js` does).
- `_featured_image_field.html` (`featured_image_field(src, about)`) and `_md_toolbar.html` (`md_toolbar()`), used by all three editors.
- `story_save` and `blog_save` answer `X-Requested-With: fetch` with JSON (`_editor_save_payload`, `_editor_save_failed`); featured images go through `_apply_featured_image` (upload, WebP conversion, File Browser pick).
- Markdown toolbar (`[data-md-toolbar]` inside a `[data-md-editor]`, `initMdToolbars` in `app.js`), first used on the post body. Edits go through `execCommand("insertText")` so they join the undo stack, with a `setRangeText` fallback. Lists, headings and quotes add the blank lines Python-Markdown needs around them. The image button opens the File Browser picker in a new `md-image` mode and inserts `![alt](/pub/<file>)` via `window.tspMdInsertImage`.
- `app/widths.py`: a `site` width mode beside `boxed` and `full`. `resolve_width()` draws `site` as boxed at the resolved `container_max_px`; public routes pass the resolved values and the header, footer, page, contact and Recovery Contacts templates use the `width_px` Jinja global, so templates still only know `boxed` and `full`. Save routes accept `site` (`WIDTH_MODES`), the page-level `*_width_mode` model defaults are now `site` (migrations still add `boxed`), and `_width_control.html` is the shared admin control. Design → Layout lists each surface's mode (`width_usage()`).
- `forms_overview.form_rows()`: one row per built-in and custom form with its inbox URL and waiting count (pending posts, stories and Recovery Contacts, unread contact messages, unseen custom-form submissions). `forms_registry` entries gain `inbox_endpoint`.
- Live previews for the Web Frontend studios: `POST /tspro/frontend/preview` (`staged_preview.render_staged`) runs the posted forms through their own save routes with the session's commits turned into flushes, renders the public path with a nested request carrying the admin's cookie, and rolls back. Only settings saves in `PREVIEWABLE` may run; file inputs and remove/clear fields are dropped. `_live_preview.html` and `fe_live_preview.js` draw it as a scaled iframe with light/dark and desktop/phone switches; `fe_studio.js` drives the studio tabs and asks before leaving with unsaved changes.
- Design → Header (`header_appearance=1`, `_save_header_appearance`): header width through `_width_control.html`, height, logo width, and `utility_bar_*` and `header_alert_*` colors with new `*_dark` columns (empty means the light color). Dark colors render through `data-ub-dark` / `data-ab-dark` rules in `frontend.css`; `frontend.UTILITY_BAR_COLOR_MODES` lists the themes that honor the utility bar colors. The Header and Footer tabs swap the drawn stage for a live preview of the page.
- `_icon_picker_modal.html`, the shared icon picker, used by Header and Footer. Secondary footer links store `open_in_new_tab`.
- `app/form_specs.py`: specs for the built-in forms (`free` for Contact, `fixed` for Story and Announcements/Events) with `resolve_fields`, `normalize_fields` and `field_map`, exposed as the `builtin_form_fields` / `builtin_field_map` Jinja globals. `contact.html` renders its fields through the new `frontend/_form_field.html` macro (extracted from `_custom_form_body.html`); `contact_submit` validates required fields from the spec and appends extra answers to the message. `_submission_form_body.html` takes its labels, help and placeholders from `field_map`.
- `_confirm_modal.html` and `window.tspConfirm({title, message, confirmLabel})` (`app.js`): an in-app confirmation dialog that resolves true or false. A form with `data-confirm` (plus optional `data-confirm-title`, `data-confirm-label`) asks before submitting, in place of a native `confirm()`. Settings → Global uses it for location deletes and officer / fellowship row removal.
- Settings → Global sorting: `.erow-head` and `[data-glist-sort]` hold `.erow-sort` buttons (`wireSort` / `wireRowSort` in `locations.html`); officer and fellowship rows are reordered in the form, so a save stores the sorted order (`sort_order` follows the posted order).
- `SiteSetting.pic_title` (`pic_role_label` falls back to "Public Information Chair") and `IntergroupOfficer.is_pic`, both added by `_migrate_sqlite`. `pic_save` stores the title; `_sync_pic_officer` writes it as the officer's position. `_pic_officer` finds the `is_pic` row, and adopts the existing row titled Public Information Chair (or the current title) on first use. The help modal, `frontend/contact.html` and `frontend/blocks/contact.html` show `pic_role_label`.
- `User.theme_pref` (`system` / `light` / `dark`, empty until chosen; added by `_migrate_sqlite`) and `POST /tspro/account/theme` (`account_theme_save`). `base.html` and `setup.html` carry it as `data-theme-pref` and resolve `data-theme` before paint (falling back to the browser's `tsp-theme`, with old theme names mapped to light or dark, then `prefers-color-scheme`); `app.js` follows device changes under `system`, saves from `[data-theme-pref-value]` controls and `#theme-toggle`, and migrates a browser's old choice to the account once.

### Changed
- File Browser: a file opens in its own view, `GET /files/media/<id>` (`main.media_file`, `media_file.html`), in place of the `#file-lightbox` dialog, which is gone with its script and its `.file-lightbox`, `.lightbox-stage`, `.lightbox-nav*`, `.lightbox-counter`, `.lightbox-image` and `.lightbox-pdf` rules. The view reuses the editors' `.card.post-studio > .st-body--split` (file in `.st-preview`, details in `.st-controls` as `.ds-group`s with `.pe-facts`), the click-to-copy chip `.copy-btn` for the path, `.fb-side-back`, `.media-pagination-controls` and `.fb-empty`; new CSS is only its height (it fills the window like the list) and keeping the details beside the file down to a 700px card. Names and thumbnails in the list link to it with `data-swap`. `_media_browse()` (search, kind, uploader, sort) is shared by `media_list` and the view's Previous and Next; `_media_visible_query()` is the visibility filter both use, so a file a user can't see in the list 404s. `_media_usages()` lists meeting files and logos, library items and covers, posts (featured, gallery, body), stories, blog posts and pages that use the file; `_media_image_facts()` reads dimensions and EXIF date and camera with Pillow. The row menu moves to `_media_macros.html` (`media_actions`, with `back` for the delete's return and `download`); `media_size` too. Global search links a file to its view.
- `_metric_toggle.html` is the shared `.ds-seg-btns` (`role=radio`, `aria-checked`, set by app.js in place of `aria-pressed`) with the shared `chip()` help; the `.metric-toggle` and `.metric-toggle-help` styles are gone (`.metric-toggle` stays as the script hook). The window `<select>` on Visitors and 404s takes `.btn`, and their top-bar buttons drop `.btn-sm` for the top bar's standard size; `.wt-window-form select` is gone.
- The sliding highlight (`.st-seg-thumb`, app.js) also drives `.ds-seg-btns`, finding the chosen part by `aria-selected`, `aria-checked`, `aria-current` or a checked radio, following `change` events, and running again on pages brought in by `tspSwapPage`; on `.ds-seg-btns` the shape takes the raised-chip look and the chosen part drops its own.
- Setups a swapped-in Watchtower page needs run again through `tspOnEachPage`, marking what they bind: the Show more expanders (`data-wt-expand`), the charts (`data-wtc`), Create User from a request; the Unique / Hits toggle is delegated and reapplied. The 404s and Requests pages' document-level listeners and the self-block dialog's are added once per document, the latter acting on whichever dialog is on the page.
- The shared segmented control (`.ds-seg-btns`) styles link options (`> a`, current one by `[aria-checked="true"]` or `[aria-current="page"]`). Watchtower's tabs (`watchtower/_tabs.html`) use the accent segmented control `.st-seg`, which now also takes link parts (`> a`, the current one `[aria-current="page"]`), keeping only their spacing and phone swipe (`.wt-tabs > .wt-tabs-track`); the `.wt-tab` look and its dark variants are gone, as are `.fb-view > a` and `.ts-switch > a`, which restated the shared option for links.
- Gap tokens `--gap-3xs` (2px) through `--gap-5xl` (32px): 2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 32. All 1,262 `gap` / `row-gap` / `column-gap` values in app.css use them; 1,154 matched a step exactly and 108 (odd pixel sizes and fractional rems such as .55rem) moved to the nearest one. 1px hairline gaps, 0 and computed values are unchanged.
- 49 selectors written twice in app.css, in the same @media / @container context and setting different properties, are one rule each: the later copy's declarations (and its comment) moved into the first. A same-moment computed-style A/B showed one change: the live Markdown editor's `minmax(0, 1fr)` columns, which a later copy of `.md-editor` had overridden, now apply.
- Corner radius tokens `--r-xs` (4px), `--r-sm` (6px), `--r-md` (8px), `--r-lg` (10px), `--r-xl` (12px), `--r-2xl` (14px) and `--r-pill` (999px); `--radius` and `--card-radius` point at `--r-xl` and `--r-2xl`. The 629 single-value `border-radius` declarations in app.css with one of those sizes use them.
- `--card-pad` splits into `--card-pad-y` / `--card-pad-x`. Editor pages use them: `.post-studio-main` is padded `--card-pad` (was 20px 22px 24px) and the settings panels' side inset is `--card-pad-x` (`.ds-group`, `.st-panel-intro` and the `.st-controls` header, menu and page-settings sections, which each set 18px).
- Spacing tokens on `:root`: `--content-px` / `--content-pt` (page padding), `--layout-gap` (between laid-out columns: `.fb-pick--page`, `.dash-grid`, `.mtg-layout`, `.mtg-main`/`.mtg-side`, `.ig-layout`), `--card-pad`, `--stack-gap`, `--card-radius`, with one 720px block that sets the phone values (it replaces the 480px `--content-px` change and its `.card` / `.stat` padding overrides). `.card` uses them (it was `padding: 2rem`), as do `.stat`, `.data-card`, `body.embed .embed-content`, the Settings panes and `.modal-head` / `.modal-body` / `.modal-foot` (now `--content-px` at the sides; were 18px, 24px and 18px). `.data-card-head` takes the tinted 30px icon tile and `.data-card` drops its 4px brand left edge.
- Removed the per-context card copies those replace: `.dash-grid .card.data-card`, `.mtg-layout .card.data-card` and `.ig-layout > .card` padding, radius, border and shadow; `#settings-modal .data-card` and `body.embed .card` / `.card.data-card` / `.card:not(.data-card)` chrome; the `html.in-settings` rules and the base.html script that set that class; and the Settings phone card and pane paddings.
- Settings panes are spaced uniformly by ID rules: `padding: 60px 24px 24px; gap: 16px` (phone 14px, gap 14px), with `.data-card` margins zeroed so the gap alone separates cards. Pages in a `.settings-frame` iframe get `html.in-settings` (set in base.html's head from `window.frameElement`) and match: `.embed-content` 14px 24px 24px (phone 14px), data cards 18px 20px with 16px between (phone 16px, 14px).
- `locations.html`: at 760px and under, Officers and Fellowships rows fold to an `.erow-summary` button (position and name; name and Virtual or country and region) kept in step as fields are typed; rows open on click, new rows (cloned from `is-open` templates) start open, and a row with an invalid field opens on submit.
- The Modules pane's Trusted Servants Email List description no longer mentions the retired dashboard widget.
- `users.html`: the Create user role select defaults to `viewer` (it had no selection, so the first option, `admin`). `request_access_submit` turns away a filled `website` honeypot (answering as if sent), checks the email's shape, verifies Turnstile when it's on, and trims its fields; the sign-in page's form carries the honeypot and the Turnstile widget.
- `--content-px` and `--content-pt` are set on `:root` (20px, 14px at 480px and under) instead of on `.content` (28px and 22px), and `.content`'s bottom padding is `--content-px` instead of 48px. `.fe-save-bar` uses them for `left` and `bottom` in place of a fixed 28px and 22px, and `.fb-pick--page`'s `--fb-h` subtracts two of them; the `.content:has(.fb-pick--page)` bottom-padding override is gone.
- `zoom_accounts.html` uses the `.fb-pick--page` list layout: `tab` (accounts, calendar), `only=overlaps` (`_zoom_conflicts`), `sort` (name, uses), `view`, `q` (name, sign-in, notes); the OTP widget moves into the sidebar outside the live regions. Passwords reveal and copy through a delegated `[data-za-pw]` script. `zoom_account_new` and `zoom_account_edit` take GET (`zoom_account_edit.html`, `.post-studio`, the account's schedule slots with overlaps); `zoom_account_edit` answers the save bar with JSON and refuses a blank or duplicate name.
- `trusted_servants_list.html`: a `.ts-switch` segmented control (People / Updates) at the top of the `.fb-side` sidebar; `tab=history` is a two-pane view (`.ts-upd-list` beside `.ts-upd-view`) of the update picked by `update=<id>` (else the latest), searchable by subject or message, with the People filters, sort and view hidden. The subject's `{name}` is filled per recipient.
- `trusted_servants_blast.html` is a `.post-studio` page: the body in `.md-editor-live` with `md_toolbar`, the audience (same form fields) and recent updates in Audience and Sent before tabs, a live `.ts-reach` count, and a `tspConfirm` before posting. `_blast_compose_page(prefill, status)` renders it; `trusted_servants_blast_send` re-renders it with the posted values (400) instead of redirecting when it refuses a send, and returns to the Email List's Updates sent view after sending.
- `.btn:disabled` is faded with a not-allowed cursor.
- `intergroup.html` lists accounts (`.ig-acc`) with `data-copy-text` Copy buttons and a client-side filter over five accounts, and the setup as `.ig-server` rows and `.ig-notes`. `intergroup_edit` (`GET /intergroupemail/edit`) renders `intergroup_edit.html` (`.post-studio`, sortable account rows through the shared `.file-list-sortable`, Mail servers and Webmail tabs) and answers the save bar with JSON, with a redirect when new accounts need their ids. Copy buttons take `data-copy-text` (copied as is) beside `data-copy-url`.
- `library_detail.html` uses the `.fb-pick--page` list layout, rendered by `_library_page` for both `library_detail` and `intergroup_library_detail`: `q` (title, file name, summary, link, categories), `cat`, `kind` (`_LIB_KINDS` from `_library_item_kind`), `public`, `sort` (custom/name/added/kind; custom by default, name for Intergroup libraries), `view` (cookie). Drag-reorder (`.file-list-sortable` on the `tbody`) only in custom order with no filter, so the saved order covers the whole library.
- `reading_form.html` and `library_form.html` are `.post-studio` editor pages with the save bar. `reading_edit` answers it with JSON (a redirect when the file, thumbnail or content source changed) and returns to the editor; `reading_new` returns to the library; `library_edit` answers with JSON (a redirect on rename or new categories) and returns to the settings page. `reading_delete` and bulk delete use `trash.soft_delete_library_item` and return to the referrer.
- `app.js`: the reading lightbox and the reorder save bar are delegated (they survive a live search); a File Browser pick and a content-mode switch fire `input` so an editor's save bar notices.
- `contact_form.html` and `frontend_form_submissions.html` use the `.fb-pick--page` list layout through `_list_page.html`. `contact_form` takes `show` (inbox, unread, archived; the old `view=active|archived` still works), `delivery` (sent, failed), `sort` (received, name), `view` and `q`. `frontend_form_submissions` takes `show` (inbox, new, archived; `archived=1` still works), `sort` (received, name), `view` and `q`, searched over the decoded answers. Sort and view are kept in cookies.
- `frontend_form_submission_detail.html` is laid out like `contact_message.html` (`.msg-studio`: `.msg-from` header, answers through `_submission_fields.html`, details in the side column). Single-item actions on both inboxes return to the referrer, or the list when they leave the item's own page (`_contact_back`, `_submission_back`).
- `base.html`: the Web Frontend sidebar link is no longer active on `main.frontend_form_submission*` pages.
- `trusted_servants_list.html` and `recovery_contacts.html` use the `.fb-pick--page` list layout through `_list_page.html`. `trusted_servants_list` takes `account` (portal/manual), `sort` (name/email/joined), `view`, `q` (name, email, phone, notes) and `tab=history`. `recovery_contacts` takes `show` (`_RC_SHOWS`: published, pending, updates, removals), `only` (sponsor/contact), `sort` (name/added/contacted), `view`, `q` (also phone digits) and `tab=log`, with counts per section that apply the other filters. Sort and view are kept in cookies.
- Recovery Contacts actions return through `_rc_back`: to the referrer, or the list when the action deleted the entry whose page it came from. Email List and Recovery Contacts manual adds land on the new entry's page. The visibility switch posts `field` as a form field.
- The Zoom Accounts calendar is a time grid (`.zcal`): `_zoom_week` places each schedule by its busy window (`_zoom_busy`: `opens_time` or start, to the end, capped at midnight) as a percentage of the hours shown (6 AM to 10 PM, widened to fit), Sunday first, one lane per account, overlapping times packed into columns, and a compact `_short_range` label. A block's lane comes in as `--zl` / `--zw`; on hover or focus it transitions to the full column width over an opaque background (no transition under `prefers-reduced-motion`). Accounts take one of six colors (`.za-c0`..`.za-c5`, with dark values); `acct=<id>` shows one account with meeting names, and the editor's calendar link uses it. A `.zcal-now` line marks the current time on today.
- `_zoom_conflicts` compares busy windows, so a room's opening time counts toward an overlap.
- `zoom_tech_edit.html` uses the standard `.st-body--split` 60/40 columns. The `.zt-doc` rules read the `--zt-*` design properties, each falling back to the admin theme.
- `zoom_tech.html` renders `zoom_tech_doc.render` output in `.zt-page` / `.zt-wrap` (text at 46rem by default, centered) with a `.zt-toc` `<details>` beside it in the Wiki layout, folded above the text in a container under 820px, and a scroll-tracked current section. `zoom_tech_save` takes `zoom_tech_title`, `zoom_tech_template` and the version in use (`zoom_tech_body`, blank kept so an emptied page stays empty, or `blocks_json`), then `then=convert` (overwrite the other version with a conversion and switch) or `then=switch` (switch to the kept version); a plain save answers the save bar with JSON. The block version renders through `render_sections` in the same layout.
- `posts.html`, `stories.html` and `blog_list.html` use the `.fb-pick--page` list layout through the new `_list_page.html` macros (`search_form`, `side_link`, `sort_link`, `view_switch`, `bulk_bar`). `posts` takes `q` (title, summary or place) and `view`, and passes `status_counts` / `kind_counts` from `_post_status_filter` / `_post_kind_filter`; `stories` stores its sort and view in cookies, adds `author_desc` and `updated_asc`, and passes `status_counts` / `featured_counts`; `blog_index` adds `author_desc` and `updated_asc`, stores sort and view, and passes `cat_counts` / `tag_counts`. Every filter's counts apply the other filters.
- Bulk selection is one delegated script in `app.js` (`initBulkSelect`: `[data-bulk-scope]`, `[data-bulk-check]`, `[data-bulk-all]`, `[data-bulk-bar]`, `[data-bulk]` with `data-bulk-confirm` / `data-bulk-needs`), replacing three inline copies; confirms go through `tspConfirm`.
- Live search: `form[data-live-search]` (`initLiveSearch` in `app.js`) fetches the page as the box changes and swaps each `[data-live]` part, then fires `live:updated`. The File Browser's rename, select, filename-preview and Preview handlers are delegated so swapped rows keep working. The Search page runs its query as you type.
- `meetings.html` and `libraries.html` use the File Browser's `.fb-pick--page` layout (`.fb-side` sidebar, `.card.fb` scroll area, sticky `.fb-tbl` headings) with new `.lst-*` thumbnails, day picker and grid cards; the topbar view, status and sort controls and the New button moved into the sidebar. `meetings` takes `q` (name or location), `type` and `day` (0 to 6) and passes per-filter counts, file counts and `runs` from the new `_schedule_runs` (days sharing a time merged); it sorts by `libraries` and `files` too. `libraries` takes `q` (name or description) and `public` (`shown` / `hidden`) and sorts by `meetings`. Both store the view as `list` / `grid`, reading the old `table` / `cards` cookies. Table rows keep the hover-revealed Actions button (`.lst-tbl` overrides the File Browser's always-visible menu); grid cards use the compact menu. Archive and Delete in the row menus use the confirm modal.
- `.st-seg` controls get a `.st-seg-thumb` (added by `app.js`) that moves with `transform`, width and height to whichever button has `aria-selected="true"`, watched with a MutationObserver and ResizeObserver; the chosen button drops its own fill. No motion under `prefers-reduced-motion`.
- New `--hover` colour token (`#f2f3f8` light; the same as `--panel-2` in dark), used by every `:hover` rule that had a `--panel-2` background (33 rules).
- `meeting_detail.html` is a `.mtg-layout` grid: `.mtg-main` (about, schedule as `.mtg-sched` rows with `today_dow` from `meeting_detail`, queued `schedule_changes`, and a `.mtg-files` card whose libraries and categories are `fe_studio.js` tabs, so `#<category>` links open them) and a sticky `.mtg-side` (the platform cards and `.mtg-location`). The description renders through `markdown_block`. The `.tabs` row, per-category cards and the old `.meeting-info` / `.meeting-details-grid` / `.schedule-table` / `.zg-maps-link` styles are gone.
- `meeting_new` and `meeting_edit` take GET (the editor) as well as POST; `meeting_edit` answers the save bar with JSON (`_editor_save_payload` plus `form_action`, `page_url`, `logo`), and creating a meeting redirects to its editor. `file_new`, `file_edit` and `file_delete` return to the editor's Files tab when posted with `return_to=editor` (`_meeting_file_return`). The meetings list, its row menu and the meeting page link to the editor.
- File Browser: the count moved into `.fb-side` (`.fb-side-total`); the files `.card.fb` is its own scroll area sized to the window (`--fb-h` on the page, `100vh` in the picker), with sticky `.fb-tbl thead th`. The page drops its bottom padding so it doesn't scroll as well.
- `media.html` renders the `.fb-side` sidebar on the page as well (`.fb-pick--page`, a sticky card), replacing the `.fb-toolbar` row (search, count, `.fb-sortbar`, view) and the top-bar Upload; the embed-only pane rules are scoped to `body.embed`. Removed the `.fb-toolbar`, `.fb-count` and `.fb-sortbar` styles.
- The blog list filter card became a `.list-filters` row (styled in `app.css`); `[data-auto-submit]` forms (`initAutoSubmitFilters` in `app.js`) submit when a menu changes or the search box is cleared.
- `#media-picker-modal` has no `.modal-head`: the frame fills a 90vh panel and `.media-picker-close` floats over its corner. In picker mode the embed page drops its padding, the `.fb-side` sidebar runs the full height (sticky, titled "File Browser"), and the files sit in `.fb-pick-main` on `--bg`; the multi-select bar moved to the foot of the files so it sticks to the bottom.
- `input[type="file"]::file-selector-button` (and `::-webkit-file-upload-button`) styled as `.btn-primary` across the admin.
- `blog_edit.html` shows the Markdown editor (`md_toolbar`, live preview in `markdown` mode, as the public templates render `body`) unless the post has blocks; only then does it load `post_body_editor.js` and the block palette.
- `_cleanup_retired_asset` also counts `/pub/` references in `BlogPost.body_blocks_json` and `body_blocks_backup_json`, so an image a block post or a kept block version uses isn't deleted with another post.
- `story_edit.html` and `blog_edit.html` are `.st-studio.post-studio` cards (`data-studio="story"` / `"blog"`, driven by `fe_studio.js`) in the post editor's 60/40 layout. Top-of-page Publish / Move to Drafts submit the form with `action`. Delete forms in all three editors use `data-confirm`.
- `_slug_history.html` takes a `slug_kind` ("story", "blog") and links the matching public path.
- `.fe-save-bar-content` sizes to its contents.
- Light admin `--bg` is `#f2f3f8` (was `#f6f7fb`), and so is the unstyled-page guard background in `base.html`.
- The floating Settings close button (`#settings-modal .settings-main-head [data-close]`) is transparent at rest and takes its panel background, border and shadow on hover or keyboard focus.
- Row-menu columns in `.tbl` tables carry an "Actions" heading (`th.th-actions`, or `th.posts-th-actions` on the post, story and blog lists), right-aligned over the menu.
- The admin `.page` body has no `max-width` (was `calc(1400px - 2 * var(--content-px))`); the `.page:has(.fe-admin-layout)` and `.page:has(.admin-404)` opt-outs went with it.
- `post_edit.html` is one `.st-studio.post-studio` card (`data-studio="post"`, driven by `fe_studio.js`) split 60/40: the writing in `.post-studio-main`, the settings in `.st-controls` with Publish, Event, Links and Images panels. The Event tab button (`data-post-event-tab`) hides while Event is unticked; `public_visibility` is a radio `.ds-seg-btns`; the Zoom group hides while Online is off. Removed the unused `.post-subhead`, `.post-zoom-block` and `.post-form > .card` rules.

- Design page rebuilt: `frontend_design.html` with `static/js/design_studio.js` and `static/css/design_preview.css`. Tabbed controls beside a sticky preview cloned from a `<template>` into a shadow root, so admin theme rules (neobrutal borders, link and heading styles) can't reach it. Controls are grouped by element: link and nav colors under Links, card colors, card radius and `card_shadow` under Cards, container settings under Layout. The card colors no longer render twice with a mirror sync.
- Scale tokens use stepped sliders labelled from the new `design.SCALE_UI`; on/off tokens use switches; decoration and case use segmented controls; CSS lengths get a slider plus a text box. The form contract is unchanged (`design_<key>`, plus `design_<key>_enabled` for colors), and an unedited form posts the saved overrides exactly.
- `design.design_studio_data()` gives the page the theme defaults, the valid saved overrides, the scales and `SHADOW_SCALE_COMPONENTS`; the preview composes shadows and the mega-menu `dark_variant` in JS the same way the emitter does.
- The dark preview mirrors `frontend.css`: fixed dark button colors, `.fe-th-nav-link` in `--fe-dm-text`, and mega-menu links through `dark_variant`.
- `section_gap` has no control: `--fe-section-gap` is emitted but no stylesheet reads it. A saved value is carried through a hidden input.
- Default appearance is a compact segmented control, saved through the save bar.
- `color_text`, `color_text_dark` and `color_text_soft` render on the Colors tab and again on the Text tab as unnamed `data-mirror` copies; `design_studio.js` routes a mirror's edits and resets to the original and repaints every copy, so each token still posts once.
- The Navigation page's Mega menu appearance card moved to a Mega menu tab on the Design page, with the `megamenu_link_*` tokens from Links. `frontend_nav_appearance_save` became `_save_mega_appearance()`, which `frontend_design_save` runs when the post carries `mega_appearance=1`; the `/frontend/nav-appearance` route is gone. The field names and clamps are unchanged.
- `frontend_design` passes the active mega menu style (`mm_name`, `mm_kind` from the template partial). Settings that style's partial doesn't read are dimmed with a note: colors and text sizes are read by `classic.html` and `recovery-blue.html` only, the stagger by `recovery-blue.html` only, and the `color_megamenu_link*` tokens only take effect in `themed.html`, since the other two set `--fe-color-megamenu-link` inline from the panel text color.
- The Site theme picker draws a per-theme thumbnail (`.theme-thumb-<key>` in `app.css`): a miniature homepage in each theme's default palette, heading face and card shape, in place of the shared `homepage` sketch. The other template pickers are unchanged.
- The Site theme modal's `restore_mode` radios are a `.ds-seg-btns` segmented control with one hint line; the active segment and hint follow the checked radio through `:has()`, since the picker runs without `design_studio.js`. The modal form drops the 2rem `.form` gap. The posted values are unchanged.
- One set of segmented-control rules in `app.css` (9px track, 6px options, raised active option) now draws `.ds-seg-btns`, `.ds-kind`, `.nav-megalink-seg`, `.view-toggle`, `.ar-view-tabs`, `.fe-mlist-link-type`, `.dynbg-modal-tabs`, `.pbe-segmented`, `.content-mode-seg`, `.ts-aud-submode` and the `.fe-template-picker` pill. Each component keeps only its layout rules; the pill, brand-fill and accent-fill variants and the dark-mode overrides of `.content-mode-seg` are gone. `wp_import_map.html` gives `.wp-target-pillgroup` the same shape and keeps its per-target colors.
- `_frontend_subnav.html` renders both the desktop list and the phone `<select>` from one list, `fe_admin_nav._SECTIONS`, exposed as the `fe_subnav(site)` Jinja global. Groups are Look, Structure, Content and Site; Visitor metrics is marked as leaving the area.
- The `template_picker(frontend_themes, …)` pill is removed from every Web Frontend page header except Design.
- `frontend_dashboard` renders a fixed status strip (`frontend_enabled`, theme and default mode, cookie banner, caching) and the staging sync card above the widget grid. `FE_DASHBOARD_WIDGET_KEYS` drops `fe-status`, `fe-branding` and `fe-header-footer`; their `fe_dash_show_*` columns are no longer read. `fe_dashboard_customize` also saves `fe_admin_autohide_sidebar`.
- `frontend_header.html` is a studio (`fe_studio.js` tabs, `live_preview` of `/`, with `?__mm=<id>` holding a mega panel open through `data-fe-open-megamenu`). `frontend_navigation` and `frontend_nav_megamenu` redirect to it; their templates are gone. Nav item CRUD redirects to `#menu`, nav reorder saves on drop, and `frontend_nav_column_new` refuses a fourth column (`MEGAMENU_MAX_COLUMNS`).
- `_nav_megalink.html` puts the text fields in the block's top row and the options in a `data-megalink-more-panel`; `_nav_item_fields.html` posts the same `style` values through a shape and corners control. `app.js` exposes `tspMegaCollect` so the preview posts unsaved mega blocks as JSON to `frontend_nav_megamenu_save_all` (`render_staged` accepts `json` entries).
- `frontend_branding.html` is a tabbed studio with client-side previews. `frontend_branding_save` also handles `frontend_logo` / `clear_frontend_logo`; the `/frontend/logo-save` route is gone.
- `frontend_footer.html` is a studio: the seven content modals became `st-panel` tabs (same field names, still parsed by `parse_footer`), the layout is a `frontend_footer_template` radio in the form, the row builder shows only for a custom layout, and a prebuilt shows its `FOOTER_PREBUILT_BLOCKS` slots. `frontend_footer_save` delegates to `_apply_footer_form`, which only rewrites a custom layout's rows; `/frontend/footer/customize` copies `FOOTER_PREBUILT_ROWS` into a new `CustomLayout`.
- Design → Footer (`footer_appearance=1`, `_save_footer_appearance`): width through `_width_control.html`, min height, font scale, `frontend_footer_bg_mode`, and the background via the new `blocks.parse_footer_bg` (controls in `_footer_bg_controls.html` with `footer_bg_controls.js`). New tokens `color_footer_dark_{bg,line,text,muted,chip,chip_hover}` (defaults are the old hard-coded values) replace the literals in the dark footer rules of `frontend.css`; `frontend.FOOTER_SURFACE_THEMES` marks where they apply.
- `frontend_form_studio.html` replaces the five form settings templates; `_form_studio_ctx` describes each form. `_field_builder.html` replaces `_form_field_builder.html` and the custom form's inline copy, with `custom`, `free` and `fixed` modes and in-place editing. `frontend_forms` renders `forms_overview.form_rows`. Contact and Recovery Contacts page copy is saved by their form routes; the Page templates routes only write it when posted.
- `frontend_templates.html` rebuilt around `app/page_templates.py` (`GROUPS`, `KINDS`, `appearance_support`, `sample_path`): one kind at a time (`?kind=`), its layout radios and page fields in one form posting to the kind's existing save route, and Appearance in a second form posting to `frontend_template_settings_save` for the chosen layout. `appearance_support` reads each layout template for the `--tpl-*` variables it uses and knows which routes emit `template_css_vars`; unsupported groups are hidden and disabled so they don't post. The per-kind extras moved to `_tpl_extras.html`; CSS thumbnails are replaced by the live preview. Template save routes return to the referring kind.
- `frontend_page_edit.html`: the settings card is an `st-studio` with a `live_preview` of `frontend.page_preview` (GET) that posts the form with `save_action=publish` (new `overrides` option) and `watch=True`, which re-renders when the posted fields change without an event (the block builder's hidden `blocks_json`). Width uses `_width_control.html`. Pill labels come from `_PAGE_BLOCK_CATALOG`.
- `frontend_page_layout_save` applies a preset to the draft (`draft_json.blocks_json`, with a revision) for published pages. `frontend_page_save` adds a redirect from the old slug of a published page and forces the homepage public; `frontend_page_status`, the bulk action and `frontend_page_delete` refuse to unpublish or delete the homepage.
- `frontend_popup_edit.html` and `frontend_404.html` rebuilt as studios. New `frontend_404_show_sub`, `frontend_404_show_art` and `frontend_404_show_home` columns (default on) read by `frontend/404.html`. `block_editor.js` only shows a section title input for sections that already have a title.

- Font choices move to the design form (`fonts_present` marker in `frontend_design_save`); `frontend_fonts_icons_save` redirects to Design → Text and the fonts page becomes the Font & icon library.
- Caching page rebuilt with master switches that disable their dependent settings via `:has()`.
- Privacy & cookies page rebuilt as a studio with a staged banner preview; region presets apply client-side and `frontend_cookie_compliance_apply_preset` is removed. Overlay previews run with `document.cookie` stubbed so the admin's own consent cookie neither hides nor answers the banner.
- Redirects page rebuilt list-first with add/edit modals; renamed-item rows resolve their current URL (`_history_entity_url`) and `new_slug` is read-only.
- Admin search registry labels match the current subnav.

- Live previews take `only` (selector list), `fit` and `pad`: the frame hides everything but the matched parts before first paint and, with `fit`, sizes the stage to them (`LP_HEADER`, `LP_FOOTER`, `LP_MAIN`, `LP_FORM` in `_live_preview.html`). The stage reserves its height server-side.
- `.st-body--split` (preview 60%, settings 40%) for Header and Footer; `.st-body--side` now puts the preview on the left too.
- `static/js/fe_rows.js`: compact rows that open to edit (`data-ol-row`, `data-ol-toggle`, `data-ol-body`, `data-ol-sum`), used by menu items, mega menu blocks and utility bar items; menu item forms are inline (`.hdr-item-form`) and `frontend_nav_item_edit` is previewable.
- Footer page: a `home` panel lists the parts with their status; `fs_missing` offers the palette add (custom layouts) or Customize (built-in). Copyright builder writes the same `footer_copyright` string.
- `base.html` pre-paint: a style for the remembered studio tab (`tsp-studio-preload`, removed by `fe_studio.js` / `design_studio.js`), panes marked `data-studio-pane`, and `html.tsp-preload` disabling sidebar transitions until load. Footer and design-token picker styles moved from end-of-body `<style>` blocks into `app.css`.
- `fe_studio.js` follows `hashchange`. The modal reopen memory forgets a modal whose form submits for real.
- Page and popup editors render their settings form before the structure card.

- All studios use `.st-body--split` with an `.st-seg` segmented control (a wrapping grid) inside the settings column; the `.ds-tabs` strips are gone from Web Frontend studios.
- Page templates: the left rail is replaced by a `details` picker (`.tp-pick`) in the card head.
- Footer parts render through `fs_part` (a `fe_rows.js` row) instead of `fe_studio` panels; `data-ol-goto` opens a row by key.
- `fe_live_preview.js` double-buffers: each render loads into a hidden iframe that replaces the shown one after load, isolation, sizing and fonts.
- `?__mm=` previews add `body.fe-mm-instant`, which finishes mega menu transitions and animations at once.

- `_item_picker.html` (`item_picker` macro) for selector card heads, used by Page templates, the page and popup editors and the form pages; routes pass `_picker_pages`, `_picker_popups` and `fs.picker` (`_picker_forms`). Picker actions can open a dialog (`modal`).
- `frontend_pages`, `frontend_popups` and `frontend_forms` redirect to the editor of the last item edited (session `fe_last_page`, `fe_last_popup`, `fe_last_form`) or the first; `frontend_section_empty.html` covers no pages or popups. New page and New popup dialogs moved to `_new_page_modal.html` and `_new_popup_modal.html`.
- Staged previews follow up to four redirects within the site; isolation skips matches that aren't rendered.

- `layout_picker` takes `show_trigger=False` to print only its dialogs; the page editor puts them after its form and opens them from a Layout field on the Page part.

- `_layout_thumb.html` draws layout-card thumbnails from a layout's `blocks_json` (recursive over `container` children, `split` panels and grid containers); used by `layout_picker` and `_new_page_modal.html`.

- `structure_block_palette` renders a docked, grouped, searchable library (`.fe-block-library`) inside the structure card (`structure_card(..., library=catalog)`, or a `.fe-structure-split` on the popup editor) instead of the floating FAB panel. `page_structure.js` adds blocks through one `insertBlock(type, zone, clientY)` for drops and clicks; a click appends to the root zone.
- Live previews accept `overlays='popups'`, which keeps popups and hides the cookie banner (the popup editor).

- Structure rows (`.fe-page-structure-row--split`) are inline-size containers with a one-line head and icon-only actions; container queries stack 3- and 4-column rows under 640px and all rows under 440px. Pill actions are absolutely positioned. The block library folds (`.is-lib-folded`, localStorage `fe-block-library-folded`).
- The `submission_form` page template kind (`page_templates.KINDS`), its `widths.py` entry and the form studios' `template_label` / `template_name` read Submission form instead of Forms.
- `_item_picker.html` menus: groups are bordered boxes with a ruled, tinted heading; entries are single rows with the sub text right-aligned and truncated (full text in `title`).
- `frontend_footer.html`: the controls column is two studio panels, `layout` (layout choice and rows, formerly the Layout row) and `options` (the `fs_part` rows). `fe_rows.js` `data-ol-goto` shows a row's hidden studio panel before opening it.
- Branding: the identity pane is a header live preview (`LP_HEADER`). `frontend_branding_save` is in `PREVIEWABLE`; `render_staged` sets `g.staged_preview`, and the route then reads the preview-only `preview_logo` field (`none` drops the logo, `new` stands one in). `fe_live_preview.js` fires `lp:load` with the frame's document before showing it; Branding swaps in the chosen file's object URL there.
- Design page: the `.ds-tabs` strip (and its scroll fades in `design_studio.js`) is replaced by an `.st-seg.ds-seg` control at the top of `.ds-controls`; `.ds-body` uses the studios' 3fr/2fr split and the card head gets the studios' rule.
- `.st-seg-scroll` / `[data-seg-scroll]` (`app.js`): a segmented control that scrolls on one row, with edge fades as a mask driven by registered `--seg-fade-l` / `--seg-fade-r` properties, wheel-to-sideways scrolling and the selected part kept in view (a MutationObserver on `aria-selected`, so jumps made from script scroll it too). Every studio's `.st-seg` now sits in one; its parts grow to fill the row (`flex: 1 0 auto`) and keep their labels in narrow columns.
- `.sidebar nav a.active`: weight 650 and a 3px brand bar (`::before`); `.sidebar nav` reaches 6px left (negative margin, matching padding) so its sideways clip doesn't cut the bar. `.settings-tab.active` gets the same bar and weight on desktop (not in the phone list view).
- Sidebar top (`base.html`): `.sidebar-dash-btn`, `.sidebar-quicknav` (Web / View / Watchtower), `.sidebar-notif-btn` and `.sidebar-search-btn` are replaced by one `.side-top` group of `.side-item` rows sharing the nav links' metrics and active style; the public-site link is `.side-item-end` inside Web Frontend's `.side-item-row`, with `.side-live-dot`. Hooks are unchanged (`data-open-search`, `data-notifications-trigger`, `data-live-chip`, `data-live-chip-group`). `tspSwapPage` swaps `.side-top` whole.
- Sidebar: `.side-top` and `#sidebar-nav` share one scroll container, `#sidebar-scroll` (the brand stays pinned above it) (scroll memory and the live nav refresh now track it); the nav no longer scrolls on its own. `_sidebar_nav.html` gives every link a `.nav-icon` (`_nav_icons` by key, with prefixes for Intergroup libraries, forms and external links) and a `.nav-label`; links are flex rows. Action rows drop their leading "+ " for the plus icon.
- `build_sidebar` labels the `main` section "Main", so it renders with a collapsible divider like the others; the first section's divider drops its top rule under `.side-top`.
- `users.html`: the users table is a `.ulist` of grid rows (check, avatar, main, role, actions) that wrap at 700px and 420px; the row's inline Reset password button moves to its row menu and its Self-reset / Two-factor switches to the Edit dialog only (the save bar's toggle queues stay, unused). Sorting is a `[data-users-sort]` select. Old `.users-tbl`, `td.users-actions`, `.users-th-*`, `.users-reset-allow-*` and `.users-mfa-*` styles are removed.
- `locations.html` (Settings → Global): locations render as a `.glist`; the officers and fellowships editors are `.erows` grids of `.erow` rows (`grid-template-areas`, column headings in `.erow-head`, field labels shown below 760px) instead of tables, with country and region grouped in `.erow-geo` (the element Virtual hides). Field names, the hidden template rows and the save routes are unchanged. The old `.locations-tbl`, `.officers-tbl` and `.fellowships-tbl` styles are removed.
- Settings save bar: `#settings-save-bar` is the last child of `.settings-nav` (moved into `.settings-main` below 720px). `window.tspSettingsHost.dirty(pane, key, on, save)` lets iframe panes add their unsaved changes to the bar's count; the bar's Save awaits each pane's `save()` after the modal's own forms. In an iframe, `window.tspSettingsPane` (`app.js`) reports to it and withdraws on `pagehide`. Users (`users.html` `saveAll`) and Global (`locations.html`, officers and fellowships forms posted with fetch) use it and hide their own save bar and buttons when attached.
- The Public Information Chair form (`main.pic_save`) moved from `users.html` to `locations.html` (`.pic-form`, rendered for admins only since the route is `admin_required`), saved through Global's settings-bar hook.
- `PIC_OFFICER_ROLE` / `_pic_officer()` / `_sync_pic_officer()` (`routes.py`): the officer whose position is "Public Information Chair" mirrors `SiteSetting.pic_*`. It is created if missing (on the Global page and on either save), re-synced by `pic_save` and `officers_save`, and `officers_save` ignores its posted fields (keeping only its position in the list) and never deletes it. `locations.html` renders it read-only with a lock (`.erow.is-locked`, `data-pic-mirror`).
- Dashboard (`index.html`, `_dash_widget.html`, `app.css`): shared `.dash-widget-head` / list / `.dash-empty` / `.dash-stat` styling under `.dash-grid`; the grip is absolutely placed and shown on hover. `dash_widget` takes `view_all_tab` (opens a Settings tab) and `dash_empty(text, icon)` renders empty states. The server widget is a `.dash-stats--6` strip (admins) or a `.dash-role-caps` list (other roles); load average is split into `load_1` / `load_rest` fields in `initServerMetrics`. Access requests uses the macro, with locked accounts as a sub-section. Unused role-panel, metric-tile, vm-widget-stat, access-requests-card and relnotes CTA styles are removed.
- Dashboard reorder (`initDashboardReorder`): pointer events instead of HTML5 drag and drop (`draggable` attributes removed). The widget is lifted (`position: fixed`, `.is-lifted`) above a `.dash-placeholder`; each move tries the placeholder at every index and keeps the slot nearest the card (masonry `dense` packing makes DOM-neighbour placement unpredictable), re-packs and FLIP-animates the others. Drop animates into the slot, Escape or `pointercancel` restores, and grips are buttons that move their widget with the arrow keys. Touch drags start only from the grip.
- `--shadow` is now the Dashboard widget shadow in the light, dark and solarpunk themes, and a new `--shadow-hover` covers hover lifts; resting and hover card shadows that were hard-coded (block library, officer roster, page-builder blocks, Watchtower KPIs, backup hero, template and dynbg cards and others) use the tokens. Overlays (menus, dialogs, toasts, dragging) keep their own elevation.
- Settings dialog (desktop): `.settings-main-head` is reduced to the floating close button (the title stays for screen readers), panes get top padding for it, `.settings-body`, `.settings-frame` and `body.embed` use `--bg`, and `.data-card` (and every `body.embed .card`) takes the Dashboard widget chrome, replacing the brand left border.
- `.topbar` uses `var(--shadow)`.
- `meeting_detail.html`: the Zoom card carries `.zoom-card--brand`, a pale blue background (`--zc-bg`, with a dark-mode value) and matching dividers, with white chips and OTP panel; buttons are the defaults. The Google Meet and Teams cards are unchanged.
- `media.html`: a single `.fb-toolbar` (search, count, sort, `.fb-view` segmented List / Grid) replaces the top-bar view and sort controls and the picker's copy of them; list rows (`.fb-tbl`) gain an Uploaded column and `_size()` formatting, with columns folding into `.fb-sub--narrow` under 760px; grid cards (`.fb-card`) show name, size and date with a compact `row_menu` (new `compact` option, icon-only). File actions share an `_actions` macro, and delete uses `data-confirm`. Thumbnails fall back to the type icon on image load errors (`.is-broken`). Adds a global `.sr-only` utility. The old phone `.media-tbl` rules are removed.
- File Browser sorting: list headings are `_sort_th` links (`aria-sort`, `.erow-sort` arrows) and the grid (and the list under 760px) gets a `.fb-sortbar`; the sort select and direction button are gone. A new column starts ascending for text and descending for size and upload date. `media_list` adds `sort=by` (outer join on the uploader, unknown uploaders last).

### Fixed
- `media_download` moves to `/files/media/<id>/download`: `/files/<id>/download` belonged to `file_download` (a meeting file), registered first, so the File Browser's Download served the meeting file with the same id. `media_delete` returns to the list it came from when the form carries a `back` list URL.
- `app.js`: click-to-copy chips (`.copy-btn`) are delegated and copy through `copyText`, which falls back to a hidden textarea where the clipboard API is off; the File Browser's upload input is delegated, the phone filter fold runs on every page setup, and the picker's multi-select looks up its bar each time and marks picked files again on every page, so all of them survive a swapped-in page.
- On a phone, Watchtower's tab strip jumped back to its start after each switch (moving the kept nav out and back in reset its sideways scroll), hiding the chosen tab. `tspSwapPage` puts the scroll back, and the chosen part is scrolled to the middle of its strip when tapped and after each swap (`revealCurrent`), Back and Forward included.
- The alert bar's Details and Close sat at the top of a two-line message; they are centered in the bar (`align-self: center`), the icon staying by the first line.
- A phone's top-bar swipe strip brought in by `tspSwapPage` (a Watchtower section) had no edge fade: `topActionsSwipeFade` runs through `tspOnEachPage`, wiring each strip once and watching its children's sizes, and centers the current tab by `aria-current`.
- The sliding highlight covered Watchtower's tab labels: `.st-seg.has-thumb` now lifts every part, links included, above the shape, and a chosen link drops its own fill.
- Moving between Watchtower's sections shifted the page: `.topbar h1` has a 34px minimum (the top-bar controls' height), and on a phone a `[data-swap-nav]` page keeps its top-bar controls on the title's row (the same swipe strip), so the bar is one row on every section. `tspSwapPage` keeps a `[data-swap-nav]` the new page shares (same `aria-label`) as the same element, taking the new links' content and `aria-current`, so its highlight slides instead of being redrawn.
- `.badge-success` and `.dynbg-modal-preview-surface--dark` sat above the base rules (`.badge`, `.dynbg-modal-preview-surface`) that, at equal specificity, overrode their colors; they now follow them.
- Settings > Alert Bar's Markdown editors use the editor pages' single-shell look (`:is(.post-studio-main, .alert-form) .md-editor-live`, `.alert-form` a size container): the text box and preview without their own borders, the text box in the body font, and, stacked, the Preview label in the preview pane instead of the toolbar.
- Settings on a phone (720px and under): the active pane is padded 14px (gap 14px) and its cards 16px with 14px between them, and the pane and section-list heads 12px 14px, overriding each pane's desktop 20px 24px (or 2rem) and the cards' 18px 20px; iframe panes keep no padding.
- An empty `.top-actions` is hidden (`:not(:has(*))`): on a phone it wrapped to a second line and its row gap left the top bar 10px taller under the heading.
- Help tooltips (`.heading-help`) clipped by a scrolling or overflow-hidden ancestor, such as the list sidebar `.fb-side`, float: app.js moves the tooltip to `<body>` as `.help-tooltip.is-floating` (fixed, above modals) beside its button, flips it above when there is no room below, and puts it back on close, Escape, scroll or resize.
- `zoom_account_delete` sets `zoom_account_id` to NULL on `MeetingSchedule` and `Meeting` rows itself: SQLite here doesn't enforce the `ON DELETE SET NULL`.
- File Browser picker: `body.embed .fb-pick-main` loses the 58px right gutter and has a 20px margin on every side; `.media-picker-close` sits inside the files card's top-right corner (28px, 28px), over the empty end of its header row. Esc inside the frame posts `media-picker-close` to the parent.
- `.alert-banner` had no dark-mode colors and showed light-mode yellow on the dark page; `[data-theme="dark"] .alert-banner` tints it instead.
- A meeting saved with every library unticked kept its libraries: `library_ids` wasn't posted at all, so `_apply_library_selections` never ran. The editor always posts an empty `library_ids`.
- `.avif` files counted as images in the File Browser's type sort but showed as plain files (`_media_type`).
- The File Browser's sort, view and page links dropped the multi-select picker mode.
- The blog editor included `_slug_history.html` with the blog post as a `post`, so it looked up announcement / event history under the blog post's id.
- A File Browser pick for a featured image set its hidden field without an event, so the save bar didn't appear.
- `.help-tooltip` resets `text-transform`, `letter-spacing`, `text-align` and `white-space`, so it no longer inherits an uppercase label's styling. The overview's `.fe-status-card` and its strip drop `overflow: hidden` while a help chip inside is open, so the tooltip isn't clipped.
- `.tbl` row menus: the reveal rule used `tr:focus-within`, so a trigger focused by a mouse click stayed visible after the pointer left the row; it now uses `tr:has(:focus-visible)`.

- The `page-marketing` preset stamped two empty containers; it now carries the hero, the three-column feature grid and the closing button its description lists (refreshed by `_seed_page_layouts`).
- Firefox painted admin pages with a live preview before `app.css` applied. The preview `<iframe>` is now created by `fe_live_preview.js` instead of being in the markup, and `base.html` hides `<html>` (on the theme background) until `app.css` sets it visible, with a 3 s fallback.
- `frontend_page_delete` clears `cookie_compliance_policy_page_id` when it points at the deleted page.
- The Design page preview in a dark admin theme (`dark`, `neobrutal-dark`, `cyberpunk`) painted light card colors under the admin's light text. The preview now has a Light/Dark switch that starts from the admin theme, and it uses the site's own text tokens.
- A `dotted` link, mega-menu or button decoration was emitted as `text-decoration: dotted`, which sets only the line style and draws no line. `design.text_decoration()` now emits `underline dotted`.
- `ArchivoBlack-Regular.woff2` was the Google Fonts latin-ext subset, with no basic Latin glyphs, so every Neobrutal heading fell back to Arial Black. It is now `ArchivoBlack-latin-ext.woff2` beside a new `ArchivoBlack-latin.woff2`, split by `unicode-range` like Fraunces.
- The template-picker pill showed the theme key (`recovery-blue`): the name lookup set a variable inside a Jinja `for` loop, which does not leave the loop. It now uses a `namespace`.
- `frontend_form_contact` wrote `contact_form_show_phone` and `contact_form_subject_required` from inputs the page no longer has, so every save set both False. `frontend_form_story` blanked the eleven legacy `story_form_*` wording columns the same way. Both writes are gone. `story_submission_submit` takes "email required" from the builder's `submitter_email` block (`_story_email_required`), falling back to the column, matching the public form.
- `frontend_meetings_list_template_save` rewrote `frontend_meetings_list_protips_json` and `_sidebar_links_json` on every post, including the layout grid's, which carries neither. The sections now carry `protips_section` / `sidebar_links_section` markers and are only rewritten when present.
- The footer background's Solid and Gradient panes both posted `footer_bg_color`, so `parse_footer` read the Solid picker for the gradient start. The gradient start is now `footer_bg_gradient_start`. The Solid picker showed `#0b1026` for an empty color and saved it on any footer save; a `footer_bg_color_custom` flag now keeps the color empty until it is picked.
- `cookie_compliance_remember_days` of 0 fell back to 365 through `or 365` in `_inject_cookie_compliance` and the admin template. Only a missing value falls back now.
- `frontend_cookie_compliance_generate_policy` created the page with `is_published=True`. It is now a draft; the policy picker lists public published pages plus the linked page, marked when it is a draft, so saving the settings doesn't unlink it.
- `headers/classic.html` hard-coded its links and never read `nav_items`, so Navigation, the mega menu editor and Design → Mega menu had no effect on the Classic theme, and its mega menu panels rendered with no trigger. It now renders `nav_items` with the same `data-megamenu` wiring as `themed.html`, falling back to the fixed links when there are none.
- `base.html` kept the app sidebar on every `main.frontend_form*` and `main.frontend_custom_form*` endpoint, which caught the form settings pages as well as the inbox. The exception now covers only the inbox routes (`main.frontend_form_submission*` other than `main.frontend_form_submission` itself).
- `_normalize_redirect_pair` rejects sources under `/tspro`, `/static` and `/pub`, and the `before_request` redirect lookup skips `/tspro` as well as the asset prefixes, so a stored rule can't lock the admin out.
- `contact.html` and `recovery_contacts.html` fall back to `aurora-blobs` when no key is stored, so clearing the picker could never remove it. `frontend_template_settings_save` now stores `none` for those two kinds when the picker posts blank, and the templates treat it as no backdrop.
- The mega menu Search block rendered an input nothing handled; it now hands its text to the site search modal. Nav and mega-menu links offered every form as a trigger, but only the Announcements/Events form has a modal (`forms_registry` `has_modal`).
- `frontend/base.html` emitted `<meta name="description">` only inside the `frontend_og_enabled` branch. It is now emitted from the page or site description (falling back to `frontend_tagline`) regardless, and `og:url` / `og:image` are built from `SiteSetting.site_url` when set instead of the request host.
- `_FOOTER_PREBUILT_BLOCK_TYPES` was referenced but never defined, so `frontend_footer` raised NameError whenever a prebuilt footer was active. It is now `frontend.FOOTER_PREBUILT_BLOCKS`, which also drives the picker previews (Stacked lacked secondary nav, Mega listed link columns twice and no social icons).
- `_normalise_module_form_slug` passed a blank value to `_slugify_form_title`, which returns `form`, so clearing a built-in form's address saved `/form`.
- Settings modal saves (`submitSettingsForm` in `app.js`): a save whose redirect lands on a 404 (the referrer page of a module just disabled) counts as saved instead of throwing `HTTP 404`, and turning off any module (`.special-page-toggle-form` with its switch off) swaps the Dashboard in behind the open modal: `swapPage()` fetches `/tspro/`, replaces the topbar heading and actions, flashes, `section.page` and the sidebar's pinned buttons, pushes the address, runs the new content's scripts and re-runs `app.js` page setups registered with `onEachPage` (`window.tspRunPageSetups`: modal openers and closers, dashboard reorder, masonry, server metrics, online users). Those setups mark their elements so nothing binds twice, and pollers stop once their element is gone. `_online_widget.html` guards on its element instead of a page-wide flag. The Web Frontend toggle no longer reloads the page (`data-reload-on-save` removed from use); turning a module on refreshes the pinned buttons in place.
- `.users-bulkbar[hidden]` now hides; its `display: flex` kept the bar on screen after Clear.
- Settings → Modules appended "Email" to `ig_page_title` (default "Intergroup Email"), doubling the word in the Email Accounts row, its switch title and the Intergroup module description; they now say Email Accounts.
- `#relayFields` and `#smtpFields` were plain blocks inside the flex `.form`, so their fields had no gap; they are now flex columns inheriting the form's gap.

### Removed
- 181 superseded declarations in app.css (26 rules emptied): each never set an element's style on any of 89 screens in desktop, phone and dark against two databases, every class in its selector is used only in templates those runs loaded (and is not built in JS, Python or stored content), and the rule that beat it is a plain app.css rule applying at least as broadly. A same-moment A/B of computed styles, old and new stylesheet, showed no difference on any of those screens.
- 68 CSS declarations (50 in app.css, 18 in frontend.css) that a later rule with the identical selector, in the same @media / @container context, sets again or covers with a shorthand; 15 rules emptied by this went too.
- 374 CSS rules no page uses (372 in app.css, 2 in frontend.css; about 1,000 lines): rules whose every selector names a class that no template, script, Python module or stored content refers to, directly or by a built-up name. Shared rules lost only those selectors. Screenshots of 57 admin and public screens at desktop, phone and dark showed no change.
- The dashboard's Join the email list widget (`trusted-servants` in `DASHBOARD_WIDGET_KEYS`, its Customize toggle, `trusted_servants_subscribe` at `POST /email-list/subscribe`, and the `.ts-widget-*` rules). `User.dash_show_trusted_servants` stays, unused, so older databases and backups load.
- The unused `.zoom-cal` table and `.cal-slot`, `.cal-time`, `.cal-link` rules.
- The Zoom account add and edit modals and the `.zoom-accounts-*`, `.zoom-otp-widget`, `.zoom-otp-title` and `.notes-*` rules.
- The `.ts-page-wrap`, `.ts-page-toolbar`, `.ts-blast-form`, `.ts-blast-actions`, `.ts-aud-*` (outside the shared segmented-control lists), `#ts-add-modal` / `ts-edit-*` modal and `.rc-settings-grid` rules.
- The Intergroup Email edit modal and the `.intergroup-grid`, `.ig-email-list`, `.ig-setting*`, `.ig-webmail` and `.ig-learn` rules.
- `library_readings_bulk_categories` and `library_readings_bulk_delete`; the library page's add, edit, bulk-categories and library-edit modals; the Intergroup library search/sort/filter and old bulk-bar scripts in `app.js`; the `.ig-lib-*`, `.ig-cat-chip*`, `.lib-bulk-*` and `.lib-row-select` rules.
- `frontend_form_submissions_bulk_delete`, `frontend_form_submissions_bulk_archive` and `_submissions_redirect`; the submission modal, inline expand and their scripts; the `.contact-card*`, `.fe-submission-row*`, `.fe-subs-*`, `.fe-sub-modal*`, `.fe-sub-detail` card/hero/foot and `.fe-vis-roles` rules.
- The Email List and Recovery Contacts add and edit modals, the Recovery Contacts client-side sort/filter script, and the `.rc-tbl`, `.rc-badge-*`, `.rc-match-*`, `.rc-filter*`, `.rc-modal-*`, `.ts-blast-*` and `.ts-row-actions` rules.
- The Zoom Tech Training edit modal.
- The `.list-filters` filter row and `initAutoSubmitFilters` (`[data-auto-submit]`), unused once Stories and Blog moved their filters to the sidebar; the Search page's Search and Clear buttons.
- The meeting create / edit modal (`_meeting_modal.html`), its `marked` preview, `.fe-modal-save-bar`, `.public-alert-expiry*`, `.otp-toggle`, `.md-editor-input`, `.schedule-change-form-row` and the extended-content fieldset styles, and the zoom-account, location and library lookups the meetings list and meeting page made only for it.
- The story edit modal: `story_modal_close.html`, `_story_embed` / `_story_embed_kwargs` and every `embed=1` story redirect, the `story-modal-close` message listener and `story-edit-frame` handling in `app.js`, and the stories list's modal markup and styles.
- The blog editor's own featured-image picker (`blog-fi`, via `pbeOpenImageBrowser`) and sidebar card layout.
- `frontend_pages.html`, `frontend_popups.html` and `frontend_forms.html`, and the routes only they used: `frontend_pages_bulk`, `frontend_page_rename`, `frontend_popup_status`.
- The `/frontend/header-save`, `/frontend/header-template` and `/frontend/megamenu-template` routes, which nothing used.
- The unused `frontend/footers/recovery-blue.html` (not in `FOOTER_TEMPLATES`), the `frontend_footer_text` context value only it read, the `/frontend/footer-template` route and the footer page's own second save bar.
- The unused `frontend_form_submission_import_to_story` route and the `_default_*_form_blocks` / `_resolve_module_form_fields` helpers.
- The site index "Sort order" setting from the admin: no layout read it. Contact and Recovery Contacts page copy is no longer on Page templates (it is on their forms).
- The Neobrutal Light, Neobrutal Dark, Cyberpunk and Solarpunk admin themes: their `[data-theme]` tokens and rules in `app.css`, the `.theme-picker` swatches in Settings → Appearance and the setup wizard, and their unstyled-page guard backgrounds. Web Frontend themes are unaffected.
- The `.brand-version` badge from the sidebar footer and its rule in `app.css`; the version stays in the About modal.
- The sidebar `.brand` text (`.brand-title`, `.brand-sub`) and the unused `.brand-logo-lg`; the sidebar now shows `logo_tspro_about.svg` at 64px wide.
- The sidebar's Admin section: `_ADMIN_CATALOG` (Watchtower only, already hidden from the list) and `_DYNAMIC_SECTION_ITEMS` from `app/sidebar.py`. Every catalog item renders in Main, gated by `_is_visible` as before. `sidebar_order_json` no longer saves an `admin` list; a stored one is read as the tail of Main (`_main_order`) and a stored `admin` section key is ignored.

## [2.20.2] — 2026-09-30

### Changed

- The detail-page featured image (`.fe-event-detail-cover`, `.fe-event-time-cover`) uses the primary card shadow tokens (`--fe-card-primary-shadow`, `-hover-shadow` and their `-dark` pairs) in place of its own lg/xl recipe. The raw `--fe-color-card-{primary,secondary}-shadow` vars it alone used are no longer emitted.

## [2.20.1] — 2026-09-29

### Changed

- Settings rows put the switch first: `order: -1` on the switch (or its `.special-page-toggle-form`) in `.special-page-row`, `.special-page-subrow`, `.post-toggle-row`, `.fe-og-toggle-row`, `.cc-row` and `.fe-cache-row`, with the last three left-justified.

### Fixed

- `.form label { flex-direction: column }` outranked `.mode-toggle`, stacking and centering switches inside forms. A `.form label.mode-toggle` rule keeps every such switch on one left-aligned row, replacing the one-off Fellowships Index override.

## [2.20.0] — 2026-09-27

### Added

- **Password generator on Create User** (Settings → Users). Generate, a length picker (16 / 20 / 24 / 32), Show / Hide, Copy, a strength readout with the generated password's entropy, and a live checklist mirroring `validate_password_policy`, including the no-username / no-email rule; the field's custom validity blocks submit until it passes. `autocomplete="new-password"` so password managers offer to save it.

### Changed

- **`_generate_password` hardened.** Independent `secrets.choice` draws over a 70-character alphabet without look-alikes (`0 O 1 l I`), default length 20 (about 122 bits), clamped to 16 to 32, and whole-password rejection until `validate_password_policy` passes for the account, instead of one forced character per class plus a shuffle. `/users/generate-password` accepts `length`, `username` and `email` and returns `Cache-Control: no-store`. The Reset password modal passes the account's username and email.
- **Watchtower → Requests row actions use the shared `row_menu` dropdown.** Create User, Mark Handled / Reopen, Archive / Restore and Delete moved from inline buttons into one Actions menu, matching the other admin list tables. The IP column's Block / Unblock button is unchanged. Below 720px the table (`.wt-req-table`) stacks into labelled cards, with the status badge and Actions trigger on the first line and the trigger always visible, instead of scrolling sideways with Actions off-screen.
- **Watchtower → Requests roles stack one per line** (`.wt-req-roles`) at every width, so a request with several roles no longer makes the Roles column the widest in the table.
- **Watchtower tab strip swipes on phones.** Below 720px the tabs sit in one row inside a new `.wt-tabs-track` that scrolls sideways, instead of wrapping to three rows. The edges fade only where tabs are hidden past them (`topActionsSwipeFade` in app.js now also drives `.wt-tabs-track`), and the strip opens scrolled to the current tab.
- **Settings modal uses a sidebar.** The horizontal `.settings-tabs` strip is now a vertical `.settings-nav` with icons, grouped Account / Administration / About, and each pane has a `.settings-main-head` with the section title and close button. `.settings-tab[data-tab]` is kept, so deep links, search results and the users-prefill path work unchanged. Below 720px the nav and the pane are two screens that slide: picking a section adds `.settings-show-pane`, the back button removes it, and closing the modal resets to the list. The save bar now sits in the pane column.
- **About → Release notes shows the running X.Y line only.** New `load_release_notes_for_line()` in `app/about_docs.py` (Jinja global `app_release_notes_for_line`) keeps entries whose version shares `app_version`'s major.minor, falling back to every entry when the line has none. The summary row gains an "All release notes on GitHub" button linking to `RELEASE_NOTES.md` on main; the changelog below is unchanged.

### Removed

- **Changelog section in About.** The `<details class="about-changelog">` block, its CSS, `load_changelog()` / `_parse_changelog()` and the `app_changelog` Jinja global are gone, and the image no longer copies `CHANGELOG.md`. The file stays in the repo for the release tooling.

### Fixed

- **Boxed checkboxes stacked above their label inside forms.** `.form label` (a column flex) outranks `.check`, so every `label.check` inside a `.form` without its own override put the box, centered, above its text. `.form label.check` is now a row with the box top-aligned to the first line of text, and the 16 labels whose text was loose (bare text, or text plus a muted note) now wrap it in one `<span>`, so it wraps as a block beside the box.

## [2.19.10] — 2026-09-23

### Added

- **Dates on posts in search.** Announcements & events, stories, and blog posts show a right-aligned date in the ⌘K palette and on the full search page. Events show their event date (`Event May 26, 2026`); everything else shows when it was posted (`Posted Mar 1, 2026`).
- **Live side-by-side preview on the announcement / event Body** (same layout as the meeting description; stacks on narrow screens). The preview renders through the same `markdown_block` filter as the public page, so Markdown and inline HTML both show as visitors will see them. `{event_*}` tags resolve against the Starts / Ends fields as currently typed, and the preview refreshes when those fields change. `/markdown-preview` accepts `event_tokens=1` plus `event_start` / `event_end` for this.
- **Past-event warning on duplicated drafts.** A draft made with Duplicate (`Post.duplicated_from_id`, new column) now asks for confirmation before **Save draft** or **Publish** if its event has already ended, going by Ends, or Starts when Ends is blank. You can choose **Change the date**, which jumps to Starts, or save / publish anyway.
- **Edit a queued meeting schedule change.** Each scheduled change in the meeting modal now has **Edit**, which loads it back into the editor, alongside **Cancel**.

### Changed

- **Scheduled changes are staged in the meeting modal and saved by the modal's Save.** **Queue schedule change**, Edit, and Cancel update the list right away, with a "not saved yet" / "will be cancelled on save" badge, and show the save bar. Save commits everything in one pass: first the queued changes through the new `POST /meetings/<id>/schedule-changes/sync` (validated as one batch, all or nothing), then the meeting's own fields. Anything typed into the editor but never queued gets queued on Save instead of being dropped. Before this, queuing posted on its own and cleared the save bar, so other unsaved edits in the modal were silently skipped. Queued changes also didn't show up until the page was reloaded. The single-change `schedule-changes/new` and `…/delete` routes were removed.

### Fixed

- **Tabbed Markdown editors split into two columns.** A later side-by-side `.md-editor` rule (meeting description) was also applying to the library reading body's Write / Preview editor, splitting it into columns. Tabbed editors now show one pane at a time as intended.

## [2.19.9] — 2026-09-17

### Added

- **`app/charts.py` — chart geometry as a module.** Every Watchtower chart was previously its own hand-written SVG path built with arithmetic inside Jinja (`namespace()` accumulators, inline `'%.1f'|format` coordinate maths), which is why none of them carried an axis. `time_chart()` and `bar_chart()` take the roll-up rows `watchtower.py` already produces and return pure numbers: plot box, tick positions, label stride, per-series path `d` strings, and a `points` payload for the hover layer. Templates now render, they don't calculate.
- **`nice_axis(data_max, ticks=4)`** snaps an axis maximum to a readable step drawn from a 1/1.5/2/2.5/3/4/5/6/8/10 ladder × a power of ten — 28,855 → 32,000 in 8k steps. The ladder is deliberately finer than the usual 1/2/5, which would put a max of 480 on an 800 axis and waste 40% of the plot height. Steps are integers (these are counts); `compact()` formats ticks as 8k / 1.5M.
- **`templates/watchtower/_chart.html` — shared `line_chart` / `bar_chart` macros.** Labelled y-axis + hairline gridlines, x-axis ticks at a stride from `_x_label_stride()` (every day ≤10 points, monthly past 130), a horizontal unit caption, crosshair, and a `<details>` table-view twin. Both chart types emit the same `points` contract, so one hover implementation covers both.
- **Chart hover layer in `app.js`.** Crosshair + tooltip listing every series at the pointer; nearest-x lookup over the emitted point coordinates, so the pointer only has to be *closest* to a date, never land on a 2px line. Bars get a full-plot-height transparent hit rect per slot. Keyboard parity (←/→/Home/End/Escape) because the tooltip must never be the only route to a value. Tooltip content is inserted with `textContent` — labels originate in logged request data.
- **Table-view twin under every chart**, and a legend on the two-series visitor chart. Both are required relief: `#10b981` measures 2.47:1 against the card, under the 3:1 floor, so identity and value have to be reachable as text rather than colour alone.

### Changed

- **Watchtower 404s, Overview visitor traffic, and Overview failed logins** now render through the shared macros. The failed-login severity thresholds moved out of the template into a `color_fn` passed from the route. Hits and unique visitors share one y-axis — never a second scale.
- **Visitors tab gridlines are solid** (`.vm-grid-line`). A dashed rule reads as a projection or a threshold when it is only a ruler.
- **Dashboard sparkline keeps its form** but names its own range in `aria-label` and a `<title>`, so the trend isn't shape-only for a screen reader. It sits beside labelled stat tiles, so it isn't in the "no way to read a value" category the other charts were.

### Fixed

- **`preserveAspectRatio="none"` removed from the charts that carry text.** It scales x and y independently, stretching every glyph along with the plot — the reason these charts had to stay wordless in the first place. `.vm-chart`'s `max-height: 360px` went with it; with the aspect ratio locked, a cap letterboxes the plot on a wide monitor instead of shortening it.
- **`el.hidden = false` doesn't work on SVG elements.** `hidden` is an `HTMLElement` IDL property, so assigning it to an `SVGLineElement` sets a JS expando and leaves the attribute (and the UA `display: none`) in place. The crosshair and focus dots toggle the attribute directly.
- **Tooltip rode the top of the plot** and drifted into the card heading on tall cards. It now sits above the topmost series value at the crosshair and flips below the point when there isn't headroom, so it never leaves the card.

## [2.19.8] — 2026-09-16

### Added

- **Watchtower → 404s: "Top source IPs" panel.** Per-IP 404 leaderboard for the selected window, between the Top missing URLs / Top referrers pair and the Recent 404s table. `watchtower.top_404_ips(days, limit)` groups `NotFoundEvent` by `ip` for count / distinct-path count / first-seen / last-seen in one query, then batch-resolves active `IPBlock` rows, recent-login usernames (`recent_login_user_ips`) and each IP's most-hit path — no per-row queries. Rows with a NULL `ip` (pre-2.8.1 events, logged before the column existed) are excluded. Route passes `top_ips=wt.top_404_ips(days=window, limit=300)`; the list reuses the shared `wt-rank-list--expandable` contract (30 rows, "Show 30 more").
- **`scanning` chip at ≥10 distinct paths per IP.** The distinct-path count is what separates an automated probe from link rot — one address on one path is a stale bookmark, one address across a wordlist is recon. Amber, mixed toward `--text` so it stays legible on both panels.
- **Self-block guard (`templates/watchtower/_self_block_modal.html`).** The `_ip_block_gate` before_request in `create_app()` is unconditional — a blocked IP is 403'd ahead of routing with no exemption for signed-in admins — so banning your own address locks you out of TS Pro with no in-app recovery. New partial, included by `overview.html` / `access.html` / `requests.html` / `not_found.html`, contributing a confirmation modal plus a **capture-phase** `submit` listener matched on the form's action path (`…/watchtower/ban-ip`), not a marker class, so every current and future Block form is covered without opting in. Capture phase lets it pre-empt the 404s tab's own bubble-phase fetch handler; on confirm it injects `confirm_self=1`, sets `dataset.selfBlockConfirmed` and re-dispatches via `requestSubmit()` so the page's normal handler still runs. `window.confirm` is stubbed for that one synchronous dispatch to swallow the now-redundant native confirm those handlers raise.
- **`self_ip` in the 404s contexts + "your IP" row chips** on the Top source IPs panel, the Recent 404s table, and the lazily-fetched per-path IP fragment. Sourced from `_requester_ip()` (`request.remote_addr`, ProxyFix-corrected — the same value `_ip_block_gate` compares against, so the match is correct by construction).

### Changed

- **`watchtower_ban_ip` refuses to ban the requester's own IP** unless `confirm_self` is present. JSON callers get `409 {ok: false, self_ip: true}`; form posts get a flash + redirect. Single choke point, so it covers all six Block forms across the four tabs.
- **A confirmed self-block bypasses the `protect_known_users` guard.** That guard refuses to ban an IP a user signed in from within 30 days, to stop an admin locking out a real user. Your own IP is necessarily a recent-login IP, so leaving it armed made the confirmation unreachable. Gated on `ip == _requester_ip() and confirm_self` only.
- **Own-IP branch precedes the `trusted_user` branch** in all three 404s Block surfaces and renders a live button rather than the greyed protected one — same reason: the modal is a far more specific warning than the trusted-user tooltip, and greying it out would remove the choice entirely.

### Fixed

- **Ranked-list columns staggered row to row.** The action track was `auto`, and every `<li>` is its own grid, so the track sized to that row's own content: a "Blocked" chip (84 px) pushed the bar and count 17 px left of rows showing a "Block" button (67 px), and a "redirected" chip (147 px) did the same by 14 px against "Redirect" (133 px). Both tracks are now fixed (`90px` / `150px`). Costs the label column ~17 px in the common state, visible only on the narrower Top missing URLs card.
- **Sidebar Watchtower button one type-step small.** It inherited `--fs-xs` from the shared `.sidebar-quicknav-btn` rule while the Dashboard and Notifications buttons it stacks with are `--fs-sm`. Overridden on `.sidebar-quicknav-watchtower` only, matching the existing precedent that bumps that button's icon to 16px; the narrow Web/View pair keeps `--fs-xs`.

## [2.19.7] — 2026-09-16

### Fixed

- **Hairline seams through the Pattern tile background.** Each mask was one tile
  stamped out by `mask-repeat: repeat` at `w * scale` by `h * scale` — sizes that
  are almost always fractional (waves-11 at scale 2.5 is 66.375 x 62.5), so the
  tiles never landed on whole device pixels and the compositor's per-tile quads
  seamed wherever the rounding error accumulated. One visible line every N tiles,
  and N moved as the Scale knob changed the fractional part. Each layer is now a
  single full-size mask that tiles ITSELF through an SVG `<pattern>`
  (`mask-size: 100% 100%; mask-repeat: no-repeat`): one paint with a tiling
  shader, so there are no per-tile edges to seam. `scale` consequently moves out
  of the stylesheet and into the image's `patternTransform`, so
  `pattern_mask_layers()` takes it and the `scale` knob drops its `css_var`; the
  picker preview, trigger chips and hero-block preview pass it through. Side
  effect: the tiling grid was centred by `mask-position` and is now anchored at
  the mask box's corner, so an existing surface's pattern shifts phase once.
- **`waves-15` left a slack band once per tile.** Its two ribbons are the same
  wave stacked 9.6675 apart, but the tile was 30 tall — not a whole number of
  pitches — so every wrap opened a 20.335 gap where the others are 9.6675, which
  read as a break line between tiles. The tile is now cut to the motif's own
  pitch (2 x 9.6675) with the geometry that crosses the shorter boundary
  re-entering from the other side (`PATTERN_TILE_FIXES` / `wrap_y`, which travels
  to the picker through `/dynbg/patterns.json` so both renderers agree). Checking
  every motif whose layers are one shape at a uniform pitch, waves-15 was the
  only one of 330 whose tile didn't divide evenly; the other eight already did,
  and motifs built from different shapes have an uneven rhythm by design.

## [2.19.6] — 2026-09-16

### Fixed

- **Container blocks dropped every per-preset knob and the Freeze-movement
  flag.** Unlike the other surfaces, a container block doesn't hand the renderer
  its saved JSON — `_blocks.html` and `frontend/page.html` rebuild the config as
  a Jinja dict literal, and that literal never listed `knobs` or `animate`.
  `decode_config` reads both off the top level, so knobs arrived as `{}`: the
  pattern preset's `pattern` key came back `None`, `normalize_pattern(None)`
  resolved it to `'random'`, and the motif re-rolled on every request no matter
  which one the admin pinned. Scale, line weight, rotation, dot size / gap and
  motion speed fell back to the recipes' defaults for the same reason, and
  "Freeze movement" never applied. Both literals now carry `'animate'` and
  `'knobs'`, matching the twelve `frontend/*_list.html` builders that had them
  all along. Nothing to re-save — the values were stored correctly, only the
  render dropped them.

## [2.19.5] — 2026-09-16

### Added

- **Dynamic backgrounds: a per-mode "Shade lightness" limiter on the colour
  randomiser.** The generator rolled one mid-lightness band (0.45-0.65) for both
  modes, so a dark-mode column with "random colours" on came back as bright as
  the light one and the section stopped reading as dark. `random_colors()` now
  takes a lightness centre and draws from ±`RND_LIGHT_SPREAD` around it, and the
  new `rnd_light` mode key feeds it — defaulting to 55 in light mode (the band
  it always had) and 26 in dark. The picker exposes it as a slider in each
  mode's Randomize fieldset, governing the per-page-load shuffle and the "Roll
  colours" button alike. `random_color_seed()` splits the hue/saturation roll
  from the shading so both modes still share one roll: same hues, each in its
  own band.
- **…and the same slider dims a FIXED palette.** One `rnd_light` value per mode,
  rendered wherever it's the live control: in the Randomize fieldset while
  "Colours" is on (where it limits the generator), and again at the head of the
  Colours fieldset while it's off (where it lightens / darkens every filled slot
  together, and "Roll colours" draws its palette at that shade). The copy that isn't live
  greys out rather than vanishing, so the value stays readable but there's only
  ever one place to set it. The chip nudge is a lightness *shift* from the
  palette as last rolled or typed, not an absolute — a hand-mixed palette keeps
  its internal contrast and returning the slider returns the colours.
- **Dynamic backgrounds: the pattern motif has its own randomise toggle.**
  "Random each load" was entry #1 of a 330-option `<select>`, where a pinned
  motif and a shuffling one looked identical. The `pattern` knob now declares
  `random_value`, and the picker renders it the way colours and positions
  already are: a checkbox, the motif `<select>` it gates, and one button for the
  state you're in — **Shuffle sample** while randomising, **Roll** (pick one and
  keep it) while pinned. Turning the checkbox off pins whatever the preview was
  showing rather than snapping to the top of the list. Stored shape is
  unchanged (`knobs.pattern`, absent = random).

### Changed

- **The pattern preset's backdrop controls moved into the Colours fieldset.**
  "Background" (solid / linear gradient) and "Gradient direction" now sit
  directly under the Background and Gradient end colour chips they act on,
  instead of in the per-mode Pattern fieldset — choosing a gradient while the
  second colour it reads lived in a different fieldset made the pair impossible
  to set as one decision. The Pattern fieldset keeps the motif's Opacity. Stored
  shape is unchanged (`pat_bg` / `pat_bg_angle` on the mode block).
- **Every label in the dynbg picker folds its helper prose into a `chip()`
  tooltip.** The Options tab was labels + inputs + a line or three of grey prose
  each; it now reads as `Name ⓘ` + control, with the explanation one click away.
  Covers Freeze movement, both Randomize toggles, both Shade lightness sliders,
  Saturation / Brightness / Colour fill / Pastel wash, motif Opacity, Gradient
  direction, the overlay scope pair, and the per-slot Colours blurb (now a chip
  on that fieldset's legend — the JS still rewrites it per preset). The JS-built
  "Randomize pattern" row gets the same treatment via a new `makeChip()` that
  clones the template's info glyph. Button-adjacent notes ("Preview another of
  the palettes visitors will get") and slider scale hints ("0.1 = coarse · 2.0 =
  fine") stay inline — they annotate an action or an axis, not a heading.
- **"Roll colours" and "Shade lightness" lead the Colours fieldset.** Both were
  below six colour slots, where the two controls you reach for *before* mixing
  anything read as an afterthought you had to scroll past the chips to find.
- **The dynbg picker's preview and tab bar stay put while the panel scrolls.**
  The tab strip moved out of `.modal-body` to sit beside the preview band as a
  non-shrinking child of `.modal-panel`, so scrolling the preset grid no longer
  carries the Background / Options tabs off-screen.

## [2.19.4] — 2026-09-16

### Added

- **Hero particle layer takes a colour and an opacity, per theme.** `login_fx.js`
  painted `rgba(255,255,255,…)` in twelve places; those now resolve through an
  `ink(alpha)` helper fed by new `color` / `opacity` options, with `setInk()` /
  `setOpacity()` for live updates. Defaults (opaque white) are byte-identical to
  the previous output, so the login screen, its appearance preview and the
  footer's particle layer are unchanged. The hero block stores
  `particle_color` / `particle_color_dark` / `particle_opacity` /
  `particle_opacity_dark`; the public canvas carries them as data attributes and
  re-tints in place on theme toggle. Dark values fall back to light, so blocks
  saved before the split render unchanged.
- **`.fe-btn-blue` ("Blue (filled)") hero button style.** Rides the
  `.fe-btn-primary` light-mode rules (same selectors, not a copy) and overrides
  only dark mode, where it mutes toward slate —
  `color-mix(--fe-color-btn-primary-bg 55%, #475569)`, 70% on hover — instead of
  primary's near-black navy. Carries all three dark signals.
- **Dynamic backgrounds: kept layouts.** Each mode block accepts a `positions`
  dict alongside `randomize_positions`. `dynbg.normalize_positions()` filters it
  against `POSITION_VARS` and a strict length/angle value pattern, so a stored
  layout can't inject arbitrary CSS into an inline style;
  `resolve_positions_css()` stamps it for any mode that isn't randomising,
  filtered to the active preset's var family. The picker gains "Roll positions"
  / "Reset layout" beside the Positions toggle, and "Roll colours" inside the
  Colours fieldset.
- **Hero subheading renders Markdown + inline HTML** via the existing
  `markdown_inline` filter (nh3-sanitised). The element moved from `<p>` to
  `<div>` so block-level markdown nests legally; frontend.css keeps block
  children on the hero's rhythm. The modal previews it through the vendored
  `marked`.
- **Shared design-token picker exposes `window.tspDesignTokenPicker`**
  (`scan` / `refresh`) plus a `tsp:design-tokens-refresh` event, for screens
  that set colour-input values programmatically.
- **`window.BlockEditor` exposes `iconCatalog` / `iconPaths`**, so the hero
  modal renders real button icons instead of a `[name]` placeholder.

### Changed

- **Dynbg randomise panel refactored to one action per toggle.** The single
  "Shuffle preview" button re-rolled the sample palette, the sample layout AND
  the pattern motif, and reseeded the fixed colour slots — so shuffling to see a
  layout silently discarded a hand-picked palette. Split into
  `shuffleSamplePalette()` / `shuffleSampleLayout()` / `rollColors()`, each
  wired to a button under its own checkbox. The Positions row keeps its place in
  both states; only the button inside it swaps.
- **Unticking "random colours" no longer overwrites populated colour slots** —
  it seeds from the sample only when the slots are empty.
- **Hero particle controls regrouped** into `.hero-part-mode` Light / Dark
  columns (same treatment as the dynbg modal's split); the Size field greys out,
  disables and explains itself for effects listed in `data-nosize-effects`
  (`waves`).
- **Hero preview contain-fits its content.** `.fe-hero-inner` gets a
  JS-computed `scale()` (down only) recomputed on every sync, via
  ResizeObserver on the content and frame, and on `document.fonts.ready` — the
  admin shell fetches Fraunces lazily, so first paint could land in the wider
  Georgia fallback and bake a wrong height into the fit.

### Fixed

- **Hero preview wrapped the heading earlier than the live page.** The admin
  override pinned `.fe-hero-inner` to 820px; the public box is sized by
  `.frontend-body .fe-container` (1400px max) and shrink-to-fits to 829.2px as a
  flex item, leaving the heading 679px — a one-line fit with nothing to spare.
  The override now sets no width at all and only prevents flex shrink.
- **`.fe-btn-green` / `.fe-btn-yellow` had no dark variant under a forced-dark
  hero or a forced-dark site** — their dark cluster keyed only on
  `html[data-theme="dark"]`, so they kept light-mode colours in the hero modal's
  Dark preview while the primary button beside them darkened.
- **Native colour inputs drew a square swatch inside a rounded chip**, so every
  rounded colour control in the admin read as a broken outline. One base rule
  now rounds `::-webkit-color-swatch` / `::-moz-color-swatch` to the chip's own
  radius and drops the UA border.
- **Colour chips stacked under the token picker didn't share an edge** with the
  picker's injected controls (its inline-layout left margins pushed each row
  right) and a page-level input padding squeezed the swatch into a thin bar.
- **Token badge / hex caption went stale** when a modal populated its colour
  inputs in code (no `input` event) — the hero modal now calls the picker's
  refresh after populating. Both also gained contextual tooltips naming the
  control and distinguishing "matches a token" from "bound to a token".
- **Dashboard widget empty states mixed two sizes in one card**; the eight
  `<p class="muted">` states in `index.html` now carry `smaller`, and the Access
  Requests card's titles take the widget-title size inside a `.dash-widget`.
- **Settings/toggle row labels truncated instead of wrapping**
  (`.u-name` inherits nowrap + ellipsis from the sidebar user chip), which ate
  the tail of "Auto-hide app sidebar in Web Frontend" and its help chip in a
  narrow column.
- **The last boxed row in a `.list` lost its bottom border** —
  `.list li:last-child { border-bottom: none }` outranks `.special-page-row`'s
  own four-sided border.
- **"Show tagline in hero" looked like a dead switch** when the Tagline field is
  empty; the toggle now says so.
- **`.hero-typo-color-row` bottom-aligned its columns**, staggering a pair when
  only one carried a token badge.

## [2.19.3] — 2026-09-15

### Changed

- **The admin type scale steps up ~5%, anchored on a 0.9rem base.** Ten values
  in `:root` and nothing else: `--fs-3xs` 0.575rem, `--fs-2xs` 0.65, `--fs-xs`
  0.75, `--fs-sm` 0.825, `--fs-base` 0.9 (was 0.85), `--fs-md` 0.95, `--fs-lg`
  1.05, `--fs-xl` 1.3, `--fs-2xl` 1.7, `--fs-3xl` 2.1. Steps were re-rounded to
  clean rem values rather than multiplied through, so each moved 4–7% and the
  ratios between them hold. Every `font-size` in the admin already resolved to a
  token, so no rule outside the `:root` block changed.

## [2.19.2] — 2026-09-15

### Changed

- **Admin typography runs off a ten-step scale.** `app.css` carried 64 distinct
  `font-size` values across 708 declarations (12.4 / 12.48 / 12.8 / 13 / 13.12 /
  13.4 / 13.6px all coexisting). Every numeric size in the admin stylesheet and
  in the 19 admin templates that carry inline `<style>` blocks now resolves to
  one of ten `--fs-*` tokens declared in `:root`: `3xs` 8.8px, `2xs` 10px, `xs`
  11.2px (`.smaller`), `sm` 12.4px (buttons), `base` 13.6px (body, inputs,
  table cells, nav), `md` 14.4px (card/widget titles), `lg` 16px (app title,
  section headings), `xl` 20px, `2xl` 25.6px, `3xl` 32px. Sizes snapped to the
  nearest step by ratio; the largest shift was ~11%. Two decorative glyphs (a
  2.4rem drag affordance, a 100px file-picker hit target) and all `em`-based
  sizes keep literal values. Net effect is a step down in size overall from
  pre-2.19.2 — the base was 1rem, it is now 0.85rem.
- **`.btn` and its contextual overrides use `--fs-sm`**, one step below body
  text, across the base component, topbar top-actions (and the `select` paired
  with them), modal buttons rendered from a `top_actions` block, the frontend /
  footer save bars, the template picker, the nav mega-link delete form, tour
  actions and the two upload `label.btn` rules. `.btn-sm` stays at `--fs-2xs`;
  the oversized login and Zoom guide CTAs keep their own sizes.

### Fixed

- **Dashboard widget empty states no longer mix two sizes in one card.** The
  eight `<p class="muted">` empty states in `index.html` inherited the body size
  while their neighbours (Locked Accounts, Forms, Currently online) spelled out
  `smaller`; they now all carry `smaller`. The Access Requests card's `.ar-title`
  / `.locked-accounts-title` take the widget-title size when rendered inside a
  `.dash-widget`, matching every other widget head.
- **Settings/toggle row labels wrap instead of truncating.** `.u-name` inherits
  `white-space: nowrap` + ellipsis from the fixed-width sidebar user chip; in a
  narrow column (the Web Frontend Status widget below ~1030px) that silently ate
  the tail of "Auto-hide app sidebar in Web Frontend" *and* the help chip riding
  at the end of the label. `.special-page-info .u-name` now wraps.
- **The last boxed row in a `.list` keeps its bottom border.** `.list
  li:last-child { border-bottom: none }` outranks `.special-page-row`'s own
  four-sided `border`, erasing the bottom edge of the final card — visible on
  the Web Frontend Status widget's auto-hide toggle.
- **The Status widget's two toggle cards have room between them.** Spacing moved
  from a 4px bottom margin on each row to a 12px flex `gap` on the list, so the
  last card stays flush with the divider below it.

## [2.19.1] — 2026-09-15

### Fixed

- **Staging sync no longer reports a healthy peer as "Unreachable".** The Web
  Frontend dashboard's sync widget pings the peer on every page load, and a
  single dropped DNS query — routine for a containerised install resolving
  through Docker's embedded resolver once the record's TTL lapses — was enough
  to paint the pairing as unreachable until the admin re-tested by hand in
  Settings → Data. Outbound sync requests (ping / pull / push) now retry once
  when the first attempt never reached the peer, i.e. a temporary name
  resolution failure or a refused connection; a definitively unknown host
  (a typo in the peer URL) still fails immediately, and TLS errors are never
  retried. A failed lookup now says so instead of blaming reachability, the
  raw network error is logged for diagnosis, the widget states the reason
  inline rather than hiding it in a tooltip, and its status pill is clickable
  to re-check. Sync requests also identify themselves with a proper
  `trusted-servants-pro/<version>` user agent, which CDN/WAF-fronted peers are
  less likely to challenge.

## [2.19.0] — 2026-09-15

### Added

- **Dynamic backgrounds are now configured per mode.** The picker's Options tab
  is a Light | Dark split: each mode owns its palette (six slots), its
  random-colours / random-positions toggles, its tone (saturation, brightness,
  colour fill) and its texture overlay. Rendering goes through `-light` /
  `-dark` CSS-var swaps, so a surface follows the visitor's theme with no
  per-preset CSS. Config moves to `{modes: {light: {…}, dark: {…}}}`; flat
  pre-split configs expand on decode. The live preview splits the same way,
  with a per-mode "Shuffle preview" that seeds the colour chips from the sample
  palette when random colours is off.
- **New "Pattern tile" preset** — 330 seamless SVG patterns vendored from
  Pattern Monster (MIT; licence text and a reproducible importer included),
  rendered as per-layer CSS masks so multi-colour tiles take their inks from
  the palette. Grouped motif select, scale / line weight / rotation knobs, and
  a per-mode opacity + solid-or-gradient backdrop. The catalogue is served
  lazily from `/dynbg/patterns.json`.
- **Colour fill slider** paints the soft recipes' base with the palette, so a
  surface can dial out the page's white / black entirely, and a **speed knob**
  for aurora blobs (proportional `cq`-unit drift, so it reads at hero scale).
- **Classic recipes, for moving an existing site over on its own schedule.**
  The rework changes how the soft presets render — it pulled their hard-coded
  pale layer opacities out (they were what kept every palette washed out and
  made the new tone sliders no-ops) and retired `aurora-bands`. The old CSS
  lives on verbatim as its own catalog entries: `aurora-blobs-classic`,
  `mesh-gradient-classic`, and `aurora-bands` under its original key.
  - **Surfaces configured before the rework resolve to them automatically.**
    Configs written since carry a version stamp (`v`, or `bg_dynbg_v` on the
    per-template leaves and block data, which store discrete keys rather than
    one blob). `dynbg.render_key()` reads it: a selection carrying neither the
    stamp nor a per-mode block can only have been made against the old
    recipes, so it renders the `-classic` twin. One call in
    `frontend/_dynbg_apply.html` covers every public surface; one in the
    picker macro keeps the admin chip, the picker's selected card and the page
    in agreement. Migrating is then deliberate: the resolved key is what the
    hidden input posts, so the first save through the picker writes the choice
    down explicitly and stamps the version.
  - **`pastel_light` is restored** as `pastelize()` plus a per-mode `pastel`
    tone knob — the classic opacities alone don't reproduce the old look,
    because the wash softened the palette itself. A legacy config's saved
    strength decodes into its light mode, and the classic presets show a
    "Pastel wash" slider carrying that value rather than leaving it as
    invisible state.
- **The utility bar folds its side items into an overflow popover when the row
  won't fit.** The bar is a `1fr auto 1fr` grid whose sides are wrapping flex
  rows, so each side's min-content width is only its widest pill — a long
  live-meeting name grew the centre column until the remaining pills overflowed
  their own column and collided with the message. A fit pass measures the row
  (behind a transient `is-measuring` class that puts every column at
  max-content) and folds whole items into a per-side `⋯` popover until it fits:
  innermost-first, always from the currently wider side, skipping items already
  collapsed to a single icon. The requirement is `2 × max(left, right) +
  centre`, not the plain sum, because the `1fr` sides split what the centre
  leaves. Last resort is an ellipsis on the meeting name. Every pass restarts
  from the expanded row, so items return on resize or when the meeting ends.
  Mobile is untouched — the swipe strip already handles it.

### Changed

- **~470 verbose admin subheadings collapsed into click-to-open info chips**
  across 70 templates, via new shared `chip` / `hrow` macros in
  `_help_chip.html` that emit the markup the topbar heading help already used.
  Empty states, live status lines, interpolated data rows and radio/preset
  cards whose description is what you read to make the choice were left inline.
  The Settings modal's Modules and Data panes keep their descriptions inline
  too (all 31) — there, the blurb is what tells you what a module or data
  operation is.
- **Auto-archive is event-owned in the Announcements & Events editor.** Tagging
  a post as an Event locks the toggle on, shows the archive moment computed
  from the event's end date (recomputed live), and clears the hand-set
  announcement deadline on save, so the date on screen is the only one that can
  fire.
- **The yellow save bar POSTs through fetch** instead of submitting, so a
  routine save no longer costs the admin their scroll position; `post_save`
  answers `X-Requested-With: fetch` with JSON the page reconciles in place.
- **The save bar docks to an open modal**, pinning to the panel's lower-left
  corner rather than sitting in the subnav column behind the backdrop.
  Positioned by writing coordinates from the panel's rect — not by reparenting
  — so the existing save handler, leave animation and Save Draft / Publish
  augmentation keep working on the same element.
- **The editor reopens the modal you were in after a reload**, by replaying the
  original trigger click with real coordinates (a bare `.click()` reads as a
  card-header click and collapses the card).
- Topbar action buttons run at 13px to match the save bar's, block-edit modal
  panels keep their 14px radius on the scrollbar side via `clip-path`, and the
  Web Frontend subnav narrows 248px → 198px, giving the content column 50px
  back.
- **Dotted grid and Diagonal lines moved below the picker's divider** and are
  marked "Retiring" — Pattern tile covers the same ground with a far wider
  motif library. Nothing changes for a surface already on either: same keys,
  caps and knobs, rendered as before.
- The picker's preset grid is split in two (current presets, then the
  kept-for-continuity ones) with `auto-fit` tracks, so a short row's cards
  stretch across the full width instead of stranding empty tracks on the right.

### Fixed

- **Saved dynamic-background config was being truncated in the markup — and
  wiped on the next save.** `|tojson` returns markup that escapes `<`, `>`, `&`
  and `'` for a `<script>` body but deliberately leaves `"` alone, and being
  safe it bypasses autoescaping too. In a double-quoted attribute the value
  ended at the JSON's first quote, so every trigger rendered
  `data-dynbg-modes="{"` and posted a bare `{` in its hidden input. Both that
  and the footer's sinewave-wave input are `forceescape`d now.
- **Every dynamic-background preview chip painted as an empty box.** The
  thumbnail centred itself with negative margins, but a margin percentage
  resolves against the containing block's *width* on both axes — so
  `margin-top: calc(-50% / 0.18)` pulled the recipe up by half the chip's width
  and landed it above a chip that clips its overflow. Centring is
  `translate(-50%, -50%)` now.
- **Server-rendered trigger chips are hydrated on load.** The Jinja macro can't
  do palette maths or resolve a motif, so a chip showed brand defaults — or
  nothing at all with a randomised palette — until the picker was opened once.
  `paintTrigger` is split out of `applyToTrigger` and run over every trigger at
  `DOMContentLoaded`, without touching inputs or firing change events.
- The trigger's status line read `_mb.intensity`, a key that no longer exists,
  so every chip printed a bare "% intensity" with no number.
- **The Templates page ran each card's help text into its title.** Collapsing
  admin help into info chips moved the blurb inside the `<h2>` as the chip's
  tooltip body, and the index builder reads its row titles with
  `h2.textContent` — which doesn't care that the tooltip is visually hidden. The
  whole paragraph came back glued to the title in the heading's own weight and
  size, in the row name and the modal title, while the blurb row vanished with
  its old selector. The heading is read from a clone with `.heading-help`
  stripped, and the blurb comes from the chip's tooltip.
- `form.action` returned a `<button>`, not the URL — `HTMLFormElement` is
  `[LegacyOverrideBuiltIns]` and the top-of-page `name="action"` buttons shadow
  the property.
- The featured-image preview only rendered one of its two states, so an AJAX
  clear had no placeholder to reveal; both are always present now with `hidden`
  picking between them.
- The floating "Add block" palette drops beneath any open modal instead of
  floating crisp and clickable over the dialog.
- Web Frontend → Header → Utility bar: item rows are a fixed two-column form
  instead of a five-across strip that wrapped raggedly; "Open in new tab" is a
  plain inline checkbox again (it had been picking up the row's
  `input { width: 100% }` rule and the `.check` pill chrome); the remove ✕ stays
  top-right at every width.
- The frontend admin save bar is anchored to the frontend subnav column by id
  rather than inheriting the main sidebar's width, which spilled 50px into the
  content column.
- Hints inside `.form label` were blockified onto their own line by the column
  flex direction; `.field-label-row` puts them back beside the label.
- Recovery Contacts hides the Pending review card when nothing is waiting.

## [2.18.10] — 2026-09-14

### Added

- **Libraries can be archived.** New `Library.archived_at` (NULL = active),
  mirroring `Meeting.archived_at`, with `library_archive` / `library_unarchive`
  routes gated to admins like library delete already is. Archiving hides the
  library without touching its items or its meeting associations, so restoring
  puts it back exactly where it was.
  - The Libraries list gains **Active / Archived** tabs in the toolbar, with a
    count on the Archived tab. The tab pair only appears once something has
    been archived, so the toolbar doesn't carry a permanently empty tab, and
    `show` is deliberately not persisted in a cookie — Archived is somewhere
    you visit on purpose, and a sticky one would strand you on an empty list
    after restoring the last archived library.
  - Archive / Restore sit in the row's Actions menu and on the library's own
    detail page, which also shows an "Archived" chip beside its title.
  - **Archived libraries drop off the public side**, the same way archived
    meetings do: the Literature Library page, the Site Index, and public
    search. Without that last one a search result would link to a section
    that no longer renders.
  - `_migrate_sqlite` gains the matching `archived_at` column so existing
    installs pick it up on boot (this project has no Alembic).

### Fixed

- **The sidebar no longer jumps back to the top on every page load.**
  `#sidebar-nav` is its own scroll container and every admin navigation is a
  full page load, so anyone working in a section near the bottom had to
  re-scroll after each click. The offset is kept per tab in `sessionStorage`
  and restored before paint, clamped to the new page's nav height. The
  live-badge poller re-renders the nav in place (`innerHTML = html`), which
  resets `scrollTop` just as hard, so that path preserves it across the swap.
- **The Forms sidebar links stopped dumping you in an empty Pending review
  tab.** "Announcements/Events Form" and "Story Submission Form" forced
  `?show=pending`, so they opened an empty list whenever nothing was awaiting
  review — and did it inconsistently, since the same two pages reached from
  the Admin sub-group opened on Active. They now land on the default tab like
  every other link. The pending count still shows as the sidebar badge, and
  the Pending review tab itself turns amber while it has items, so it's
  findable without hijacking every visit.
- **The File Browser's row rule no longer breaks under the actions column.**
  `.row-actions` sets `display: flex`, and when that lands on the `<td>`
  itself the cell drops out of the table's row-height contract: it sized to
  its own content (52px against its siblings' 61px), so its bottom border sat
  above theirs and the line under each row read as stepped. Table cells stay
  `table-cell` now and lay their contents out inline. Same trap the
  `users-actions` CSS has a comment warning about.
- **Stories with a live post showed a blank Status column.** The cell only
  had chips for pending / draft / archived / featured, so the most common
  state — published — rendered nothing at all. It gets a "Published" chip.

### Changed

- **Actions menus extended to the remaining lists.** Custom Forms, Libraries
  (table view) and Meetings (table view). Libraries and Meetings had no row
  actions at all before — reaching Edit, Archive or Delete meant opening the
  record first. Both menus mirror the permission gates their detail pages
  already apply, so the menu can't offer something the target route would
  refuse. Meetings' Edit links to the detail page, where the edit modal lives
  (`meeting_edit` is POST-only). The Custom Forms enable/disable switch stays
  inline — it's live state the admin scans down the column, not an action.

- **Every admin table's row buttons now sit behind the shared Actions
  menu.** The dropdown built for the Web Frontend Pages list is now the
  pattern everywhere: 13 more tables converted, so a row reads as data with
  one trigger at its end instead of a strip of three-to-five buttons.
  Announcements & Events, Blog, Stories, Popups, Redirects, Navigation, File
  Browser, Locations, Zoom Accounts, Recovery Contacts, Email List, Users.
  Each item keeps its original wiring — `form=` references, nested
  single-purpose forms, confirm dialogs, modal triggers and JS hooks are
  unchanged; only the wrapper and classes moved.
  - The picker view of the File Browser keeps its inline Preview / Select
    buttons — those are the primary choice in a file-picker modal, not row
    admin.
  - Fixed a latent bug the move exposed: the `[data-copy-url]` handler set
    `btn.textContent` for its "Copied!" flash, which inside a menu item would
    have deleted the icon and label permanently (the restore only put text
    back). It now swaps an inner `<span>` when there is one and falls back to
    the button otherwise, so plain text copy buttons behave exactly as before.
  - Stories' "Download attachment" asked for a `paperclip` icon that isn't in
    the catalogue, so it had been silently rendering no icon at all; it uses
    `download` now.

- **Every row-level delete control in the admin now uses the same red trash
  button.** Row deletes were split three ways — a text "Delete", an `x` icon,
  or a trash icon — sometimes within one screen. All of them now match the
  Recovery Contacts pattern: `btn btn-sm btn-danger`, icon-only
  `icon('trash')`, with a `title` naming what's being removed (the tooltip
  also supplies the accessible name, since the button has no text). 24 controls
  across 19 templates: blog posts / categories, contact messages, nav items and
  links, mega-menu columns and blocks, popups, redirects (both tables), library
  files, locations, officers, fellowships, media (grid and list), meeting-modal
  files, posts, stories, users, Zoom accounts, backup targets, sidebar order.
  - Both "you don't have permission" disabled twins (library detail, media)
    were switched too, so they still mirror their enabled siblings.
  - Deliberately left alone: bulk-action toolbar buttons ("Delete selected"),
    which need a text label; full-size deletes on a record's own editor page;
    the icon-picker "Remove icon" controls; repeater-row and gallery-item
    removes inside editor forms, which discard an unsaved input row rather
    than a stored record; and the Stories list's **Reject** button, which is a
    distinct action from Delete and sits beside it.

## [2.18.9] — 2026-09-14

### Changed

- **WeasyPrint 69.0 → 70.0.** The PDF engine behind the printable meeting
  list, the recovery-contacts contact sheet, and reading PDFs. Every
  transitive pin already satisfied 70.0's floors (`pydyf>=0.11`,
  `tinyhtml5>=2.0.0b1`, `tinycss2>=1.5`, `cssselect2>=0.8`, `fonttools>=4.59.2`,
  `Pillow>=9.1`), so `weasyprint` is the only line that moved.
  - Verified against 69.0 output: `/printlist.pdf` and `/contactlist.pdf`
    render the same page counts with byte-identical extracted text;
    `/contactlist.pdf` is pixel-identical. `/printlist.pdf` differs in 0.19%
    of pixels, all of it sub-pixel glyph shaping inside the day-header pills
    — same strings, same positions. Its ~6% smaller file is compression, not
    dropped content.

## [2.18.8] — 2026-09-14

### Changed

- **Admin list tables stopped overflowing on narrow viewports.** The Pages
  list forced the document to ~1476px wide and dragged a horizontal scrollbar
  onto every viewport below that, down to the 720px breakpoint. Root cause: a
  nowrap flex row's min-content width is the SUM of its buttons, and a table
  cell can never render narrower than its min-content — six row actions put a
  ~1135px floor under the table.
  - **Row actions collapse into an Actions dropdown** (`templates/_row_menu.html`,
    a reusable `{% call row_menu() %}` macro + `initRowMenus` in `app.js`). The
    panel is `position: fixed` and placed on open, so the card's overflow can't
    clip it; it flips above the trigger near the viewport bottom, closes on
    Escape with focus restored, and follows scroll.
  - **The trigger is revealed on row hover**, with three fallbacks so it isn't
    stranded for non-mouse users: `:focus-within`, `.is-open`, and
    `@media (hover: none)` for touch. It fades with `opacity`, not `display`,
    so the column never changes width and rows don't jump under the pointer.
  - **Phone layout** turns each Pages row into a three-line card — title, slug,
    then status chip and date on one line — with Actions on the right. The
    generic `.card .tbl { overflow-x: auto }` rule otherwise made the table its
    own scroll container and pushed Actions off the right edge.
  - **Web Frontend subnav now collapses at 1000px, not 900px.** Between those
    it claimed 280px the viewport didn't have. Benefits every Web Frontend page.
  - **Layout column is hidden below 1200px** on the Pages list — it renders
    "Standard" for every row since the wiki template was retired.
  - Shared fixes: `.row-actions` and `.top-actions` wrap, `.view-controls`
    wraps (it was one ~490px unbreakable child overflowing the Posts and
    Announcements headers), long tokens in `<code>`/mailto cells break instead
    of setting a floor, and chips are `nowrap` so they never split mid-word.
  - **Locations**: the Officers and Fellowships tables are grids of text
    inputs, and a bare `<input>` carries a ~211px intrinsic min-content width —
    four of them put a ~1060px floor under the table. They're fluid now, and
    both tables stack into labelled cards on phones with the remove button
    bottom-aligned to the first field via a row grid (not absolute
    positioning, which had it floating level with the field's label). One
    shared `--stack-field-h` makes inputs and button the same height, which is
    also what stops iOS zooming in on focus.
  - The Fellowships remove control is now the same `x` icon button the
    Officers table and the rest of the admin use, instead of a text "Delete".
  - The current-homepage row no longer gets a background tint; the Homepage
    chip already says it.

### Added

- **Rename a page from the Pages list.** Changing a page's name previously
  meant opening the editor and scrolling past the layout, structure and
  Unplaced-blocks cards to reach Page settings → Title. Each row in Web
  Frontend → Pages now carries a **Rename** action opening a small modal with
  Title + URL slug, posting to a new `frontend_page_rename` route. Renames are
  recorded in the page's revision history under a violet "Renamed" chip.
  - **Moving the slug offers a 301.** When the slug actually changes, the
    modal surfaces a pre-ticked "Redirect the old URL to the new one", which
    mints a `UrlRedirect` row — the same table Structure → Redirects manages
    and the `before_request` hook matches, so old inbound links keep working.
    The offer is suppressed for the homepage, which is served at `/` and whose
    slug therefore isn't a public URL.
  - **Renaming back reclaims the slug.** A redirect whose source is the page's
    *new* path would shadow the page outright (the redirect hook runs before
    routing), so any such row is dropped on rename. Without this, renaming
    A→B→A would leave the page unreachable at `/A`.
  - **A pending draft follows the rename.** `draft_json` carries its own
    `title`/`slug`; left alone, publishing a stashed draft would silently
    revert the rename. The snapshot is patched to match.

- **List block items are drag-reorderable in the Web Frontend page editor.**
  A List block's rows previously offered only add and remove — changing the
  order meant retyping every item. Each row in the BlockEditor modal now
  carries a `grip-vertical` handle wired to SortableJS (the same library and
  handle idiom the section / block / footer-column sorters already use), and a
  drop splices the moved entry into its new slot in `data.items`, marking the
  page dirty. Applies anywhere the BlockEditor mounts: Pages, Popups, and the
  Zoom-tech content editor.
  - The per-row `oninput` / remove handlers no longer close over the loop
    counter. A drag rearranges the DOM without a re-render, so those closures
    went stale the moment a row moved — typing in a dragged row would have
    written to the slot it occupied *before* the drag, and × would have
    deleted the wrong item. Both now resolve the index from the row's live
    position in the container.

## [2.18.7] — 2026-09-01

### Fixed

- **Card styles columns overflowed the card in the Web Frontend design
  editor.** A grid item's automatic minimum size is its content's min-content
  width, and a `<select>`'s min-content is its widest `<option>` — the
  transition presets (`normal · 200ms cubic-bezier(0.2, 0.8, 0.2, 1)`) measure
  ~364px, which put a 436px floor under each `.fe-card-style-col`. The
  `1fr 1fr` tracks therefore refused to shrink: the pair stayed 890px wide
  inside a card only ~700px across, and the Secondary column spilled past its
  right edge (the Primary column overflowed identically, hidden behind its
  neighbour). Reproduced from 1280px down to 920px, and again below ~470px in
  single-column mode. `.fe-design-field-control select` already carried
  `min-width: 0`, but that only governs flex shrinking *inside* the tile —
  nothing let the grid track itself shrink. Fixes, all in `app.css`:
  - `min-width: 0` on `.fe-card-style-col`, plus the same guard on
    `.fe-btn-style-col` — structurally identical and one long preset away from
    the same failure, though not currently triggered.
  - `min-width: 0` on `.fe-design-field` and `max-width: 100%` on its
    select / text / number controls, so nothing inside a tile can re-impose an
    intrinsic width.
  - `padding-right: 62px` on a mirror tile's title. The absolutely-positioned
    "Synced" badge sits over the top-right corner; once the columns could
    actually get narrow, wrapped titles ran underneath it.
  - Two-column → one-column breakpoint raised 900px → 1100px. The old value was
    written to keep field tiles readable but was never exercised — below 1100px
    the tracks were overflowing rather than shrinking, so the ~250px columns it
    would have produced never appeared.

## [2.18.6] — 2026-09-01

### Added

- **"Submit an announcement or event" now reachable from the events list and
  every post detail page, not just the announcements list.** The Submit pill
  introduced on the announcements omni bar was the only entry point to the
  submission form outside the nav, so a visitor reading an event page had no
  way to find it. One resolver now feeds every surface:
  `frontend._submission_link(site)` returns the admin's custom URL
  (`SiteSetting.frontend_announcements_list_submit_url`), else the built-in
  submission form while `submission_form_enabled` is on, else `""` — which is
  each surface's signal to render nothing. The announcements list's own inline
  copy of that logic was replaced by the call. No new columns, no migration.
  - **Events list, all five layouts.** `events_list/omni.html` grows a Submit
    pill beside the Archive pill, plus the `fe-events-omni-scrollwrap` shell and
    scroll-hint JS the announcements bar already had, so both pills swipe in
    from the right under 600px. The four layouts with no omni bar
    (`cards` / `calendar` / `timeline` / `magazine`) include a new
    `events_list/_submit_pill.html` under their heading; it reuses the omni
    Archive/Submit pill classes so the button reads identically everywhere.
    `events_list()` passes `list_submit_url`.
  - **Announcement / event / archive detail pages.** New
    `events/_submit_cta.html`, included by all four `EVENT_TEMPLATES` partials
    (`classic` / `poster` / `minimal` / `timeline`) *below* the detail card grid
    so it reads as a footer band rather than another panel of the post's own
    content. Because those partials are shared, the one include covers
    `event_detail`, `announcement_detail`, and `archive_detail`, which each pass
    `submit_url`. Styled as a dashed outline over the page background — no fill,
    no elevation, no hover lift — with the secondary (`fe-btn-ghost`) button, so
    it stays visibly subordinate to the post's filled `.fe-event-detail-card`s.
  - The admin help text under **Templates → Announcements list → Submit button**
    now states that the one URL drives all three surfaces and that they hide
    together when it resolves empty.

### Changed

- **The public-site live dot moved from the sidebar's Web button to the View
  button.** The green pulsing dot reports `site.frontend_enabled`, and View is
  the button that opens the public site — so the state and the thing it opens
  are now the same control. The state text moved with it into View's tooltip.
  One fallback kept: a non-privileged user with the public site off gets no View
  button at all, so in that single case the dot stays on the Web indicator
  rather than vanishing. Dot styling is unchanged.

## [2.18.5] — 2026-08-11

### Added

- **Per-post public visibility, as its own axis.** New `Post.public_visibility`
  column (`auto` / `public` / `private`; added to `_migrate_sqlite`, existing
  rows take `auto` and behave exactly as before). `auto` follows the lifecycle,
  `public` keeps a post on the public site even as a draft or scheduled ahead,
  `private` takes it off entirely — no lists, no detail page, no images, no
  search index. Pending-review submissions are never public under any of the
  three. Enforcement is centralized rather than per-surface:
  `frontend._post_live_clause()` grew from "scheduled-post gate" into the
  complete public gate (pending + private + forced-public + draft + schedule),
  and since it was already chained onto every public `Post.query`, the fourteen
  now-redundant `is_draft` / `is_pending_review` filters across `frontend.py`,
  `search.py`, and `blocks.py` came out — which is also what makes the
  forced-public state hold on every surface instead of one. `is_archived` is
  deliberately *not* in the clause: archiving decides where a post is filed, not
  whether the public may see it, so lists that want only live posts keep
  filtering it themselves. `Post.is_publicly_visible` is the Python-side twin,
  used where a row is already in hand. Admin surface: a **Public visibility**
  picker in the post editor, an **Always public** / **Hidden** chip in the editor
  header and the Announcements & Events list, `View on Frontend` now offered on a
  forced-public draft, and `post_duplicate` resets the copy to `auto` so a
  duplicate can't inherit its way onto the public site.
- **Portrait featured images render whole on the announcement / event / archive
  detail page.** `thumbnails.image_dimensions()` reads an upload's pixel size
  from the image header only (no pixel decode), honors EXIF orientation, and
  caches on `(filename, mtime, size)`; the `image_shape` Jinja global wraps it.
  `frontend/events/classic.html` stamps the image's own ratio as an inline
  `aspect-ratio` and an `is-portrait` class when it's taller than wide, so a
  movie-poster-shaped flyer keeps its top and bottom instead of losing them to
  the fixed 4:3 frame. Landscape and near-square art (0.95 tolerance) are
  untouched. CSS adds a 720px height guard, `object-fit: contain` as the backstop
  for extreme ratios, and a 340px width cap on the single-column mobile hero. The
  `timeline` layout already sized covers naturally; `poster` is a background-image
  hero by design and `minimal` has no cover.

### Fixed

- **Archived posts' featured images 404'd for every logged-out visitor.**
  `routes._public_image_visible()` treated `is_archived` as "not public" for all
  content types, but an archived *post* keeps a public page at `/archive/<slug>`
  — so every archived announcement and event rendered a broken featured image to
  anyone not signed in. Rows publishing their own `is_publicly_visible` rule
  (Post) are now asked directly, so the image routes always agree with what the
  public site renders. Stories and blog posts have no public archive and keep the
  previous rule. Side effect of routing through the same rule: a *scheduled*
  post's image is now gated too, where before it was fetchable ahead of its
  publish date.
- **Fresh-install boot race between the two gunicorn workers.** On an empty DB
  both workers run `create_app` concurrently. `db.create_all()` reflects the DB
  then issues `CREATE TABLE` per missing table, so the loser could have its
  reflection go stale mid-run and abort on "table already exists" with only part
  of the schema built — and that error was swallowed, letting the worker carry on
  into `_migrate_sqlite` and the seeders against a half-built DB. `create_all()`
  now retries (three attempts); re-reflecting creates whatever is still missing
  and a repeat loss is a no-op. `_migrate_sqlite` is hardened for the same
  window: `PRAGMA table_info` on a not-yet-created table returns no rows, which
  used to read as "column absent" and drive an `ALTER TABLE` into "no such
  table", killing the worker. An empty PRAGMA now means "not my table to
  migrate", and "no such table" joins "duplicate column" as a tolerated race
  error.

## [2.18.4] — 2026-08-11

### Fixed

- **Scheduled posts leaked past `published_at` on four public surfaces.** Every
  public `Post.query` is supposed to chain `_post_live_clause()`; three files
  never did. `blocks.py::filtered_events` — which feeds the homepage Upcoming
  Events block and the per-page events blocks — decided "upcoming" purely from
  `event_starts_at`, so a post scheduled a month out but dated sooner appeared
  immediately. A post tagged both announcement *and* event exposed this: the
  announcement side was gated, the event side was not.
- **Same gap in the public search index, with a content leak.**
  `search.py::_events_source`, `_announcements_source`, and `_archive_source`
  omitted the clause. `build_search_index()` feeds `/api/search-index`, an
  unauthenticated JSON endpoint whose rows carry each post's title, summary, and
  body text — so a scheduled post disclosed its content, not merely its
  existence, ahead of publication.
- **Pending visitor submissions were in the public search index.**
  `_events_source` also omitted `is_pending_review`, so a post submitted through
  the public form appeared in site search before any admin decision.
- `_post_live_clause()` now accepts an optional `site` so callers already holding
  the `SiteSetting` row skip a redundant lookup; the no-arg form is unchanged and
  the eight existing call sites in `frontend.py` were already correct. Its
  docstring now states that *every* public `Post` query needs it — the omission
  is invisible until someone actually schedules a post, which is why it survived.

### Security

- **cryptography 49.0.0 → 50.0.0** (PYSEC-2026-3552), flagged by the weekly
  `pip-audit --strict` workflow. No API changes: Fernet (`app/crypto.py`,
  `app/backup.py`) and PBKDF2HMAC + AES-GCM (`app/bundle_crypto.py`) were
  exercised on 50.0.0, `pip check` is clean with `paramiko==5.0.0`, and the key
  derivation is untouched so existing encrypted credentials and backup bundles
  still decrypt.

## [2.18.3] — 2026-08-10

### Added

- **Click-to-reveal shortening for IPv6 in Watchtower.** New `app/ipfmt.py`
  exposes `ip_display()` as a Jinja global: it compresses an address to RFC 5952
  form and, past a 24-character threshold, elides the middle hextets keeping two
  on each side (`2001:db8…370:7334`). A full IPv6 is up to 45 characters, so
  rendering one verbatim in the `nowrap` IP cells widened the tables until the
  page scrolled sideways. The shared `watchtower/_ip_cell.html` macro emits a
  `<button>` carrying both forms, toggled by a delegated listener in `app.js`;
  `_ulog_event.html` imports the macro itself because `routes.py` renders that
  partial standalone for the activity-log pagination API. Applied to all ten IP
  renders across Requests, Access, 404s, the per-path IP panel, Overview, and the
  activity feed. IPv4, short IPv6, and unparseable values (proxy chains,
  `unknown`) render unchanged; IPv4-mapped addresses keep their dotted tail
  rather than Python's canonical hextet form. Blocklist lookups, ban forms, and
  confirm dialogs continue to use the raw stored string.
- **"Use address" generator for the event Google Maps field.** Builds
  `https://www.google.com/maps/search/?api=1&query=<address>` — byte-for-byte the
  URL `frontend/events/*.html` already synthesises when `google_maps_url` is
  empty. No geocoding API (no key, no per-deploy config), so the button cannot
  validate the address; it echoes the query it used. Newlines in the address
  textarea collapse to comma-separated parts, and `encodeURIComponent` keeps the
  result free of the whitespace `sanitize_url` rejects.

### Changed

- **Auto-archive behaviour documented in the post editor.** The Event details
  card gained a note covering the midnight-next-day cutoff, the
  `event_ends_at` → `event_starts_at` fallback, the never-archives case when both
  are blank, and the drafts exemption. The announcement auto-archive panel now
  describes its off state, and both cards reveal a cross-reference clause when a
  post is tagged Announcement *and* Event, since `_auto_archive_events()`
  evaluates both arms and whichever fires first wins.
- Event-tag picker relabelled to "Insert dynamic date & time tags".

### Fixed

- **Watchtower → Requests no longer scrolls the page sideways.** Beyond the IPv6
  contribution, the eight-column table plus its three-button action cell exceeded
  the content area beside the sidebar even with all-IPv4 rows (1085px into 971px).
  Wrapped in `.wt-tbl-scroll`, matching the existing `.users-tbl-scroll`
  treatment, so the overflow scrolls inside the card.

## [2.18.2] — 2026-08-01

Mobile admin UI pass. All changes are scoped to `@media (max-width: 720px)`
except the topbar scroll mask, which is inert on wider viewports because the
strip does not overflow there. No schema, config, or behavioural change.

### Changed

- **Admin modals go full-bleed below 720px.** `100vw` × `100dvh`, zero margin,
  square corners, reclaiming the ~2rem gutter the desktop `calc(100vw - 2rem)`
  panel width reserved. The inner form grows to fill the now full-height panel
  (`flex: 1 1 auto; min-height: 0`), so a short modal's footer button row lands
  at the bottom edge rather than floating mid-screen.
- **Fellowships Index (Settings → Global) stacks as labelled cards** instead of
  scrolling horizontally. The Virtual toggle is left-aligned with the rest of the
  row, and the remove control is relabelled "Delete".
- **Settings → Modules rows stack vertically** — info, Access picker, and toggle
  — fixing a column layout that crushed descriptions to one word per line and
  wrapped the subrow card off-screen.
- **Watchtower → Access tables stack as labelled cards**: login sessions,
  suspicious IPs, and the IP blocklist. Driven by the `data-label` attributes on
  each `<td>`, surfaced through `::before` in the stacked layout.

### Added

- **Scroll-driven edge fade on the topbar action strip** as a "more to swipe"
  affordance. A `ResizeObserver` plus scroll listener sets `--swipe-fade-l` /
  `--swipe-fade-r`, so each edge fades only while content is actually hidden past
  it and clears once that end is reached.

## [2.18.1] — 2026-07-31

### Fixed

- **Real visitor IPs are captured again behind Cloudflare.** 2.18.0 flipped `TSP_TRUST_CF_HEADER` to opt-in (default off). On the common Cloudflare-in-front topology that silently regressed IP capture: with `CF-Connecting-IP` no longer honored, `ProxyFix` landed on the Cloudflare edge IP (`172.64.0.0/13`, e.g. `172.71.x.x`), so every visitor was recorded under the same shared address — breaking per-IP login lockout, Watchtower IP bans, and the password-reset / contact-relay rate limiters. The header is now trusted **by default** again (disable with `TSP_TRUST_CF_HEADER=0`). This does **not** reopen the H3 vulnerability: the 2.18.0 edge-IP verification is retained, so `CF-Connecting-IP` is only honored when the post-`ProxyFix` peer is a published Cloudflare edge IP — a forged header on a non-Cloudflare deploy is still ignored. Deployments that set `TSP_TRUST_CF_HEADER=1` as a workaround can keep it; it's now redundant.

## [2.18.0] — 2026-07-31

Security-hardening release. A full audit (see `docs/SECURITY_AUDIT.md`) drove
five phases of fixes across the whole codebase; the highlights below are grouped
by theme. No database migration is required. One small non-security change rides
along: a per-edge fade on the events omni-bar scroller (continuation of the
2.17.6 swipe-hint polish).

### Security

- **Stored-XSS surfaces closed.** Media uploads are extension-blocklisted and served with `Content-Disposition`/CSP so an uploaded `.html`/`.svg` can't run as script; anonymous event/contact URL fields (`zoom_url`, `google_maps_url`, `website_url`) and every editor-authored URL column (blocks, nav, footers, CTAs, headers, megamenus, meetings, events, archives) now render through a `safe_url` filter that rejects `javascript:`/`data:` schemes.
- **Parser-based SVG sanitizer.** `_sanitize_svg` now parses the XML and prunes on the decoded tree — `script`/`foreignObject`/`iframe`/`embed`/`object` subtrees, every `on*` handler, and any attribute whose decoded value carries a `javascript:`/`vbscript:`/`data:text/html` scheme (defeating the char-reference-encoded bypass). DOCTYPE/ENTITY documents are refused (XML-bomb guard). A response-level CSP (`default-src 'none'`) backs every inline-served SVG.
- **Proxy-header trust is opt-in.** `CF-Connecting-IP` / `X-Forwarded-For` are no longer trusted by default, so a client can't rotate a spoofed source IP to defeat login lockout, MFA limits, or Watchtower bans. Admin accounts are now subject to the same per-username lockout budget as everyone else.
- **Credential-endpoint gating.** The `/zoom-accounts` management page, per-account reveal, and `meetings/<id>.json` are gated appropriately; the meeting-detail host-password and OTP-code surfaces remain available to every signed-in role (site policy: viewers host meetings) but are no longer exposed to anonymous requests.
- **Enforced admin 2FA.** Admin accounts require TOTP — the setup wizard can't be skipped by an admin, the requirement can't be toggled off while the account is an admin (Users tab, edit modal, and self-service disable all refuse), and promotion to admin sets it. Non-debug first-boot seeds get `mfa_required`.
- **Rate limiting.** Password-reset requests (per-IP + per-identifier) and the Recovery-Contacts contact relay (per-IP hourly + per-listing daily) are now throttled via the shared `login_failure` table; `remote_restore_chunk` now honours the restore limiter.
- **SSRF hardening.** The WordPress importer routes every fetch through `safe_get` (http(s) only, public-address-only, per-hop redirect re-validation with auth dropped cross-host, 25 MB image cap, allowlisted on-disk extensions); `TSP_IMPORTER_ALLOW_PRIVATE=1` re-enables LAN imports. WeasyPrint PDF generation uses a locked URL fetcher (only `data:` and our own `/pub` files) and escapes the interpolated title.
- **IMAP fail-closed.** OTP retrieval aborts instead of sending credentials in cleartext when STARTTLS fails on a plaintext connection.
- **Streaming uploads.** `_save_upload` streams to disk in 1 MiB chunks (atomic rename) instead of buffering multi-GB payloads in RAM; anonymous story attachments now take a document/image/audio allowlist and a 200 MB per-file cap.
- **Open redirects closed.** Central `_safe_return_url` helper for Watchtower `return_url` targets; logout `next` rejects backslash smuggling; `file_view`/`reading_view` external hops pass through the URL scheme guard.
- **Data-exposure fixes.** CSV exports (form submissions, visitor metrics) neutralise spreadsheet formula injection; pending/draft/archived post, story, and blog images 404 for anonymous visitors; Recovery-Contacts confirmation tokens are stored hashed; an unmatched Recovery-Contacts update now enters the moderation queue instead of self-publishing.
- **Remote restore / export.** Remote restore accepts only end-to-end-encrypted archives (bearer token alone can no longer replace TS Pro); `/settings/export` is POST-only.
- **Hygiene.** `users_create` enforces the password policy; login verifies against a dummy hash on unknown usernames to remove the timing oracle; `zoom.key` is created `O_EXCL` mode 0600; blog category colours are hex-validated; the utility-bar tooltip is entity-escaped before attribute interpolation.

### Changed

- **Dependencies bumped to current releases** — Flask 3.1.3, Werkzeug 3.1.8, cryptography 49, Pillow 12.3, WeasyPrint 69, paramiko 5.0, requests 2.34.2, and the rest. `pip-audit --strict` now reports no known vulnerabilities (was 45 CVEs across 10 packages). paramiko 4.0 dropped DSA, so the SFTP backend looks up `DSSKey` defensively.
- **HTML sanitizer migrated bleach → nh3.** bleach reached end-of-life; all five sanitizing filters now use `nh3.clean` with the same allowlists (and, as a bonus, strip `<script>`/`<style>` contents and stamp `rel="noopener noreferrer"` on links).
- **CSP tightened** with `worker-src 'none'` and `manifest-src 'self'`. (`script-src-attr 'none'` and script nonces remain deferred pending removal of inline event handlers.)
- **Shipped `docker-compose.yml` is safe by default** — the `admin/admin` seed and `TSP_DEBUG=1` are no longer hardcoded; both come from `.env` (see the new `.env.example`), so a naive production bring-up hits the first-boot password guard instead of shipping a known default.
- **Session lifetime is configurable** via `TSP_SESSION_DAYS` (default unchanged at 180).

### Added

- `.github/workflows/pip-audit.yml` — runs `pip-audit --strict` on requirements changes, weekly, and on demand.

## [2.17.6] — 2026-07-29

### Added

- **Mobile swipe hints on the utility bar.** The top strip gets the same pulsing chevrons as the announcements omni bar — at half the pulse speed (2.8s) and sized for the slim bar — pinned to the bar's outer edges, clear of every button and text item. Direction-aware: right/left/both depending on where more content sits, including live-meeting mode (where they flip dark against the yellow and frame the LIVE badge). Content approaching an active edge fades out under a per-edge CSS mask so wide items slide under the chevron elegantly instead of colliding.

### Changed

- **Omni-bar swipe hints restyled.** The chevrons lost their circular chip background (now bare, slightly larger glyphs) and moved into dedicated 24px side gutters outside the scroller, so the left chevron no longer collides with pill text at the far scroll position.
- **Pill icons restored on mobile.** A legacy `display: none` under 600px was stripping the icons from the omni-bar pills (Cards, GSR Summary, Archive, Submit — and the events-page tabs); removed, so the icons render on mobile again.

### Fixed

- **Omni-bar pill shadows no longer clip on mobile.** The horizontal scroll container also clips vertically, slicing off the pills' drop shadows; the bar now pads its clip box (margins compensated) so shadows paint fully with unchanged spacing.

## [2.17.5] — 2026-07-29

### Added

- **"Submit" pill on the public announcements list.** The /announcements omni bar gains a Submit pill to the right of the Archive pill (same capsule styling) that takes visitors to the submission form to add an announcement or event. A new **Templates → Announcements list → Submit button** setting overrides the URL; left blank it links to the built-in submission form (slug-aware) and the pill hides automatically while that form is disabled, so the default can never 404. New `SiteSetting.frontend_announcements_list_submit_url` column with matching `_migrate_sqlite` entry.
- **Mobile swipe hints on the announcements omni bar.** Under 600px the bar scrolls horizontally with Archive + Submit parked off-screen; a pulsing right chevron now overlays the bar's edge to cue the swipe, flipping to a pulsing left chevron once the pills are in view (cueing the swipe back to the Cards / GSR Summary tabs). Scroll-position-driven, non-interactive (swipes pass through), hidden on desktop, and static under `prefers-reduced-motion`.

## [2.17.4] — 2026-07-29

### Fixed

- **Approving a visitor-submitted announcement/event no longer schedules it hours into the future.** Submissions store a UTC creation timestamp while the posts system uses site-local naive datetimes, so the editor's "Posted on / schedule for" field fell back to a value 4–5 hours ahead — and clicking Post saved it back, leaving the post invisibly "scheduled" until that time elapsed. The editor now prefills the field with the current site-local time when opening a pending submission (type over it to deliberately schedule), and the quick "Approve & publish" action stamps `published_at` with site-local now when it's unset or in the future, so approved submissions go live immediately with a correct "Posted on" line.

## [2.17.3] — 2026-07-28

### Fixed

- **Icon picker selections now commit on the page builder, popup editor, and Fonts & Icons pages.** The shared picker is deferred-commit (clicking a cell only highlights it; the footer Save button writes the selection back), but these three pages embedded a stale pre-2.9 copy of the modal footer with the Save/Remove buttons `hidden` — so a highlighted icon was silently discarded when the modal closed. Most visibly, this made hero-block CTA button icons impossible to set.

### Added

- **Per-button hover colours on hero CTA buttons.** Each button's Advanced section gains "Hover background" and "Hover text colour" pickers (primary style, alongside the existing background/text overrides). They ride new `--fe-btn-hover-bg` / `--fe-btn-hover-text` inline CSS vars; left blank, the existing darkened-mix hover fallback is unchanged. In dark mode the chosen hover colour seeds the same auto-darkening recipe the resting colour already uses.
- **"Green (filled)" hero button style preset** — `#24d366` background with white text, hovering slightly darker (`#1fb357`). Dark mode follows the yellow preset's pattern: dimmed to `#1fb357` at rest, `#1a984a` on hover.

## [2.17.0] — 2026-07-21

### Added

- **Auto-updating event date/time tags in a Post's GSR Summary and Body.** New `app/event_tokens.py` resolves `{event_*}` tags (single braces, case-insensitive) against `Post.event_starts_at` / `event_ends_at`: `datetime`, `datetime_short`, `full`, `date`, `date_short`, `date_numeric`, `time`, `time_short`, `weekday`, `weekday_short`, `month`, `month_short`, `month_num`, `day`, `day_ordinal`, `year` — each also available as `{event_end_…}` — plus `{event_range}`, `{event_time_range}`, `{event_time_range_short}`. An end equal to the start is treated as no end (the editor pins a blank Ends to Starts), a tag with no source datetime resolves to empty string, and an unrecognised `{event_…}` word is left verbatim so typos stay visible.
- **Tag palette in the announcement/event editor** (`templates/_event_tag_palette.html`): a collapsed `<details>` panel under the Content card whose chips insert at the caret of the last-focused Content textarea. Examples render server-side from `event_tokens.catalog()` and refresh from the new `main.post_event_tag_preview` JSON route (debounced on the Starts/Ends inputs), so formatting rules are never duplicated in JS.
- **Save-time warning** when a post carries tags but has no `event_starts_at` — they'd otherwise render as blank text publicly.

### Changed

- **`Post.summary` / `Post.body` are now hybrid properties that expand tags on read**; the mapped columns moved to `Post._summary` / `Post._body` (`db.Column("summary"/"body", …)`, so the SQLite schema and `_migrate_sqlite` are untouched). Every existing renderer — lists, cards, event/announcement detail templates, the GSR sheet, OG/link previews, ICS + calendar JSON, notification emails, and the Python-side search blobs — picks up resolved text for free. The hybrid `expression` returns the raw column, so query filters (`ilike`, `contains`, ordering, bulk updates) and constructor kwargs behave exactly as before.
- **`Post.summary_raw` / `Post.body_raw`** expose the authored text; the edit form and the Duplicate action read these so tags survive a round trip instead of being flattened into literal dates.

## [2.16.9] — 2026-07-16

### Changed

- **In Settings → Data, the per-target "Manage" button next to a configured off-site backup now opens that target's edit modal directly** (connection, schedule, encryption), instead of the general "Manage backups" list. The row button carries a `data-modal-src` pointing at `backups_edit` for its target — reusing the existing `openModal` per-trigger override — so the separate "Manage backups" button still opens the full list, and each target's edit view has a "← Back to backups" link.

## [2.16.8] — 2026-07-16

### Changed

- **Off-site backup temp files now stage in a dedicated `<DATA_DIR>/temp` subdir instead of the data-volume root, and orphans are auto-reclaimed.** The export archive (`tsp-export-*`), its VACUUM'd DB copy, and the encryption ciphertext (`tsp-e2ee-*` for TS Pro Backup, `*.enc` for passphrase targets) are all written under `/data/temp` and deleted after a successful upload — as before. New: a startup + pre-run **orphan sweep** removes any of those temp files left behind by an interrupted run (container restart mid-deploy, OOM, or a crash during a slow chunked upload), which previously accumulated on disk indefinitely. The sweep is scoped to `/data/temp`, matches only the two backup temp prefixes, and skips anything newer than 1 hour, so an in-flight backup and every live data file (`tsp.db`, `zoom.key`, `uploads/`, daily `backups/` snapshots) are never touched. `TSP_TMP_DIR` still overrides the scratch location wholesale.

## [2.16.7] — 2026-07-16

### Changed

- **The "Powered by Trusted Servants Pro" footer in notification emails now links to [gettspro.com](https://gettspro.com).** Each footer element (the "Powered by" label, the logo, and the "Trusted Servants Pro" wordmark) is wrapped in its own anchor — email clients can't wrap a table row in a single link — with inline color and `text-decoration:none` so the footer looks identical but is now clickable. Applies to both `email/branded.html` and `email/form_submission.html`.

## [2.16.6] — 2026-07-04

### Changed

- **Rebranded from Viibeware to Hyprlab, and moved the project to the `hyprlab` GitHub and Docker Hub accounts.** The published image is now `hyprlab/tspro` (was `viibeware/trusted-servants-pro`); the source repo is now `github.com/hyprlab/trusted-servants-pro`. Updated across `README.md`, `install.sh`, `uninstall.sh`, `docker-compose.deploy.yml`, and the changelog/release-notes links to the companion `hyprlab/tspro-relay` and `hyprlab/tspro-backup` images.
- **The "Built by" credit in Settings → About and the login footer now read Hyprlab**, using the new `icon_hyprlab.png` mark (the old `viibeware.svg` and its CSS-mask treatment are removed — the login-footer logo is now a plain image). Added a **gettspro.com** link under the About credit. Copyright line updated to © Hyprlab.

## [2.16.5] — 2026-06-28

### Fixed

- **The header logo now actually appears at the top of emails (was falling back to text).**
  The header logo is an SVG, which email clients can't render, so it needs a `.png` twin.
  The gate that decided whether to show the logo only emitted its URL when the twin
  *already existed on disk*, and the on-demand rasterizer lived in the image route — which
  never runs unless that URL is emitted. Result: on any install whose logo predated the
  auto-twin-on-upload (i.e. no twin on disk), every email showed the site name as text.
  `_email_logo_png_ready` now rasterizes the SVG→PNG twin on the spot when it's missing,
  then emits the logo URL, falling back to text only when no raster can be produced.

## [2.16.4] — 2026-06-27

### Fixed

- **Admin password resets now send a password-reset email, not a new-account welcome.**
  The reset action reused `_send_welcome_email`, so the recipient got an "An account has
  been created for you / Welcome aboard" message that read as a brand-new account. The
  helper now takes a `reason` (`created` vs `reset`); the reset path frames the email as
  a password reset — subject `Your … password has been reset`, header `Password reset`,
  and an intro noting an administrator reset the password — while the credential/role
  content stays identical.
- **The reset confirmation shows as two separate toasts.** The "Reset & send email"
  success previously bundled both notices into one flash; it now emits two separate
  flashes (`Password reset for X.` and `Password reset email sent to Y.`) so they render
  as distinct toasts.

### Changed

- **Admin reset-password modal copy** now says "a password reset email will be sent"
  (was "the welcome email will be re-sent"), matching the email the recipient receives.

## [2.16.3] — 2026-06-27

### Fixed

- **Logos in HTML emails now render in Thunderbird (and other CORP-respecting
  clients).** Every response carried `Cross-Origin-Resource-Policy: same-origin`,
  which Gecko-based mail clients honor — so the logo images were blocked when loaded
  into the non-same-origin context of a rendered email, even with remote content
  allowed and the images returning a clean `200 image/png`. The public asset responses
  that `imgcache` already owns (static + image endpoints) now send
  `Cross-Origin-Resource-Policy: cross-origin` so they're embeddable in email; every
  non-asset response keeps the strict `same-origin` default, so page security is
  unchanged. (The `?v=` cache-bust token was never the cause.)

### Changed

- **Email logo URLs build from the canonical `site_url` instead of the request host.**
  `_email_asset_url`/`_email_tspro_logo_url` route both the bundled TSP logo and the
  uploaded site logo through the admin-configured `site_url`, so they resolve to the
  public domain even for admin-triggered or background sends whose request host could
  be an internal/Docker hostname a mail client can't reach.

## [2.16.2] — 2026-06-27

### Added

- **Creating a user straight from an access request now closes the request out
  automatically.** The Create User button on Watchtower → Requests forwards the
  request id (`access_request_id`) through the prefilled Settings → Users form; on
  successful creation `users_create` marks that request handled and archived (logging
  `access_request.archive`). It's a silent no-op for ordinary user creation and for
  missing/already-archived rows.
- **The Requests page drops the row live, no refresh.** After the create, the reloaded
  Users iframe `postMessage`s the parent (`tsp:access-request-archived`); the Requests
  page removes the matching row, adjusts the Active/Archived tab counts, and swaps in
  the empty state if the list runs out. Tab counts are now always-rendered spans so JS
  can update them.

### Fixed

- **The Users tab no longer hides the Edit/Delete buttons behind a horizontal
  overflow.** With every column present the users table can be wider than the Settings
  modal on smaller laptops, pushing the right-most actions column off the edge where it
  got clipped. The Edit/Delete buttons now stack in a narrow hugging column on desktop,
  and the table sits in a horizontal-scroll wrapper so nothing is ever clipped out of
  reach. On mobile the actions stay side-by-side in the card layout.

### Changed

- **The Settings modal is a touch wider on desktop (1180px → 1280px)** so dense panes
  like the Users table fit without horizontal scrolling. It still shrinks to fit
  narrower viewports.

## [2.16.1] — 2026-06-21

### Fixed

- **The yellow save bar no longer overflows when its button changes to "Saving…".**
  The save-bar button can't shrink and several bars pin/fix their width the instant
  Save is clicked, so swapping the label to the wider "Saving…" spilled the button out
  of the rounded bar. The shared `.fe-save-bar-btn` now reserves `min-width` for its
  widest label ("Save" → "Saving…" → "Saved"), so the bar is sized for it up front —
  no overflow and no width jiggle. Applies to every save bar (meeting modal, Settings,
  frontend editor, Users, etc.).

## [2.16.0] — 2026-06-21

### Added

- **Google Meet and Microsoft Teams alongside Zoom on meetings.** Each meeting can
  now carry up to three video platforms. Every platform has an enable toggle in the
  meeting editor; when a toggle is off, its fields collapse to a single toggle row
  and the platform renders nowhere (backend detail page or any frontend theme).
  Disabling keeps the stored link/ID/passcode so re-enabling restores them. New
  `Meeting` columns (`zoom_enabled`, `gmeet_*`, `teams_*`) with matching
  `_migrate_sqlite` entries; `zoom_enabled` defaults on so existing online meetings
  are unchanged. A `Meeting.conferencing_platforms` property drives identical
  rendering across the backend detail page, the shared meeting-list card (all
  layouts), and all four detail themes (classic, minimal, card_stack, magazine).
- **IP tracking on access requests + one-click IP blocking.** Each access request now
  records the submitter's IP (best-effort, via the same Cloudflare-aware helper the
  contact form uses; new `access_request.ip_address` column). Watchtower → Requests
  shows the IP per row with a **Block IP** / **Unblock** control wired to the existing
  IP blocklist. The block sends `protect_known_users`, so it won't lock out an IP a
  signed-in user recently used (pointing the admin to Watchtower → Access to override).

### Changed

- **Backend meeting detail page: External links card now sits directly under
  Libraries** (template-local reorder; the global `FILE_CATEGORIES` order — and the
  frontend/upload forms that depend on it — are unchanged).
- **Conferencing card accents on the backend detail page.** Google Meet gets a green
  left border, Microsoft Teams a purple (`#8157f6`) one, distinct from Zoom's.
- **The Teams join button reads "Join Teams"** on the frontend (the card heading still
  shows the full "Microsoft Teams").

## [2.15.13] — 2026-06-15

### Added

- **Per-row archive and delete buttons on the submission inbox.** Each row now has
  archive (or restore, on the Archived tab) and delete buttons right in the list —
  always visible alongside View — so a single submission can be filed or removed
  without opening it or using the bulk bar. They're inline POST forms targeting the
  existing endpoints; delete still confirms first.

## [2.15.12] — 2026-06-15

### Changed

- **The "View" button is always visible on a submission row**, even while the card
  is collapsed — moved from inside the expandable panel into the row header (next to
  the expand chevron), so the full record is one click away without expanding first.
  Collapses to an icon-only button on narrow screens.

## [2.15.11] — 2026-06-15

### Changed

- **"View Submission" now opens a modal** instead of navigating to the detail page.
  The popup is styled like the detail record: a sticky header (submitter name +
  close), a scrollable email-style body, and a sticky footer with Archive/Restore +
  Delete. Closes via the ✕, the backdrop, or Escape. Opening it marks the submission
  seen and updates the sidebar count chip live (preserving the behaviour the
  detail-page view had).

## [2.15.10] — 2026-06-15

### Added

- **Open Graph / link previews for custom form pages.** A custom form's public page
  now emits OG + Twitter tags — `og:title` from the form title, `og:description` from
  the form description, and `og:image` from a per-form preview image (a new upload in
  the form editor's **Link preview (Open Graph)** card). When no per-form image is
  set, it falls back to the site-wide frontend OG image.

### Changed

- **Submission rows expand/collapse with a smooth animation** instead of snapping
  open, using a CSS grid-rows height transition (respects reduced-motion).

## [2.15.9] — 2026-06-15

### Added

- **Expand a submission inline from the inbox.** Each row in a form's submission
  inbox now expands on click to show the full record in the same email/detail style
  (labelled fields, checkbox/radio options as check pills, clickable email/phone,
  file download links) without leaving the list. Each expanded row has a **View
  Submission** button through to the full detail page. The field rendering is now a
  shared partial, so the inline view and the detail page stay identical.

## [2.15.8] — 2026-06-15

### Added

- **"View on frontend" link on the form backend page.** A form's submissions inbox
  now has a button that opens that form's live public page in a new tab (shown when
  the form is enabled), available to admins and granted non-admin managers alike.

### Fixed

- **Collapsed sidebar sections no longer flash open on navigation.** Their collapsed
  state is now applied before the sidebar paints (via the same pre-paint head script
  that sets the theme), so a section you collapsed stays collapsed across page loads
  instead of briefly expanding and snapping shut.

## [2.15.7] — 2026-06-15

### Added

- **Submissions now have a "seen" state.** Opening a submission's detail view marks
  it seen, which clears it from the form's "new" count chip (sidebar **and** the
  dashboard Forms widget) and removes its entry from the Notifications Center. "New"
  now means un-archived **and** un-seen, so the count reads like an unread inbox.
- **Click a notification to clear it.** Clicking a notification in the Notifications
  Center now dismisses it (dropping the sidebar bell count) before navigating to its
  target. Cmd/Ctrl/Shift-click (open in a new tab) clears it without hijacking the
  navigation.
- **"Your Access" documents per-form submission access.** The Settings → Your Access
  permission matrix has a new row — *Manage submissions for a form an admin grants
  your role* — shown as a "granted per-form" marker for Editor / Intergroup Member /
  Viewer, with a footnote. The role-capability bullets (dashboard card + welcome
  email) gained matching lines.

### Fixed

- **The form pages no longer collapse the main sidebar.** The submission-inbox and
  custom-form pages share the Web Frontend's ``main.frontend_*`` endpoint prefix,
  which had triggered the editor's auto-hide-sidebar behaviour — wrong for non-admins
  who manage a granted form but have no Web Frontend access. Those pages now always
  render the normal app sidebar.

## [2.15.6] — 2026-06-15

### Added

- **Every form email now uses the branded HTML style.** A new shared template
  (`email/branded.html`) gives every email the app sends the same polished,
  mobile-friendly look introduced for custom-form submissions: brand gradient,
  site logo, labelled field sections (with email/phone/URL links and check-pill
  options), optional call-to-action button(s), and a "Powered by Trusted Servants
  Pro" footer. Each email keeps its plain-text version as the multipart fallback.
  Converted: the **contact form**, **story submission**, **announcements/events
  submission**, **access request**, **Recovery Contacts** new-listing notification
  and "contact a listing" message, the Recovery Contacts **verification email**
  (with **Confirm** + **I didn't request this** buttons), the **removal-confirmed**
  and **disavow** operator alerts, the **welcome email** for new accounts, and the
  **password-reset email**.

### Changed

- The Forms-sidebar submission-count chips are **blue** (matching the other
  attention chips) instead of orange.

### Fixed

- N/A

## [2.15.5] — 2026-06-15

### Added

- **Per-form submission access for non-admin roles.** Each custom form can now
  grant Editors / Intergroup Members / Viewers access to *its* submissions only.
  Granted roles get the form in a new sidebar **Forms** section with its own inbox
  + archive, and can view, archive, delete, and export entries (editing the form
  itself stays admin-only). The old monolithic "Custom Form Submissions" admin
  link is retired in favour of this per-form list — shown to admins too. The
  built-in **Contact Form** inbox and the three module forms (Announcements/Events,
  Story Submission, Recovery Contacts) now also live in the Forms section.
- **Per-form submission-count chips.** Each Forms-section inbox carries an orange
  number chip showing its un-archived submission count, updated live by the
  attention-count poller and re-hidden at zero.
- **Custom-form submissions in the Notifications Center.** New submissions surface
  as notifications (role-gated per form, 14-day window), each linking to the
  submission detail page.
- **Dynamic backgrounds for custom forms.** Each custom form's edit page has a
  **Background** card with the full dynbg picker (presets, overlays, custom
  palette, knobs). When set it overrides the site-wide Forms background on that
  form's public page; when unset it inherits the shared background as before.
- **"View submission in app" button** in the submission notification email, linking
  straight to that submission's detail page in the backend.
- **CSV export for role-gated managers.** Non-admin managers can download a form's
  entries as CSV, same as admins.
- **"Submit another response" button** on a custom form's thank-you page, re-opening
  the empty form for another entry.

### Changed

- **Submission detail page redesigned** to match the branded submission email:
  gradient accent bar, an identity hero (avatar, submitter name, form, submitted
  time / IP / field count, clickable email & phone chips), one labelled row per
  answered field with selected options as check pills and live email/phone/file
  links, and a clean actions footer. Theme-aware.
- **Submission progress UX.** Submitting a custom form now locks the form, swaps the
  button into a spinner state, and shows an elegant blurred overlay ("Submitting… —
  please keep this page open") so visitors see clear progress during a slow upload
  and don't double-submit.
- **The custom-form thank-you page is cleaner** — the form description is hidden once
  the green confirmation appears, so only the confirmation (and the "Submit another"
  button) shows.
- **Submission backend pages show their visibility roles** in the topbar, and the
  per-form **Submission access** card was restyled (left-aligned checkboxes).
- **Notifications sidebar chip is now orange.**
- Removed the now-redundant form-switcher dropdown from the submission pages (each
  form has its own sidebar entry).

### Fixed

- **Submission IP capture prefers IPv4.** The submitter's IP now unwraps
  IPv4-mapped IPv6 and honours Cloudflare's Pseudo-IPv4 header, so submissions show
  a real IPv4 where one exists (genuine IPv6-only clients still show IPv6).

## [2.15.4] — 2026-06-15

### Added

- **Branded HTML emails for custom-form submissions.** Notifications now go out
  as a polished, mobile-friendly HTML message (with a plain-text fallback): brand
  gradient, the site's logo, the form title + site-timezone submitted time, each
  field in its own labelled section (email/phone become clickable links),
  selected checkbox/radio options shown with check marks, an attachments card,
  and a "Powered by Trusted Servants Pro" footer. Email-safe table layout with
  hosted-image logos, so it renders across the mainstream clients (Apple Mail /
  iOS Mail / Gmail).
- **Archive a single submission from its detail view.** The submission detail
  page has an **Archive** button (it returns you to the submissions list); on an
  already-archived submission it reads **Restore**. Complements the bulk
  archive/restore on the list.
- **SVG → PNG rasterizer.** Added `cairosvg` (rendering through the existing
  libcairo runtime). Uploading an SVG now auto-generates a same-stem PNG twin for
  raster-only contexts — notably the HTML emails above, which can't display SVG —
  served at `/site-branding/footer-logo.png`. The PNG twin is cleaned up when its
  SVG is retired.

### Changed

- **Submission emails list only the options the submitter selected.** Checkbox
  and radio fields now show just the ticked/chosen items (each with a check mark)
  instead of every option with its state.

### Removed

- **The "Import to Stories pending review" button** is gone from the
  custom-form submission detail view — a leftover migration tool that didn't
  belong on general custom-form submissions.

## [2.15.3] — 2026-06-15

### Changed

- **The custom-form "Name" field is a single full-name input again** (not a
  split First / Last). It's still recognised as the submitter's display name in
  the submissions list, and now stores one plain value like a text field. The
  builder's Placeholder field is re-enabled for it. Existing submissions captured
  under the old composite remain readable (stored as the joined "First Last"
  string).
- **More breathing room on the public form** — 2rem of space between a custom
  form's description and its first field (scoped to custom forms).
- **Field help text now renders under the field title, above the field**
  (previously it sat below the field). The validation error still shows below
  the field, and help + error are now independent (help no longer disappears
  when an error is shown). Custom forms only.

### Fixed

- **Public-form checkbox/radio options stacked their box above the label.** The
  public page also loads `app.css`, whose `.form label { flex-direction: column }`
  outranked the option rule — so each box rendered on top of its text. Scoped the
  option rule so the box sits inline-left of its label, one option per line.

## [2.15.2] — 2026-06-15

### Added

- **"View on frontend" button for custom forms.** Appears on the form edit page
  (top bar) when the form is enabled, and on each row of the Forms list when the
  form is toggled on — the list button shows/hides live as you flip the enable
  switch (no reload). Both open the form's public URL
  (`url_for('frontend.page_detail', slug=…)`) in a new tab.

### Fixed

- **The public custom-form page rendered its description and fields
  side-by-side.** A CSS class-name collision: the admin "Custom Form
  Submissions" list rows and the public form page both use
  `.fe-submission-card`, so the `display: flex; align-items: center` added to it
  for the list checkboxes in 2.15.1 leaked onto the public form — floating the
  intro into a left column and cramping the fields on the right. Scoped the admin
  rule to `.fe-submissions-list .fe-submission-card`, so the public form returns
  to its proper stacked layout (description on top, full-width fields).

### Changed

- **Public form polish.** Option-type fields (select / radio / checkboxes) with
  no options configured are now skipped on the public page instead of rendering
  an empty, unusable label, and the Submit button is right-aligned.

## [2.15.1] — 2026-06-15

### Added

- **Archiving + bulk actions for Custom Form Submissions.** The submissions page
  now has **Active / Archived** tabs (with counts scoped to the form filter), a
  checkbox on every row, and a bulk bar to **Archive**, **Restore**, or
  **Delete** the selected submissions — the action buttons appear only once a row
  is ticked, and each action returns you to the same form-filter + tab. New
  `is_archived` / `archived_at` columns on `FormSubmission` (added in
  `_migrate_sqlite`, mirroring the `access_request` archive pattern).
- **Download a form's submissions as CSV.** Filter to a single form and click
  **Download CSV** to export its entries — columns are the form's fields by label
  (builder order), preceded by Submitted + IP. Checkbox values are joined with
  `;`, file fields show the original filename, and timestamps render in the site
  timezone. Respects the active/archived tab.
- **Enable/disable toggle on each custom form** in the Forms list, matching the
  built-in "Available forms" switches (new JSON-in/JSON-out
  `frontend_custom_form_toggle` route, reusing the existing per-row toggle JS).

### Changed

- **Add field no longer auto-opens the field editor.** Clicking *Add field* drops
  a collapsed, type-labelled block into the form; its editor modal opens only
  when you click the block — so adding several fields in a row doesn't keep
  popping modals open.
- **The custom-form edit page no longer has collapsible cards.** The Visibility /
  Settings / Fields cards are always expanded (page-level `data-no-collapse`
  opt-out for the collapsible-cards feature) — no click-to-collapse title bars.

### Fixed

- **Hidden buttons stayed visible.** `.btn { display: inline-flex }` outranks the
  UA `[hidden]` rule (equal specificity, later wins), so the bulk "Delete
  selected" / "Archive" buttons — which hide until a row is ticked — still
  showed. Added a global `.btn[hidden] { display: none !important }`.
- **The form-builder card title bars read as clickable** even with collapse
  disabled. The page-level `data-no-collapse` opt-out now also resets the pointer
  cursor and the blue heading hover-colour the collapsible cards use to advertise
  their toggle.

## [2.15.0] — 2026-06-14

### Added

- **New "Name" field for custom forms.** The custom-form field-type dropdown now
  leads with a **Name** type that renders two inputs on the public form — *First
  name* and *Last name* — and stores the joined full name under the field's key,
  so it reads as a single value in the submissions list, the detail view, and the
  notification email. A composite Name field is also picked first as the
  submitter's display name in the submissions list. Scoped to custom forms; the
  built-in Contact/Story/Events builders keep the primitive set.
- **"Auto convert to WebP" for featured images.** The Announcements/Events edit
  page has a checkbox that transcodes an uploaded featured image to WebP on save
  (quality 82, EXIF-orientation honoured, alpha preserved). SVGs, already-WebP
  files, and undecodable uploads pass through unchanged.
- **Multi-select bulk delete for custom forms.** The Forms page lists each custom
  form with a checkbox plus a "Select all / N selected / Delete selected" bar.
  The Delete button only appears once at least one form is ticked; submissions
  cascade away with their form. Per-row delete stays as the no-JS path.

### Changed

- **Custom-form field editor is now a popup modal** instead of an inline
  accordion. Clicking a field block opens a centered modal (backdrop, ✕, Escape,
  one-open-at-a-time); the inputs stay inside the form so saves are unaffected.
- **Add field drops a collapsed block** with its label pre-filled from the field
  type (e.g. "Email", "Name") — the editor modal opens when you click the block,
  not automatically. Clicking anywhere on a field block's head opens its editor.
- **The URL slug follows the form name as you type** and stops once you edit the
  slug yourself; existing forms whose slug already differs from their title are
  treated as already-edited, so renaming never silently changes a live URL.
- **The yellow save bar appears immediately on a brand-new form** so it can be
  saved without touching a field, and the separate "Save settings" button was
  removed — saves happen only via the save bar.
- **Submission timestamps for Announcements/Events render in the site timezone**
  (with a `%Z` abbreviation) instead of a hard-coded "UTC", matching how Stories
  already display. Storage is unchanged (UTC-naive); only the display was fixed.
- **Web Frontend dashboard count chips are now blue.** Orange "needs attention"
  chips are reserved for Watchtower and the dashboard alert badges; the
  Notifications sidebar chip is also blue now — only Watchtower stays orange.

### Fixed

- **The custom-form field editor wouldn't open.** The JS toggled the body's
  `hidden` attribute, but visibility is CSS-driven by an `.is-open` class on the
  card — and `.fe-form-field-body { display:flex }` outranked the UA `[hidden]`
  rule, so clicking *Edit* did nothing and new fields couldn't get a label
  (then vanished on save, since blank-label fields are dropped). The toggle now
  drives `.is-open`.
- **Form slug fields failed validation in current browsers.** `pattern="[a-z0-9-]*"`
  is an invalid regex under Chrome's new `v`-flag pattern compilation (dangling
  hyphen), throwing during `checkValidity()`. Escaped the hyphen
  (`[a-z0-9\-]*`) across every affected template.
- **The Web Frontend admin subnav drifted under the topbar while scrolling.** Its
  sticky offset now equals its natural position (`--topbar-h + --content-px`),
  so it stays put with zero travel.
- **The main app sidebar bounced on overscroll.** It was `position: sticky`, so
  the page's rubber-band dragged it; it's now `position: fixed` (pinned to the
  viewport), with `.content` explicitly anchored to its grid column so the
  layout is unchanged at desktop and mobile widths.
- **The Forms page "Available forms" rows were squished** after the bulk-select
  column was added (the checkbox grid column leaked onto the checkbox-less
  built-in rows). The extra column is now scoped to the custom-forms list.

## [2.14.4] — 2026-06-14

### Changed

- The dashboard's **"Currently online"** widget now lists only backend (`/tspro`)
  activity — a signed-in user sitting on a public Web Frontend page no longer
  appears — and continues to exclude the viewing admin from their own list.

## [2.14.3] — 2026-06-14

### Fixed

- **Non-admin users can now manage their own 2FA.** The self-service endpoints
  (`/settings/mfa/begin|enable|disable|regenerate-recovery`) were still gated
  `@admin_required` from when 2FA was admin-only — so after the card moved to
  Settings → Your Access (any role), a non-admin's "Turn off two-factor" (or
  setup) silently failed, leaving `mfa_required` set and re-prompting the setup
  wizard at every login. Changed them to `@login_required`; they only ever act
  on `current_user`, so each user manages their own 2FA and no one else's.

### Changed

- 1rem gap between the authentication-code field and the Verify button on the
  login 2FA setup wizard.

## [2.14.2] — 2026-06-13

### Fixed

- **Turning 2FA off in Settings → Your Access now fully reflects the off state.**
  The yellow "2FA has been turned on for your account" notice and the red
  "Turn off two-factor" button now disappear when you turn it off (a scoped
  `.mfa-card [hidden]` CSS rule — the elements' `display: flex` / `inline-flex`
  was beating the `[hidden]` attribute, so toggling them had no visible effect).
- **The Users-tab Two-factor toggle stays in sync.** When a user enables or
  disables their own 2FA from Your Access, the admin Users tab iframe (if open
  in the same Settings modal) reloads so its per-row toggle reflects the new
  state instead of going stale until the modal is reopened.

### Changed

- Reworded the login setup wizard from "Two-factor authentication is **required**
  for your account" to "**available** for your account" — it's optional and
  skippable, so "available" reads truer.

## [2.14.1] — 2026-06-13

### Added

- **Per-account 2FA control in Settings → Users.** Each user row has a
  **Two-factor** toggle (also in the Edit-user modal). Turning it on flags the
  account as requiring 2FA; turning it off fully clears any requirement,
  enrolment, secret, and recovery codes. New admin accounts default to
  requiring 2FA at creation time (other roles default off).
- **2FA is available to any role**, not just admins. The login challenge gate
  dropped its `is_admin()` restriction; `mfa_required` is now the master "2FA
  on for this account" switch (distinct from `mfa_enabled`, which means
  enrolment is complete).
- **One-time login setup wizard.** When an account is flagged to require 2FA
  but hasn't enrolled, the next sign-in (after the correct password) routes to
  `/tspro/auth/mfa-setup`: scan the QR / enter the key, confirm a code, and save
  the recovery codes. The user may **Skip for now** to sign in without enrolling
  — the wizard reappears at each login until they enrol or turn 2FA off.

### Changed

- **Personal 2FA self-management moved to Settings → Your Access** (visible to
  every role) from the admin-only Security tab, since 2FA now applies to any
  role. The card shows three states — Off, **Setup required** (with an admin
  notice and a one-click turn-off), and Enabled. Disabling or regenerating
  recovery codes remains password-gated. The Security tab keeps the
  app-wide settings (Turnstile, Zoom OTP).
- New `user.mfa_required` column (added by `_migrate_sqlite`). On the boot that
  adds it, any account already enrolled is backfilled to `mfa_required = 1` so
  live 2FA keeps challenging under the new master-gate model.

## [2.14.0] — 2026-06-13

### Added

- **Optional two-factor authentication (2FA) for admin accounts.** Admins can
  enable a time-based one-time-password (TOTP) second factor from
  **Settings → Security**. Enrolment shows a QR code plus a manually-typeable
  key; the codes are standard RFC 6238 (HMAC-SHA1, 6 digits, 30 s), so any
  authenticator works — 2FAS, Google Authenticator, Aegis, 1Password, etc. The
  TOTP engine is stdlib-only (`hmac`/`hashlib`) and validated against the
  RFC 6238 test vectors; the shared secret is stored Fernet-encrypted, never in
  clear. 2FA is strictly admin-only and per-account — other roles never see the
  step, and an admin who is later demoted is silently exempt rather than locked
  out (`User.mfa_active()` re-checks `is_admin()`).
- **Single-use recovery codes.** Ten one-time codes are generated at enrolment
  and shown exactly once; only their SHA-256 hashes are stored. Either a TOTP
  code or a recovery code completes the sign-in, so a lost authenticator doesn't
  lock an admin out of the only admin account. Codes can be regenerated from the
  Security card (password-gated).
- **Two-step sign-in challenge.** After a correct password, an MFA-enabled admin
  is routed to a dedicated `/tspro/auth/mfa` page to enter their code before the
  session starts. The challenge is IP rate-limited (reusing the login limiter)
  and the half-authenticated state expires after 10 minutes.

### Changed

- New dependency: `qrcode==7.4.2` (enrolment QR rendering; uses the already-
  vendored Pillow backend). The verification path itself pulls in nothing new.
- New `user` columns `mfa_enabled`, `mfa_secret_enc`, `mfa_recovery_codes_json`
  (added by `_migrate_sqlite`; fresh installs via `create_all`).

### Security

- Disabling 2FA and regenerating recovery codes both require re-entering the
  account password, so a walked-up-to, already-unlocked session can't silently
  strip the second factor. Login failure buckets are cleared only after the
  second factor verifies — a stolen password alone can't reset the lockout
  budget on the MFA step.

## [2.13.2] — 2026-06-13

### Changed

- **Backend flash/toast messages now appear below the topbar** instead of
  floating over it, so transient "Saved" / error toasts no longer cover the
  topbar's action buttons. The offset tracks the live topbar height (which can
  wrap taller on narrow viewports) via a small `--topbar-h` measurement.

## [2.13.1] — 2026-06-12

### Added

- **Full-page search results at `/tspro/search`.** Surfaces everything the live
  search palette (⌘K) finds, uncapped, with type-filter chips (per-type counts)
  and sorting — Relevance (default), Name A–Z / Z–A, and Recently updated.
  Covers every searchable type: meetings, libraries + library files, meeting
  attachments, announcements/events, stories, blog posts, files, locations,
  users, pages, and Settings / Web-Frontend jump targets. The palette and the
  page share one backend helper (`_search_sections`) so matching and
  role-gating stay identical; a lightweight relevance score (label-prefix >
  label > snippet hits, DB order as the stable tiebreak) drives the default
  sort.
- **AJAX filtering & sorting on the results page.** Clicking a type chip or
  changing the sort fetches only the swappable results region (a new
  `_search_results_region.html` partial, returned when the request carries
  `X-Requested-With: fetch`) and replaces it in place — no full-page reload.
  The URL stays in sync via `history.pushState`, back/forward re-fetch via
  `popstate`, and the swap preserves the current scroll position. Falls back to
  a real navigation if the fetch fails; chips remain plain links for no-JS.

### Changed

- **Search palette is now stateful.** A full-width "See all results" button is
  pinned as a sticky footer linking to the full page. The last query + results
  are preserved in `sessionStorage`, so opening a result and coming back
  restores where you left off; a Clear button (and closing the window) wipes
  that state.
- **Result snippets are flattened to plain text.** Inline HTML carried in some
  descriptions/bodies (e.g. `<b><i>…`) is stripped — and any tag clipped by the
  char-budget slice is dropped — so neither the palette nor the page shows
  literal markup.

## [2.13.0] — 2026-06-12

### Changed

- **Announcement / event post editor relaid out.** `post_edit.html` is split
  into a logical top-to-bottom card flow — **Type & title** (now also holding
  "Posted on / schedule for" and the announcement auto-archive control, merged
  in from the former standalone Publishing card) → **Content** → **Event
  details** → **Links** → **Images**. Links moved above Images. All monospace
  faces on the page (body/summary textareas, slug input + prefix, slug-history
  chips, inline `code`) now inherit Inter via `.post-form` overrides. Inter-card
  spacing tightened (`.form.post-form` gap 1.25rem; cards lose their own
  bottom margin) and datetime inputs capped at 320px so the "Today" button
  hugs the field.
- **Auto-archive control restyled as a cohesive panel.** The "Auto-archive this
  announcement" switch + datetime now share one bordered, panel-tinted block
  matching the "Online event" toggle row (shared `.post-toggle-row` /
  `.post-toggle-info` classes), with the date field revealing below a divider
  inside the same panel.
- **"Remove current image" restyled as a pill toggle.** The featured-image
  clear checkbox renders as a chip (`.post-featured-clear`) — neutral outline
  at rest, red fill + × icon when armed — instead of a bare checkbox.
- **Topbar header is now sticky and full-width.** `.topbar` is pinned
  (`position: sticky; top: 0`) across every backend page with the sidebar's
  `var(--panel)` background, a `var(--border)` bottom border, and a soft
  shadow — fully theme-aware (dark/night-mode compatible). The readable-width
  cap moved off `.content` onto the inner `.page` body
  (`max-width: calc(1400px - 2 * var(--content-px))`), so the bar bleeds the
  full grid column out to the right edge of the viewport while page content
  keeps its prior width and left alignment. Frontend-admin / 404 full-bleed
  opt-outs moved to `.page:has(…)`. The bar's bottom margin uses
  `var(--content-px)` so the gap below it matches the container's
  left/right gutters at every breakpoint.

### Added

- **Instant featured-image preview.** Choosing a file in "Upload new image"
  swaps the thumbnail immediately via `URL.createObjectURL` (no save needed),
  hiding the empty placeholder and clearing any stale File-Browser pick.
- **Live "Remove current image".** Arming the clear pill hides the thumbnail
  on the spot (`.is-cleared`); unchecking — or picking a new upload — restores
  it. The actual delete still happens server-side on save.
- **Swipeable mobile topbar actions.** On phones the top-actions row is a
  single non-wrapping, horizontally swipeable strip (`overflow-x: auto`,
  `flex-wrap: nowrap`, hidden scrollbar, `touch-action: pan-x`) instead of
  wrapping to multiple rows; list-page view controls ride in the same strip.

### Fixed

- **Gallery "Choose from File Browser" alignment.** The button bottom-aligns
  with the file input instead of floating to the upload-label column's center.
- **Zoom OTP retrieve copy reworded** on the Meeting and Zoom Accounts pages:
  "After Zoom prompts for the code, click this retrieve button and the system
  will fetch it — it may take up to a minute to retrieve."

## [2.12.6] — 2026-06-11

### Changed

- **Trusted Servants sign-up widget reworked for shared accounts.** The
  dashboard widget (`index.html`) now always renders a single blank "Join the
  list" form — no per-user subscription state, no pre-filled account details
  (fields default to empty with `autocomplete="off"`), no "Save changes" /
  "Remove me" variant. `main.trusted_servants_subscribe` no longer upserts on
  `user_id`; it inserts a fresh `TrustedServantSubscriber` with `user_id = NULL`
  on every submit, so multiple people sharing one login each get their own
  admin-managed entry. `index()` stops looking up the per-user subscription.
  Editing/removing entries remains admin-only on `/email-list`.
- **Libraries dashboard widget excludes Intergroup libraries.** `index()` now
  filters `Library.is_intergroup == False`, mirroring the `/libraries` page, so
  the widget only lists general Libraries-module entries.

### Removed

- **`main.trusted_servants_unsubscribe` route** (`/email-list/unsubscribe`) and
  its widget form — end users no longer self-remove from the list.

## [2.12.5] — 2026-06-10

### Added

- **Scheduled / future posts.** A published announcement/event with a future
  `published_at` is now hidden from every public surface until that moment, then
  appears automatically. Centralized in `frontend._post_live_clause()` (NULL =
  legacy/always visible; site-local-naive comparison) and chained onto all nine
  public `Post` queries (lists, past/archive, canonical resolver, the three
  detail routes, both sitemap feeds). `post_save` keeps a future date on publish
  instead of stamping "now"; the admin list shows a teal "Scheduled" badge
  (`posts.html`, `posts()` passes `now_local`); the editor relabels the field
  and adds a "Today" button.
- **Exhaustive backend search** (`api_search`). All post states (drafts,
  archived, pending) with type/state labels, plus Stories, Blog posts, and
  page-builder Pages. New role-gated navigation results jump to a Settings tab
  (opens the modal) or a Web Frontend section. Non-admins never receive
  admin-only destinations.
- **Users tab: filter, sort, multi-delete** (`users.html`). Client-side filter
  box, sortable columns (username/name/email/phone/role), and checkbox
  multi-select backed by a new admin-only `auth.users_bulk_delete` route (skips
  self + invalid ids).
- **Rollback snapshots button in Settings → Data.** The snapshots modal is now
  shared chrome in `base.html` (de-duped from `frontend_dashboard.html`) and
  opened from both the staging-sync card and the Web Frontend overview; the
  staging-sync card's header icon now matches the Frontend bundle card.
- **"Today" button** on the event start/end datetime fields, which also keeps
  the end ≥ start automatically.

### Changed

- **Dashboard moved to a pinned sidebar button** styled like the Notifications /
  Watchtower buttons (`_is_visible('dashboard')` → False, button in `base.html`).
- **Custom post URL is honored on drafts.** `post_save` honors an explicit slug
  whenever the post isn't publicly addressable yet, and the editor stops
  auto-deriving the slug once the admin customizes it — so a draft publishes at
  the chosen URL with no redirect.

### Fixed

- **Mobile horizontal overflow on the post editor.** `.post-form` pins
  `min-width: 0` on grid rows/fields, keeps inputs fluid, and clips horizontal
  overflow so long URLs/fields no longer cause a horizontal scrollbar.

## [2.12.4] — 2026-06-09

### Added

- **Rollback snapshots modal on the Staging Sync card** (`app/routes.py`,
  `app/templates/frontend_dashboard.html`, `app/static/css/app.css`,
  `app/static/js/app.js`). A "Rollback snapshots" button opens a popup listing
  the auto-saved pre-sync bundles (newest first) with date, size, and a download
  link each, plus step-by-step restore instructions (download → Settings → Data
  → Frontend bundle → Import frontend). Two new admin-only routes back it:
  `GET /settings/frontend-sync/snapshots` (JSON list) and
  `…/snapshots/<name>` (download, filename-pattern validated like the DB-snapshot
  route). The snapshot directory is now a shared `_frontend_sync_snapshot_dir()`
  helper. The list is fetched on each open so it stays fresh after a Pull/Push.
  Staging-install only, matching the sync controls.

## [2.12.3] — 2026-06-09

### Added

- **Staging-sync Pull/Push controls on the Web Frontend overview**
  (`app/templates/frontend_dashboard.html`, `app/static/css/app.css`,
  `app/static/js/app.js`). Nested inside the existing **Status** widget on a
  **Staging** install: a live connection pill (an async ping to the peer via the
  frontend-sync `test` route), the paired Live site's label + URL, and
  arm-then-confirm **Pull from Live** / **Push to Live** buttons that reuse the
  AJAX `frontend_sync_pull` / `frontend_sync_push` routes — so the frontend can
  be moved without opening Settings. Results and last-pulled/pushed timestamps
  update in place. Gated on `self_role == 'staging'` + a configured token and
  Live URL, so it never renders on the Live (receiver) install.

## [2.12.2] — 2026-06-09

Reshapes the frontend staging-sync wizard (2.12.1) around an explicit **role**
choice and moves every wizard action to AJAX so the settings modal never reloads.

### Added

- **`FrontendSyncPeer.self_role`** (`app/models.py`) — `'live'` or `'staging'`
  (`''` until chosen). The wizard's first step asks which install this is and
  then shows only that role's fields. `allow_inbound` is derived from the role
  (live ⇒ on, staging ⇒ off) instead of a separate checkbox, so the two stay
  consistent. Back-filled on existing 2.12.0/2.12.1 installs by a new
  `_migrate_sqlite` entry (`app/__init__.py`); fresh installs get it from
  `db.create_all()`.

### Changed

- **Role-scoped wizard** (`app/templates/base.html`, `app/static/js/app.js`,
  `app/static/css/app.css`). A **Live** install only mints the shared token and
  is set to receive (its "Finish" step hands off the token + this site's address
  to paste into Staging). A **Staging** install pastes the token, enters the Live
  URL, tests, then Pulls/Pushes. The stepper is built client-side from the chosen
  role's step list. Choosing Staging is gated behind a "set up your Live site
  first" confirmation, enforcing the pairing order.
- **All wizard actions submit over AJAX** (save / generate / test / pull / push).
  The outbound routes (`app/routes.py`) return JSON when called with
  `X-Requested-With: fetch` and keep the flash + redirect path as a no-JS
  fallback. Field updates (the new token, paired state, last-synced timestamps)
  apply in place, so the settings modal stays open throughout.

### Fixed

- **The settings modal no longer closes/reopens on every wizard action.** 2.12.1
  worked around the full-page reload by reopening the modal afterward, which
  flickered on each "Save & continue"; the AJAX submit path removes the reload
  entirely.

## [2.12.1] — 2026-06-09

Reworks the **frontend staging sync** setup UI (shipped in 2.12.0) from a single
flat card into a guided five-step wizard, and fixes the settings modal closing
out from under the admin on every sync action. No model, route, or wire-format
changes — purely the admin-facing setup experience in **Settings → Data**.

### Changed

- **Frontend staging sync is now a step-by-step wizard** (`app/templates/base.html`)
  — Overview → Pair token → Peer address → Test → Sync, driven by a clickable
  stepper. The overview draws the two installs with explicit Push/Pull arrows so
  "which side am I on, and which way does the frontend move" is no longer
  ambiguous. The token step now renders the actual shared token in a copy-to-
  clipboard box (the model already exposes a decrypt `token` property) instead of
  only flashing it once at generation, and the inbound checkbox spells out which
  install should tick it. Styles live under `.fe-sync-*` in `app/static/css/app.css`,
  mirroring the existing `.wp-wizard-stepper` pattern; with JS disabled every step
  stays visible so the card still works.

### Fixed

- **The settings modal no longer closes when you run a sync action.** The wizard's
  forms do full-page POSTs (`data-no-ajax`), which dropped the admin back to the
  page behind the modal after Generate / Save / Test / Pull / Push. A new
  `feSyncWizard` handler in `app/static/js/app.js` records a reopen flag plus the
  target step before each submit and, on the resulting reload, reopens the modal to
  the **Data** tab and restores the wizard step — so generating a token leaves you
  looking at the freshly minted token with its Copy button.

## [2.12.0] — 2026-06-08

Adds **frontend staging sync**: an authenticated, bidirectional HTTP sync that
moves the scoped frontend bundle between two paired installs, so a developer can
iterate on a dev/staging copy and push the result to production (or pull prod's
live frontend down to work on). Only the public frontend moves — presentation
(theme / nav / mega-menus / layouts / fonts / icons / `frontend_*` settings),
page-builder Pages, and referenced assets — never users, meetings, libraries,
Zoom accounts, backups, or recovery Stories. Built on the existing scoped
frontend bundle (`_frontend_export_payload` / frontend import), wrapped in a
network API that mirrors the remote-restore security shape.

### Added

- **`FrontendSyncPeer` model** (`app/models.py`) — one paired sibling install:
  `base_url` + a Fernet-encrypted shared `token` (the same secret lives on both
  installs and authenticates traffic in both directions, constant-time compared)
  + `allow_inbound` (off by default; gates whether this install will serve a
  pull or accept a push) + `last_pulled_at` / `last_pushed_at` / `last_inbound_at`
  audit columns. Kept in its own table rather than on `SiteSetting` so a
  `frontend_*` column can't sweep the token into the synced bundle. New table is
  auto-created by `db.create_all()` at boot — no `_migrate_sqlite` entry needed.
- **Inbound API** on a new CSRF-exempt `frontend_sync_bp` blueprint
  (`app/routes.py`, registered + exempted in `app/__init__.py`), token in the
  `X-Frontend-Sync-Token` header, rate-limited per IP via
  `LoginFailure(kind="frontend_sync")`: `GET /api/v1/frontend-sync/ping`
  (reachability + version probe), `GET /api/v1/frontend-sync/pull` (streams a
  scoped bundle), `POST /api/v1/frontend-sync/push` (snapshots the current
  frontend, then applies the pushed bundle, returning a JSON summary).
- **Outbound client** (`app/frontend_sync.py`) — `ping` / `pull_from_peer` /
  `push_to_peer` using `requests`, with friendly error mapping (unreachable,
  bad token, rate-limited, version mismatch) and audit-timestamp updates.
- **Admin UI** — a "Frontend staging sync" card in **Settings → Data**
  (`app/templates/base.html`) with peer label / base URL / shared-token fields,
  a **Generate token** action, an **Allow inbound** toggle, and
  **Test connection** / **Pull from peer** / **Push to peer** actions (typed
  `REPLACE` confirm). Backed by four `@admin_required` routes
  (`/settings/frontend-sync/{save,test,pull,push}`). The configured peer is
  injected into templates via `inject_globals`.
- **Pre-apply snapshot** (`_frontend_sync_snapshot`) — the receiving side writes
  a FULL frontend bundle (including Stories) to
  `<data>/frontend-sync-snapshots/frontend-pre-sync-<stamp>.zip` before applying
  (pruned to the 10 most recent), so any sync is reversible via the existing
  Frontend bundle import.

### Changed

- Refactored the existing frontend export/import into reusable helpers shared by
  the manual admin forms and the new sync (`app/routes.py`):
  `_frontend_export_payload(include_stories=…)` (omits the `stories` key for the
  presentation+pages sync scope — import already no-ops when it's absent),
  `_write_frontend_bundle_zip(dest, include_stories)` (manifest now records a
  `sync_scope`), and `_import_frontend_bundle_zip(zip) -> (ok, summary)`. The
  `/settings/frontend-import` form route is now a thin wrapper over the helper;
  its REPLACE-confirm + flash behavior is unchanged.

## [2.11.1] — 2026-06-08

Makes the **hour-of-day charts read in TS Pro's configured timezone**
instead of UTC. Both the Watchtower "Failed logins · last 24 hours" chart and
the frontend visitor-metrics "Hour of day" chart now bucket by the IANA zone
set in **Settings → Server Timezone** (`SiteSetting.timezone`), so the busy-hour
bars line up with the fellowship's wall clock rather than the host's UTC.

### Changed

- **Visitor "Hour of day" distribution** (`visitor_metrics.hourly_distribution`)
  shifts each UTC timestamp by the site's current offset inside the SQLite
  `strftime` rollup, keeping the aggregation server-side. The chart caption and
  CSV export section now show the active zone label (e.g. `EDT`) in place of the
  old hard-coded `UTC`. (`app/visitor_metrics.py`, `app/templates/watchtower/visitors.html`, `app/routes.py`.)
- **Watchtower failed-login hourly chart** (`watchtower.hourly_failed_logins`)
  builds its rolling 24-hour window and buckets per row in site-local time
  (DST-correct), and the card now labels the active zone. (`app/watchtower.py`,
  `app/templates/watchtower/overview.html`, `app/routes.py`.)
- New `site_offset_seconds()` and `site_tz_label()` helpers in `app/timezone.py`.

Note: SQLite has no IANA-tz support, so the visitor chart applies the zone's
*current* offset — a window straddling a DST change is approximate by one hour
at the boundary. The Watchtower chart converts per row and is fully DST-correct.

## [2.11.0] — 2026-06-07

Adds **remote restore**: the off-site TS Pro Backup server can push a stored
backup back into this install on operator request — out-of-band recovery for a
corrupted database, a locked-out admin, or an accidental login/IP lockout, when
you can't drive a restore from inside TS Pro. **Off by default**; the admin
opts in per backup target. Pairs with TS Pro Backup **1.3.0+**.

### Added

- **Inbound remote-restore API** (`POST /api/v1/restore`, `/restore/chunk`,
  `/restore/finalize`), served on a dedicated root-level blueprint
  (`restore_bp`) and CSRF-exempt — it's machine-to-machine, like the upload
  side. It is deliberately **not** behind the admin session (that's the access
  that's unavailable in a lockout). It reassembles the pushed archive, decrypts
  it, and applies it through the existing `_perform_data_import()` (which swaps
  the DB + uploads + `zoom.key`, runs migrations, clears login lockouts,
  scrubs domain-bound Turnstile, and recycles workers). (`app/routes.py`.)
- **Auto-pairing.** When remote restore is enabled on a TS Pro Backup target,
  `TSProBackupBackend.open()` (and "Test connection") publish this install's
  public URL + a shared restore token to the backup server via its
  `POST /api/v1/register` endpoint — best-effort, so a registration hiccup
  never blocks a backup. (`app/backup_backends.py`, `app/routes.py`.)
- **Admin opt-in** on the backup-target edit form: an **"Allow remote restore"**
  toggle plus a **public URL** field (off by default). Enabling mints the token;
  the next save / test publishes it. (`app/templates/backups_edit.html`.)
- **`pubkey.public_from_private()`** — derives the `tsppk_…` public key from a
  `tspsk_…` private key, used to verify a supplied restore key matches the key
  on file before any destructive action. (`app/pubkey.py`.)

### Security

- **Two independent secrets gate every inbound restore.** The push must carry
  the per-target restore token (`X-Restore-Token`, constant-time compared,
  Fernet-encrypted at rest) **and** a private key that both decrypts the
  archive *and* derives to the target's stored `e2ee_public_key` — checked
  *before* any DB swap. A stolen token alone cannot push an attacker-crafted
  archive. Failed attempts are rate-limited per IP (a distinct `LoginFailure`
  kind, so it never interferes with the console login limiter) and audit-logged.
  The supplied private key is used in-memory only — never stored or logged.

### Schema

- `BackupTarget` gains `allow_remote_restore`, `restore_token_enc`,
  `public_url`, and `last_remote_restore_at` (additive boot migration).

## [2.10.10] — 2026-06-07

### Fixed

- **Visitor IPs behind Cloudflare are now recorded correctly instead of the Cloudflare edge IP.** With the app fronted by Cloudflare (→ Caddy → gunicorn), the login log, Watchtower 404 tracker, IP-block gate, activity log, and form submissions were all recording a Cloudflare address (e.g. `172.71.x.x`) rather than the real visitor — because `ProxyFix(x_for=1)` peels back only one `X-Forwarded-For` hop, but Cloudflare adds a second. A new `_CloudflareRemoteAddr` WSGI shim (installed inside ProxyFix) rewrites `REMOTE_ADDR` from Cloudflare's `CF-Connecting-IP` header — a single, Cloudflare-set value holding the true client IP, immune to the XFF hop-count guesswork and to client-supplied XFF spoofing. Because every IP consumer reads `request.remote_addr`, all of them are corrected at once. Falls back cleanly to the previous XFF behaviour when the header is absent, is only active when a proxy is trusted (`TSP_TRUSTED_PROXIES` > 0, the default), and can be disabled with `TSP_TRUST_CF_HEADER=0` for non-Cloudflare proxies. Already-logged rows are not rewritten. (`app/__init__.py`.)

### Changed

- **The Watchtower 404s tab won't let you block an IP a real user signed in from.** To avoid accidentally 403-ing a legitimate visitor out of TS Pro, every IP shown on the 404s tab (the Top-missing-URLs expandable IP list and the Recent-404s table) is now cross-referenced against successful logins from the last 30 days. If a user signed in from that IP, the 404 row still shows but its "Block" button is greyed out and disabled, with a tooltip explaining why and naming the user (e.g. "Can't block — jason signed in from this IP in the last 30 days…"). The `/watchtower/ban-ip` route enforces the same guard server-side for the 404 flow (the Access / Overview block forms are unaffected, so an admin can still deliberately block such an IP there). Two batched helpers (`recent_login_user_ips` / `recent_login_user_for_ip`) resolve the IP→username map without N+1 queries. (`app/watchtower.py`, `app/routes.py`, `app/templates/watchtower/not_found.html`, `app/templates/watchtower/_not_found_ips.html`.)

- **Blocking an IP from the Watchtower 404s tab no longer reloads the page.** Under **Watchtower → 404s → Top missing URLs**, expanding a missing URL lists the IPs hitting it, each with a "Block IP" button. Clicking Block used to POST the form and reload the whole tab, throwing you back to the top of the list. It now blocks via `fetch` (the `/watchtower/ban-ip` route returns JSON when called with `Accept: application/json`) and swaps that row in place for a "Blocked" chip with a small confirmation toast — so the expanded list stays open and you can keep working down it, blocking more IPs without losing your place. The no-JS form path still posts-and-redirects as before. (`app/routes.py`, `app/templates/watchtower/not_found.html`, `app/templates/watchtower/_not_found_ips.html`.)

### Added

- **A public "Copy URL" button on the event and meeting detail pages.** The event/announcement/archive detail head (`classic` event template) and the meeting detail head (`classic` meeting template) now show a "Copy URL" pill to the right of the category chips, above the title. It carries a link icon and copies the canonical page URL (`request.base_url`) to the clipboard, flashing green to confirm. The button reuses the existing `.fe-copy-btn` clipboard handler (`navigator.clipboard` with the `document.execCommand` fallback for plain-HTTP LAN access), so it works in non-secure contexts. Styled as a `.fe-copy-url-pill` — a pill matching the `.fe-meeting-type` chip height with a slight 1-px border like the "Edit" shortcut. Visible to everyone (not role-gated). On the meeting head the chip + button are wrapped in a new `.fe-meeting-detail-chips` flex row. (`app/templates/frontend/events/classic.html`, `app/templates/frontend/meetings/classic.html`, `app/static/css/frontend.css`.)

## [2.10.9] — 2026-06-05

### Changed

- **The dashboard's "Currently Online" count and the User Log live widget now track only real page views — not asset fetches.** Presence was recorded by a `before_request` blocklist that tried to enumerate every asset route by endpoint-name suffix (`_image`, `_logo`, `_favicon`, …) and URL file extension. Routes that didn't fit the naming convention slipped through — notably the home-screen icon endpoints (`site_apple_touch_icon` / `site_frontend_apple_touch_icon`, whose names end in `_icon` and whose URLs carry no extension), so a browser quietly refetching `/site-branding/apple-touch-icon` kept its user pinned as "online" and parked their live location on a non-page URL. Tracking moved to an `after_request` hook gated on the **response itself**: presence is recorded only for a `200 text/html` response. That definitively excludes icons, images, PDFs, file downloads, JSON API/metrics polls, redirects, and error pages — regardless of how the serving route or its URL is named — and it's self-maintaining, so any future asset endpoint is excluded for free. The throttle/change-detection behaviour is unchanged. (`app/routes.py`, comment sync in `app/auth.py`.)

### Added

- **Sidebar and dashboard attention chips now update live, without a page reload.** The number chips on the backend sidebar (per-section nav badges, the Watchtower quick-nav chips, the Notifications bell) and the dashboard widget badges (Access Requests, Locked Accounts, Off-site Backups, Forms) used to reflect new submissions/requests only on the next full page load. They now poll a new `GET /tspro/_live/counts` endpoint every 20 s (and immediately when a backgrounded tab regains focus) and reconcile each chip in place — so a chip appears, increments, and disappears on its own as work arrives and is cleared. The counts come from one shared helper (`_attention_counts()`) that also seeds the initial render, so a polled value can never drift from what the page first showed; every count stays role-gated exactly as the rendered chip is. Chips now always exist in the DOM (hidden at 0) and carry a `data-live-chip` key; the poller only flips the number + the `hidden` flag, never replacing elements, so bound handlers (dashboard drag-reorder, the Notifications modal trigger) are untouched. Dashboard-only counts (failed backups, forms attention) are requested via `?dash=1` only while the dashboard is on screen, keeping every other page's poll cheap. Also fixed a latent CSS issue where `.nav-badge`'s `display` outranked the UA `[hidden]` rule, so an always-rendered chip wouldn't hide at 0 (`.nav-badge[hidden] { display: none }`).

## [2.10.8] — 2026-06-02

### Fixed

- **Encrypted off-site backups no longer crash the worker ("server offline") on large archives.** `encrypt_archive_file()` read the entire archive into memory and called `Fernet.encrypt()` on the whole blob — peak memory ran to ~1 GB+ for a ~294 MB archive (input + ciphertext + a ~33%-larger base64 token + copies), which OOM-killed the gunicorn worker (SIGKILL / exit 137) mid-request and surfaced in the browser as a "server offline" error after a long pause. Encryption (and the matching decrypt on restore) is now **streamed in 4 MiB chunks** — each chunk is one length-prefixed Fernet token — so peak memory stays flat (~200 MB total process, independent of archive size; a 4 GB backup encrypts in the same footprint as a 4 MB one). Measured: the 294 MB archive now encrypts in ~2 s instead of being killed. The on-disk format is bumped to **v0x02**; the legacy **v0x01** single-token format is still readable by `decrypt_archive_file`, so encrypted backups taken before this change still restore. Affects **every passphrase-encrypted target** (FTP/SFTP/Dropbox); TS Pro Backup was already streamed (`app/pubkey.py`) and was unaffected.
- **Dropbox backup wizard no longer shows a spurious "connection failed" error on the first "Continue to schedule" click.** The wizard's "Test connection" button submits the form first — which exchanges the Dropbox **one-time** authorization code for a refresh token and stores it — then tests. Because the auth-code field still held the now-spent code, clicking "Continue to schedule" re-submitted it, and `backups_wizard_step2_post` tried to exchange the single-use code a second time, which Dropbox rejects; the second click then worked only because the redirect had cleared the field. `step2_post` is now idempotent: if an auth-code exchange fails **but a working refresh token is already stored**, the spent code is treated as a harmless stale value and the wizard proceeds, instead of blocking with a misleading error. (A genuine first-time failure — no stored token and a bad code — still blocks and surfaces the error.) The wizard also now clears the consumed auth-code field after a successful test, avoiding the redundant exchange entirely.

## [2.10.7] — 2026-06-02

### Added

- **Disk-space tile on the dashboard Server widget.** The admin-only Server widget (Dashboard → "Your Role and Server Stats") gains a **Disk** tile alongside CPU and Memory, showing percent used plus `used / total` (e.g. "92 GB / 196 GB") and a sparkline. Measured on the **data volume** (`DATA_DIR` — the disk that actually fills, since the DB, uploads, and backups all live there), falling back to the host root. The tile turns amber at ≥85% — the same threshold as the low-disk banner and Notification Center entry — so the dashboard reads as a live monitor at a glance. `metrics.snapshot()` now takes an optional `disk_path` and returns `disk_total`/`disk_used`/`disk_percent`; `/api/server-metrics` passes the configured data dir. The admin metrics grid widens from 5 to 6 tiles (`server-metrics-grid-6`), with the responsive breakpoints updated to match. Admin-only by construction (the whole Server column is gated on `is_admin()`).

## [2.10.6] — 2026-06-02

### Added

- **Daily image-prune janitor (`docker-prune` compose service).** A new sidecar in both production compose definitions (`install.sh`'s generated `docker-compose.yml` and `docker-compose.deploy.yml`) runs `docker image prune -af --filter until=72h` and `docker builder prune -af --filter until=72h` once a day. This is the actual guarantee against the disk-fill class of failure: `WATCHTOWER_CLEANUP=true` only reclaims images from updates Watchtower *itself* performs, so images orphaned by manual `docker compose pull`, re-tagged `:latest` churn, or partial pulls accumulate unbounded (a long-lived box was observed with 170 images / ~20 GB reclaimable on a full 24 GB disk). The janitor sweeps everything unused for >72h regardless of how it was orphaned. It mounts `docker.sock` (same privilege Watchtower already holds); the prune is host-wide, so it's intended for a dedicated TSP host. Left out of the dev `docker-compose.yml`, where a host-wide prune would disrupt other local projects.
- **Low-disk-space warning for admins.** New `app/diskcheck.py` runs a cached (5-min TTL), log-throttled (hourly) `shutil.disk_usage()` check on the data volume and host root, de-duplicated by device id. When either crosses 85%, admins see a banner on every admin page (`base.html`, gated in both the `inject_globals` context processor and the template) and a `disk_space:low` entry in the Notification Center (`app/notifications.py`, inside the admin-only source block). The notification uses a stable key so a dismissal sticks until the condition clears (then re-surfaces if it crosses again via the existing prune-on-resolve logic), while its body re-derives each render so the figures stay live. A `WARNING` is logged when the threshold is first crossed. Both surfaces are strictly admin-only — verified for admin (shown), viewer (hidden), and anonymous (hidden).

### Changed

- README's "Keeping disk usage in check" section documents the new prune janitor and the admin low-disk warning, and notes that re-running `install.sh` adopts the janitor on existing installs.

## [2.10.5] — 2026-06-02

### Changed

- **Deployment hardening so an unattended host can't fill its own disk.** Two compounding gaps could fill a server's disk over months of unattended operation, after which *every* disk-backed operation failed — including off-site backups (`database or disk is full`) and even `docker compose pull` (`no space left on device`):
  - **Container log rotation.** All three compose definitions (`install.sh`'s generated `docker-compose.yml`, `docker-compose.deploy.yml`, and the dev `docker-compose.yml`) now set `logging: { driver: json-file, options: { max-size: 10m, max-file: 3 } }` on every service. Docker's default `json-file` driver is unbounded; on a long-running box the container writable layers had grown to multiple GB of unrotated logs.
  - **Watchtower image cleanup (documented + reinforced).** `install.sh` already set `WATCHTOWER_CLEANUP=true`, but installs predating that flag accumulate one stale image per 24-hour auto-update — a long-lived box was observed with **170 images (167 unused, ~20 GB reclaimable)** filling a 24 GB disk. Added an explanatory comment in the generated compose and a new **"Keeping disk usage in check"** section in the README documenting the settings and the manual remediation (`docker image prune -af` / `docker builder prune -af`, then re-run `install.sh` to adopt the hardened compose) for boxes that predate them.
- No application code changed in this release; it is compose/installer/documentation only. (Existing deployments must refresh their `docker-compose.yml` — re-run `install.sh` — to pick up the new settings, since `docker compose pull` only updates images, not the compose file.)

## [2.10.4] — 2026-06-02

### Fixed

- **Off-site backups no longer fail with `database or disk is full` when the system temp dir is small.** `build_export_archive()` staged its scratch files — the `VACUUM INTO` copy of the database and the in-progress zip — in the system temp dir (`/tmp`) via `tempfile.NamedTemporaryFile()` with no `dir=`. On many production hosts `/tmp` is a small tmpfs or a space-constrained container overlay, while `VACUUM INTO` needs roughly the full database size in free space at the destination; once a TS Pro install's archive grew large enough the export aborted with `(sqlite3.OperationalError) database or disk is full [SQL: VACUUM INTO '/tmp/tsp-export-…db']`, taking down **every** off-site target (TS Pro Backup, Dropbox, FTP/SFTP) since they all build the same archive first. Scratch files now stage on the **data volume** (`UPLOAD_FOLDER`'s parent — the same mount that holds `tsp.db` and `uploads/`, so headroom is guaranteed), with the encrypted-restore decrypt (`decrypt_archive_file`) and the TS Pro Backup e2ee `put()` ciphertext staging alongside their source files for the same reason. A new optional `TSP_TMP_DIR` env var overrides the scratch location for installs that mount a dedicated scratch volume; if the chosen directory isn't writable the code falls back to the system temp dir.

## [2.10.3] — 2026-06-02

### Added

- **Contact and Recovery Contacts pages now honour the Dynamic Background picker (Settings → Web Frontend → Templates).** Both pages previously hard-coded the `aurora-blobs` backdrop directly in their templates, so the backdrop couldn't be changed from the admin. They now resolve their dynamic background from the same per-template settings every other list/detail surface uses — `template_settings(site, 'contact', 'split')` and `template_settings(site, 'recovery_contacts', 'default')` — and apply it through `frontend/_dynbg_apply.html` (recipe + custom colours + overlay + per-preset knobs). The admin picker and its save path (`frontend_template_settings_save`) already existed for both surfaces; only the public templates (`frontend/contact.html`, `frontend/recovery_contacts.html`) were ignoring the saved value. Each page **defaults to `aurora-blobs` when nothing is saved**, so existing sites render identically until an admin picks something. (The `/chat` page is a regular `Page` and was already dynbg-configurable via the page editor, so it was left as-is.)
- **Colour-coded backend chips on the Manage Backups screen.** Each configured off-site target now shows a prominent, colour-coded chip with an icon and friendly name — **TS Pro Backup** (shield/indigo), **SFTP** (server/green), **FTP/FTPS** (server/slate), **Dropbox** (box/sky) — beside its status pill, replacing the tiny muted `· FTP` backend code so the backend each target uses reads at a glance (`backups_list.html` + a new `.backup-kind-chip` rule set in `app.css`, dark-mode aware; FTP rows show `FTPS` when TLS is on).

### Changed

- **Redesigned the off-site backup connection edit screen.** The edit form now leads with a prominent connection-type banner — a large kind icon, the friendly backend name, a one-line description, and a status badge ("End-to-end encrypted", "FTPS · TLS encrypted", "SSH file transfer", "Cloud storage") — instead of a tiny muted backend code. Fields fill the panel width and are sized up (the setup wizard's 720px card cap is dropped on this screen), with endpoints, hosts, and remote paths rendered in a monospace face so long strings read clearly. All new styling is scoped under `.backup-edit`, so the setup wizard is untouched.
- **Moved the WordPress importer card to the bottom of Settings → Data.** It now sits below the everyday data tools (full archive, frontend bundle, off-site backups, database snapshots) since it's a one-off migration aid rather than routine maintenance.

### Fixed

- **Off-site backup targets no longer get stuck showing "Running" forever.** `run_target()` runs synchronously: it flips the target's status mirror (and the `BackupRun` row) to `running`, uploads, then flips to `ok`/`failed`. If the process was interrupted mid-run by a restart — a deploy, OOM, or a long upload that overran a worker timeout (a scheduled 3 AM run is a prime candidate) — the final flip never happened and the pill read "Running…" indefinitely with no recovery path. The scheduler now reconciles orphaned `running` rows on boot (only the lock-winning worker does this, so workers don't race): each interrupted `BackupRun` is marked `failed` with an "Interrupted — the server restarted while this backup was in progress." message and a `finished_at`, and every affected target's status mirror is resynced to its most recent resolved (`ok`/`failed`) run, or `never_run` if none.

## [2.10.2] — 2026-06-01

### Added

- **TS Pro Backup — an off-site, end-to-end-encrypted backup destination.** A fourth backup `kind` (`tspro_backup`) joins FTP/SFTP/Dropbox, targeting a dedicated [`tspro-backup`](https://hub.docker.com/r/hyprlab/tspro-backup) server over its `/api/v1` HTTP API. New `app/pubkey.py` implements the client half of a hybrid ECIES scheme (`TSPEPK01` envelope): ephemeral X25519 → HKDF-SHA256 → AES-256-GCM, streamed in 1 MiB blocks so multi-GB archives cost O(1) memory. The backup server issues each site an X25519 keypair and advertises the **public** key via `/api/v1/ping`; `TSProBackupBackend` (in `backup_backends.py`) encrypts every archive to that key before upload, so the server only ever stores ciphertext it cannot read. The matching **private** key is held by the operator out-of-band and is only ever supplied at restore — it is never stored in TS Pro. New `BackupTarget` columns `api_base_url`, `api_key_enc` (Fernet), and `e2ee_public_key` (additively migrated); the backend learns chunked-upload capability + chunk size from `/ping` and splits large ciphertext so a body-size-limited proxy (e.g. Cloudflare's 100 MiB cap) can't reject it.
  - **Wizard + edit integration.** The backup wizard gained a TS Pro Backup option on step 1; step 2 collects the API endpoint + per-site key; **Test connection** pings the server, *pins* its current public key on the target, and shows the key's fingerprint (`tspro_fp` Jinja filter) so the admin can confirm it against the backup server's console. A server-side key rotation is surfaced as an error rather than silently re-pointing backups at an undecryptable key. The encryption-at-rest step is replaced by an "end-to-end encrypted automatically" notice (the passphrase layer is never double-wrapped on top of `TSPEPK01`).
  - **Restore + recovery.** The target's Restore page accepts the site's `tspsk_…` private key and decrypts by *content* (magic bytes), not file extension. The data-import flow (`_decrypt_if_encrypted`) also learned the `TSPEPK01` envelope, so an operator can recover directly from a downloaded `.enc` by pasting the private key into Settings → Import even when the Restore page isn't reachable. Legacy passphrase bundles (`TSPENC01`) continue to work unchanged.
- **Watchtower notification chips are now pinned to the tab that owns them, plus a "Needs attention" widget on the Overview.** The sidebar Watchtower quicknav button already showed a combined attention count, but once an admin clicked through there was nothing indicating *which* of the six tabs the number lived in. Each attention source now renders a colour-coded chip on its owning tab in `templates/watchtower/_tabs.html` — `recovery_contacts_abuse_count` (danger/red) on **Overview** (where the flagged-requests panel lives), `locked_accounts_count` (blue) on **Access**, and `pending_access_count` (warn/amber) on **Requests** — using the same three counts already provided by `inject_globals()`, so no new queries were added. The Overview also gained a **Needs attention** card (`templates/watchtower/overview.html`) that lists every active item with an icon, count badge, one-line description, and a clickable row linking straight to the area needing attention (`#wt-rc-abuse`, `/watchtower/requests`, `/watchtower/access`); it collapses to a green "All clear" line when nothing is pending.

### Fixed

- **Synchronous backup runs no longer 500 with `DetachedInstanceError`.** The "run now" button and the wizard's first run read `run.status` after the app context (and its session) tore down, raising on a detached instance whose attributes had been expired by commit — masking the real outcome. `run_target()` now `refresh()`es and `expunge()`es the row before returning so the status stays readable after detach.
- **`.nav-badge-warn` now renders amber instead of brand-blue.** The warn modifier was defined *before* the base `.nav-badge` rule in `app.css`, so the base brand-blue background overrode it by source order (the same trap `.nav-badge-danger` already sidestepped by being defined after the base). Moved the warn rule below the base so the amber colour wins everywhere it's used — including the new Watchtower Requests-tab chip and the existing pending-access quicknav chip.

## [2.10.1] — 2026-05-31

### Added

- **API-relay connection test + live status pill (Settings → Domain / Email).** The API-relay transport gained a **Test connection** button and a colour-coded status pill (Connected / Not connected / Not tested) that surfaces the relay's reachability and API-key validity *without sending a message*. The Test button validates the URL + key typed into the form **before** they're saved; opening the Email tab re-probes the saved relay so the pill reflects the live connection, and a failure shows the underlying reason (a rejected key, an unreachable host, etc.). Backed by a new `POST /settings/relay-test` route and `app/mail.py`'s `relay_health()`, which calls the relay's Bearer-authenticated `GET /api/health` (added in [`hyprlab/tspro-relay`](https://hub.docker.com/r/hyprlab/tspro-relay) **v0.1.1**) and falls back to an auth-only `POST /api/send` probe for older relays — so the key is still validated without delivering mail. New `SiteSetting` columns `relay_status`, `relay_status_detail`, and `relay_checked_at` (additively migrated) persist the last outcome for the pill's initial render.

### Changed

- **Saving changed relay credentials clears the cached connection-test result**, so the pill never claims "Connected" against a URL or key that no longer applies — the Email tab re-probes on its next open to refill it.

## [2.10.0] — 2026-05-30

### Added

- **Email relay transport — an alternative to direct SMTP for hosts that block outbound SMTP ports (e.g. DigitalOcean).** Under **Settings → Domain / Email**, a new **Sending method** selector toggles between **Direct SMTP** and **API relay (HTTPS)**. In relay mode TS Pro POSTs each message as JSON over HTTPS to a companion relay container ([`hyprlab/tspro-relay`](https://hub.docker.com/r/hyprlab/tspro-relay)) that performs the actual SMTP delivery, so SMTP credentials never need to live on the app host. New `SiteSetting` columns `mail_transport`, `relay_url`, and `relay_api_key_enc` (Fernet-encrypted, additively migrated); the API key field follows the same "leave blank to keep / clear" pattern as the SMTP password.
- **`SiteSetting.mail_ready()`** — a transport-aware helper that reports whether outgoing mail is configured for the *active* transport (relay needs a URL + From address; SMTP needs a host + From address). `app/mail.py`'s `send_mail()` now branches on `mail_transport`, with `_send_via_relay()` handling the HTTPS POST (base64 attachments, Reply-To, JSON error surfacing).

### Changed

- **All notification call-sites now gate on `mail_ready()` instead of `smtp_host`**, so access-request emails, contact-form sends, recovery-contact alerts, and backup-failure alerts all work under either transport. The frontend Reply-To sender delegates to the relay in relay mode.
- **The Email settings UI hides the SMTP server fields when API relay is selected** (and shows the relay URL / key fields instead), driven by the sending-method toggle, so only the relevant fields are visible. The test-send reports which transport it exercised.

## [2.9.5] — 2026-05-30

### Added

- **Guided Zoom Meeting launcher — a stepped, blur-backdrop wizard on the backend meeting detail page.** Online/hybrid meetings gain a **Launch Zoom Meeting (Guided)** button above the Zoom ID/passcode block that opens a modal walking a host through three steps: **Sign in** (warns hosting needs a Mac/Windows/Linux desktop — not iOS/Android/Chromebook — and shows the assigned account login + click-to-copy password with reveal), **Get code** (reminds the user to click *"Or alternatively, Verify via one-time passcode"* rather than "Allow on other devices", then retrieves the OTP — see below), and **Start the meeting** (a Launch button on the start URL plus Meeting ID/passcode to copy, and a caveat to sign out of any other Zoom account in the browser first). Each step carries an annotated screenshot that opens in a lightbox; the stepper circles at the top are clickable (and keyboard-accessible) to jump between steps.
- **Automatic OTP-code retrieval over IMAP (`app/otp_fetch.py`).** A new fetcher logs into the shared OTP inbox read-only (IMAP `EXAMINE` — never marks mail read), finds the freshest Zoom sign-in code, parses the 6-digit passcode, and returns it with the email's own timestamp. Stripping `<head>`/`<style>`/`<script>` first keeps embedded CSS/font-URL digits from polluting the search, and a hint-scored extractor (anchored on "expire", "passcode", "verification"…) isolates the real code over stray numbers (map coordinates, dates, phone numbers, zips). Backs the wizard's Step 2, an inline **Retrieve latest code** button on the meeting detail OTP Email section, and the OTP Email widget on the **Zoom Accounts** page — all sharing one `initOtpFetch()` handler via a `[data-otp-widget]` container, so seasoned hosts can pull a code in place without opening the wizard.
- **IMAP mailbox settings in Settings → Security → Zoom OTP Email.** The existing OTP-email credentials gained IMAP server / port / SSL / optional username / mailbox / optional app-password fields (encrypted via Fernet, additively migrated). Username/password fall back to the email + password above when left blank.
- **Location now resolves to its full address with an Open-in-Maps link.** The meeting detail Location card shows the saved Location's complete address (not just the name) plus an **Open in Maps** button (the record's `maps_url`, else a Google Maps search). Resolution moved to the route with tolerant matching (exact normalized match, then a difflib similarity ≥ 0.86 fallback) so a one-character typo in the meeting's free-text location still resolves.

### Changed

- **The "Retrieve latest code" button now polls the inbox for up to 3 minutes.** Zoom is slow to send the passcode email, so a single check usually came up empty. Clicking Retrieve now keeps checking every ~6 seconds (showing a spinner and "Checking for code…") until a code lands or 3 minutes elapse; it stops early on a configuration/login error. Backed by a new `retryable` flag on the fetch response (the "no email/code yet" and transient-network cases are retryable; config/login errors are terminal). Copy updated to "it may take up to a minute to retrieve a code".
- **A live expiry countdown is shown next to a retrieved code.** Zoom codes die 10 minutes after the email is sent, so the fetch response carries `expires_in_seconds` (`600 − age`) and the client renders a ticking `m:ss` countdown beside the code — green normally, amber under a minute, and a red "Code expired — request a new code from Zoom." at zero. Wired into all three retrieve spots (wizard, meeting detail, Zoom Accounts) via the shared `initOtpFetch()` handler.
- **OTP section renamed to "Zoom One-Time-Passcodes (OTP)"** everywhere it appears (meeting detail, Zoom Accounts page, Settings → Security), and on the meeting detail page it's wrapped in a `zg-card` panel matching the Schedule/Location cards.
- **Meeting detail page restyled into a balanced two-column card layout.** The Zoom section is wrapped in its own `data-card` (brand-accent panel) in the right column, the full-height vertical divider is gone, the logo moved into the left column so the Zoom card rises to the top, and the Schedule and Location sections sit in their own card-style containers. The 50/50 grid is preserved even for in-person meetings (the right column simply renders blank).
- **OTP code freshness window tightened to 10 minutes, and the newest code always wins** when several arrive in the window (ranked by Zoom-origin, then code confidence, then recency — so a genuine code can't be hijacked by a stray number in a newer non-code notice).
- **Click-to-copy chips render in Inter with normal letter spacing, and the "Click to copy" tooltip now has a green background.**

### Fixed

- **OTP search no longer misses codes near the UTC midnight boundary.** IMAP `SINCE` compares against each message's `INTERNALDATE` in the *mail server's* timezone (DreamHost is US-Pacific), so a code arriving just after UTC midnight was dated the previous day server-side and excluded. The `SINCE` window is widened by a day to absorb any server offset; the precise per-message UTC timestamp check still enforces the real freshness window.
- **`/api/live-meeting` (and any `/api/*` background poll) no longer skews visitor metrics.** The utility bar polls `/api/live-meeting` every 30s on every public visitor; those machine requests were being recorded as `VisitorEvent` rows and inflating totals and the top-paths list. `_should_skip` now drops all `/api/*` requests at record time, and a shared `_NO_API` clause excludes any historical `/api/*` rows from every aggregation (totals, daily series, uniques, top paths/referrers, device/browser/OS donuts, hourly distribution) — non-destructively, without deleting the rows.

## [2.9.4] — 2026-05-29

### Added

- **Dynamic-background picker reorganised into Background + Options tabs with a live preview.** The modal now leads with a fixed preview band (`.dynbg-modal-preview`, a sibling between `.modal-head` and the scroll body so it sits flush under the title bar and nothing scrolls above it) that re-renders on every settings change — preset, overlay, colours, pastel strength, randomize toggles, and per-preset knobs all repaint the sample in place. The **Options** tab merges the former Overlay + Colours panels and only shows the controls that apply to the active preset (driven by a new `PRESET_CAPS` capability spec stamped onto the panel as `data-dynbg-preset-caps` JSON), so admins never see a knob that does nothing for the chosen background.
- **Per-preset tuning knobs.** A generic `knobs` JSON dimension (validated/scoped by `dynbg.normalize_knobs` against `PRESET_CAPS`, stamped as CSS custom properties by `knobs_to_css_vars`) carries each preset's sliders without per-field plumbing. Dotted grid exposes Dot size / Spacing / **Rotation** / Opacity; diagonal lines exposes Angle / Spacing / Opacity / Thickness. Round-tripped end-to-end through `routes.py`, `frontend.py` template settings, the block editor, and the page-hero modal.
- **Size + Intensity on every texture overlay.** Previously only Noise grain was tunable; Scanlines, Linen, Vignette, Crosshatch, and Dot weave now each expose a Scale (`--fe-dynbg-ov-scale`) and Intensity (`--fe-dynbg-ov-opacity`) slider via the new `OVERLAY_KNOBS` spec, with per-overlay slider bounds set in the modal. Defaults of ×1 reproduce the original look so existing saves render unchanged.
- **Foreground/background colours for the pattern presets.** Dotted grid and diagonal lines are now two-colour presets labelled **Dots/Lines** + **Background** — Colour 1 (`--fe-dynbg-c1`) drives the dot/stroke colour and Colour 2 (`--fe-dynbg-c2`) the surface fill (light + dark). Custom colours now actually affect these patterns; leaving a slot blank falls through to the brand token.
- **Server-randomised picker thumbnails.** `dynbg.thumb_style()` seeds each catalog tile with a fresh random palette + random positions per page load, so the picker reads as a lively sample set rather than identical brand-default renders.
- **Animated mobile menu reveal (Recovery Blue).** Tapping the hamburger now slides the primary nav dropdown down with an eased fade (`@keyframes feMobileMenuDrop`, 280 ms `cubic-bezier(0.2, 0.8, 0.2, 1)`), and the mega-menu panel uses the SAME entrance on mobile (≤ 880 px) regardless of the desktop panel-fade toggle, so opening either reads as one consistent motion instead of a hard cut. Both replay on each open via their `.fe-nav-open` / `.open` class; gated by `prefers-reduced-motion`.

### Changed

- **Dynamic-background recipes extracted into a shared `app/static/css/dynbg.css`**, now linked by both the admin shell (`base.html`) and the public frontend templates so the picker's live preview and thumbnails render the real recipes. These rules are no longer duplicated in `frontend.css` — single source of truth.
- **Unset custom-colour slots display a ∅ null glyph** in the picker chips instead of the brand-default blue swatch, so an admin can tell at a glance which slots are overridden vs. falling through to the theme token.
- **Default randomize-on for the presets that have movable parts.** Aurora blobs / mesh / bands default the randomize-colours (and positions, where applicable) toggles on when first picked; the deliberate fg/bg pattern presets default them off.
- **Footer signed-in auth buttons are left-aligned and wrap.** The "Return to dashboard" + "Logout" pair in the `admin_login` footer block now sits left-aligned with a 1 rem gap (was pushed to opposite column edges via `justify-content: space-between` + `margin-left: auto`) and wraps to a second line when the block is too narrow.
- **More breathing room under the mobile hamburger dropdown.** The Recovery Blue mobile nav panel gained an extra 1 rem of bottom padding (`8px 20px calc(16px + 1rem)`) below its last button.

### Removed

- **Retired the Starfield, Noise paper, and Spotlight glow base backgrounds.** All of their catalog entries, CSS recipes, and supporting code were removed. The six texture *overlays* (Noise grain, Scanlines, Linen, Vignette, Crosshatch, Dot weave) are unaffected. Any surface previously set to one of the three retired presets falls back to "no dynamic background" (its solid colour / uploaded image still renders).

### Fixed

- **Dotted-grid rotation now tiles across the whole surface instead of a narrow band.** The dots layer was only oversized `inset: -30%` (≈1.6×), so on a wide/short (or tall/narrow) surface a near-90° rotation shrank the dotted region to a band the width of the *short* side — a per-axis-percentage limitation (`inset`/`width %` can't size off the *longer* dimension). `.fe-dynbg-dotted-grid` is now a CSS size query container and the dots layer is a centred square sized `200cqmax` (2× the host's longest side); a centred square of side 2·max always exceeds the host's diagonal, so the lattice fully covers at any angle and aspect ratio.
- **The pastel-strength slider now live-updates the picker preview.** Dragging it re-pastelises the in-modal sample immediately (the admin shell is light mode, so the preview applies the pastel directly to `--fe-dynbg-cN`) instead of only taking effect after save.
- **Recovery Blue header is now fully sticky on mobile.** The shared headroom script still slides the header up on scroll-down at desktop widths, but the transform is neutralised at ≤ 880 px (`.fe-header-recovery.fe-header-hidden { transform: none }`) so the helpline bar + hamburger stay pinned and reachable while scrolling instead of hiding.
- **Mobile utility bar no longer reveals a neighbouring item's pill at rest.** The horizontal swipe strip's snap "pages" were sizing to their content width — a percentage `flex-basis` collapses to content inside a horizontal scroll container — and the strip retained the header's inline side gutter, so each page was inset and the gutter exposed the adjacent item. Pages now pin to the full viewport via `min-width: 100%` (which resolves against the container's definite width), the strip is forced full-bleed with `padding: 0 !important` (beating the inline gutter, mirroring the existing `max-width: none !important`), and `overflow: hidden` clips any container wider than the viewport so nothing bleeds past a page edge.

## [2.9.3] — 2026-05-28

### Added

- **Per-template "Card body preview" setting on the announcements_list and events_list customize panels.** New radio + character-count input on `tpl_customize_panel` (gated on `kind in ('announcements_list', 'events_list')`) stores `card_body_mode` (`'full' | 'truncated'`) and `card_body_max_chars` (clamped 50..2000, default 200) into the per-template settings leaf via `frontend_template_settings_save`. The character input is `disabled` until the truncated radio is selected; an inline IIFE re-gates it on the fly. `frontend.py::template_settings` was extended to include the two new keys in its passthrough allowlist — without this the loader silently dropped the keys and persisted saves wouldn't apply on the public render. **(Fixed in same commit.)**
- **`_announcement_card.html` reads the mode + char cap from `_announcements_list_tpl`** (the dispatcher template's scoped variable). Truncated mode slices `ann.body` via Jinja's `truncate(N, True, '…')` BEFORE piping through `markdown_block`, so the trailing ellipsis lands inside the rendered paragraph. Default mode = `full` — preserves the legacy render for sites that haven't touched the setting.
- **`_event_card.html` adds a new `.fe-events-card-body-preview` block** rendering `ev.body` under the existing `ev.summary` line, controlled by the same mode + cap pair read from `_events_list_tpl`. Default mode = `truncated` at 200 chars — events historically rendered only `summary`, so an unbounded body would balloon every card; the opinionated default keeps cards compact while letting admins flip to full for long-form previews. The Magazine "More events" tiles force-compact via the include's `compact=true` and bypass the new block entirely.
- **"Read more ›" link on every list card.** Renders unconditionally at the bottom of `.fe-announcements-card-body` and `.fe-events-card-body` (and on the Timeline layout's `.fe-events-tl-card`), independent of body length or truncation setting. Targets the post's detail URL via `post_url(...)`. New `.fe-card-read-more` CSS class — accent-coloured weight 600 text with a `›` chevron that slides 3px on `:hover` / `:focus-visible` (motion gated by `prefers-reduced-motion`). Timeline variant carries `position: relative; z-index: 2` so the visible link's pointer events win over the card's absolute `.fe-events-tl-card-link` overlay.

## [2.9.2] — 2026-05-28

### Added

- **Pastel-strength slider on the dynamic-background picker.** Replaces the previous binary "Use pastels in light mode only" checkbox with an integer 0-100 slider + live numeric readout. `dynbg.normalize_pastel_strength()` accepts and coerces legacy booleans (`True` → 100, `False` → 0), ints, and numeric strings; `pastelize(hex_str, strength=100)` lerps between the source HSL values and the full pastel target so intermediate slider positions produce intermediate paleness. `encode_config()` persists the int (omits when 0); `decode_config()` returns the int (legacy boolean records resolve to 100). `colors_to_css_vars()` and the per-template settings JSON leaf (`bg_dynbg_pastel_light`) carry the strength end-to-end. Form-parse paths in `routes.py` now pass the raw form value through and let `encode_config` clamp.
- **Themed featured-image elevation on detail pages.** New CSS rule on `.fe-event-detail-cover` (Classic) and `.fe-event-time-cover` (Timeline) emits an `lg` shadow at rest, expanding to `xl` on `:hover` / `:focus-visible` / `:focus-within`, with the colour driven by new `--fe-color-card-primary-shadow` + `--fe-color-card-primary-shadow-dark` CSS variables emitted from `design.py::card_chrome_css_vars`. Light/dark variants composed via `color-mix(in oklab, var(--…) <alpha>%, transparent)`. Transition is a flat `box-shadow 200ms ease` (no theme-token indirection so the timing stays predictable across themes). Border on the Classic cover stripped (`border: 0`) and the legacy `translateY(-3px)` hover lift overridden with `transform: none` — elevation now reads as pure shadow expansion, no jumping.

### Changed

- **Detail-page hero is now a 33 % / 66 % split** between the featured-image column and the body column (previously a fixed 427 px / 1fr). The fixed `height: 320px` on `.fe-event-detail-cover` was also dropped so the cover scales with the column width via its `aspect-ratio: 4/3` instead.
- **Pastel target at strength 100 is now ~50 % paler than the previous all-or-nothing pastel band.** The legacy full-pastel target (`min(sat, 0.339)`, lightness 0.69–0.75) is now halved on saturation and pushed halfway toward pure white on lightness, landing in cream / blush / mint territory. `#ff0000` at strength 100 now resolves to `#ded0d0` (was `#ca9595`).
- **Meeting detail logo bumped to 240 px on desktop** across all four meeting-detail layouts. Both the classic-specific `.fe-meeting-detail-head-logo .fe-meeting-logo` rule and the shared base `.fe-meeting-logo` rule updated; the `max-width: 600px` mobile override (140 px) is preserved.

## [2.9.1] — 2026-05-28

### Fixed

- **Dynamic Background picker rendered BEHIND the template-edit modal that triggered it.** Both modals had `z-index: 100`; same-z-index siblings stack by DOM order. The `#dynbg-picker-modal` lives in `base.html` (early DOM), but the per-template settings modal on `frontend_templates.html` is built dynamically via JS and `document.body.appendChild`'d at runtime — landing AFTER the picker in the DOM, so the picker painted under it. Bumped `#dynbg-picker-modal`, `#media-picker-modal`, and `#icon-picker-modal` to `z-index: 105` (above content modals at 100, below the sticky save bar at 110). Future global pickers should join the same selector.
- **Authenticated users with a public tab open showed as "persistently online on `/api/live-meeting`".** The utility bar's poller fetches `/api/live-meeting` every 30 s (and on every visibility change) when the LIVE-badge toggle is on, and `_track_last_seen` in `routes.py` only skipped `main.api_*` endpoints — but the live-meeting endpoint lives on the **frontend** blueprint as `frontend.api_live_meeting`, so each poll rewrote `last_path` to `/api/live-meeting` and refreshed `last_seen_at`, keeping the user warm forever. Added a path-based skip (`request.path.startswith("/api/")`) so background polls on any blueprint's `/api/*` route are excluded from location tracking. Match by path (not endpoint name) so future API routes on any blueprint inherit the skip automatically.

## [2.9.0] — 2026-05-28

### Added

- **Page draft slot for already-published pages.** New `Page.draft_json` (TEXT) + `Page.draft_saved_at` (DATETIME) columns capture an in-flight snapshot of every editable field (title, slug, blocks_json, layout, background, padding, SEO, colors, fonts) without touching the live row. `frontend_page_save` reads a `save_action` form field (`publish` | `draft`); the `draft` branch writes a typed snapshot dict to `draft_json` and clears it on the next publish, while the `publish` branch keeps the existing column writes and now also nulls out the draft slot atomically. Uploaded draft assets (bg / og images) still land on disk so a Publish later can reference them; un-published draft uploads are picked up by the daily orphan-cleanup pass. `frontend_page_edit` detects a stashed draft, deserialises it, expunges the Page from the session, and overlays the draft values onto the in-memory object so autoflushes during the rest of the view can't accidentally persist draft values to the live row. New `frontend_page_discard_draft` endpoint clears the slot.
- **Edit history for pages with one-click restore.** New `PageRevision` model — `page_id` FK with cascade delete, `action` ('draft' | 'publish'), `snapshot_json` (same shape as `draft_json`), `created_at`, `created_by_id` (FK to User). `_record_page_revision()` is called from both save branches; `_PAGE_REVISION_LIMIT = 50` per page, older rows trimmed in the same transaction. New `frontend_page_revisions` endpoint returns a JSON list for the editor modal; `frontend_page_revision_restore` writes the chosen snapshot into `draft_json` (non-destructive — the live row is untouched until the admin Publishes) and logs the restore as its own draft revision for audit. New `History` button + `#page-history-modal` in the editor renders the list with Draft/Published chips, local-time timestamps, author, and a Restore form per row.
- **Live-update preview window via opener polling.** `frontend/page.html` injects a poller (in `preview_mode` only) that reads `window.opener.document.getElementById('page-blocks-json').value`, debounces to 500ms ticks, and silently re-POSTs to `/_preview/page/<id>` when the JSON changes. The fetched HTML replaces `document.body.innerHTML` in place — inline scripts are cloned+replaced so lottie / dynbg / copy-script init code re-runs. Poller state lives on `window.__tspPreviewState` so it survives the body swap; an immediate post-fetch re-poll catches keystrokes that landed during the in-flight fetch. Scroll position snapshotted across each swap. Editor side just opens the named preview window once and never re-submits — the preview pulls instead of the editor pushing.
- **Throttled BlockEditor → hidden-input sync.** `editModal` input/change listeners now `editor.serialize()` and write to `#page-blocks-json` on a leading-edge + trailing-edge 150 ms throttle so continuous typing in a heading / paragraph keeps the hidden field fresh (and therefore the preview poller's reads accurate). Pure debounce previously only flushed on a typing pause; a long sentence typed without breaks left the preview stuck at the pre-typing value.
- **Yellow save bar reskinned for the page editor.** The page-edit IIFE relabels `#fe-save-bar-btn` to "Publish", injects a sibling "Save Draft" button (ghost-style, text + border tinted with the Publish button's fill `#422006` for a matched-pair look), and wires both to flip `#page-save-action` before triggering the shared `feSaveBar` save loop. A `__tspViaDraft` flag short-circuits the capture-phase reset so the draft proxy click doesn't get overwritten back to publish.
- **Top-level "Publish draft" shortcut.** Conditionally rendered in `top_actions` when `draft_active` is true — same submission path as the yellow bar's Publish button, but visible without needing a dirty edit to expose the save bar. Lets admins publish a stashed draft exactly as-is.

### Fixed

- **Two-column container scrambled child blocks on save when the cells had different lengths.** The save path round-robin-flattened cells into `data.blocks` and the load path round-robin-redistributed them, so `left=[A,B]` + `right=[C,D,E]` round-tripped to `left=[A,B,E]` + `right=[C,D]`. CSS grid's `auto-flow: row` can't express unequal columns; the fix persists cell membership explicitly as `data.cell_lengths: [2, 3]` (concat-by-cell flat list + per-cell counts). All four touchpoints updated: `page_structure.js::rebuildContainerFromRow` writes `cell_lengths`, `makeRowSplit` slices by it on initial draw, `routes.py::_page_active_tree` uses it for the structure card render, and the public `templates/frontend/page.html` + `templates/_blocks.html` container blocks emit a `.fe-pp-grid-cell` flex-column sub-wrapper per cell carrying `grid-column: N` so the actual page renders the layout as built. Legacy data without `cell_lengths` falls through to the previous round-robin distribution on every path, so existing pages are unaffected until their first save.
- **Unplaced blocks bin pills had no background / chrome and blended into the bin.** Base `.fe-page-structure .fe-page-structure-block` styles are scoped to the structure card, but the orphan bin renders inside a separate `.fe-page-orphans` section (siblings, not nested), so orphan pills inherited none of the base flex / padding / border / brand-soft bg styling — only my earlier padding override. Added dedicated `.fe-page-orphans-list .fe-page-structure-block` rules mirroring the structure card's pill chrome with `var(--panel)` background so pills read as discrete cards against the bin's `var(--panel-2)` bg, plus an explicit `gap: 8px` on the list container.
- **Status chips on the Pages list collided when a row had both a visibility chip and an "Unpublished changes" chip.** Wrapped them in `.fe-page-status-pills` (`display: flex; gap: 6px; flex-wrap: wrap`).

## [2.8.3] — 2026-05-28

### Added

- **Content-page Preview live-updates.** The Preview button on the page editor (`frontend_page_edit.html`) now opens the preview into a fixed, named window (`tsp-page-preview-<page_id>`) and the editor re-POSTs the current `blocks_json` to that window on every change to the edit form, debounced 700 ms. The structure card already dispatches `input` events from the hidden `#page-blocks-json` field whenever pills are dragged / removed / edited, so the live-update wiring just listens for those at the form level. Live-update only fires when the preview window is still open (`win.closed` check) so editing without an open preview costs nothing. Scroll position is preserved across reloads by a small companion script injected into `frontend/page.html` (preview-mode only) that stashes `window.scrollY` in `sessionStorage` on `beforeunload` and restores it on next load.

### Fixed

- **Markdown lists in admin-authored post / meeting bodies didn't render unless the author left a blank line before the dash.** The detail templates piped these fields through the `markdown` Jinja filter, which is bare Python-Markdown with no preprocessing — Python-Markdown requires a blank line before a list / heading / blockquote when it follows a paragraph, so `intro⏎- item` rendered inline. Switched to the existing `markdown_block` filter, which inserts the required blank line for the user before any list / heading / blockquote that directly follows non-blank content. Affects all four meeting-detail templates (`frontend/meetings/classic.html`, `card_stack.html`, `magazine.html`, `minimal.html`) for `meeting.description` and all four event-detail templates (`frontend/events/classic.html`, `minimal.html`, `poster.html`, `timeline.html`) for `event.body`. Event templates are reused by `/announcement/<slug>` (see `frontend.announcement_detail`), so this covers announcement bodies too.
- **SVG image blocks rendered at the SVG's intrinsic width instead of the admin-chosen `max_width_pct`** when the block sat inside a flex container with `align-items: center`. Block-level `<figure>` children of a centered flex parent only stretch when given an explicit width — `max-width` alone has nothing to clamp because the figure shrink-wraps to the SVG's intrinsic dimensions (e.g. `<svg width="452">`). The image-block renderer in both `templates/frontend/page.html` and `templates/_blocks.html` now appends `width: <pct>%` to the figure's inline styles when the src ends in `.svg` (case-insensitive, query/fragment stripped), and `width: 100%; height: auto` to the img, so SVGs scale to fill the chosen percentage regardless of their source dimensions. Raster images keep the existing `max-width: 100%` semantics so a small image in a wide figure doesn't get upscaled.
- **Unplaced blocks bin on the page builder wrapped pills horizontally with a different background**, making mixed-length labels jumble. The `.fe-page-orphans-list` zone now stacks pills vertically (`flex-direction: column; gap: 6px`) matching the structure tree, the `background: var(--panel)` per-pill override was dropped so orphan pills inherit the same `var(--brand-soft)` tint as placed pills, pill padding bumped to `10px 12px` with radius `10px`, and the bin container's radius bumped to `12px`.

## [2.8.2] — 2026-05-26

### Added

- **CSV export on Watchtower → Visitors.** New **Export CSV** button in the tab's top actions downloads the current window's metrics — daily traffic, top paths, top referrers, devices/browsers/OS — as a single CSV. Server-side aggregation reuses the same `visitor_metrics` helpers the page renders from, and the export honours the active **Unique visitors / Hits** mode so the export numbers match what was on screen.

### Fixed

- **Events auto-archive sweep was running on the server's UTC clock instead of the site-configured timezone.** `event_ends_at` is stored as naive site-local (parsed straight from the admin's HTML5 `datetime-local` input), but `_auto_archive_events` was building its cutoff from `datetime.utcnow().date()` — so an event ending at 9 pm Pacific would be flagged "past" any time after 1 am UTC the same day, and conversely a 2 am Eastern end-time wouldn't sweep until UTC midnight rolled past it. Cutoff is now `now_local_naive(site).date()`. Same fix applied to the four other places that gate on "is this event past?": `frontend._post_in_archive`, the `events_list` route, the `archive` route, `blocks.filtered_events`, and `search._events_source` + `search._archive_source`. Watchtower / visitor-metrics callers also use `datetime.utcnow().date()` but compare against UTC-stamped system rows so they're correct as-is and not touched.
- **Watchtower → Visitors daily-traffic chart polish:** legend back on the right, donut grid lines up at all viewport widths, and hover tooltips now show the exact count + date on the daily chart and the full slice breakdown on the donuts.

### Internal

- **Video Streamer module parked under `archive/video_streamer/`** — full implementation (Flask routes, `flask-sock` WebSocket ingest, ffmpeg `StreamManager`, admin UI, public HLS viewer with `hls.js`, sidebar entry, file-upload source, browser-camera source) preserved as a self-contained archive plus an `integration.patch` capturing the seven touchpoints. Not on the active code path; the archive's README documents the restore recipe (`git apply` + four `mv`s) for a future release. SiteSetting columns and the `video_stream` table left in `_migrate_sqlite` history so an upgraded DB stays compatible if the module is reinstated.

## [2.8.1] — 2026-05-26

### Added

- **Source IPs visible on Watchtower → 404s with one-click blocking.** Every row in **Top missing URLs** now has an **IPs** chevron button (route icon) that lazily fetches and inlines a panel listing the distinct IPs hitting that URL in the current window — IP, hit count, last-seen timestamp, and a per-IP **Block IP** button. Already-blocked IPs render as a red "Blocked" chip instead. The **Recent 404s** table gained a **Source IP** column plus a per-row **Block** button. Blocking from either surface reuses the existing `/watchtower/ban-ip` endpoint and returns the admin to the 404s tab; the ban reason is auto-populated with the 404 path. Powered by a new `not_found_ips_for_path()` aggregator + `GET /watchtower/not-found/path-ips` HTML-fragment endpoint; one batched `IPBlock` lookup populates the "Blocked vs Block" state per page load so there are no N+1 queries. New `NotFoundEvent.ip` column (`VARCHAR(45)`, indexed) captures source IP on every public 404 going forward — existing rows display "—" since they predate the column.

## [2.8.0] — 2026-05-26

### Added

- **Cookie Compliance module** — new "Cookie Compliance" entry under **Web Frontend → Setup** that runs a privacy/cookie banner on the public site. Module-level on/off toggle. Three prompt modes: **Notice** (informational, single dismiss), **Consent** (Accept / Reject equally prominent), and **Strict opt-in** (GDPR-compliant — non-essential cookies blocked until accept). Three regional quick-start presets (GDPR/UK GDPR, CCPA/CPRA, Generic) apply best-practice defaults — mode, copy, position — in one click. Auto-region inference (Cloudflare/Fastly/Vercel country headers + `Accept-Language` fallback) escalates EU/UK visitors to strict and California visitors to consent regardless of the configured mode (auto can only escalate, never relax). Banner copy is fully customizable (title, body, accept/reject/more labels, position: bottom-bar / bottom-left / bottom-right / modal). Visitor choice persists in a first-party `tsp_cookie_consent` cookie for a configurable lifetime (default 365 days, max 730, `SameSite=Lax`, `Secure` on HTTPS). Three **starter privacy policy generators** (GDPR / CCPA / Generic) create a fully-seeded Page and link it as the policy with one click — admin just fills in placeholder fields (organisation name, contact email, retention periods). 13 new `cookie_compliance_*` columns on `SiteSetting` with matching `_migrate_sqlite` entries; new module `app/cookie_compliance.py` owns region inference + presets + templates.
- **Privacy & cookies footer block** — draggable from the footer builder palette. Renders a "Privacy policy" pill linking to whatever's configured under Cookie Compliance plus a "Cookie settings" pill that clears the consent cookie and re-prompts the banner so visitors can change their mind later. Both pills only render when the corresponding piece is configured — the block gracefully no-ops if dragged in before Cookie Compliance is set up.
- **Unique visitors / Hits toggle** on the Watchtower **Visitors** tab and (then-renamed) Web Frontend Metrics page. Default emphasis switched from hits to **unique visitors** — the more meaningful number for "how many real people". Segmented pill toggle with a `?` tooltip explaining each mode; preference persists in `localStorage` and is restored before paint so the page never flashes the wrong side. Both sets pre-render server-side so the toggle flips instantly. KPI tiles, daily traffic chart, top paths, top referrers, devices, browsers, OS, and hour-of-day all swap their counts (and re-rank where applicable) when toggled.
- **"Manage redirects" button** on the Watchtower **404s** tab top actions, links straight to `/tspro/frontend/redirects` so the admin can hop from spotting a 404 to managing redirects without navigating.

### Changed

- **Web Frontend Visitor Metrics page is now the Watchtower Visitors tab.** All panels (rich daily-traffic chart with hover tooltips, hour-of-day strip, Devices/Browsers/Operating systems donuts, expandable Top paths / Top referrers lists, summary KPI tiles) live in one place. `/tspro/frontend/metrics` 301-redirects to `/tspro/watchtower/visitors` with the query string preserved. The Web Frontend admin subnav's "Visitor Metrics" entry, the main `/tspro` dashboard widget's "Open metrics" button, and the Web Frontend dashboard widget's "Full metrics" button all link to the new home. Both dashboard widgets now show **unique visitors** as the headline (sub-line still surfaces hits + hits/visitor ratio); the sparkline in the Web Frontend widget switched from hits to uniques to match.

### Fixed

- **Sidebar quicknav pills (Web / View / Watchtower) no longer get an underline on hover.** They inherited an underline from the global `a:hover { text-decoration: underline }` rule because `.sidebar-quicknav-btn:hover` was setting bg/color/border but not `text-decoration`. Added the explicit override.

## [2.7.5] — 2026-05-26

### Added

- **Create a redirect from any 404 in one click** — every row in the **Top missing URLs** and **Recent 404s** sections of Watchtower → 404s now has a **Redirect** button. Clicking it opens a modal pre-filled with the source path; type the target, save, and a 301 is added to the `UrlRedirect` table without taking you off the page. The row in-place swaps to a "redirected" chip so you can immediately spot which URLs you've handled and keep going through the list. New JSON endpoint `POST /watchtower/not-found/redirect` (CSRF-protected via the global `X-CSRFToken` fetch wrapper); validation mirrors the full Redirects admin page.
- **Wildcard redirects** — source paths ending in `/*` (e.g. `/swag/*`) now match every URL under that prefix and land them all on the literal target. Exact-match rules always win over wildcards; among wildcards the longest prefix wins, and the `/` boundary keeps `/swag/*` from accidentally catching `/swagger`. The Watchtower modal grew a **Use `/*`** helper button that converts the clicked 404 path into a parent-prefix wildcard, and the Redirects admin page (`/tspro/frontend/redirects`) explains the syntax. Validation rejects `*` anywhere other than a trailing `/*`, a bare `/*`, `*` in the target, and self-loops where the target falls under the wildcard prefix.
- **Expandable Top missing URLs / Top paths / Top referrers cards** on both the Watchtower **404s** and **Visitors** tabs. Each card shows 30 rows initially and a **Show 30 more** button below the list reveals the next batch with a quick fade/slide-down keyframe (220 ms cubic-bezier, ~8 ms per-row stagger; respects `prefers-reduced-motion`). The card-head meta updates live to "showing X of Y" and the button hides itself when the pool is exhausted. Server now fetches up to 300 rows for these lists so most expand sessions don't need another round-trip. The expander lives in `app/static/js/app.js` and matches any `[data-wt-expand]` / `[data-wt-expand-btn]` pair.

### Fixed

- **Watchtower → Visitors "Hour of day" chart was rendering as 24 flat 1-px ticks** even with thousands of views in the window. Root cause: `.wt-hourly` was using `align-items: flex-end`, which sized each column to its tiny tick label instead of stretching to the 140 px container; the inner `flex: 1` track then collapsed to ~1 px, leaving the bars' percentage heights with no reference. Changed to `align-items: stretch` (with `min-height: 0` on the column + track for safe flex shrinking); tracks keep their own internal `align-items: flex-end` so bars still bottom-align. Hour labels now show under **every** column (was every 4th).

## [2.7.4] — 2026-05-26

### Added

- **Recovery Contacts page template on Web Frontend → Templates** — the public `/contactlist` page now has its own card in the Templates list, modelled on the Contact page template and uniform with every other template: a "Directory + form" style card, the shared Customize panel (background / fonts / sizes), and page-level controls for the heading / subheading / Markdown intro plus container width. These appearance settings moved here out of the Forms admin (new `frontend_recovery_contacts_template_save` route; `recovery_contacts` registered as a template kind). The Forms page keeps the form mechanics (visibility, admin alerts + recipient, submit-button label, success message, bot protection) and links up to the new section — and no longer writes the moved fields, so saving it can't clobber them. No schema changes: reuses the existing `recovery_contacts_*` columns + `frontend_template_settings_json`.

### Changed

- **Template Edit modals show a single save bar.** Editing inside a template modal previously surfaced two "Unsaved changes" bars — the global yellow bar pinned to the page *and* a second one in the modal footer. The redundant in-modal bar is gone; modal edits now commit through the one global save bar (`#fe-save-bar`), which already stacks above the modal, batches every dirty section, and keeps the modal open after saving. Inline per-section Save buttons stay hidden inside the modal and a stray Enter routes through the global Save instead of a full-page reload.
- **More breathing room between paragraphs** in the body text of announcement cards on the `/announcements` list (cards view) — `1.1em` paragraph margins, with the first/last paragraph still flush to the card edges.

### Fixed

- **"Contact us" button on the Recovery Contacts page no longer shows an underline on hover.** Being an `<a>` styled as a button, it was inheriting the generic frontend link-hover underline (`.fe-page a:hover`); a higher-specificity rule now suppresses it. (The Contact page's submit is a `<button>`, so it was never affected.)

## [2.7.3] — 2026-05-25

### Added

- **Phone numbers are formatted for display** on the public Recovery Contacts directory + PDF (stored values are untouched). North American numbers are hyphenated — `202-555-0100`, or `1-202-555-0100` with a leading 1 — and numbers carrying any other country code are rendered in that country's standard international style via libphonenumber (e.g. `+44 20 7946 0958`), even when the `+` was omitted. Unparseable/partial numbers show exactly as entered. New dependency: `phonenumbers` (`app/phone.py`, registered as the `phone_fmt` Jinja filter).
- **"Contact us" call-to-action on the Recovery Contacts page** — a divider-topped section showing the Contact page's subheading and a button through to the public contact form. On desktop it sits under the directory cards; on mobile it moves to the bottom of the page, below the form. Only shown when the contact form is enabled.

### Fixed

- **Utility-bar button labels no longer wrap on mobile** — items like "Print List" / "Contact List" stay on one line (the bar is already a horizontal swipe strip), via `white-space: nowrap` on the utility-bar leaf items.

## [2.7.2] — 2026-05-25

### Changed

- **Signed-in admin button renamed to "Return to dashboard"** (was "Back to TS Pro dashboard") across all three mega-menu variants (`classic`, `recovery-blue`, `themed`) and the footer admin block. The admin nav-link editor help text was updated to match.
- **Recovery Contacts form settings** — added a 1 rem gap between the two toggle rows in the "Admin email alerts" section, and clarified the removal-alerts toggle copy to make explicit that the admin is emailed **only after** the person clicks the confirmation link (so you're never asked to remove someone who hasn't confirmed they want off the list — no behaviour change from 2.7.1).

## [2.7.1] — 2026-05-25

### Added — Recovery Contacts: anti-abuse on self-service update/removal

Hardens the public update/removal flow against malicious requests aimed at a listing's owner, and surfaces what it catches in Watchtower.

- **24-hour update rate-limit** — a second update request against the same listing within 24 h is rejected with a "wait 24 hours" message; the second submission's data is **never ingested**, and the attempt is flagged. Tracked via `RecoveryContact.last_update_request_at`. The "I'm updating my existing entry" block now states the once-per-24h limit.
- **"I didn't submit this" link** — every update/removal confirmation email now carries a second link beside the confirm link. Clicking it discards the pending request and **locks the listing against any update/removal request for 7 days** (`RecoveryContact.requests_locked_until`); the confirmation page reports the request was discarded. While locked, both update and removal requests are refused.
- **Watchtower panel + attention chip** — a "Recovery Contacts · flagged requests" panel on the Watchtower **Overview** tab lists each flagged request (rate-limited 2nd update or owner-disavowed) with the requestor's IP, a one-click **Block IP** (reusing the IP blocklist), and **Resolve**. Unresolved flags drive a red attention chip on the Watchtower sidebar quicknav and an anomaly callout. Listings with flags/locks also show **Flagged** / **Locked until …** badges in the Recovery Contacts admin table.
- **Data model** — new `RecoveryContactAbuse` table (kind, targeted listing snapshot, requestor IP, attempt count, lock deadline, resolved state) + a `record_recovery_contact_abuse()` helper that bumps an existing unresolved row instead of duplicating. New `recovery_contact` columns patched in via `_migrate_sqlite()`; the abuse table is created by `db.create_all()`. New audit-log events: `update_rate_limited`, `disavowed`, `request_blocked`.

### Added — Recovery Contacts form & directory refinements

- **"Contact me by email through the site" is on by default**, and is **force-checked + locked** whenever a member hides both their phone and email — so there's always a way to reach them.
- **"Need help?" link** at the foot of the form, pointing to the public `/contact` page.
- The **"available to sponsor"** checkbox now sits below the "contact me by email" option.

### Changed — Recovery Contacts polish

- **Directory cards adopt the Primary card design tokens** (`--fe-color-card-primary-bg/border`, plus the `-dark` variants) and join the shared `.fe-card-primary` shadow/hover aggregator, so they match meeting/submission cards in every theme and dark mode.
- **Pale-green tint** on the "I'm updating my existing entry" block (mirrors the pale-pink removal block); checking **"Remove me from the list"** now greys out and disables every other field except Name + Email.
- **PDF**: contact-only listings (phone + email both hidden) now print **"Contact through the site — <site>/contactlist"** as a clickable link — the visible text drops the `https://` while the link still targets the full `https://` URL.
- Removal-block copy now ends "Use the email from your listing."

### Fixed — Recovery Contacts live search

- Typing in the directory search now actually **hides non-matching cards** until the box is cleared — the card's `display: flex` had been overriding the `[hidden]` attribute, so excluded entries stayed visible.

## [2.7.0] — 2026-05-25

### Added — Recovery Contacts module

A new self-service member directory: visitors add themselves (name + phone + email), pick exactly what shows publicly, and reach each other directly. Public page served at **`/contactlist`**; admin management lives at **TS Pro → Recovery Contacts**; settings live under **Web Frontend → Forms → Recovery Contacts**. Off by default and 404s when disabled, like every other module surface.

- **Public directory + submission form** (`app/frontend.py`, `templates/frontend/recovery_contacts.html`). Two-column layout inside the shared dynbg section so themes + dark mode flow through automatically: the member list (with header chip/title/subheading) on the left, the submission form on the right. Email is required; phone is optional. Entries appear only after an admin approves them.
- **Per-entry display control** — each member chooses to show their phone, email, both, or neither (`show_phone` / `show_email`, surfaced via the `public_phone` / `public_email` model properties). An admin can adjust visibility per row afterward.
- **"Available to sponsor"** opt-in adds a red-heart badge to the listing so members seeking a sponsor can spot them.
- **Private "Contact me" relay** — opting into *Let people contact me by email through the site* adds a **Contact me** button that opens a modal; the message is emailed to the member with **Reply-To set to the sender** so their address is never exposed (`_send_with_reply_to`). Honeypot + Turnstile protected. The backend shows a contact-count chip per member. This box is **checked by default**, and is **forced on + locked** whenever the member hides both phone and email — so there's always a way to reach them.
- **Double opt-in update & removal** — checking *I'm updating my existing entry* or *Remove me from the list* matches the member **by email** and sends a confirmation link. Clicking the link **applies the change automatically** (update overwrites the matched entry; removal deletes it) with **no admin approval** (`/contactlist/confirm/<token>`). Unconfirmed requests still surface to the admin to action manually. The removal block greys out and disables every other field except Name + Email; the update block is tinted pale green, the removal block pale pink.
- **Live search** filters the directory as you type (name / phone / email, plus the keyword **"sponsor"**) and hides non-matching cards until cleared.
- **Branded PDF** of the directory via WeasyPrint at **`/contactlist.pdf`** — honours the active `?q=` filter, stacks the logo over the public URL, centres the title, and downloads as `<Site-Name>-Recovery-Contacts_<yyyymmdd>.pdf`. Listings reachable only through the site (phone + email both hidden) note **"Contact through the site — https://<site>/contactlist"** in place of empty phone/email cells.
- **Admin backend** (`app/routes.py`, `templates/recovery_contacts.html`): pending-review table with per-request match panels (Apply update / Approve as new / Remove / Dismiss), a published table with inline visibility toggles + per-row edit, a **manual add** modal, and an **Activity log** (audit trail) of submissions, email confirmations, relayed contacts, and every admin action — each row carrying the actor (visitor vs named admin), timestamp, and IP.
- **Integrations** — sidebar entry with a pending-count badge, inclusion in the dashboard **Forms** widget, an entry in **Web Frontend → Forms** (`app/forms_registry.py`), and **admin email alerts** (toggleable for new entries and for removals).
- **Data model** (`app/models.py`) — new `RecoveryContact` table (display flags, sponsor/contact opt-ins, contact count, shared confirmation token for update+removal, self-referential `matched_entry_id`) and `RecoveryContactLog` table for the audit log, plus a `log_recovery_contact()` helper. New `recovery_contacts_*` columns on `SiteSetting`. Tables are created by `db.create_all()`; all additive columns are patched in via `_migrate_sqlite()` (race-tolerant for the 2-worker gunicorn setup). Legacy `/phonelist` 302-redirects to `/contactlist`.

### Changed — Directory cards adopt the Primary card design tokens

The Recovery Contacts list cards now read surface + border from the Primary card tokens (`--fe-color-card-primary-bg` / `--fe-color-card-primary-border`, with the `-dark` variants) and join the shared `.fe-card-primary` shadow/hover/transition aggregator, so they match meeting/submission cards in every theme and dark mode.

## [2.6.1] — 2026-05-24

### Added — Neobrutal theme

A seventh frontend theme: **neobrutalism** — colourful flat surfaces (yellow / pink / cyan / lime), thick black borders, hard offset drop-shadows (no blur), chunky Archivo Black headings, and controls that "press" on click (translate + shadow shrink). Styles every region — header, mega menu, homepage, footer, list/detail pages — in both light and dark; in dark mode the canvas goes near-black while the bright blocks stay colourful with their text pinned to ink for legibility (`app/static/css/themes/neobrutal.css`).

- **Geometric hero backdrop** — a faint graph grid plus bold black-outlined shapes (circles + a tilted square) scattered to the corners, drawn entirely in CSS on the hero's `::before` / `::after`.
- **Randomised on each load** — `neobrutal_hero_css_vars(site)` (`app/design.py`, registered as a Jinja global and injected onto `<body>` in `frontend/base.html`) emits fresh random positions per request, so the primitives re-scatter on every refresh. Each shape roams a generous region within its own corner so the centred headline always stays clear; the square's rotation randomises too. No JavaScript — server-rendered, so no flash.
- Newly vendored font: **Archivo Black** (`app/static/fonts/archivo-black/`). Registered in the font catalog + theme registries (`fonts.py`, `frontend.py`) with full design tokens (`design.py`, default light mode).

### Fixed

- Neobrutal footer location cards no longer darken to near-black on hover (the shared force-dark hover rule was burying the black card text) — the hover now re-asserts the bright surface; its feedback is the lift + larger hard shadow.

## [2.6.0] — 2026-05-24

### Added — Four new frontend themes (Modern Dark, Cyberpunk, Sanctuary, Terminal)

Beyond Classic and Recovery Blue, the Web Frontend now ships four complete themes, each styling every public region — header, mega menu, homepage, footer, and all list/detail pages — in both light and dark mode:

- **Modern Dark** — deep-indigo "mission control" canvas with a diffuse aurora, film grain, teal→cyan gradient buttons, Fraunces display over Inter.
- **Cyberpunk** — near-black neon-grid HUD with scanlines, cyan/magenta, sharp zero-radius edges, and Orbitron/Chakra Petch type.
- **Sanctuary** — warm sand/cream canvas, sage-green + clay accents, Lora humanist serif, soft rounded cards.
- **Terminal** — utilitarian command line: phosphor-green on near-black, all-monospace, flat boxy panels, prompt-prefixed headings + a blinking cursor.

Themes apply non-destructively via theme-scoped CSS (`app/static/css/themes/<key>.css`) loaded only for the active theme — switching never rewrites page/block content. Shared `frontend/headers/themed.html` + `frontend/megamenus/themed.html` partials drive every alternate theme. Newly vendored fonts: Orbitron, Chakra Petch, Lora.

### Added — Per-theme saved state

Switching themes auto-saves the outgoing theme's appearance fields (design tokens, fonts, default mode, per-template settings, mega-menu colours) into the new `SiteSetting.frontend_theme_states_json` and restores the incoming theme's last state, so returning to a theme brings it back exactly as left. The theme switcher modal gained a **When applying** chooser — *Return to last saved state* / *Reset to default* — pinned as a fixed band so it and the Apply button stay visible as the theme grid scrolls.

### Added — Mega-menu dynamic backgrounds, dark-mode colours, and blend

- **Dynamic background** picker for the mega-menu panel (the same `dynbg` system the hero/pages use), rendered behind the links via an `fe-dynbg-host` panel and clipped to its rounded corners.
- **Render dark in light mode** toggle — forces the dynbg's dark variant in light mode so a dark panel sits behind light text.
- **Independent light/dark colour pickers** — separate background + text colours per mode.
- **Background ↔ dynamic blend** slider — the dynbg layer's opacity over the solid colour (0 = colour only, 100 = dynbg only).
- Mega-menu **headings, links, and buttons** (including the admin "Back to TS Pro dashboard" button) now obey the configured Text colour; the Logout pill keeps its distinct amber. Dark mode auto-lightens the text colour for legibility.

New additive `SiteSetting` columns (all via `_migrate_sqlite`): `frontend_mega_bg_dynamic_key`, `frontend_mega_bg_dynbg_config_json`, `frontend_mega_bg_dynbg_dark`, `frontend_mega_bg_color_dark`, `frontend_mega_text_color_dark`, `frontend_mega_bg_dynbg_blend`.

### Added — "Text — Darkmode" design token

A new Colors token controls dark-mode text site-wide: anywhere the **Text** token is used, this value takes over in dark mode (body, headings, card/event titles, page-builder content). Hardcoded neutral dark-text colours (`#e2e8f0` / `#f1f5f9` / `#cbd5e1`) are routed through a `--fe-text-dark-active` channel defined only in dark mode, so light mode is untouched.

### Changed — Recovery Blue: frosted-glass header + footer cards

The Recovery Blue header is now a translucent frosted-glass bar (`backdrop-filter: blur + saturate`), and the footer location cards use a light frosted-glass surface — both light and dark. The desktop nav no longer draws a dark navy box behind its links (scoped to the mobile dropdown).

### Fixed — Dark-mode token connections + Modern Dark polish

- Hardcoded recovery-blue dark values now resolve through the active theme's dark tokens: card hover borders → `--fe-dm-border-hover`, the Files & Readings panel + events/announcements active tab + section dividers + meeting-type badges.
- The derived dark primary-button colour is re-resolved on `<body>` so it tracks the theme instead of falling back to blue.
- Themed-header nav links default to the dark-mode text colour (no more dark-on-dark).
- Modern Dark: fresh teal/violet hero scene (dropping leftover recovery-blue particles), rebuilt footer, and removed the white box around the "What is CMA" / "Additional Resources" sections in light mode.
- The Design page's per-token **Reset** now dispatches input/change events so the unsaved-changes save bar appears.

### Backup

Every new frontend setting scopes into the frontend export/import automatically (the field list is prefix-derived from `SiteSetting` columns); the `color_text_dark` token rides inside the exported `frontend_design_json`.

## [2.5.1] — 2026-05-23

### Changed — "Powered by" footer block links to gettspro.com

The footer builder's **Powered by** attribution block now links to `https://gettspro.com` instead of the project's GitHub repo (`templates/frontend/footers/blocks/_powered_by.html`). The block's description in the footer builder palette was updated to match (`app/frontend.py`).

## [2.5.0] — 2026-05-22

### Added — Popups: site-wide modal popups built with the page builder

A new **Popups** section under **Web Frontend → Content** lets admins author modal popups using the same drag-and-drop block builder as content pages, fired from `#name` anchor selectors anywhere on the public site.

- **New `Popup` model** (`app/models.py`) — `name` (the trigger handle / `#` selector, unique + slugified), `title`, `blocks_json` (same section/block schema as `Page`), an `is_enabled` toggle, plus the popup's own chrome: `width` + `max_width_pct`, `height_mode` (auto/fixed) + `height`, `padding`, `bg_color` (+ optional `bg_color_dark`), `border_radius`, `shadow`, overlay (`overlay_enabled` / `overlay_color` / `overlay_opacity`), `position` (centre/top/bottom), per-device visibility (`show_desktop` / `show_mobile` / `mobile_full_width`), and behaviour (`close_on_overlay`, `show_close_button`, `auto_open` + `auto_open_delay`). The new table is created by `db.create_all()` on upgrade — no migration needed.
- **Admin CRUD** (`app/routes.py`): list / create / edit / save / enable-disable / delete under `/tspro/frontend/popups`, plus a **Popups** entry in the Web Frontend subnav (`_frontend_subnav.html`).
- **Builder reuses the page builder verbatim** — the editor renders the shared structure card with draggable block pills, the blue "Add block" floating palette, and the BlockEditor modal, driven by the same `page_structure.js` and `_frontend_structure_card.html` macros content pages use. `block_editor.js` gained an optional `allowedTypes` mount option so the popup palette is scoped to content blocks (the homepage-section blocks — hero / meetings / events / features / faq — and the wiki TOC are excluded).
- **Triggers** (`templates/frontend/_popups.html`, included site-wide in `frontend/base.html`): any link to `#name`, any element with `data-popup="name"`, and a matching URL hash on load / `hashchange` open the popup; it closes via the × button, a backdrop click (when enabled), or Escape. Popups are surfaced to every public template by a `frontend` blueprint context processor; content renders through the shared `render_sections` macro so popups inherit every block style the site already ships.
- **Editor-only preview** route (`/_preview/popup/<id>`) force-opens a popup on a neutral page so admins can preview drafts before enabling them.

### Fixed — Public homepage no longer 500s when no homepage is configured

`frontend/page.html` built its page-shell inline style from `page.*` even in `index()`'s no-homepage fallback (which renders with `page=None`), so the public `/` returned a 500 (`'None' has no attribute 'pad_top'`) during the brief pre-seed window on a fresh install or if the designated homepage page was deleted. The template now guards every `page.*` access and renders a friendly "no homepage configured yet" placeholder (with a *Set a homepage in Pages* shortcut for signed-in editors) instead of crashing.

## [2.4.0] — 2026-05-21

### Added — Live meeting bar updates without a page refresh

The utility-bar "LIVE: <meeting>" badge now appears, updates, and clears on its own as online/hybrid meetings open and close — visitors no longer have to reload to see it.

- **New endpoint** `GET /api/live-meeting` (`app/frontend.py`) returns the current live-meeting state as JSON (`{"live": …, "name": …, "join_url": …}`), reusing the exact `current_live_meeting()` logic the server render uses so a poll always matches a refresh. Public, gated on the admin's live-badge toggle, uncached.
- **Poller in the utility bar** (`_utility_bar.html`) fetches that endpoint every 30s (and on tab refocus) and updates the bar in place: inserts/updates/clears the LIVE badge + Join CTA and toggles the bar's `is-live` styling (clearing the idle inline colours so the yellow shows). The server-rendered state still paints the correct bar on first load; the poller just keeps it fresh. When a site uses the badge but has no other bar items, the bar is rendered `hidden` so the poller has a target and reveals it only when a meeting is live.
- **Container collapse is now CSS-driven.** Containers with a `collapsed_icon` (e.g. a Helpline pill) always emit both the collapsed icon and the full container; which one shows is decided by the bar's `.is-live` class + viewport. This fixes the collapse so it works whether the bar was rendered live OR flipped live by the poller (previously the collapse was gated on the server-render live state and didn't trigger on the dynamic path).

## [2.3.3] — 2026-05-21

### Changed — Web Frontend quick-nav visible to non-admins (read-only)

The sidebar Web/View quick-nav previously rendered only for admins. Signed-in non-admins (viewer / editor / intergroup_member) now see it too when the Web Frontend module is enabled:

- **Web** renders as a non-clickable status indicator (a `<span aria-disabled="true">`, not a link) that still shows the live dot — so non-admins can see at a glance whether the public site is live, but can't open the admin panel they aren't authorized for. The icon/label are muted to read as a status chip; the live dot keeps full strength.
- **View** opens the public site in a new tab — shown to non-admins when the site is live (admins keep it always, since they get the editor preview even while the public toggle is off, and a non-admin would otherwise be bounced straight back).
- Admins are unaffected: clickable Web link + View + Watchtower as before. A lone Web button (non-admin, site off) spans the full quick-nav width.

## [2.3.2] — 2026-05-21

### Fixed — Redirects match with or without a trailing slash

The redirect handler (`_url_redirect_handler`) matched the incoming path against `UrlRedirect.source_path` exactly, so a rule stored as `/donate` 404'd for visitors hitting `/donate/` (and vice versa). The lookup now checks both slash variants in a single indexed query (`source_path IN ('/donate', '/donate/')`), preferring an exact match when both a slashed and unslashed rule exist. Root `/` is matched as-is. Still one query per request, so no added per-request cost.

## [2.3.1] — 2026-05-21

### Fixed — Dark-mode form & contact-page text contrast

Several frontend form surfaces rendered text in near-black against a dark background in dark mode.

- **Submission / story form labels + legends** (`.fe-submission-form label` / `fieldset legend`): these carry an explicit light-mode colour (`var(--fe-color-text)`) that overrode the card's inherited dark-mode text colour, so on the dark submission card (`/submissionform`, `/storyform`, submission modals) every field label and the fieldset legend were nearly invisible. Flipped to the dark-mode text tokens (`--fe-dm-text` / `--fe-dm-text-strong`).
- **Contact card stayed white in dark mode**: its dark override referenced `var(--fe-color-surface, #111827)`, but the design token is defined (light) and never flipped, so the fallback never applied — leaving a white card (with dark inputs) on the dark page. Now uses the real dark surface tokens (`--fe-dm-surface` / `--fe-dm-border`) plus a light base text colour, mirroring `.fe-submission-card`. The contact form's own labels now follow the same dark-mode rule (the earlier `:not(.fe-contact-form)` carve-out was removed once the card itself went dark).
- **Contact aside text** (`.fe-contact-title` "Get in touch", `.fe-contact-intro`, the public-information-chair name and other channel values, and channel labels) sits on the dark page rather than the card and had no dark override, so it rendered near-black. Lifted the heading to `--fe-dm-text-strong`, intro/values to `--fe-dm-text`, and labels to `--fe-dm-text-muted`.

Verified with a headless browser in dark mode: `/submissionform` and `/contact` now render all labels, headings, and contact values at readable contrast against their dark surfaces.

## [2.3.0] — 2026-05-21

### Added — Frontend image & asset caching control panel

A new **Web Frontend → Setup → Caching** admin page that makes returning visitors stop re-downloading images on every page view, while keeping changes instant.

- **Root cause fixed**: the `_security_headers` after-request hook forced `Cache-Control: no-store` on every path except `/static/` and `/pub/`, *overwriting* the `max-age` that image routes (`/story-image`, `/blog-image`, `/post-gallery-image`, `/site-branding/*`, …) set themselves. So most frontend images were re-fetched on every visit. Caching is now centralized in `app/imgcache.py::apply_cache_headers`, wired into the same hook (it owns image/static responses; everything else still gets `no-store`).
- **Cache-busting without template surgery**: a `?v=<token>` is auto-appended to all ~121 image URLs and every `/static` URL via Flask's `url_defaults` hook (`imgcache.inject_bust`) — no per-call-site edits. Images use a monotonic `SiteSetting.media_cache_version` token (read live, request-cached in `g`); `/static` uses `version.__build_id__` (a content hash of the `app/` tree), so each deploy busts CSS/JS/fonts automatically.
- **Instant freshness on change**: `imgcache.note_image_change()` advances the version token whenever an image is uploaded/replaced. Wired into the central `_save_upload` (image extensions only) plus the three direct-`.save()` image routes (custom icon, page background, brand logo). A change → new URL → immediate refetch; unchanged images stay cached for the full lifetime with zero requests.
- **The panel** (`frontend_caching.html`): master image-caching toggle, cache lifetime (1h–1yr presets, default 7 days), auto-refresh-on-change toggle, `immutable` toggle; a separate static-assets toggle + lifetime (default 30 days); and a Maintenance card showing cache version, last-cleared time, and on-disk thumbnail count/size, with **Clear image cache now** (bumps the token for all visitors) and **Rebuild thumbnails** (deletes generated `_thumb_` files, regenerated lazily) actions.
- **Admin-uploaded fonts** (the `site_custom_font_asset` route) are cached aggressively too, but treated as self-busting (their URLs embed a UUID filename) so they don't churn on the image token.
- **Schema**: 8 additive `media_cache_*` columns on `SiteSetting` (enabled, max-age, immutable, static toggle + max-age, autobump, version, cleared-at), with matching `_migrate_sqlite` entries. Defaults: image + static caching **on**.
- **Untouched**: HTML pages, API/JSON, admin pages, and document downloads stay `no-store` / Flask defaults, so dynamic surfaces like the live-meeting utility bar remain per-request fresh. Verified end-to-end with a headless browser against sandboxed copies of the DB (migration on real data; static `public, max-age=2592000, immutable` + build-id token; image `public, max-age=604800, immutable` + version token; toggle-off → `no-store`; upload/clear bump the token immediately).

## [2.2.2] — 2026-05-21

### Fixed — Frontend export now carries per-page OG overrides + story dates

The scoped frontend bundle serialises `Page` / `Story` rows with explicit field lists that had drifted from the models, silently dropping two admin-editable, public-facing fields on export/import:

- **`Page.og_title` / `og_description` / `og_image_filename`** — per-page Open Graph (social-share) overrides set in the page editor. The OG image is now also collected so it ships in the bundle's `assets/`.
- **`Story.published_at`** — the public "posted on" timestamp; without it, imported stories reset their date to the import time.

Both are now exported and restored. Bundle `format_version` bumped 4 → 5; older bundles still import (the new fields fall back to model defaults). Also corrected the asset-collection comment to match actual behaviour (every ref is kept; the zip step skips names with no file on disk, so regex false-positives never ship and real refs never drop) and simplified the now-redundant `final_assets` loop. Verified with an isolated export → fresh-install import round-trip: pages (incl. OG), stories (incl. `published_at`), settings, and referenced assets reproduce verbatim. The whole-site export was already drift-proof (full DB via `VACUUM INTO`).

### Changed — Dashboard + sidebar polish

- **Dashboard drag handles**: the three macro opt-out widgets (Your role / server metrics, Currently online, Access requests) rendered their handle as an absolute top-left chip, a different size/offset/position from every other widget. They now render the handle inline at the start of their own title row (`.dash-drag-handle--in-head`), reproducing the macro handle exactly (in-flow, 22px brand grip). Removed the dead "inset for absolute chip" padding rules.
- **Sidebar**: Watchtower quicknav icon bumped to 16px (Web/View stay 14px); Notifications & Search button gap tightened 10px → 8px; the Web button's live-status dot now reuses the Currently-online widget's emerald pulsing ping to signal "frontend module enabled and public".

## [2.2.1] — 2026-05-20

### Changed — Footer builder converged onto the page block builder

The Footer admin now uses the same inline structure-builder flow as content pages, replacing its bespoke form + separate layout-builder modal.

- **Inline structure card** (`frontend_footer.html`): footer blocks arrange into drag-drop rows/columns (Sortable), click-to-edit pills opening the existing per-type content modals, an "Add block" palette + "Add row" (1–4 col) controls, and a **sticky save bar** in place of the "Save Footer" button. All block editors render unconditionally now (any block addable from the palette).
- **Self-contained `footer_builder.js`** owns the drag/palette/remove/save-bar and serialises the arrangement into a hidden `footer_layout_json` (rows/columns of block types) — **no changes to the shared page-builder JS or macros**, so the page editor is untouched.
- **Save** (`frontend_footer_save`): the posted arrangement upserts the active footer `CustomLayout` (promoting a prebuilt to an editable custom layout when needed); block **content** still saves via the unchanged `parse_footer`. **Public render is unchanged** — `_custom.html` + the 11 footer block partials already consume `CustomLayout` rows + the content dict, so live footers are byte-identical until edited.
- **Converters** (`blocks.py`): added lossless `footer_blocks_from_content` / `footer_content_from_blocks` / `footer_layout_to_blocks` / `footer_blocks_to_layout_rows` (round-trip tested) bridging the content dict, the block-list, and layout rows.

## [2.2.0] — 2026-05-20

### Added — Preview frontend pages (and homepage) before publishing

An editor-only preview surface for content pages and the homepage, so changes can be checked before they go live.

- **Preview route:** ``frontend.page_preview`` (``/_preview/page/<id>``, GET + POST) renders a Page through the same pipeline as the public site, gated to signed-in frontend editors (``can_edit_frontend``) — never the public. **GET** renders the saved content (so DRAFT/unpublished pages, which ``page_detail`` hides even from editors, can finally be previewed); **POST** renders the ``blocks_json`` posted from the structure editor — the current *unsaved* edits — with page-level settings (background, layout, SEO) taken from the saved row.
- **Shared render path:** extracted ``frontend._render_page(page, site, sections=…, preview=…, unsaved=…)`` from the duplicated tails of ``index`` and ``page_detail`` (TOC, lottie detection, meetings/events hydration, OG tags, context); all three now render through it, so the preview is byte-for-byte the public render.
- **Editor button:** a **Preview ↗** action in the page editor builds the live block JSON via ``new FormData(form)`` (firing the editor's existing serialize hook) and POSTs it to the preview route in a new tab — no save required.
- **Pages list:** a **Preview** link per row (works for drafts).
- **Banner:** ``frontend/page.html`` shows a fixed preview banner (only when ``preview_mode``) with accurate wording for unsaved-changes / draft / plain-preview.
- No schema change and no change to save/publish semantics — purely additive (the live page already only changes on Save).

## [2.1.35] — 2026-05-20

### Added — WordPress importer: universal custom-field mapping

A new **Map fields** wizard step (step 3 of 5) discovers the custom fields present on the connected site and maps them, per post type, onto destination columns.

- **Discovery:** ``wp_importer.discover_fields`` aggregates every scalar custom field across the fetched posts (from the already-captured flattened ``acf`` payload) with sample values + post counts.
- **Registry:** ``TARGET_FIELDS`` is the single extension point — per-target destination fields (key, label, type, aliases). Adding a future post type is one entry here plus a row-construction branch.
- **Suggestion:** ``suggest_mapping`` pre-fills smart defaults from field-name detection (reusing the legacy alias table + date-field aliases); the admin overrides any of them.
- **Apply:** ``_extract_target_fields`` resolves each target's mapping with type coercion (text/url/datetime/date/bool — incl. an ``YYYYMMDD`` date→datetime fix), applied to **all** post types (events/announcements, stories, blog) — previously only events/announcements got custom-field mapping. Falls back to the legacy alias auto-detect when no mapping exists.
- **Saved per site:** new ``WpFieldMapping`` table (keyed by host, sentinel ``csv`` for uploads) remembers the last mapping so re-imports auto-load it. New route ``wp_import_fields`` + ``wp_import_fields.html``.

### Added — Chunked import for large WordPress sites

The 500-post fetch cap is removed and the commit runs in batches so large sites can't hit the request timeout.

- ``MAX_FETCH_POSTS`` (3,000) ceilings the single connect fetch; the connect step warns when the ceiling is hit.
- ``COMMIT_CHUNK_SIZE`` (200) bounds each commit request. The dry-run commit now processes one chunk per request, accumulating counts/warnings in the stash and rendering an auto-advancing ``wp_import_progress.html`` (progress bar, running counts, pause/stop) until done. Slug uniqueness stays correct across chunks (each batch re-reads existing rows). Small sites (≤ chunk size) commit in one pass as before.
- ``apply_plan`` gains ``count_inline``; the dry-run preview skips per-post inline-image counting on large sets (> 400 posts) to stay responsive.

### Changed — dry-run "Ready to import" is a sticky footer

The confirm block is no longer a ``.card``/``.data-card`` — it's a full-bleed sticky footer bar (``.wp-confirm-bar``) anchored to the bottom of the wizard modal, so the IMPORT field + Run-import button stay reachable while scrolling the preview. Shows the batch count for chunked imports.

## [2.1.34] — 2026-05-20

### Added — Notifications Center

A sidebar **Notifications** button (with a live uncleared-count chip) that opens a popup modal of everything needing the user's attention; each item deep-links to its section and can be cleared individually or all at once.

- **Derived, not event-sourced.** ``app/notifications.py`` walks the same attention sources the sidebar badges use (pending access requests, locked accounts, unread contact messages, posts/stories awaiting review) and turns each into a notification keyed by a stable string (``access_request:42``, ``locked_account:jdoe`` …). The only thing persisted is each user's *dismissals* — new ``NotificationDismissal`` table (auto-created by ``db.create_all``). "Uncleared" = current attention items minus dismissals; a dismissal whose item resolves is pruned so a recurring key resurfaces. No event plumbing to maintain, nothing to go stale.
- **Role-scoped.** Admins see access/security/contact items; editors and up see submissions awaiting review (gated by the relevant module being on). Viewers get no button.
- **Endpoints.** ``GET /tspro/notifications`` (HTML fragment), ``POST /tspro/notifications/clear`` (one key), ``POST /tspro/notifications/clear-all`` — the clear endpoints return the new count so the chip updates live. ``notifications_count`` is injected via the existing context processor.
- **UI.** Sidebar button mirrors the Search button chrome with a ``nav-badge`` chip; ``_notifications_modal.html`` (self-contained markup + JS, fetches the list on open) and ``_notifications_list.html`` fragment; ``.notif-*`` styles in ``app.css``. The modal is included before ``app.js`` so its ``data-close`` / ``data-open-modal`` handlers bind at init (guarded with ``is_authenticated`` since that spot also renders on the login page).

### Fixed — sidebar quicknav spacing

The sidebar is a flex column (margins don't collapse), so ``.sidebar-quicknav``'s bottom margin stacked with the Notifications button's top margin into a 14px gap. Dropped the quicknav bottom margin so quicknav → Notifications → Search share a uniform 8px rhythm.

## [2.1.33] — 2026-05-20

### Added — Watchtower 404s tab

A new ``/tspro/watchtower/not-found`` tab surfacing the public-site 404s visitors hit.

- **Model:** new ``NotFoundEvent`` table (created via ``db.create_all`` — no ``_migrate_sqlite`` entry needed for a new table). Stores ``created_at``/``day``, ``path``, the full ``referrer`` (kept in full — for internal broken links the referrer is our own site, which ``VisitorEvent`` deliberately discards) plus ``referrer_host``, parsed device/browser/os, and a daily-rotating ``visitor_hash``.
- **Recording:** ``visitor_metrics.record_404`` reuses the existing bot/asset/UA/hash helpers; called from the global 404 errorhandler in ``app/__init__.py`` only on the public-frontend branch (admin ``/tspro`` paths and signed-in users are excluded). Fully defensive — a logging failure can never turn a 404 into a 500.
- **Aggregation:** ``watchtower.py`` gains ``not_found_summary`` / ``not_found_daily`` / ``top_missing_paths`` / ``top_404_referrers`` / ``recent_404s`` / ``clear_404s``.
- **UI:** ``watchtower/not_found.html`` mirrors the Visitors tab (KPI tiles, amber trend chart, two ranked lists, recent-hits table) with a window selector and a Clear-log action. Tab added to ``watchtower/_tabs.html``; ``_ENDPOINT_LABELS`` entry added.

### Added — GSR Summary modal

The utility-bar **GSR** button now opens the GSR Summary in a modal instead of linking to ``/announcements#gsr``.

- **Shared partial:** the GSR "paper" markup was extracted from ``announcements_list/omni.html`` into ``frontend/_gsr_summary.html``, included by both the announcements page and the modal so they never drift.
- **Fragment endpoint:** ``GET /announcements/gsr-summary`` renders just that partial. The announcements query was refactored into ``frontend._active_announcements`` and is shared by the list route and the fragment. The GSR button is global but the data only lives here, so the modal fetches the fragment on first open.
- **Modal:** self-contained ``frontend/_gsr_modal.html`` (markup + style + JS, like ``_lightbox.html``), included once in ``frontend/base.html``. Centred popup on desktop; full-screen sheet covering the header on mobile (≤540px, z-index 1300 > header). Footer "Go to Announcements" button; close via X / backdrop / Esc; body scroll-lock. The GSR button keeps its ``/announcements#gsr`` href as a no-JS fallback (``data-fe-gsr-trigger``).
- **Surface:** the modal is one uniform card surface (``--fe-panel`` / ``--fe-dm-surface``); inside the modal the paper drops its sheet background + shadow (override scoped to ``.fe-gsr-modal`` and theme-qualified so it beats the shared dark paper rule), keeping only the typography.

### Changed — Utility-bar live collapse is desktop-only

When the live-meeting bar is active, a container with a ``collapsed_icon`` collapsed to its icon on every viewport. It now collapses **only on desktop** (to free centre room for the LIVE banner); at ≤720px — where the bar is a horizontal swipe strip — the full container is shown instead. ``_utility_bar.html`` emits both variants and ``frontend.css`` shows the right one per width (``.fe-utility-container--live-expanded``).

## [2.1.32] — 2026-05-20

### Added — "What's New" release-notes dashboard widget

A new dashboard widget (key ``release-notes``) renders the latest release note plus a compact history of the previous three versions, with a CTA into Settings → About.

- **Data source:** reuses ``app/about_docs.py::load_release_notes`` (exposed as the ``app_release_notes()`` Jinja global) — the same parsed ``RELEASE_NOTES.md`` the About tab reads, so the widget adds no new data plumbing.
- **Template:** rendered in ``templates/index.html`` via the existing ``dash_widget`` macro (``sparkles`` head icon, title "What's New"). Leads with a brand-tinted hero panel for the latest entry (version + ``Latest`` pill + date + headline + rendered Markdown body, clamped with a soft ``mask-image`` fade), followed by an "Earlier releases" list and a right-aligned **View all release notes** CTA.
- **Deep link:** the CTA is an ``<a data-open-modal="settings-modal" data-settings-tab="about">`` — it reuses the existing ``app.js`` handler that opens the Settings modal and activates a named tab, so it lands on Settings → About with the release-notes list expanded.
- **Per-user toggle + ordering:** new ``User.dash_show_release_notes`` column (default ``True``, all roles) with a matching ``_migrate_sqlite`` entry; ``release-notes`` registered in ``DASHBOARD_WIDGET_KEYS`` (after ``trusted-servants``) so it joins drag-reorder and the Customize modal. Persisted in ``/dashboard/customize``.
- **Styling:** new ``.dash-relnotes-*`` rules in ``app.css`` — theme-aware via ``color-mix`` against ``--brand``; the CTA sits ``align-self: flex-end`` (content-width, right-aligned).

## [2.1.31] — 2026-05-20

### Changed — Frontend → Templates page index polish

Follow-up refinements to the 2.1.29 list-of-modals refactor:

- **Active-template pill** now renders the brand colour at 18% opacity (``color-mix(in srgb, var(--brand) 18%, transparent)``) with brand-coloured text, instead of the neutral panel fill.
- **(/url) suffix** in each row title is split into its own pill chip styled like a secondary (outline) button — transparent fill, neutral border, monospace URL text.
- **Sort A→Z / Z→A toggle** moved to the far right of the toolbar (``justify-content: flex-end``).
- **1rem gap** between the stacked elements inside each index card and between cards in the list.
- **Index rows** now match the standard backend ``.card`` chrome (same border, ``var(--radius)``, ``var(--shadow)``) — the frontend-style hover lift / brand-border treatment is dropped.

### Fixed — Templates page card flash + stray collapse carrot

- The first-paint hide rule that keeps template cards invisible until the JS lifts them into modals lived in a ``<style>`` at the bottom of the content block, so the cards (and one stray modal section) briefly flashed before the rule was parsed. Moved the critical ``visibility: hidden`` rule to the top of the content block so it applies from the first paint.
- The global ``feCollapsibleCards()`` helper (which adds a chevron toggle to every ``.card`` in ``.fe-admin-main`` across FE-admin pages) was decorating cards on the Templates page too. Added a ``data-no-collapse`` opt-out — the helper early-returns for those cards and the index JS strips any chevron / collapsed state from cards as they're lifted into modals.

### Removed — "Reusable templates" intro card

The standalone intro card is gone; its explanatory copy now lives in the Templates page title's ``?`` tooltip (``heading_help``) so the legend is available without consuming a card slot.

## [2.1.30] — 2026-05-20

### Fixed — Frontend → Templates per-template modal layout

Per-template modals on the Frontend → Templates page now reflow cleanly. The customize-panel fieldset grid (Background / Fonts / Sidebar widgets / Sizes) used to inherit ``grid-template-columns: repeat(auto-fit, minmax(240px, 1fr))`` from the standalone page; inside the narrower modal width that squeezed all four fieldsets into a single row, and their heavy ``.fieldset { padding: 2rem; gap: 2rem }`` chrome overflowed into neighbours. Inside ``.modal.tpl-modal`` the grid is now capped at two columns (single column under 720px), fieldset padding is trimmed to ``1rem 1.25rem`` with ``gap: .75rem``, and the picker thumbnail grid is tightened to ``minmax(180px, 1fr)`` so wide thumbs don't push the modal body past its parent panel.

Section content inside each modal also reflows as a vertical flex stack with a 1.25rem gap so the picker form, the customize ``<details>``, and any follow-up settings form don't sit flush or appear to overlap.

## [2.1.29] — 2026-05-20

### Added — Announcement / event post galleries

Posts grow an image gallery (up to 6 images) that renders in a 3-column grid alongside the featured image on the public detail page with a click-to-zoom lightbox.

- **Model**: new ``Post.gallery_json`` (JSON list of stored filenames); ``Post.gallery_filenames`` property decodes, validates, and tail-truncates to 6. ``_cleanup_retired_asset`` reference-counts the new column via a JSON-content scan so an image referenced by another post's gallery survives a delete.
- **Admin** (``post_edit.html``): new Gallery card after the Featured image card with a thumbnail grid (auto-fill 120px min, ``object-fit: cover``), per-tile remove, multi-select upload, and File Browser picker. The picker opens in a new multi-select mode (``?multi=1``) — sticky bottom bar tallies selected items and posts them in one batch. Server save handler rebuilds the gallery list from three parallel streams (kept-existing, new uploads, picked media-ids) and routes removed files through ``_cleanup_retired_asset``.
- **Public route**: ``GET /post-gallery-image/<pid>/<idx>`` (public blueprint) with ``?thumb=<size>`` (120/240/400/720/1080) via the existing ``thumbnails.ensure_thumb`` helper. Cached thumbs ship with ``Cache-Control: public, max-age=86400`` and clean up automatically when the source retires.
- **Frontend**: shared ``frontend/events/_gallery.html`` partial included by all four event detail templates (classic, minimal, poster, timeline). 3-column grid with responsive ``srcset`` (240w / 400w / 720w). Width matches the featured image per template — inside ``.fe-event-detail-cover-col`` and ``.fe-event-time-main`` for the templates with an inline featured image; capped at ``max-width: 480px`` centred for poster + minimal. Uses the existing ``_lightbox.html`` partial via the ``data-lightbox-scope`` convention.

### Added — File Browser multi-select picker mode

The File Browser modal grows a ``?multi=1`` opt-in for batch selection — used by the post gallery picker, available to any future caller that wants to grab several files in one trip.

- New ``picker_multi`` flag on the route + a ``data-media-multi-bar`` sticky bottom action bar inside ``media.html`` with running count, Clear, and Add N items.
- Per-item Select clicks toggle into a running ``selected`` Set instead of immediately posting; the host card / row flips into a brand-tinted ``is-selected`` state with the button label flipping to "Selected ✓".
- ``Add N items`` button posts a single ``media-selected-batch`` ``postMessage`` back with the full items array.

### Fixed — File Browser list-view Select did nothing

The picker iframe's ``.media-select`` click handler walked up the DOM via ``closest('.media-card')`` to fetch the data attributes — that selector only matched grid cards. List-view rows are ``<tr>`` with the same ``data-media-id`` / ``data-stored`` / ``data-original`` attributes but no ``.media-card`` ancestor, so ``closest`` returned null and the click no-op'd. Switched to ``closest('[data-media-id]')`` so both views hit the same code path.

### Changed — Frontend → Templates page is now a sortable index of modals

The Templates page used to render every template-type configurator (Meetings list, Events list, Story detail, etc.) as a long stack of cards. Refactored into a sortable index of rows with per-template modals:

- All 16+ ``<section class="card fe-tplgrid-section">`` blocks are auto-discovered by JS and lifted into modal shells; an Edit button per row opens the matching modal.
- An A→Z / Z→A sort toggle above the list (default A→Z) persists per browser via localStorage.
- Forms inside each modal use the yellow save-bar pattern: dirty triggers the bar, the bar's Save button POSTs every dirty form via fetch, animates "Saved" with the existing ``fe-save-leave`` keyframe, then resets — the modal stays open until the operator clicks the X.
- Inline primary Save buttons inside each section are hidden in the modal so the save bar is the canonical commit affordance.

## [2.1.28] — 2026-05-19

### Added — Trailing-slash tolerance app-wide

Flipped ``app.url_map.strict_slashes = False`` in ``create_app`` so any route resolves with or without a trailing slash. External links / typos like ``/contact/`` now reach the same handler as ``/contact``; previously Werkzeug 404'd on the mismatched form depending on how the route was declared.

### Changed — Form-builder field cards expand on whole-card click + 200ms animation

The custom-form (and per-module form) field builder used to require clicking a dedicated Edit button to expand a field card. Replaced with a whole-card click target: ``data-field-edit`` button removed; clicking anywhere on a card (except the drag handle, delete button, or a raw input/select/textarea/button/link) toggles the body. Each card gets a chevron indicator on the right that rotates 180° on open. The body now animates open/close over 200ms via ``max-height`` + ``opacity`` + ``padding`` + ``border-top-width`` transitions on the ``is-open`` class.

### Changed — Module form list pages get a Manage form button

Stories, Announcements & Events, and Contact Form admin list pages now carry a **Manage form** button (settings icon) in the top action area linking to the matching form's settings page.

### Changed — Templates page section cards remember collapsed state

Every ``<section class="card">`` on ``/tspro/frontend/templates`` starts collapsed by default and persists per-card expansion state in localStorage. Heading is the clickable toggle; chevron indicator rotates on open. *(Superseded by the 2.1.29 index-of-modals refactor.)*

### Changed — Posts admin defaults to Posted newest-first; sort persisted

``/tspro/announcementsevents`` default sort is now ``posted_desc`` (newest at top by Posted date) for the active / drafts / archived tabs (pending keeps its ``submitted_desc`` default). The chosen sort persists per browser via the ``view-posts-sort`` cookie.

### Changed — Forms widget pending counts replace lifetime totals

Dashboard Forms widget rows used to show ``{subtitle} · {total} submissions · last {date}``. The total is redundant with the attention badge on the right; subhead now reads just the unreviewed count ("3 pending review") and falls back to "all caught up" when nothing's waiting on the admin.

### Changed — "Form Submissions" sidebar → "Custom Form Submissions"

Sidebar entry renamed to match the page heading; the page itself gains a **Manage forms** button up top linking back to ``/tspro/frontend/forms``.

## [2.1.27] — 2026-05-19

### Added — File-type restrictions on form file uploads

File-type form fields in the form builder grow an **Accepted file types** input — comma-separated extensions or MIME types (``.pdf,.docx`` or ``image/*``). The HTML5 ``accept`` attribute drives the picker; a new server-side ``_accept_matches`` helper enforces the same rule on submit so a tampered POST can't smuggle a disallowed type through. The accept input auto-hides on non-file cards and toggles when the type changes.

## [2.1.26] — 2026-05-19

### Changed — Module form URLs

- Each module form's Preview button on the settings page now points to the form's current public URL — the admin-set custom slug when one is configured, the canonical path otherwise.
- The canonical paths (``/submissionform``, ``/storyform``, ``/contact``) 302-redirect to the custom slug when set so only one URL serves the form at a time.

## [2.1.25] — 2026-05-19

### Added — Story submission pipeline

Story submissions land in the Stories admin pending-review tab instead of Form Submissions. New public ``/storyform`` route (renders through the shared Submission Form template chrome — Classic / Minimal / Split) with optional file attachment + an Accept Terms checkbox. Admins approve to drafts, reject, or download the attached file for offline review. A one-shot importer on the Form Submission detail page migrates legacy custom-form story submissions into the new flow.

### Added — Form builder integrated into all three module forms

The custom-form field builder is now embedded in all three module-form settings pages (Announcements/Events, Story, Contact). Admins drag/edit/add/remove fields with the same UI custom forms use; each form ships with a default block set matching its built-in layout. Per-field labels, placeholders, help text, and options are editable inline inside the builder.

### Added — Configurable public URL per module form

Each module form gains a configurable public URL slug — the built-in path keeps working and the catch-all dispatcher serves the form at the admin-picked slug as well. Settings page shows the canonical URL pre-populated so it's always visible.

### Changed — Forms admin polish

Custom forms get a Visibility card with an on/off toggle matching the module-form pattern. "Submission Form" is renamed to "Announcements/Events Form" throughout the UI. Submission Form template card is renamed "Forms Template" since it now drives the chrome of every public form.

## [2.1.24] — 2026-05-19

### Changed — Post edit page polish

- Top **Save post** / **Save draft** primary buttons replaced by the yellow save bar pattern. State transitions (Publish, Move to Drafts) stay in the top action area as explicit lifecycle actions.
- Summary field renamed to **GSR Summary** with an updated subhead.
- Headline card gets 1rem of breathing room between groupings.
- Event checkbox subhead changed to "Shows up in event feeds."
- Event details card hides entirely when the Event checkbox is off and toggles live without a save.
- Links card sits above Event details in the layout order.

## [2.1.23] — 2026-05-19

### Added — Multi-row Links section on posts

The Event website field becomes a top-level **Links** section that applies to announcements and events alike. Each row carries a URL, a label, a Primary (solid) / Secondary (outline) button style dropdown, and an "open in new tab" checkbox. **+ Add another link** stacks as many call-to-action buttons as needed; rows with a blank URL are silently dropped at save time. Frontend event detail templates (classic, poster) honour the per-link button style; minimal + timeline keep their inline text-link rendering.

## [2.1.22] — 2026-05-19

### Added — Announcement auto-archive

Post edit gains an announcement-only "auto-archive after date/time" toggle (hidden when Event is checked — events already auto-archive via ``event_ends_at``). The auto-archive sweep handles announcements past their deadline and runs on the public list + detail routes so the public side stays in sync without an admin visit.

### Fixed — Posted on field

Edit form now populates from ``display_posted`` so legacy rows show their stored timestamp.

### Changed — Event details consolidated

Event website + Event contact fold into the main Event details card as subheaded sections.

### Changed — Meeting modal Queue-schedule-change submit is inline

Fetch-driven save with the existing yellow save bar flipping to **Saved** and animating out instead of closing the modal.

## [2.1.21] — 2026-05-19

### Added — Public alert expiry + future schedule swaps

The meeting edit modal grows two scheduling helpers:

- **Public Alert Message** gets a toggle + datetime-local picker that auto-hides the alert after the chosen moment and wipes it from the field on the next page load.
- New **Scheduled changes** fieldset under Day & Times — queue a full future schedule swap with an effective date; the next page load past that date replaces the current days + times with the queued set and deletes the queued row.

### Changed — Public meeting alert presentation

The public meeting alert background is solid amber (no more transparent wash) and the alert now also renders on the meetings list cards above the description across all three layouts.

## [2.1.20] — 2026-05-19

### Added — Featured-image File Browser picker on post edit

Announcements & Events edit page gains a **Choose from File Browser** button next to the featured-image upload input. Opens the existing media picker modal; selecting an item swaps the inline preview, stashes the MediaItem id in a hidden input, and clears any pending file upload so the browser pick is what saves. Upload, picker, and the existing "Remove current image" checkbox are processed in priority order on the server.

## [2.1.19] — 2026-05-18

### Added — Pending-submissions chip + unified Forms dashboard widget

- **Sidebar chip** on the Announcements & Events entry shows the number of visitor-submitted posts awaiting review.
- **Dashboard Forms widget** replaces the old standalone Contact Form widget, rolling up every form on the system (Submission Form, Contact Form, plus every CustomForm row) with submission counts, last activity, and warn-tinted attention badges. New custom forms surface automatically.

## [2.1.18] — 2026-05-18

### Changed — Form Submissions list: card layout with per-row submitter preview

The Form Submissions index used to render each row as a thin "Form name · timestamp · IP · View details →" strip. Replaced with a card-per-row layout that surfaces who submitted, how to reach them, and what they wrote, so an operator can triage at a glance without opening every row.

- **New ``_summarise_form_submission(sub)`` helper** in ``routes.py`` walks the parent CustomForm's ``blocks_json`` to identify fields by type + name heuristics (since the operator types free-form labels): NAME_HINTS = ``full_name`` / ``your_name`` / ``submitter_name`` / ``name`` / ``contact_name``; phone hints = ``phone`` / ``tel`` / ``mobile``; subject hints = ``subject`` / ``title`` / ``topic``; body hints = ``message`` / ``comments`` / ``body`` / ``details`` / ``description`` / ``notes``. Returns ``display_name`` (with email-localpart and "Anonymous" fallbacks), ``email``, ``phone``, ``headline`` (140-char trimmed), ``field_count`` (non-empty answers), ``file_count``.
- **``frontend_form_submissions``** route precomputes a ``{sub.id: preview}`` dict and threads it into the template so the Jinja loop stays declarative (no payload JSON parsing in the template).
- **``frontend_form_submissions.html``** renders each submission as a card with:
  - a brand-blue avatar circle with the submitter's first initial (muted grey when "Anonymous")
  - bold submitter name + form pill + site-local timestamp on the head row
  - 2-line clamped headline below
  - chips for email, phone, field count, file count (when present), and IP (muted, mono)
  - right-side chevron with a hover slide on the card
- **CSS** replaced the old ``.fe-submission-row`` flat strip with the new ``.fe-submission-card`` system — hover lifts the border to brand-blue with a soft shadow, mobile breakpoint at 640px drops the chevron and stacks the timestamp.

### Changed — Zoom Accounts calendar shows 12-hour times

The grid's ``cal-time`` cells used to render ``18:45–20:00``. Now ``6:45 PM–8:00 PM`` via the existing ``|fmt12h`` filter — matches the rest of the app's time displays.

### Changed — Sidebar Intergroup section: "+ Add Library" → "+ Add IG Library"

The admin-only action pinned to the bottom of the Intergroup subsection used to read "+ Add Library" — easy to confuse with the standalone "+ New Library" button on the main libraries page (which creates a regular non-Intergroup library). Renamed to "+ Add IG Library" so the operator sees at a glance that this entry creates a library scoped to the Intergroup module.

### Changed — Currently Online widget no longer shows the viewing admin

A small UX nit: the widget surfaced the admin who was viewing it, which added noise (the admin already knows they're signed in) and inflated the header count. ``/api/online-users`` now drops the viewing admin from ``users`` and recomputes the active ``count`` from the filtered list. The dashboard's server-metrics tile and its tooltip-names list got the same treatment so the count + names stay in sync between the two surfaces.

## [2.1.17] — 2026-05-18

### Added — Custom forms support Cloudflare Turnstile

The events-submission form, the contact form, and the admin login all already gate POST through Cloudflare Turnstile when ``SiteSetting.turnstile_enabled`` is on. Custom forms were the only public POST surface left without the same protection — bots could (theoretically) target an admin-authored form's URL directly.

- **``frontend/_custom_form_body.html``** renders the standard ``<div class="cf-turnstile">`` widget (same chrome the contact + submission forms use) when ``site.turnstile_enabled && site.turnstile_site_key``. Picks up the Turnstile script for free — the wrapping ``frontend/submission.html`` dispatcher already loads it conditionally; no extra JS hop on the custom-form path.
- **``frontend.py::custom_form_submit``** runs ``_verify_turnstile`` against ``cf-turnstile-response`` before any storage / email work when ``turnstile_enabled``. Failed verification builds a replay dict from the incoming form (proper checkbox multi-value handling so multi-select state survives) and re-renders the form with a new ``__turnstile__`` form-level error + HTTP 400. The visitor doesn't lose their typing.
- **Form-level error banner** in ``_custom_form_body.html`` — keyed on ``cform_errors['__turnstile__']`` so the rejection copy sits above the fields rather than associating with any single input. New ``.fe-custom-form-banner`` / ``.fe-custom-form-banner--error`` CSS (light + dark mode variants).

Verified end-to-end with Cloudflare's always-passes test sitekey + a no-token POST against a custom form: widget renders, JS loaded, server rejects untokened POST with HTTP 400 + banner shown + typed values preserved.

## [2.1.16] — 2026-05-18

### Changed — Off-site backup datetimes now render in the site's configured timezone

Every backup datetime display path was hard-coded to UTC even though admins set their tz on Settings → Timezone. Promoted everything to render in the site's local zone with a tz abbreviation suffix (e.g. ``May 18, 03:00 PDT``) instead of ``May 18, 03:00 UTC``:

- New ``|fmt_site_local`` Jinja filter (``app/__init__.py``) that attaches UTC to a naive datetime, converts to ``site_timezone(SiteSetting)``, and formats with ``%Z`` so the abbreviation lands on the end. Already-aware datetimes are converted directly rather than double-stamped.
- ``backups_list.html`` (per-row last/next run + recent-activity rows), ``backups_runs.html`` (run history detail), ``index.html`` Backups dashboard widget (Last successful / Next scheduled run + Recent activity rows), and the wizard step-5 finalize flash all now run through the new filter.
- **Cron expression itself is interpreted in the site's timezone**, not UTC. ``compute_next_run`` in ``app/backup_scheduler.py`` attaches the site's zone to the base datetime before handing it to croniter, computes the next firing in local time, then converts back to naive-UTC for storage. So ``0 3 * * *`` now means 3 AM local (matching what the admin sees on the wall clock) — not 3 AM UTC. Falls back to UTC when no app context is available so the scheduler boot path stays robust. Both the wizard's step-3 schedule hint and the edit page's hint now read "*interpreted in the site's timezone — set on Settings → Timezone*".

### Changed — Currently Online widget keeps idle users visible for an hour

The widget used to drop a user the moment their ``last_seen_at`` aged past 5 minutes — handy for "who's working in TS Pro admin RIGHT NOW", but lost track of admins who'd been around recently and hadn't yet been seen by another. Lift the list cap from 5 min to **1 hour** while keeping the 5-minute window as the "active" threshold:

- New ``IDLE_WINDOW = timedelta(hours=1)`` in ``app/routes.py``. ``_online_users()`` now returns ``(active_count, users)`` where ``users`` is everyone within the 1-hour idle window (newest-first) and ``active_count`` is the within-5-min subset — what the dashboard's server-metrics tile + the widget header still reports as "currently online".
- ``/api/online-users`` adds an ``is_idle`` boolean per user (``last_seen_at`` past 5 min but within 1 hour).
- ``_online_widget.html`` adds ``fmtIdle(iso)`` returning "*no activity in X mins*" with pluralisation, renders idle rows with an ``is-idle`` class + ``data-idle="1"`` attribute, and the per-second tick-updater picks ``fmtIdle`` vs ``fmtAgo`` based on the row's idle flag.
- CSS for ``.online-row.is-idle`` drops opacity to 0.55, mutes the avatar and location-link colors, and skips the just-moved flash so idle rows don't pulse.
- Empty-state copy changed from "*Nobody is currently signed in.*" to "*No users active.*" — fires only when nobody's been seen at all in the past hour.
- The dashboard's server-metrics tile tooltip continues to list only the active subset, so the count and the names match.

### Fixed — Newly-logged-in user shows up in the Currently Online widget immediately

``User.last_seen_at`` was only ever set by the request-tracker's before_request hook on a non-skipped GET. If a fresh login's post-redirect GET happened to be skip-listed (an asset request, an API ping) or the visitor closed the tab before the redirect resolved, the user wouldn't appear in the widget on the next 5-second poll. ``auth.login`` now stamps ``user.last_seen_at = utcnow()`` at the moment ``login_user()`` returns, so the row enters the widget regardless of what the redirect lands on.

## [2.1.15] — 2026-05-18

### Changed — Form Submissions moved out of the Web Frontend admin into the main app sidebar

The Form Submissions admin used to live as a Web Frontend subnav entry under **Structure**, alongside the form builder. Reaching the inbox from anywhere outside the Web Frontend admin meant clicking into the FE area first — an awkward extra step for a destination admins consult independently of the FE editing surface. Promoted it to a first-class sidebar entry in the **Admin** section of the main app sidebar.

**Sidebar (``app/sidebar.py``):**

- New ``form_submissions`` entry in ``_ADMIN_CATALOG`` with ``endpoint="main.frontend_form_submissions"`` and an ``active_kind="prefix:main.frontend_form_submission"`` so the link lights up both on the list and on the per-submission detail page.
- ``_is_visible`` returns ``True`` only for admins (``user.is_admin()``) — the link never enters the rendered HTML for non-admin sessions.
- Picks up the existing ``admin_reorder_catalog`` walk automatically, so the item appears in **Settings → Sidebar** drag-reorder UI without further code changes.

**Removed from Web Frontend admin (``_frontend_subnav.html``):**

- Subnav link under Structure is gone (both the desktop nav `<a>` and the mobile picker `<option>`).

**Submissions admin pages now render standalone:**

- ``frontend_form_submissions.html`` + ``frontend_form_submission_detail.html`` dropped their ``.fe-admin-layout`` wrapper and ``_frontend_subnav.html`` include. They now render as plain admin pages (extending ``base.html`` directly), matching the layout pattern of ``contact_form.html``.
- Submissions-list page's old "← Back to forms" top_actions link removed (the sidebar is now the canonical entry point).
- Detail page keeps its "← Back to submissions" top_actions link — that's natural list↔detail navigation, not Web-Frontend-specific chrome.

## [2.1.14] — 2026-05-18

### Fixed — Custom form submit 500'd when building the recipient-email subject

After the CSRF fix in 2.1.13, posting a valid CustomForm submission hit ``AttributeError: 'SiteSetting' object has no attribute 'frontend_site_name'`` while building the recipient-email subject line. The brand-name column is ``frontend_title``, not ``frontend_site_name`` — I'd guessed at the column name from memory rather than grepping the model. Fixed in ``frontend.py::custom_form_submit``; also added the standard ``if site else None`` guard so a never-configured install doesn't trip on the attribute access either.

## [2.1.13] — 2026-05-18

### Fixed — Custom form submit returned "CSRF token is missing"

Every public CustomForm POST was rejected with HTTP 400 ``The CSRF token is missing.`` because the form body partial omitted the hidden CSRF input. Flask-WTF's app-wide ``CSRFProtect`` requires a token on every POST; the legacy events-submission and contact public forms both include one. Added ``<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">`` to ``frontend/_custom_form_body.html``, matching the shape the other two public forms use.

## [2.1.12] — 2026-05-18

### Added — Custom forms with a drag-and-drop field builder

A whole new admin-authored forms system: build any form from the Web Frontend admin, give it its own URL, collect submissions in a unified admin inbox. Lives alongside the existing events/announcements Submission Form and the dedicated Contact Form — those keep their specialised business logic untouched.

**Models** (new tables, auto-created via ``db.create_all()`` on boot, no ``_migrate_sqlite`` needed):

- ``CustomForm`` — ``slug`` (unique-indexed, drives the public URL), ``title``, ``description`` (markdown-supported intro), ``blocks_json`` (the ordered field set), ``recipients_csv``, ``redirect_url`` / ``thank_you_message`` (one wins on submit), ``enabled``, ``created_at`` / ``updated_at``.
- ``FormSubmission`` — ``form_id`` FK (cascade delete), ``payload_json`` (``{"fields": {…}, "files": {name → {stored, original}}}``), ``ip``, ``created_at``.

**Admin index (``Web Frontend → Forms``)** — same page as the registry-form list, with a new **Custom forms** section. Single **+ Add form** button creates a disabled-by-default stub (``Untitled form`` / ``untitled-form[-N]``) and drops the operator onto the edit page with the title input autofocused + selected.

**Edit page (``/tspro/frontend/forms/custom/<id>/edit``)** — settings card on top (title, slug with reserved-route + Page-slug + CustomForm collision guards, description, recipients CSV, redirect URL / thank-you message, enabled toggle), field builder below. Eight field types: ``text``, ``email``, ``phone``, ``textarea``, ``select``, ``radio``, ``checkboxes``, ``file``. Per-field config: label, name (auto-snake-case from label, unique-suffixed on collision), required toggle, placeholder, help text, options (one-per-line for select/radio/checkboxes). HTML5 drag & drop reorder via the ``⋮⋮`` handle on each card; cards start ``draggable="false"`` so cursor placement + drag-highlight in the field's textareas work normally — the handle's ``mousedown`` flips the card draggable for the duration of the gesture, ``dragend`` / window-``mouseup`` resets.

**Public render** routes through the shared "Forms" template — the same ``frontend/submission.html`` dispatcher the events/announcements submission form uses, with the operator's currently-selected template variant (Classic / Minimal / Split), dynamic background, width mode, and padding. CustomForm-specific overrides (``heading_override`` = title, ``intro_override`` = description piped through ``|markdown_block``) sit in place of the SiteSetting defaults; a new ``form_body_partial`` parameter on each variant swaps the events form body for ``frontend/_custom_form_body.html``. Contact form unchanged — kept on its own template per product spec. The ``- list`` markdown shape works without the operator needing a blank line above (``markdown_block`` auto-inserts it).

**Submit handler** validates fields against the form's blocks (``required``, basic email format), stores a ``FormSubmission`` row, optionally emails recipients (one address per submission with Reply-To set to the submitter's email field when one exists), then either redirects to ``redirect_url`` or renders the thank-you message inline. File uploads land under ``UPLOAD_FOLDER`` with UUID-prefixed filenames; payload JSON stores the filename + the operator-uploaded original. Validation failures re-render with field-level errors AND previously-typed values so the visitor doesn't lose their typing.

**Form Submissions admin** — new sidebar entry under **Structure** in the Web Frontend subnav. List page at ``/tspro/frontend/forms/submissions`` shows the 200 most recent submissions across all custom forms, filterable by form via a dropdown. Per-submission detail at ``/forms/submissions/<id>`` pairs each value with its field label (from the form's blocks_json), surfaces file attachments as download links, handles deleted-form edge case by falling back to a raw JSON payload view. Delete action with confirm.

**Checkboxes help — multi-line + markdown.** The help-text input under a ``checkboxes`` field is a 4-row ``<textarea>`` with a 2000-char ceiling and a "Markdown supported" hint. Renders publicly through ``|markdown_block`` inside a block-level ``<div>`` so multi-paragraph help, lists, links, emphasis all work. Other field types keep their existing single-line ``<input>`` + plain-text render.

**Markdown description.** The form's ``description`` field on the edit page now advertises "Markdown supported" and renders through ``|markdown_block`` on the public page, sitting in place of the variant's intro slot.

### Added — Stories list "Submit a story" call-to-action

The public ``/stories`` page can now carry an opt-in CTA button under its title + subheading that links to any form on the site. Two new SiteSetting columns (``frontend_stories_list_submit_form``, ``frontend_stories_list_submit_label``) drive it. Admin Templates page picks the target form from a single grouped dropdown — **Built-in forms** optgroup for the registry entries, **Custom forms** optgroup for every CustomForm row (disabled forms show ``(disabled)`` next to their name). Identifier is stored as a registry-key (``submission`` / ``contact``) or ``custom:<id>``, resolved to a URL at render time so a CustomForm slug rename or deletion doesn't leave a dangling link. Empty / invalid / deleted-form identifiers cleanly hide the button. New shared partial ``frontend/_stories_submit_cta.html`` included from each of the six variants (paper-stack, ledger, manuscript, broadsheet, minimal-serif, magazine) right after their heading area so the CTA sits at the top of the page where visitors look first.

## [2.1.11] — 2026-05-18

### Fixed — Dropbox backup target no longer expires every 4 hours

The Dropbox backup wizard collected a raw access token from the Dropbox developer console's "Generate access token" button. Since Dropbox's Sept-2021 auth change those tokens are **short-lived (4-hour lifetime)**, so the scheduler's daily 3 AM run worked once and then failed every subsequent morning with ``AuthError('expired_access_token', None)``. Dev mode is unrelated — the token lifetime is the same on dev and published apps.

Switched the Dropbox path to the OAuth-with-refresh-token flow:

- **Three new ``BackupTarget`` columns** (``app_key``, ``app_secret_enc``, ``refresh_token_enc``) + matching ``_migrate_sqlite`` entries. The legacy ``oauth_token_enc`` column stays so pre-2.1.11 targets keep working until they're migrated; the backend falls back to it when the refresh trio is empty.
- **``DropboxBackend.open()``** prefers ``dropbox.Dropbox(oauth2_refresh_token=…, app_key=…, app_secret=…)`` when those three are present — the SDK auto-mints a fresh short-lived access token on every call. Falls back to the legacy raw-token constructor when only ``oauth_token_enc`` is set; raises a clear error message when neither is set.
- **New shared template partial ``_backups_dropbox_fields.html``** — App key + App secret + Authorization code fields, plus a JS-driven "Open Dropbox authorization page" link that fills in the OAuth URL (``https://www.dropbox.com/oauth2/authorize?client_id=<key>&response_type=code&token_access_type=offline``) so the operator gets back a *refresh* token rather than another short-lived access token. Reused by both the wizard step 2 and the edit page so future changes land in one place.
- **New helper ``_exchange_dropbox_auth_code()``** — POSTs to ``https://api.dropboxapi.com/oauth2/token`` to swap the operator's one-time authorization code for a refresh token at save time. Maps ``invalid_grant`` / ``invalid_client`` / missing-refresh-token / network errors to actionable flash messages.
- **Both POST handlers** (``backups_wizard_step2_post`` + ``backups_edit_post``) run the exchange when ``auth_code`` is present, persist the encrypted refresh token, and clear ``oauth_token_enc`` so the backend stops falling back to the (now-expired) legacy token.
- **Yellow banner on ``backups_list.html``** for any Dropbox target that still has only the legacy ``oauth_token_enc``, with a direct link to Edit so the operator can finish the OAuth dance in one click.

## [2.1.10] — 2026-05-18

### Added — Edit an off-site backup target after it's been added

Off-site backup targets were create-only — once a target was through the 5-step wizard, the only ways to change anything were Remove + recreate (loses run history) or hand-edit the row. New per-row **Edit** action on the backups list opens a single consolidated page with connection, schedule, and encryption sections stacked on one form. One Save button writes all three groups in one POST and redirects back to the list.

- **New routes:** ``GET /settings/backups/<id>/edit`` (renders the edit page) and ``POST /settings/backups/<id>/edit`` (consolidated save). Field-write logic mirrors the wizard's step 2 / 3 / 4 POST handlers exactly so a future refactor can lift them into one helper.
- **Schedule re-seeds ``next_run_at``** when the target is currently enabled so a cron change takes effect on the next scheduler tick, not the next restart.
- **Encryption gating** preserves leave-blank-to-keep-current for the passphrase and only requires the "I've saved it" acknowledgment on first turn-on or rotation — toggling an already-stored passphrase off doesn't re-prompt.
- **Test connection** posts connection-only fields to the wizard's step-2 endpoint (which skips encryption validation) so a half-typed passphrase doesn't block the network test.
- **Read-only:** ``kind`` (FTP / SFTP / Dropbox). Switching backends mid-life would orphan the existing remote archives — make a new target instead.

### Added — Admin-tunable shadow colour for primary + secondary card styles (light + dark mode)

Four new ``Card styles`` design fields on the Web Frontend Design page — **Primary card — shadow color**, **Primary card — shadow color (dark mode)**, **Secondary card — shadow color**, **Secondary card — shadow color (dark mode)** — let admins recolour the box-shadow under their primary and secondary card surfaces from the historic neutral charcoal to anything (brand-tinted glow on hero cards, warm amber on feature cards, a cool cyan glow that only shows in dark mode, etc.).

**How it works**

A new ``SHADOW_SCALE_COMPONENTS`` table in ``app/design.py`` mirrors ``SHADOW_SCALE`` but splits each preset into ``(offset+blur, alpha)``. The new helper ``shadow_with_color(scale_key, hex_color)`` composes a fresh ``box-shadow`` value by combining the chosen size scale's offset+blur with rgba derived from the operator's hex (alpha preserved from the scale). ``design_css_vars`` now uses the helper to emit **two pairs** of vars per card style — light (``--fe-card-primary-shadow`` / ``--fe-card-primary-hover-shadow``) and dark (``-shadow-dark`` / ``-hover-shadow-dark``). Each card style's resting and hover shadow share the same tint within a mode so the surface stays visually coherent. Invalid hex inputs gracefully fall back to the canonical ``SHADOW_SCALE`` string so a bad override never silently drops the shadow.

**Dark-mode handoff** is done in ``frontend.css`` via ``html[data-theme="dark"]`` selector rules that redirect every primary / secondary card consumer (``.fe-card-primary``, ``.fe-meeting-card``, ``.fe-feature-card``, …) to the ``-dark`` variant, with ``var(…, var(…))`` fallback to the light value so an install that hasn't customised the dark colour renders identically across modes.

**Defaults**

All four fields default to ``#0f172a`` (rgba 15, 23, 42) in every theme — the exact charcoal the old hardcoded ``SHADOW_SCALE`` baked in — so existing installs render byte-identical until an admin opts in.

**Admin UX**

Picks up the existing ``kind="color"`` rendering automatically — color picker + hex chip + override toggle + reset button — and slots into the existing "Card styles" two-column layout (Primary card column on the left, Secondary card column on the right) right after the resting and hover shadow scale dropdowns.

### Changed — Web Frontend Overview tab refactored to a draggable widget grid

The Web Frontend Overview tab (``/tspro/frontend/``) was just two toggles + a "Pick a section on the left to edit" placeholder list. Replaced with a customisable widget grid that mirrors the home dashboard's recipe end-to-end — same ``.dash-grid`` + ``[data-dashboard-reorder]`` chrome, same ``_dash_widget.html`` macro, same drag-to-reorder JS, same Customize-modal pattern. Operators can hide widgets they don't care about and reorder the rest; preferences persist per-user.

**New widgets** (default order):

- **fe-status** — public-frontend on/off toggle + the per-user sidebar auto-hide pref (the two existing toggles, kept as a widget so they can be reordered / hidden).
- **fe-visitor-metrics** — wide widget that lifts the five-tile overview bar straight out of ``visitor_metrics.html`` (Views · 30d / Unique visitors / Today / Yesterday / Last 7 days), backed by the same ``visitor_metrics.summary`` + ``daily_series`` aggregators the full metrics page uses. Header links through to ``/tspro/frontend/metrics``.
- **fe-pages** — last 6 updated content pages with a badge showing total page count.
- **fe-redirects** — total redirect count + the 5 most recent ``source → target`` pairs.
- **fe-navigation** — header nav-item count + one-click into the navigation editor.
- **fe-forms** — every entry in ``forms_registry.all_forms()`` (Submission, Contact) with its live/off state.
- **fe-branding** — active theme name + logo-present indicator + shortcut to branding settings.
- **fe-header-footer** — pair of quick links to the Header and Footer editors.

**Persistence:** new ``User.fe_dash_show_*`` boolean columns (one per widget, defaults True) + ``User.fe_dash_order_json`` text column for the per-user order. Matching ``_migrate_sqlite`` entries so existing installs pick them up additively.

**Routes:** new ``POST /tspro/frontend/customize`` (toggles) and ``POST /tspro/frontend/order`` (JSON drag-reorder) mirror ``dashboard_customize`` / ``dashboard_order_save`` exactly — same shape, same auth, same payload contract — so the existing dashboard-reorder JS in ``app.js`` works on either grid unchanged (selector matches ``[data-dashboard-reorder]`` on whichever page is rendered).

**Removed:** the "Pick a section on the left to edit" copy + the bulleted Header / Footer / Homepage / Pages list. Those links now live in the Header & Footer widget, the Pages widget, and the subnav.

### Added — Optional passphrase encryption for full bundles (AES-256-GCM)

Bundles contain the entire SQLite DB + every upload + ``zoom.key`` (the Fernet seed that decrypts stored Zoom / OTP / Turnstile credentials). When transmitted through a TLS-terminating proxy like Cloudflare, the edge sees the bundle in plaintext during the upload — same exposure as any other HTTPS upload through CF, but it's worth options. Operators can now encrypt the bundle with a passphrase so only ciphertext ever leaves the source host.

**New module ``app/bundle_crypto.py``:** streaming AES-256-GCM with a 32-byte key derived from the passphrase via PBKDF2-HMAC-SHA256 (600 000 iterations) and a fresh 16-byte random salt per export. Binary format is ``[magic 'TSPENC01' 8B][salt 16B][nonce 12B][ciphertext …][tag 16B]``. Encrypt and decrypt both walk the input in 1 MiB blocks via ``cryptography``'s low-level ``Cipher.update / finalize`` API so multi-GB bundles cost O(1) memory. GCM auth tag covers the entire ciphertext — wrong passphrase or any byte tampering raises ``BundleDecryptError`` at finalize time.

**Export (``data_export`` → POST):** the form on Settings → Data → Export is now a POST form with an optional **Encryption passphrase** field. Empty → plain ``.zip`` (legacy GET path still works for scripted callers); non-empty → server stream-encrypts after building the bundle and serves ``tsp-export-…-zip.enc`` with ``application/octet-stream``. Passphrase rides in the POST body, never the URL, so it can't leak via Referer / server logs / browser history.

**Import (``data_import`` direct + ``data_import_finalize``):** both routes now accept an optional ``passphrase`` form field. New helper ``_decrypt_if_encrypted(zip_path, passphrase)`` runs after the file is assembled on disk: detects the ``TSPENC01`` magic, decrypts to a fresh tempfile under the supplied passphrase, hands the decrypted path to the shared ``_perform_data_import`` helper. Bundles without the magic skip decryption (passphrase is ignored with a "warning" flash so the operator catches a mismatched bundle before it overwrites the destination). Wrong passphrase / corrupted ciphertext → red flash with a clear explanation; no partial import. Cleanup unlinks the decrypted tempfile in the finally even when the import errors.

**Browser (``base.html``):** the Import form has a new password field — placeholder "Required only for encrypted bundles", autofill suppressed via ``autocomplete="off"``. The chunked-upload JS reads the field and includes it in the synthetic finalize POST so the existing 90 MiB chunk flow works for ``.zip.enc`` bundles unchanged — chunks are just ciphertext bytes on the wire, Cloudflare's edge sees nothing recognizable. File picker now accepts ``.enc`` alongside ``.zip``.

**Passphrase generator on the export form.** Operators don't have to invent a strong passphrase: a **Generate strong passphrase** button (visible by default) produces a 24-character passphrase formatted as 6 groups of 4 (e.g. ``Xk9p-Mw2N-jVqL-3Hbt-uR5z-PnAc``) drawn from a 54-character alphabet that excludes the visually-ambiguous ``I l O 0 1`` so it can be transcribed from a printed page without second-guessing. ~138 bits of entropy. Inline **Show/Hide** toggle + **Copy to clipboard** button appear once the field has a value (clipboard falls back to a "Press Ctrl+C" selection state on older browsers / non-secure contexts where ``navigator.clipboard`` isn't available). Generated client-side via ``crypto.getRandomValues()`` so the server never sees the passphrase until the encrypted bundle download is requested.

**Save-this-passphrase warning.** A yellow ``.flash.flash-warning`` banner appears the moment the passphrase field has any value (typed or generated): *"Save this passphrase before exporting. Store it somewhere safe — a password manager, encrypted notes app, or a printed page in a vault. Without it the encrypted bundle cannot be decrypted."* No recovery channel exists; if the operator loses the passphrase the bundle is permanently undecryptable.

**Settings save-bar opt-out.** The export form carries ``data-no-ajax="1"`` so the Settings modal's save-bar tracker doesn't hide the primary submit button (the tracker normally hides ``.btn-primary`` so the floating yellow Save bar owns the commit path — the right behaviour for "save these settings" forms, wrong for "trigger this download" forms).

## [2.1.9] — 2026-05-18

### Added — Chunked bundle restore so imports work behind a 100 MiB proxy cap (Cloudflare Free)

Cloudflare's Free plan caps proxied request bodies at 100 MiB, so any non-trivial restore bundle (DB + uploads dir in one zip) hit a 413 at the edge before the request even reached the app — no spinner, no flash, the user just got a Cloudflare error page. The Import form now slices the chosen archive into ~90 MiB pieces in the browser and uploads them as separate requests, then triggers the restore once every chunk has landed. No proxy config change, no operator paperwork — pick the file, type REPLACE, click Import, watch the progress bar.

**Server (``app/routes.py``):**

- New ``POST /settings/import/chunk`` — accepts one chunk keyed by a per-upload UUID (``upload_id``), ``chunk_index``, and ``total_chunks``. Saves the chunk to ``<data_dir>/import-chunks/<upload_id>/<chunk_index:08d>.bin``. Admin-only, validates the upload_id against a strict UUID regex (no path traversal), runs an idempotent sweep that removes abandoned chunk dirs older than 24 h on every chunk POST.
- New ``POST /settings/import/finalize`` — concatenates the chunks in order into a single ``tsp-import-chunked-*.zip`` in the data dir, then hands the assembled path to the shared ``_perform_data_import`` helper that the direct-upload route already uses. Re-checks the REPLACE confirmation, verifies the chunk count matches the browser's ``expected_chunks`` (bails with a clear flash on mismatch + cleans the staging dir), cleans up after itself on both success and failure paths.
- Extracted the existing ``/settings/import`` body into ``_perform_data_import(zip_path) -> (ok, redirect_url)`` so both the direct-upload (no-JS fallback) and the chunked-upload finalize call the exact same import logic. The direct route stays in place for clients that don't run JS or scripted callers that want a single-shot upload.

**Browser (``base.html`` + ``app.css``):**

- Form's submit handler intercepts on browsers with ``fetch`` + ``File.prototype.slice`` + ``crypto.randomUUID`` (with a v4 polyfill fallback for older Safari). Slices the selected file at the 90 MiB boundary (under the 100 MiB cap with envelope room), POSTs each chunk via ``fetch``, then synthesises a hidden form POST to ``/finalize`` so the browser follows the server's redirect-to-logout natively (preserving the flashed status). On feature-test miss, the native form POST stays in place — the no-JS path still works for bundles small enough to pass the proxy.
- New progress overlay (reuses the existing ``.backup-busy`` chrome) shows a brand-coloured progress bar with "Uploading bundle… — Chunk N of M — 270 MB of 1.2 GB", flips to "Reassembling and restoring…" once the final chunk lands, and surfaces an inline error message on a failed chunk so the operator knows to retry rather than being left staring at a hung spinner.
- Card now carries a one-liner above the form explaining the 90 MB chunking behaviour, so operators behind a proxy understand why it works without them having to read the changelog.

## [2.1.8] — 2026-05-18

### Fixed — Bundle restore: recycle gunicorn workers so sibling workers see the new DB

After a full import, only the worker that ran the restore disposes its SQLAlchemy engine — sibling sync workers continue serving from connection-pool handles to the **pre-restore** SQLite file. Linux keeps the moved file readable through the open fd even after ``shutil.move``, so the symptom is intermittent: subsequent requests pick a worker round-robin, and the ones that land on the stale pool render the pre-restore DB (missing rows, 404s on uploaded media that the new DB does reference, occasional CSRF mismatches). Misdiagnosed as a cookie-collision issue on same-host dev/test pairs — the per-secret SESSION_COOKIE_NAME suffix already handles that cleanly.

``data_import`` now signals ``SIGHUP`` to the gunicorn master after the file swap. Gunicorn's HUP handler spawns fresh workers, waits until they're ready, then gracefully shuts down the old ones — the current worker finishes serving its redirect-to-logout before honouring the shutdown, so the user's response still ships. Guarded by a parent-cmdline check so it's a no-op under ``python run.py`` (debug, single process) — sending SIGHUP to bash would close the terminal.

## [2.1.7] — 2026-05-18

### Fixed — Bundle restore: auto-disable Turnstile on host change + clear login lockouts

Restoring a prod bundle with Turnstile enabled into an install on a different host (e.g. local dev / test VM) was a silent lockout: the Cloudflare sitekey is domain-bound, the widget either fails to render or fails to issue a token at the new host, and ``_verify_turnstile`` (which runs **before** the password check in ``app/auth.py``) rejects every attempt with "Security check failed" — easy to misread as bad credentials, and each attempt counts toward the per-IP / per-username rate-limit lockout.

Two-sided fix so both the source and destination cooperate:

- **Export (``app/backup.py``)** bumps manifest ``format_version`` to ``2`` and adds two context fields: ``source_host`` (the request host the export was triggered from, best-effort — scheduled background snapshots can't see one and write ``null``) and ``turnstile_enabled_at_export`` (so the importer doesn't need to peek at the restored DB to know whether to bother). The note in the manifest now also calls out the auto-disable behaviour.
- **Import (``data_import`` in ``app/routes.py``)** reads ``source_host`` from the bundle's manifest, compares to the current request host, and if they differ — or either is missing (pre-v2 bundles default to scrub) — flips ``site_setting.turnstile_enabled`` off and flashes a clear warning that names both hosts and points the admin at Settings → Security to re-enable once the sitekey matches the new host. Sitekey + encrypted secret are preserved on the row so a same-host re-import only costs one toggle flip. The importer also wipes ``login_failure`` so any lockout the admin accumulated bouncing off Turnstile mid-restore doesn't wedge them out on the new install.

## [2.1.6] — 2026-05-17

### Added — Restore bundle: busy spinner while the upload is in flight

The Settings → Data → Import form now mounts a full-viewport ``.backup-busy`` overlay (re-using the spinner already styled for the backup wizard) on submit, with **"Restoring bundle…"** / "Uploading the archive and replacing data. Don't close this tab." copy. The submit button flips to ``Restoring…`` and is disabled so the operator can't double-post. Resolves the silent-click confusion on multi-hundred-MB bundles where the browser shows no progress for tens of seconds while the upload streams.

### Fixed — Full Import: lift 256 MiB upload cap + friendly 413 page

The Settings → Data → Import form was silently failing on any prod restore bundle bigger than 256 MiB. Flask's ``MAX_CONTENT_LENGTH`` (hard-coded at ``256 * 1024 * 1024``) short-circuits the request with HTTP 413 before ``data_import`` even runs, so the browser navigated to a bare error body that rendered as a blank page — no flash, no clue. After back-button the app still worked, but no data had imported. Triggered as soon as the source install accumulated a couple hundred MB of media — the uploads dir alone is part of the bundle.

Two changes in ``app/__init__.py``:

- **Default cap raised to 4 GiB and made env-configurable** via new ``TSP_MAX_UPLOAD_MB`` (megabytes; default ``4096``, falls back to ``4096`` on a bad value). Headroom for whole-site restore archives without committing to "unlimited" — installs that need a tighter ceiling can dial it down.
- **413 errorhandler** flashes ``"Upload too large — exceeds the N MB limit. Raise TSP_MAX_UPLOAD_MB on the server and restart, then retry."`` and redirects to the Referer (same-host validated against ``request.host`` to avoid open-redirect; falls back to ``main.index``). The user lands back on the form they submitted instead of staring at a blank page.

CLAUDE.md updated to document the new default + env var.

### Fixed — Meeting edit modal: page behind reloads after a successful save

The meeting edit modal intercepts submit via ``fetch()`` to keep the modal open after a save (so the operator can keep editing), but the host page behind the modal was still rendering pre-save data once the modal was dismissed. The save handler in ``_meeting_modal.html`` now sets ``modal.dataset.reloadOnClose = '1'`` on a successful save, and a ``MutationObserver`` on the modal's ``aria-hidden`` attribute fires ``window.location.reload()`` the moment the modal closes by any path (Cancel button, X, Esc, or backdrop click). The keep-open-after-save UX is preserved — the reload only fires when the operator actually dismisses the modal, and saving twice before closing still results in exactly one reload.

## [2.1.5] — 2026-05-17

### Added — Audience controls on the email-list blast (Full list / Granular)

The Send-an-update page now opens with a full **Audience** card above Compose. Two radio modes, same shape MeetingLibrary uses for its all/granular reading selection:

- **Full list** *(default)* — fans out to every subscriber + every user with the ``intergroup_member`` role + every editor / viewer account. A static summary line under the radio reads ``X subscribers + Y intergroup + Z app users · TOTAL total (before email-dedupe)`` so the admin can see the spread before sending. Group toggles collapse via ``.ts-aud-groups[hidden] { display: none }`` (the bare HTML ``hidden`` attribute was being outranked by the block's ``display: flex``).
- **Granular** — reveals three group checkboxes (Subscribers / Intergroup members / App users). Inside Subscribers, a further "All subscribers" / "Pick which subscribers" radio reveals a scrollable checkbox list of every subscriber with Select all / Clear controls. A live summary line under the Granular radio updates on every audience-input change — group toggles, subs sub-mode flip, per-subscriber checkboxes, the bulk Select all / Clear — showing the same group + total counts the Full-list summary shows, recomputed from the current selection.

The send handler now validates ``audience_mode`` to ``all`` / ``granular``, in ``all`` forces every group + the subs sub-mode on so a stale form posts cleanly, and in ``granular`` reads the per-group toggles + the ``subscriber_ids`` checkbox whitelist (coerced to ints, only known rows allowed). Combined recipient list is **deduped by lowercased email** so a person in two groups gets one copy; the personalization ``{name}`` token uses the row's own name (subscriber.name or ``user.name or user.username``) so each recipient still sees their own. The ``recipient_count`` on the resulting BlastRun row reflects the deduped count, not the raw group sum.

### Added — Auto-hide app sidebar inside the Web Frontend admin

New ``User.fe_admin_autohide_sidebar`` boolean column (default True, ``ALTER TABLE ADD COLUMN`` migration). When on, the main app sidebar collapses to a hamburger button while the user is on a ``/frontend/…`` route — the Web Frontend has its own sub-nav (``.fe-admin-subnav``) so the outer sidebar competes with editing canvas width on laptops. ``body.fe-admin-autohide`` is set from ``base.html`` only when both conditions match; a new CSS ruleset under the existing ``@media (max-width: 900px)`` block mirrors its selectors at every viewport width so ``.sidebar`` becomes ``position: fixed; transform: translateX(-100%)`` and ``.menu-btn { display: grid }``. The existing menu-toggle handler drives ``.sidebar.open`` unchanged.

A new toggle row on the Web Frontend overview page lets the admin flip the pref off; the form carries ``data-fe-auto-submit`` so the FE save-bar tracker's ``trackable()`` check skips it (same opt-out the existing public-frontend toggle uses), avoiding a spurious "Unsaved changes" flash.

### Added — Name field on User accounts

``User.name`` — new optional ``String(120)`` column with a matching ``_migrate_sqlite ALTER TABLE`` entry. Distinct from ``username`` (the login handle): ``name`` is the friendly display form ("Jane D."). Surfaced everywhere User contact info shows up:

- Create User card has a Name input between Username and Email.
- All-users table has a Name column.
- Edit user modal has a Name input alongside Username / Email / Phone.
- ``users_create`` reads + persists ``name``; ``users_update`` honours an ``if "name" in request.form`` clause so submit-blank clears, omit-key leaves the row alone.

The email-list blast falls back to ``user.name or user.username`` when building the ``{name}`` personalization token from the IG-members or app-users groups, so blast recipients see their friendly name even if they never set up a TrustedServantSubscriber row.

### Changed — Sidebar links that leave the Web Frontend keep the sidebar open

Click handler in ``app.js`` now checks ``body.fe-admin-autohide``: when the click target's ``href`` doesn't include ``/frontend/``, the sidebar stays open through the navigation. The destination page doesn't carry the auto-hide body class so its sidebar renders statically visible — the previous unconditional ``classList.remove('open')`` produced a distracting slide-out + reflow + slide-in. In-Web-Frontend links still close the slide-in sidebar as before, and the mobile-breakpoint behaviour on non-FE pages is unchanged.

### Changed — Email-list cards drop the right border + the brand-blue left accent

Scoped CSS rule ``.ts-page-wrap .card.data-card { border-right: 0; border-left: 1px solid var(--border) }`` runs only inside the email-list admin pages (``/email-list`` + ``/email-list/blast``). The cards now sit with shadow + top + bottom + faint 1 px left/no right hairlines — the brand-blue accent reads as redundant chrome against ``.content``'s gutter on these wide-table pages. Every other consumer of ``.data-card`` (Settings panes, backups admin modal, email-list import wizard) keeps the full four-sided border + brand-blue accent.

### Changed — Email-list page title

The ``/email-list`` page heading was set to "Trusted Servants Email List" (the full module name) while the sidebar link stays as the shorter "Email List". The ``.ts-page-wrap`` outer wrap dropped its narrowing ``max-width: 1080px; margin: 0 auto`` constraint so the page sits flush in ``main.content`` like every other admin page; the wrap keeps just the flex-column + 1 rem gap shape.

## [2.1.4] — 2026-05-17

### Changed — Trusted Servants dashboard widget always shows when enabled

The widget no longer auto-hides itself after a user subscribes. The visibility gate in ``index.html`` dropped the ``and not trusted_servants_subscription`` condition; the widget now renders whenever ``trusted_servants_enabled`` is True and the user has ``dash_show_trusted_servants`` checked. Two render modes inside the widget body:

- **Not yet subscribed** — title "Join the Trusted Servants list", fields pre-fill from the ``User`` account (username / email / phone), primary action **Join the list**.
- **Already subscribed** — title "Your Trusted Servants info", fields pre-fill from the existing ``TrustedServantSubscriber`` row so the values shown match what admins see in the roster, primary action **Save changes**, plus a secondary **Remove me from the list** action below a thin divider. The secondary action POSTs to the existing ``/email-list/unsubscribe`` endpoint and is danger-tinted but transparent (text + hover background only — gentler than ``btn-danger`` since the user is removing themselves, not destroying data).

The ``/email-list/subscribe`` endpoint was already upsert-shaped (creates a new row when the user has no subscription, updates the existing one otherwise) so the form action stays the same for both modes — no route change needed.

## [2.1.3] — 2026-05-17

### Added — Trusted Servants Email List module

A self-contained admin-managed contact roster + mass-email surface, scoped to the public-facing URL ``/email-list``. Two new tables back it — ``TrustedServantSubscriber`` (one row per entry; ``user_id`` FK is nullable + unique so user-account self-subscriptions and admin-added external contacts share the same table without duplicate constraints) and ``TrustedServantBlast`` (per-send history with subject + markdown body + recipient / sent / failed counts + started/finished timestamps + sender FK). Two new ``SiteSetting`` columns — ``trusted_servants_enabled`` / ``trusted_servants_required_role`` — drive the Modules-tab toggle and the role gate; a new ``dash_show_trusted_servants`` column on ``User`` controls the dashboard widget. All four schema additions ship with matching ``_migrate_sqlite`` ALTER entries.

Three entry points:

- **Dashboard sign-up widget** (``index.html`` widget block keyed ``trusted-servants``) — visible to every signed-in user until they've added themselves. Form pre-fills name from the user's username, email from ``User.email``, phone from ``User.phone``; submits to ``/email-list/subscribe`` which upserts the subscription. The widget auto-retires once the user is on the list. Dashboard's Customize modal carries a matching toggle row.
- **Admin manage page** at ``/email-list`` — table of subscribers with per-row Edit / Delete actions, an "Add manually" modal for external contacts (creates rows with ``user_id = NULL``), an "Import CSV" wizard (see below), a "Send an update" CTA, and a send-history card showing the last 25 blasts.
- **Mass-email compose** at ``/email-list/blast`` — subject + Markdown body. Submit fires one SMTP send per recipient (via the existing ``mail.send_mail``) so the body can be personalized with a ``{name}`` token; failures don't abort the loop — each recipient is tried independently and the ``BlastRun`` row records sent vs failed counts. A full-screen busy overlay blocks the page while the synchronous loop runs.

### Added — CSV import wizard (multi-step iframe modal) for the email list

``/email-list/import`` is now a three-step wizard that lives inside an iframe modal (same pattern as the off-site backup wizard). Step 1 takes the upload; step 2 renders the auto-detected column mapping + a live dry-run summary + the first 20 sample rows; step 3 commits and auto-closes. The whole flow stays inside the same modal until completion — no full-page redirects.

Column auto-detection normalizes each header to lowercase-no-punct and matches against alias sets:

- **Name** — ``Name``, ``Full Name``, ``Display Name``, ``Contact Name``, ``Subscriber Name``, or a ``First Name`` + ``Last Name`` pair concatenated at write time.
- **Email** *(required)* — ``Email``, ``Email Address``, ``Mail``, ``Mail Address``, ``Contact Email``, ``Email ID``.
- **Phone** *(optional)* — ``Phone``, ``Phone Number``, ``Mobile``, ``Cell``, ``Tel``, ``Telephone``, ``Contact Phone``.

Any column whose header doesn't match (Status, Role, Notes, internal IDs, etc.) is dropped — extra columns can't break the import. Encoding auto-detect: UTF-8 with BOM stripping → UTF-8 with replacement → latin-1 fallback. Delimiter detection: ``csv.Sniffer`` probes for comma / semicolon / tab / pipe with comma as the default. The parsed CSV is stashed on disk as JSON under ``<DATA_DIR>/ts_import/<token>.json`` so the file uploads once and the mapping form can re-preview without re-uploading; a 24h sweep runs on every upload to purge abandoned imports.

Each mapping ``<select>`` lists every header in the CSV plus an explicit "— none —" option. Changing any dropdown auto-re-renders the preview via a GET that preserves the token + embed flag + every other select's value, so the dry-run tally + sample table stay in sync without an explicit "re-run" click. Sticky footer pinned to the iframe viewport bottom keeps **Cancel / ← Back / Import N rows** reachable while the admin scrolls through a long mapping or sample.

Row filtering: blank rows skipped, rows missing name or email skipped, rows with malformed email (no ``@`` or no dot in the domain) skipped, duplicate emails (case-insensitive, against existing rows + earlier rows in the same CSV) skipped. 5000-row cap per upload so a misclicked huge file can't hang the request.

### Added — Watchtower quicknav button + Web Frontend "Web" / "View" relabel

A new pinned button cluster sits above the sidebar search bar and below the brand block. Row 1 carries **Web** (admin panel, with the live/off status dot) and **View** (public site, opens in a new tab) — both labels were shortened from "Web Frontend" / "View site" so they fit the half-width quicknav grid cells without ellipsis truncation. Row 2 (every admin) is a full-width **Watchtower** button with a ``shield`` icon and up to two right-aligned attention chips: an amber ``nav-badge-warn`` for pending access requests (``pending_access_count``, already in the context processor), and a brand-blue chip for currently-locked accounts (``locked_accounts_count``, added to ``inject_globals`` — one query against ``LoginFailure`` only for admin viewers). When neither count is > 0 the chip slot collapses so the button reads as a clean "Watchtower" with no decoration.

Both ``watchtower`` and ``web_frontend`` entries are now hidden from the Admin-section catalog in ``app/sidebar.py`` (``_is_visible`` returns False) — exactly one entry point per surface. ``contact_form`` stays in the catalog since it isn't part of Watchtower.

### Changed — Dashboard widgets adopt data-card chrome (without the brand left accent)

Every dashboard widget — both the seven macro-driven ones (Recent Meetings, Libraries, Recent Files, Visitor Metrics, Off-site Backups, Recent Deletions, Contact Form, Trusted Servants sign-up) and the three structurally-unique ones (Server Metrics, Currently Online, Access Requests) — now renders inside a ``.card.data-card`` section. The macro head row is now a ``.data-card-head`` flex line: **[≡ drag handle (inline)] [icon] [Title] [optional badge] [View all →]**. Each call site passes a ``head_icon`` Lucide key (``calendar`` for Meetings, ``book-open`` for Libraries, ``file-text`` for Files, ``bar-chart`` for Visitor Metrics, ``cloud-upload`` for Backups, ``trash-2`` for Deletions, ``mail`` for Contact Form, ``user-plus`` for Trusted Servants / Access Requests, ``users`` for Currently Online).

Two specific behaviors:

- **Drag handle inlined in the head row**. Previously absolutely positioned at ``top: 10px; left: 10px`` with a ``.dash-widget .card-head { padding-left: 38px }`` rule clearing space for it. The new macro structure embeds the handle inside ``.data-card-head`` directly, so it lives in the flex flow and the ``.data-card-head { gap: .6rem }`` spacing handles separation. ``.dash-widget-head .dash-drag-handle { position: static }`` overrides the global absolute placement; the chip's hover styling continues to come from ``.dash-drag-handle:hover``.
- **Brand-blue left accent suppressed in the dashboard context**. The standard ``.data-card { border-left: 4px solid var(--brand) }`` reads as visual noise next to the dashboard's tight masonry, so a scoped ``.dash-grid .card.data-card { border-left: 1px solid var(--border) }`` rule restores a uniform 1 px edge inside ``.dash-grid``. Settings panes, embed-mode admin iframes (backups admin, email-list import wizard), and every other consumer of ``.data-card`` keep the accent.

The macro's ``icon`` parameter was renamed to ``head_icon`` so it doesn't shadow the global ``icon()`` Jinja helper used to render the SVG inside the macro body.

### Changed — Public URL renamed from ``/trusted-servants`` to ``/email-list``

All 13 public paths under the module moved from ``/trusted-servants…`` to ``/email-list…``. Endpoint function names (``trusted_servants_list``, ``trusted_servants_import_confirm``, etc.) and the SQLAlchemy table names (``trusted_servant_subscriber``, ``trusted_servant_blast``) stayed put so every ``url_for("main.trusted_servants_*")`` reference + the sidebar's ``active_kind="prefix:main.trusted_servants"`` keep matching. The admin toggle at ``/settings/trusted-servants-toggle`` is a different path prefix and was deliberately left alone. The page heading was set to "Trusted Servants Email List" (the full module name) while the sidebar link stays as the shorter "Email List". The page wrap dropped its ``max-width: 1080px; margin: 0 auto`` since the outer ``main.content`` already caps width at 1400 px — the old wrap centered the page inside a narrower band and produced a visibly oversized left margin compared to every other admin page.

## [2.1.2] — 2026-05-17

### Added — Submission form template system (Classic / Minimal / Split)

The public ``/submissionform`` page is now templated. Three layouts ship at launch in a new ``SUBMISSION_FORM_TEMPLATES`` registry in ``app/frontend.py``: **Classic** (centered single-column card on a tinted surface — bit-for-bit identical to what previously rendered), **Minimal** (borderless, serif heading on a thin rule, intro flows into the body, no card chrome), and **Split** (sticky rail on the left with heading + subheading + intro markdown, form card on the right; collapses to one column below 880 px). The route picks the active variant via ``SiteSetting.frontend_submission_form_template`` and dispatches to a partial under ``app/templates/frontend/submission/<key>.html``; adding a future layout is one partial + one entry in the registry.

The new admin surface lives under Web Frontend → Templates → **Submission form (/submissionform)**. Each variant gets a picker card with a rendered thumbnail silhouette (classic = card-with-rows, minimal = serif-title + rule + flat lines, split = two-column side/main grid) plus the full ``tpl_customize_panel`` macro the rest of the templated sections use — per-template background colour with dark-mode pairing, dynbg key + overlay + palette config, heading font, body font, heading-size override, body-size override, all routed through the shared ``frontend_template_settings_json`` JSON bucket keyed under ``submission_form``. A Boxed / Full width radio drives ``frontend_submission_form_width_mode`` with companion max-width (480–2400 px) and side-padding (0–20 %) knobs.

New ``SiteSetting`` columns: ``frontend_submission_form_template`` (default ``"classic"``), ``frontend_submission_form_width_mode``, ``frontend_submission_form_max_width`` (default 720), ``frontend_submission_form_padding_pct`` (default 5), ``frontend_submission_form_bg_dynamic_key``, ``frontend_submission_form_bg_dynbg_config_json``. All six get matching ``_migrate_sqlite`` entries so existing installs pick up the columns additively. A new ``frontend_submission_form_template_save`` route persists the picker + layout knobs; ``submission_form`` was appended to ``_TEMPLATE_KINDS`` and the catalog-dispatch map in ``frontend_template_settings_save`` so the shared customize-panel POST endpoint also accepts the kind. Heading / subheading / intro copy and form behaviour (allowed types, submit label, success message) continue to live on the existing Forms admin surface — this release only adds the appearance dimension.

### Changed — Submission form card opts into the Primary-card design tokens

``.fe-submission-card`` no longer carries its own hard-coded ``#ffffff`` background, ``var(--fe-accent)`` border colour, custom 16 px shadow recipe, or 160 ms transition. It now pulls ``background: var(--fe-color-card-primary-bg)``, ``border: var(--fe-card-primary-border-width) solid var(--fe-color-card-primary-border)``, and inherits shadow / transition / hover lift / hover border colour from the shared Primary-card aggregator block at the bottom of ``frontend.css`` (``.fe-submission-card`` was added to both the shape-class list and the hover-class list). Dark-mode override added alongside ``.fe-mlist-card``'s rule so the card flips to ``--fe-color-card-primary-bg-dark`` / ``--fe-color-card-primary-border-dark`` in dark mode. Net effect: Site → Design → Card styles → Primary card now re-tints the submission form's card uniformly with every other primary card on the public site (meetings list, events list, fellowships, library items, etc.). Border radius stays at 16 px and padding stays at the 2 rem / 2.25 rem inset — those weren't tokenised at the site level so they remain on the card's own rule.

## [2.1.1] — 2026-05-17

### Changed — Settings modal tabs unified on a single data-card chrome

Six settings tabs (Appearance, Users, Global, Domain / Email, Timezone, Security, Sidebar) now share the same `<section class="card data-card">` chrome the Data tab introduced — brand-blue left accent, soft shadow, icon-led head with a `data-card-head` Lucide icon + title, optional `data-card-lead` description, optional right-aligned `data-card-head-actions` slot for primary buttons. Every tab is now a single-column vertical stack of these cards. Tab-specific pane CSS converged on `padding: 20px 24px; gap: 8px; flex-direction: column` with a `.data-card > .form { margin: 0; padding: 0; gap: 14px }` rule per tab so forms inside cards adopt the card's spacing instead of the global `.form { gap: 2rem }`. Dead chrome — `.appearance-pane`, `.appearance-grid`, `.appearance-theme`, `.security-grid`, `.security-col`, `.users-top-grid > .card`, `.sidebar-order-head`, `.sidebar-order-title`, every `<hr class="settings-sep">` separator inside refactored panes — is gone.

The Users tab is the one exception to "one card per section" — Create User and Roles & permissions stay side-by-side inside a single "Add a user" data-card. The permissions list reads as guidance for picking the right role on the form, not a disconnected reference, so collapsing them into one card with two `<h3 class="users-subhead">` sub-headings matches the user's expectation. All other refactored tabs render one stacked card per logical section.

### Changed — Locations card hosts the "+ New Location" button in its head

The Global tab's Locations section moved its primary action from a standalone bar at the top of the iframe (`embed-actions` div + `top_actions` block) into a new right-aligned slot inside the `data-card-head`. The slot is exposed as `.data-card-head-actions { margin-left: auto; display: flex; align-items: center; gap: 8px; font-weight: 400 }` so any future card can use the same pattern. Companion rule `.data-card-head .btn .icon { color: currentColor }` overrides the brand-blue tint the head applies to its leading title icon so the "+" inside a `.btn-primary` doesn't render invisible against the brand-blue button background.

### Changed — Email tab renamed to "Domain / Email"; Public Domain moved there

The tab label `data-tab="email"` is now "Domain / Email" and the **Public Domain** section migrated from the Appearance tab into a new top card on this tab. Form action (`main.site_url_save`) is unchanged. The Access Request Notifications recipient field collapsed into the SMTP Server card as a single labeled input below the From-email row, eliminating the in-form `<hr class="settings-sep">` divider and the redundant inner `.u-name` sub-heading; one Save button now commits SMTP credentials + access-request recipient together. Test-email form moved to its own third data-card.

### Changed — Embed-mode data-cards keep their brand accent + shadow

`body.embed .card.data-card { ... }` restores `border-left: 4px solid var(--brand)`, `border-radius: var(--radius)`, `box-shadow: var(--shadow)`, `padding: 2rem`, `margin: 0 0 16px` inside iframe-embedded pages (Global tab, Backups admin modal, etc.). The generic `body.embed .card` rule from before this release stripped all of those for plain list cards to keep them flush inside iframes; data-cards rely on those declarations for their visual identity, so they needed an explicit override.

### Changed — Release-notes formatting: 2 rem above headings, paragraphs as bullets

In the About tab's "Release notes" `<details>`, every `<h3>` / `<h4>` subsection heading inside `.release-notes > li` now gets `margin-top: 2rem` (with a smaller `.75rem` for the very first heading in the entry so the date line + first section don't push off the top). Paragraphs that follow a heading — selected via the `h3 ~ p` sibling combinator — render as brand-bulleted list items via a `::before` content `"•"` on `padding-left: 1.15rem`. Intro paragraphs before the first heading stay as flowing prose; only body paragraphs within a subsection bullet.

### Changed — Backups dashboard widget Open Graph icon reuse

When the user opens the Manage Backups iframe modal, the existing iframe lazy-load path correctly restores `data-src` → `src` on next open even after the close handler blanks it out. Added `backups-frame` to the close-time blank list alongside `wp-import-frame`, `story-edit-frame`, `backup-wizard-frame`. (Item from 2.1.0 development log retroactively documented — the line was already in code but missing from CHANGELOG.)

### Added — Sidebar tab "Save sidebar order" button in card head

The Save button moved from inside the form body (where it sat above the description paragraph in a `sidebar-order-head` flex row) into the `data-card-head-actions` slot — clicking save no longer requires scrolling past the manual-reorder list to find it. Same right-aligned slot pattern used by the Locations card.

## [2.1.0] — 2026-05-17

### Added — Automated off-site backups (FTP / FTPS / SFTP / Dropbox)

Two new tables — `BackupTarget` (per-destination config) and `BackupRun` (per-attempt history) — back a complete off-site backup subsystem. The archive payload reuses the existing `tsp-export-<stamp>.zip` builder (DB via `VACUUM INTO` + `uploads/` + `zoom.key` + `manifest.json`), now extracted from `routes.data_export` into a shared `app.backup.build_export_archive(app)` so the manual export route and the scheduled runs produce byte-identical archives. Three backends sit behind a uniform `open/put/list/delete/fetch/close` surface in `app/backup_backends.py`: `FTPBackend` (stdlib `ftplib`, FTPS by default with a plain-FTP opt-out), `SFTPBackend` (`paramiko`, password and/or private-key auth, supports Ed25519/ECDSA/RSA/DSA key formats), and `DropboxBackend` (Dropbox SDK with chunked-upload session for >150 MB archives). All credentials are Fernet-encrypted via the existing `app/crypto.py` helpers; every delete/list path refuses non-export filenames so a misconfigured `remote_path` cannot sweep unrelated files.

`app/backup_scheduler.py` adds a single daemon thread started from `create_app()`. The thread is gated by a non-blocking `flock` on `<DATA_DIR>/.backup-scheduler.lock` so only one of the two gunicorn workers drives the loop; the loser sleeps harmlessly. `croniter` parses `BackupTarget.schedule_cron` and `compute_next_run()` writes the next firing into `BackupTarget.next_run_at` after every run. `run_target(app, target_id)` is synchronous and used by both the scheduler and the "Run now" route — it builds the archive, optionally encrypts it (PBKDF2-HMAC-SHA256 → Fernet over a passphrase, with a 21-byte `TSPB`-tagged header so the format is self-identifying), uploads, prunes remote retention only after a successful put so a botched upload cannot remove the prior good copy, writes the `BackupRun` row, updates the target's `last_status` mirror, and emails the admin via the existing SMTP path on ok→failed transitions only (no storm on consecutive failures).

The Dropbox backend wraps every API call in a `_prefer_ipv4()` context manager that temporarily overrides `urllib3.util.connection.allowed_gai_family` to return `AF_INET`. Docker's default bridge network is IPv4-only; without the override, `getaddrinfo` returns AAAA records (e.g. `2620:100:601c:19::a27d:613` for `api.dropboxapi.com`) that urllib3 tries first and the kernel can't route, producing `ENETUNREACH` (errno 101). The patch is scoped to Dropbox calls so the WordPress importer or any other `requests` consumer keeps its IPv6 capability if it needs it.

### Added — 5-step backup setup wizard as an iframe modal

Wizard pages (`backups_wizard_step1.html` through `_step5.html` + `_done.html`) match the existing WordPress importer's `wp-wizard-stepper` chrome and embed-mode pattern. Steps: **Destination** (radio cards for FTP / SFTP / Dropbox) → **Connect** (kind-specific credentials with an AJAX "Test connection" probe that round-trips a 1-byte sentinel file) → **Schedule** (preset chips + custom cron + retention count) → **Encryption** (opt-in passphrase with a "I've saved this" acknowledgement gate) → **Review** (summary + optional run-now). New `#backup-wizard-modal` lives in `base.html` with a lazy-loaded iframe pointing at `/settings/backups/new?embed=1`; the close handler blanks the iframe `src` so reopening starts a fresh wizard. In embed mode, every step's form carries a hidden `embed=1` input, the "Cancel" / "Back" links postMessage the parent (`backups-modal-close`) to dismiss the modal, and the final step renders `backups_wizard_done.html` which auto-closes after 1.2 s on success or waits for the Done click on failure.

### Added — Backups admin iframe modal (stacks above settings)

New `#backups-modal` hosts `backups_list.html`, `backups_runs.html`, and `backups_restore.html` in embed mode so the user can manage targets without leaving the settings overlay. The `backups_list` / `_runs` / `_restore` routes all accept `?embed=1` and propagate it through every redirect target (`backups_delete`, `backups_restore_post`, etc.) via a new `_backup_embed_kwargs()` helper. Inside the embedded admin, "Add backup target" postMessages the parent (`backups-open-wizard`) so the wizard modal stacks on top instead of replacing the iframe. The wizard's `backups-modal-close` handler now checks whether the admin modal is open: if so it reloads just the `backups-frame` iframe; otherwise it reloads the whole page so the Data-tab chip refreshes. The `backups-frame` iframe is added to the close-time blank list alongside `wp-import-frame`, `story-edit-frame`, and `backup-wizard-frame` so reopening any of them starts a clean session.

### Added — Off-site Backups dashboard widget

A new admin-only widget keyed `backups` joins `DASHBOARD_WIDGET_KEYS` and the `_dashboard_order` rotation, gated by `User.dash_show_backups` (defaulting True, with a matching `_migrate_sqlite` column add). The widget renders four stat tiles — Healthy / Failing / Paused (or Never run, if nothing's paused) / Total — plus the last successful backup's timestamp + target name, the soonest next scheduled run, and the four most recent `BackupRun` rows with status pills. The Failing tile flips red whenever count > 0 and the widget's title row picks up a warn-tinted nav-badge with the same count so "needs attention" reads from the dashboard at a glance. The whole interior is a single button — clicking anywhere opens the `backups-modal`. Empty state shows a "Set up your first backup" CTA that opens the wizard modal directly. The customize modal in `index.html` gained a matching "Off-site Backups" toggle row and `dashboard_customize` saves it under the existing admin-only branch.

### Added — Settings → Data tab "Off-site backups" card

New `<section class="card data-card">` block between the "WordPress importer" and "Database snapshots" sections, mirroring the existing data-card chrome (brand-blue left accent + icon-led head + lead paragraph). Renders zero or more configured targets with status pills + last-run timestamp + per-row "Manage" button; a footer row carries a primary "Set up off-site backup →" (or "Add another backup" when targets already exist) that opens `#backup-wizard-modal`, plus a secondary "Manage backups" that opens `#backups-modal`. Neither button closes the parent settings modal so the user can stack admin surfaces above the Settings overlay. A new `backup_targets()` Jinja global mirrors the existing `db_snapshots()` pattern.

### Added — Busy spinner while a backup runs

`.backup-busy` overlay (fixed inset, CSS-only ring spinner, brief explanatory copy, blocks pointer events while shown) is mounted inside the embedded backups list and on the wizard's step 5 page. It appears when any `[data-backup-runnow-form]` submits or when the wizard's "Enable target" form posts. Synchronous server-side backup can run for seconds to minutes depending on archive size and remote speed; the overlay both reassures the user the request hasn't hung and prevents double-submit.

### Changed — Inline SVG icons carry intrinsic `width`/`height` to eliminate FOUC

`_SVG_ATTRS` in `app/icons.py` gained `width="24" height="24"`. Before this, an inline `<svg class="icon">` with no dimension attributes stretched to fill its parent container during the brief window before `app.css` loaded the `.icon { width: 1em; height: 1em }` rule — visible inside any iframe (most prominent: the `cloud-upload` icon in the backups list rendering at full modal width before settling to 1em). CSS specificity still wins once the stylesheet parses, so existing sizing is preserved; the attributes only matter during the FOUC window. Affects every Lucide icon site-wide.

### Changed — Appearance settings tab refactored to single-column data-card stack

Six sections — Theme, Sidebar Footer Logo, Login Screen, Open Graph / Link Previews, Home Screen Icon, Public Domain — are each wrapped in `<section class="card data-card">` with a `data-card-head` (Lucide icon + title) and `data-card-lead` description, matching the chrome the Data tab already used. The two-column `.appearance-grid` and `<hr class="settings-sep">` separators are gone; the cards stack vertically with each card's brand-blue left accent + shadow providing the visual separator. All form actions, file inputs, IDs, and JS hooks (theme picker, login FX preview, OG image preview, Apple-touch icon preview, login transition toggle) are preserved — behavior is unchanged. Dead CSS (`.appearance-pane`, `.appearance-theme`, `.appearance-grid` two-col rules, and their media-query overrides) was removed; a small ruleset normalizes forms inside the new data-cards to a 10 px gap so the card head + lead paragraph carry the visual spacing instead of the form's default 2 rem `gap`.

### Changed — Backups modal uses 2 rem inset chrome with full-width children on desktop

`.backups-wrap` now wraps all three embedded pages (list / runs / restore). In embed mode the `.embed-content` shell's default 20 px padding is zeroed (via `:has(> .backups-wrap)`) and `.backups-wrap` owns the full 2 rem padding on desktop, scaling back to 1 rem below 720 px. The previous `max-width: 960px` constraint is dropped in embed mode so target rows / activity rows fill the panel width — read directly inside the modal without an awkward narrow inset.

### Fixed — Dropbox backend ENETUNREACH on Docker bridge networks

Symptom: "Dropbox connect failed: HTTPSConnectionPool(host='api.dropboxapi.com', port=443): … Network is unreachable" on a Docker container with the default bridge network. Cause: `getaddrinfo` returned both A and AAAA records; urllib3's connection pool tried the AAAA address first and the kernel had no route. Fixed by scoping a `_prefer_ipv4()` context manager around every `DropboxBackend` SDK call. See the Added section above for full details on why the patch is scoped (other parts of the app that legitimately use IPv6 are untouched).

## [2.0.4] — 2026-05-17

### Fixed — Macro-rendered dashboard widgets were missing drag handles + draggable attribute

Three dashboard widgets (Recent Deletions, Frontend Visitor Metrics, Contact Form) rendered without `draggable="true"` and without the `dash-drag-handle` span. The macro in `templates/_dash_widget.html` gated both on `{% if can_reorder %}`, but `can_reorder` was being set with `{% set can_reorder = true %}` inside `{% block content %}` in `templates/index.html` — Jinja's `with context` import does not reliably surface block-scoped `{% set %}` variables into the imported macro, so the gate evaluated as falsy and silently dropped both pieces of markup. The inline widgets (server-metrics, currently-online, access-requests) worked fine because they reference `can_reorder` from inside the block where it was set. The macro is dashboard-only and every dashboard widget is meant to be reorderable, so the gate is gone — `draggable="true"` and the handle span now render unconditionally inside the macro.

### Changed — Dashboard widget grid is now a CSS-Grid pseudo-masonry layout

`.dash-grid` switched from `grid-template-columns: 1fr 1fr; align-items: start` (which left awkward vertical gaps whenever the two columns' widgets had divergent heights) to a fine 8 px `grid-auto-rows` track with `grid-auto-flow: row dense` and a companion JS layout pass (`initDashboardMasonry` in `app/static/js/app.js`). The JS measures each widget's rendered `getBoundingClientRect().height`, computes `span = ceil((height + 16) / 8)` (the 16 px visual gap between widgets is folded into the span — actual `row-gap` is 0 because a real row-gap would multiply across every fine row track and explode the layout), and writes the result to `widget.style.gridRowEnd`. `dense` flow then back-fills earlier vacant tracks with later, shorter widgets so the dashboard packs tight. Recompute triggers: deferred initial run via `requestAnimationFrame`, `window.load` (covers late-loading fonts / icons), debounced `window.resize`, `ResizeObserver` per widget (covers live polling widgets whose content height changes), and after every drag-reorder commit (the reorder handler now calls `window.__tspDashLayout()`). Below the 720 px breakpoint the grid collapses to a single column with normal `row-gap: 16px` and the JS skips span assignment. `.dash-widget` carries a `grid-row-end: span 40` placeholder for first paint (uses the longhand so the JS-set `gridRowEnd` cleanly overrides — the shorthand `grid-row: span 40` expands to `grid-row-start: span 40; grid-row-end: auto` and would conflict).

### Changed — Dashboard widget drag handle: always visible chip, top-left of widget

`.dash-drag-handle` moved from absolute `top: 10px; right: 12px` at `opacity: 0.55` (revealed to 1 only on widget hover) to `top: 10px; left: 10px` at full opacity at rest, with a `var(--panel-2)` background, `var(--border)` border, and 6 px radius. Old placement disappeared behind right-aligned "View all" links and right-aligned `card-head` metadata text on most widgets, so even when the icon was rendered it was effectively invisible. Hover/active states still tighten the visual cue (brand-tinted bg, brand-tinted border) but the resting state is now a first-class affordance instead of a near-invisible ghost icon. To avoid the chip overlapping titles: `.dash-widget .card-head { padding-left: 38px; }` insets every `card-head` title; two widgets without a `card-head` get targeted padding (`.access-requests-card .ar-title` gets `padding-left: 38px`; `.server-metrics .role-panel` gets `padding-top: 18px` to clear the chip on the left column only — the right server-stats column stays at its natural top).

## [2.0.3] — 2026-05-16

### Fixed — Watchtower logged docker-bridge IPs instead of real client IPs

Production deploys (install.sh) front gunicorn with Caddy, which sets `X-Forwarded-For`, but the Flask app wasn't wrapped in `ProxyFix` — so `request.remote_addr` returned the Caddy container's bridge address (typically `172.x.x.x`) on every request. Every downstream consumer (`__init__._ip_block_gate`, `__init__._block_known_probes`, `activity._client_ip`, `auth.login` ip captures, `frontend` turnstile + contact form ip captures) inherited the wrong value, so Watchtower's Access / Visitors / Requests panels and the IP-blocklist all keyed off the proxy IP. `create_app` now wraps `app.wsgi_app` in `werkzeug.middleware.proxy_fix.ProxyFix` with `x_for=x_proto=x_host` set from a new `TSP_TRUSTED_PROXIES` env var (default 1 hop, matching the Caddy → gunicorn topology; set to 0 to disable for direct-bind deploys that don't want to trust spoofable forwarding headers). `visitor_metrics._client_ip` lost its hand-rolled XFF parser since `request.remote_addr` is now correct everywhere. Operator note: any pre-existing `IPBlock` rows that captured docker-bridge addresses are now dead — they no longer match real client traffic and should be cleared from the Watchtower IP-block panel.

### Fixed — Library item thumbnails 404'd for logged-out visitors

`reading_thumbnail` (`/readings/<rid>/thumbnail`) carried a blanket `@login_required` decorator, so the public Literature Library page (`frontend/literature_library.html`) and any page-block referencing a library item thumbnail (`_blocks.html`) rendered broken images to anonymous visitors. The route now serves the file when the user is authenticated **or** when both `LibraryItem.public_visible` and the parent `Library.public_visible` are True — matching the visibility gate the Literature Library page itself already enforces. Private libraries and admin-hidden items continue to 404 to anonymous traffic.

## [2.0.2] — 2026-05-16

### Added — Dynbg "Use pastels in light mode only" toggle

A new boolean field `pastel_light` joins the dynbg config dict (encoded/decoded by `dynbg.encode_config` / `dynbg.decode_config`, persisted into the existing `bg_dynbg_config_json` column with opt-in semantics — only `True` survives the encode so the column stays minimal). The dynbg-picker modal's Colours panel grew a new checkbox **Use pastels in light mode only**; the trigger button partial (`_dynbg_picker.html`) carries the hidden input + `data-dynbg-pastel-light` / `-input` attrs so the modal's get/set/open/save/clear flows all round-trip the value. The per-template Customize panel's pseudo-cfg (`frontend_templates.html`) and every per-page picker include the new field. The page-hero modal's client-side JSON builder, the block-editor's `dynbgTrigger` helper, and the page hero's trigger-populate path were all updated to thread `pastelLight` through.

New `pastelize(hex)` helper in `dynbg.py` produces a soft variant via HLS — preserves hue, caps saturation, and lifts lightness into a tunable band. `colors_to_css_vars(colors, cfg)` now emits a companion `--fe-dynbg-cN-light` for every colour when `cfg.pastel_light` is True. Special case: when `pastel_light` is on but the admin hasn't picked custom colours, three hardcoded pale tints (cool / warm / mint) are emitted as the light-mode fallback so the surface still softens instead of falling through to the preset's vivid brand-derived defaults. Three CSS rules under `html:not([data-theme="dark"]) [style*="--fe-dynbg-cN-light"]` re-bind `--fe-dynbg-cN` to the companion in light mode — `!important` is required because the canonical `--fe-dynbg-cN` is set inline on the same element and inline custom-property declarations otherwise outrank stylesheet rules.

15 frontend detail / list templates (meetings, events, stories, blog detail + list, archive, fellowships, literature library, printlist, announcements, site index variants) were converted from a hand-rolled inline `{% for _c in _resolved %}--fe-dynbg-cN: …{% endfor %}` loop to the canonical `dynbg_colors_css(dynbg_resolve_colors(cfg), cfg)` helper call so they emit the pastel companion vars uniformly with the list-page templates already using the helper. 9 list-template runtime cfg dicts (`meetings_list`, `events_list`, `blog_list`, `fellowships_list`, `archive`, `literature_library`, `printlist`, `stories_list`, `announcements_list`) gained a `'pastel_light': X.get('bg_dynbg_pastel_light', False)` entry. The template-level pastel band currently sits at saturation cap 0.339 and lightness 0.69–0.75 — produces confident dusty tints (cornflower, blush, sage, terracotta, ochre) rather than near-white washes.

### Added — Library item summary field + Add modal redesign + lightbox + external-link marker

A new optional plain-text `summary` column on `LibraryItem` (Text, additive migration) shown as a 3-row textarea in both the Add and Edit modals plus the standalone `reading_form.html`. The label notes the 500-character cap and a live `<N>/500 remaining` counter beneath the textarea ticks down on input — counter goes red + bold when remaining hits 0. Counter is wired generically: any textarea with `[data-summary-input]` paired with a sibling `[data-summary-counter]` (containing `[data-summary-count]`) gets the live readout.

The Add modal swaps the old two-mode Upload / Paste toggle for a three-way segmented control (`.content-mode-seg`) — **Upload file / file browser**, **Paste / type content**, **External link** — with each option owning exactly one content slot. Switching modes hides the others (`hidden` attribute + `disabled` inputs so the browser doesn't submit them); saving in a given mode clears the slots it doesn't use. The modal trigger button, header, and submit button all rename from *Add File* / *Upload* to **Add Item** / **Add item**. The Edit modal got the same treatment — header renamed to **Edit Item**, default mode derived from existing data (file → upload, body → paste, url → link, empty → upload). Updated `_apply_reading_form` enforces single-channel content per item; empty/legacy submissions still fall back to the old permissive shape so historical posts keep working.

Frontend library list (`templates/frontend/literature_library.html`) now renders the summary directly under the filename / external link URL via a new `.fe-library-item-summary` paragraph (0.875rem, `white-space: pre-wrap` so multi-line summaries preserve line breaks). External-link cards (no in-house file takes precedence) carry a small `external-link` Lucide icon in the top-right corner via a new `.fe-library-item--external` modifier — visually telegraphs the click leaves the site. The entire card became clickable via a stretched-link `::after` overlay on the title anchor; the thumbnail wrapper lifts above the overlay (`z-index: 2`) and opts into the existing `frontend/_lightbox.html` partial via `data-lightbox-scope` so clicking the thumbnail opens the image viewer instead of navigating with the title link.

### Changed — `_apply_reading_form` enforces single-channel content per item

The library-item save handler in `routes.py` was reworked so each mode owns exactly one content slot — `upload` clears body + url, `paste` clears file + url, `link` clears file + body. Empty/legacy submissions without a `content_mode` flag still fall back to the old permissive shape so historical posts keep working. New items can never accidentally carry both a file and a URL the way some legacy rows could.

### Changed — Sinewave background reads more organic

`renderSineGradient` in `login_fx.js` gained a third sine component (`f3Mul` / `amp3` / `phase3`) plus a slow y-axis modulation (`yMod` / `yAmp`) that shifts each scan-line slightly from the one above. Pure left-right symmetry breaks; the bands bend more like a real fluid surface. `randomWaveParams()` widened the per-component range and adds the new keys so randomised waves get noticeably varied shapes between renders. Existing stored waves missing the new keys fall through to the new defaults — same generator, richer canonical look. Applies anywhere the sinewave style is used (page hero, footer background).

### Changed — Footer chip hover keeps inherited text colour

`.fe-footer-location-directions:hover`, `.fe-footer-admin-login:hover`, and `.fe-footer-block-powered-by a:hover` now use `color: inherit` instead of swapping to the brand link colour — only the surface tint deepens on hover, text stays white (or whatever the footer chrome's resting text colour is). The `--logout` modifier (yellow background, black text) sets its own colour further down and is unaffected.

### Changed — Meeting card title weight on the homepage

`.fe-meeting-card-link` (the `<a>` inside the `<h3>` for each meeting tile in the homepage Meetings block) now explicitly sets `font-weight: 600`. Previously the weight was inherited from the wrapping `<h3>` (typically 700) which read heavier than other card titles on the same page.

### Fixed — `<fieldset class="fieldset" hidden>` was still rendering

The base `.fieldset` rule in `app.css` set `display: flex; flex-direction: column; …`, which beat the user-agent stylesheet's `[hidden] { display: none }` and kept hidden fieldsets visible. Added `.fieldset[hidden] { display: none; }` so any panel toggled via the `hidden` attribute (library content-mode picker, future toggled fieldsets) actually disappears.

### Added — Mobile-specific mega-menu animation + fade controls

Three new `SiteSetting` columns + admin UI under *Web Frontend → Navigation → Mega menu appearance → Mobile (≤ 720 px)*: `frontend_megamenu_animate_mobile` (bool, default True; toggles the staggered link entrance under the mobile breakpoint independently of the desktop toggle), `frontend_megamenu_animate_mobile_ms` (int, default 320; mobile-only stagger speed slider, 100–1500 ms), and `frontend_megamenu_panel_fade_mobile_ms` (int, default 180; mobile-only panel-fade speed slider, 0–1500 ms). All three are clamped to the same ranges as their desktop counterparts in the save handler, and additive `_migrate_sqlite` entries land them on existing installs. Renderers (`frontend/megamenus/classic.html` + `frontend/megamenus/recovery-blue.html`) stamp `--fe-mm-fade-ms-mobile` and (recovery-blue only) `--fe-mm-reveal-ms-mobile` in the panel's inline style and add a `fe-megamenu-animate-mobile-off` class when the toggle is off. One new `@media (max-width: 720px)` block in `frontend.css` re-binds `--fe-mm-fade-ms` / `--fe-mm-reveal-ms` to the mobile variants so every existing consumer (panel fade transition, recovery-blue reveal keyframes) swaps automatically, and the off-class zeroes the stagger keyframes under the same breakpoint. Admin form's `wireSpeed` helper now tolerates null toggle/row selectors so a standalone slider (the mobile fade speed has no companion toggle — the desktop *Show on hover fade* toggle still gates whether the fade runs at all) wires only the live readout.

### Added — Floating "Edit post" affordance on every blog detail template

A new `templates/frontend/_blog_edit_button.html` partial stamps a fixed-position chip in the bottom-right of `/blog/<slug>` for signed-in editors. Gated on `current_user.is_authenticated and current_user.can_edit() and not is_preview` — suppressed when the existing draft / archived preview banner already carries an edit link, so signed-in editors visiting a draft don't see two stacked edit affordances. Includes a pencil icon + "Edit post" label that collapses to icon-only below 640 px so the chip doesn't crowd the reading column on mobile. Dark-mode flip swaps the dark-on-light pill for a light-on-dark variant. Included in all four detail templates (classic / modern / cover / longform) right after the preview-banner include.

### Added — `admin_login` mega-menu link kind with auth-aware Login / Dashboard + Logout button row

A new `kind="admin_login"` value joins `link | title | button | section | search` in `FrontendNavLink._NAV_BLOCK_KINDS`, with a default label of `"Login"` baked into `_NAV_DEFAULT_LABEL`. The per-column add-row in `_nav_megacol.html` now includes a `+ Admin login` button so admins can drop one into any mega-menu column. In the editor (`_nav_megalink.html`), the kind suppresses the editable label + URL inputs (both are managed by the renderer) and replaces them with an explanatory note; it keeps every other styling field a regular `link` kind exposes (icon before / after, per-link size slider via `link_size_pct`, color override, open-in-new-tab) AND adopts the `button` kind's Style picker (Pill / Rounded). Form-trigger is hidden because the auto-managed href would always win.

Both megamenu renderers (`frontend/megamenus/classic.html` + `frontend/megamenus/recovery-blue.html`) grew a dedicated `elif _k == 'admin_login'` branch so the kind renders as a button (not a link). Anonymous visitors see a single **Login** chip → `url_for('auth.login')`. Authenticated users see a flex row with two chips: **Back to TS Pro dashboard** → `url_for('main.index')` on the left and **Logout** pushed to the far right via `justify-content: space-between`. The row wrapper (`.fe-megamenu-classic-block-authrow` / `.fe-megamenu-block-authrow`) bundles `--i` (existing animation index) and `--fe-mm-link-scale` (per-link size override) into one inline `style=""` so the entire pair scales together when the admin moves the size slider. Default icons (`log-in` on Login, `layout-grid` on Dashboard, `log-out` on Logout) auto-render when the admin hasn't picked an icon, matching the footer admin_login block's hardcoded icons.

### Added — Footer admin_login block flips to a Dashboard + Logout pair on sign-in

`templates/frontend/footers/blocks/_admin_login.html` now branches on `current_user.is_authenticated`. Signed-out visitors see the existing single **Login** pill. Signed-in users see a new `.fe-footer-admin-login-row` flex container with two pills — **Back to TS Pro dashboard** (`layout-grid` icon) on the left and **Logout** (`log-out` icon, `--logout` modifier) on the far right via `margin-left: auto`. Both pills reuse the existing `.fe-footer-admin-login` recipe so surface / border / hover stay consistent with the meeting-locations block.

### Added — `auth.logout` honours a validated `?next=` redirect target

`auth.logout` now reads `?next=` from the query string and redirects there when the value is path-only (`/...`) and not protocol-relative (`//...`). Invalid or missing `next` falls back to the historical `auth.login` redirect, so admin-side logout links keep their old behaviour. All three frontend logout links (mega-menu classic + recovery-blue, footer block) now pass `next=url_for('frontend.index')` so signing out from a public page returns the visitor to the homepage instead of the admin sign-in screen. The path validation closes any open-redirect smuggle — `?next=//evil.example.com/x` falls through to the login screen.

### Changed — Mega-menu button-styled kinds (admin_login, kind=button) honour the per-link size slider

`.fe-megamenu-classic-block-btn` and `.fe-megamenu-block-btn` now compute `font-size: calc(0.875rem * var(--fe-mm-link-scale, 1))` (or `0.9375rem` for the recovery-blue variant). Previously the size slider in the admin editor only affected `link`-kind anchors; button-styled kinds ignored it entirely. The default scale of 1 keeps existing button rendering byte-identical when the admin hasn't toggled the override.

### Changed — admin_login mega-menu chips inherit the base button look + carry a Logout yellow modifier

`.fe-megamenu-classic-block-btn--admin-auth` / `.fe-megamenu-block-btn--admin-auth` is a layout-only marker class — 7 px top/bottom padding and `width: auto; align-self: flex-start` (with `.fe-megamenu-recovery-blue` prefix so it beats the existing `width: 100%` rule for recovery-blue buttons). Background, border, text-color, and hover are all left to the underlying `.fe-megamenu-*-block-btn` base recipe so the chips match the existing `kind="button"` rendering — solid accent surface in classic, translucent-white in recovery-blue. Pill / rounded shape still comes from the admin-picked `-pill` / `-rounded` modifier so the editor's Style dropdown isn't a no-op. The `.fe-megamenu-classic-block-btn--logout` / `.fe-megamenu-block-btn--logout` modifier paints the Logout chip in opaque amber-yellow (`#facc15`) with black text in both themes; hover deepens to `#eab308`. A parallel `.fe-footer-admin-login--logout` modifier carries the same amber palette in the footer.

### Changed — Sidebar admin section keeps Contact Form alongside Watchtower

`_ADMIN_CATALOG` in `sidebar.py` lost the legacy `access_requests`, `user_log`, and `delete_log` rows when Watchtower absorbed them in 2.0.0; this release also drops their visibility checks from `_is_visible` since the catalog entries no longer exist. (Their POST action endpoints had already moved under `/watchtower/...` namespaced endpoints.)

## [2.0.1] — 2026-05-16

### Fixed — Meetings-list cards no longer render translucent in dark mode

Cards on the public meetings list (`.fe-mlist-card`) had two stacked dark-mode rules in `frontend.css`. The earlier one painted them at `rgba(5, 8, 15, 0.85)`, the later one at `rgba(255, 255, 255, 0.03)` — and the later rule won, producing a 3% white wash that read as transparent over the page surface. Both rules are now consolidated and point at the Primary-card design tokens: `background: var(--fe-color-card-primary-bg-dark, #131a33)` and `border-color: var(--fe-color-card-primary-border-dark, #1f2a44)`. Cards are now solid and re-tint when the admin edits *Site → Design → Card styles → Primary card → Background (dark)*. Light mode is unchanged.

### Changed — Pro Tips cards adopt the Primary-card design-token recipe

Each `.fe-faq-item` inside the standalone Pro Tips section (`_protips.html`) and the inline Pro Tips block on the sidebar meetings-list layout (`meetings_list/sidebar.html`) now carries an `fe-card-primary` opt-in class. The class is the canonical Primary-card surface (background / border / border-radius in light + dark, plus the shared `.fe-card-primary:hover` aggregator's lift + shadow + hover-border transition), so a single tunable point — *Site → Design → Card styles → Primary card* — drives meetings-list cards AND Pro Tips cards together. Three CSS rule blocks that were duplicating or fighting the recipe were removed: the hardcoded `.fe-mlist-protips-inline .fe-faq-item` light-mode bg + border, its `:hover` block, and the dark-mode override that pinned the Pro Tips bg to a translucent white. Kept the `.fe-mlist-protips-inline .fe-faq-item.is-open` accent-border rule since the hover aggregator doesn't address the open state.

## [2.0.0] — 2026-05-16

### Added — Watchtower: unified admin security + observability console

A new top-level admin module at `/tspro/watchtower` that consolidates four pre-existing surfaces (User Log, Delete Log, Access Requests, Visitor Metrics) into a single five-tab dashboard and layers new security primitives on top. **Overview** tab carries seven KPI tiles (views today / uniques today / online now / failed logins 24h / blocked IPs / pending requests / files in trash), a system-health card (CPU / memory / load / uptime, each with progress bars), a 30-day visitor SVG line+area chart, a 24-hour failed-login bar chart with red/amber/grey heat colouring, a rule-based anomaly banner (`brute-force attempt in progress` / `elevated failed-login volume` / `concentrated attack from <IP>`), a top suspicious-IPs leaderboard with one-click Block/Unblock, a recent-activity feed, an active-sessions table with force-end actions, and the live IP blocklist. **Visitors** mirrors the old visitor-metrics page inside the new shell. **Access** ships a failed-login leaderboard (Block / Unblock / Clear per IP), a manual IP-ban form (permanent or 1h / 24h / 7d / 30d), the active blocklist with hit counters, account-scoped activity feed (truncated to 20 rows with an inline expand button; the infinite-scroll sentinel only un-hides after expansion so collapsed feeds don't trigger API pages), and the login-sessions table with force-end. **Deletes** carries the same recycle-bin restore/purge workflow as before. **Requests** carries pending password resets, 30-day reset history, and the active/archived access-request inbox with Create User / Mark Handled / Archive / Delete actions.

The data layer lives in a new `app/watchtower.py` (helpers for KPI counts, daily/hourly time series, anomaly rules, top failed-login IPs joined against the IPBlock table, active-session listing, recent admin activity, IP ban/unban, login-failure clearing, session force-end, system snapshot passthrough). Templates live under `app/templates/watchtower/` with a shared tab strip partial. The five view routes plus four state-mutating action endpoints (`watchtower_ban_ip`, `watchtower_unban_ip`, `watchtower_end_session`, `watchtower_clear_failures`) and the six relocated action endpoints (`watchtower_delete_restore` / `…_purge`, `watchtower_request_handled` / `…_archive` / `…_unarchive` / `…_delete`) are all `@admin_required` and write to `ActivityLog` so every ban / unban / end-session / clear / restore / purge / request-mutation is auditable. Sidebar `_ADMIN_CATALOG` was condensed — User Log, Delete Log, and Access Requests entries are removed in favour of a single **Watchtower** row that carries the pending-access-request badge.

### Added — IP blocklist with admin-managed request gate

New `IPBlock` model (`ip`, `reason`, `blocked_by` → User FK, `blocked_at`, `expires_at`, `hit_count`, `last_hit_at`) plus a new app-level `before_request` hook that resolves the request's `REMOTE_ADDR` against the table on every inbound request, returns a flat 403 with `Cache-Control: no-store` for an unexpired match, and stamps `hit_count` + `last_hit_at` on the matching row so the dashboard can see whether a ban is actually being exercised. Expired rows get lazily deleted on the request that would have matched them so the blocklist self-cleans without a separate cron. The hook is the first `before_request` in the chain (ahead of the probe-blocker) so a banned IP gets cut off even on asset requests. `db.create_all()` handles the new table on fresh installs; no migration entry needed.

### Changed — Watchtower replaces the three legacy admin surfaces (User Log, Delete Log, Access Requests)

The standalone `GET /tspro/user-log`, `GET /tspro/delete-log`, and `GET /tspro/access-requests` routes are removed (now 404). Their templates (`user_log.html`, `delete_log.html`, `access_requests.html`) are removed too. The six action POST endpoints were renamed in place under the Watchtower namespace: `delete_log_restore` → `watchtower_delete_restore` (`/watchtower/deletes/<rid>/restore`), `delete_log_purge` → `watchtower_delete_purge`, `access_request_handled` → `watchtower_request_handled`, `access_request_archive` → `watchtower_request_archive`, `access_request_unarchive` → `watchtower_request_unarchive`, `access_request_delete` → `watchtower_request_delete`. Every internal `url_for(...)` reference was migrated — `_ENDPOINT_LABELS` (the global label dict used by the omnibar / breadcrumb resolver), the dashboard's Recent Deletions + Access Requests + Online Users tiles, the `_ulog_event.html` partial's user-deep-link, and the global-search Users section. The `GET /tspro/api/user-log-events` endpoint is preserved unchanged — it backs the activity-feed infinite scroll on the Access tab. Legacy sidebar visibility keys (`access_requests`, `user_log`, `delete_log`) were dropped from `_is_visible` since their catalog entries no longer exist.

### Added — Light/dark page background override on per-template customize panel

The *Web Frontend → Templates* customize panel's **Override page background color** control now carries a **Dark mode** dropdown next to the light-mode swatch with three options: **Same as light** (no override; default), **Auto (Surface — Darkmode token)** (emits `var(--fe-color-surface-dark)` so the dark variant tracks the site's Design palette), and **Manual** (reveals a dark-mode colour swatch that ships an arbitrary hex). `template_css_vars` (`app/frontend.py`) emits `--tpl-bg-dark` alongside `--tpl-bg`; a single new rule in `frontend.css` — `html[data-theme="dark"] [style*="--tpl-bg-dark"] { --tpl-bg: var(--tpl-bg-dark) !important; }` — swaps the live variable so every existing `var(--tpl-bg, …)` consumer (blog detail, hyperlist, stories, list pages, etc.) flips automatically with no per-template CSS. Data rides the existing `SiteSetting.frontend_template_settings_json` (no schema migration); `template_settings` loader pass-through was extended to whitelist the new `bg_dark_mode` / `bg_dark` keys so they survive the round-trip from JSON back into the renderer. `frontend_template_settings_save` drops the implicit `'same'` mode from JSON to keep the leaf lean.

### Fixed — Hover border-color flicker on classic blog detail's reading surface

`.fe-blog-cls-main` / `.fe-blog-cls-widget` / `.fe-blog-cls-bio` carry `.fe-card-primary`, so they inherited the global card hover token (`--fe-color-card-primary-hover-border`) — visible as a border colour shift on hover even though the existing suppression rule tried to neutralise it. Two fixes: `border-color` is dropped from the transition list on these three elements (no animation runs even if a hover token leaks through), and a parallel `[data-theme="dark"]` suppression rule resets to `--fe-color-card-primary-border-dark` instead of the light-mode token (the old rule restored the light border value in dark mode, producing a perceptible flicker on hover).

## [1.10.5] — 2026-05-15

### Added — Section block (nested container) inside the blog body editor

A new `section` block type ships in the body editor's palette — the first block that holds other blocks. State storage gains a recursive child list (`data.blocks`) plus two numeric margin controls (`data.margin_top` / `data.margin_bottom`, in rem; default 3 / 3, range 0–20, step 0.25). The renderer in `_blog_blocks.html` emits `<section class="bb-section" style="margin-top: Nrem; margin-bottom: Nrem;">` and recursively renders children through the same `render_blog_block` macro so a Section with nested paragraphs / headings / callouts / etc. produces the same markup it would at the top level. The new `bb-section` CSS in `frontend.css` zeroes first / last child margins so the inline section margin wins without margin-collapse weirdness.

Editor JS got a substantial drag-and-drop refactor to support nesting. Mutation helpers (`moveBlock`, `duplicateBlock`, `deleteBlock`, `insertBlockAt`) now thread a `host` array reference so they operate on the right list — top-level `blocks` OR a section's `data.blocks`. Each section's inner canvas is a `[data-pbe-zone]` element tracked in a `WeakMap` keyed to its host array; the outer canvas's drag handlers delegate to whichever zone the cursor is in, so adding a section instantly spawns a working drop zone without extra listener wiring. A `_dragSource` closure variable captures the source host at dragstart, letting cross-zone moves splice the block out of the right array regardless of where the user drops it. Reading-time estimation recurses into section children so prose inside sections still counts toward the auto-computed minutes.

Server-side `_sanitize_blog_body_blocks` was split into a list-walking helper (`_sanitize_blog_block_list`) so the section's recursive children get the same field coercion + length caps. Nesting is hard-capped at depth 1 — a Section can't contain another Section. The 200-block-per-list ceiling applies at every level. A new `margin_rem(value, default)` helper coerces the rem inputs to floats, clamps to 0–20, and rounds to 2 dp so the JSON column doesn't accumulate input-rounding noise.

### Added — Container width control on the blog detail page (`/blog/<slug>`)

Three new columns on `SiteSetting` mirror the existing blog-list shape: `frontend_blog_post_width_mode` (`boxed` / `full`, default `boxed`), `frontend_blog_post_max_width` (px, 640–2400, default 1160), `frontend_blog_post_padding_pct` (vw, 0–20, default 5). Additive `_migrate_sqlite` entries land them on existing installs. A new "Container width" fieldset in *Web Frontend → Templates → Blog detail* — same two-radio + max-width + padding-pct shape as the Blog list controls — posts to the existing `frontend_blog_post_template_save` route, which now reads and clamps all three values. All four detail templates (classic, modern, cover, longform) apply the chosen width through the shell wrapper: boxed mode swaps in the `.fe-container` class with `style="max-width: Npx;"`; full mode uses a per-template `*-shell--full` modifier and `padding-left/right: Nvw;` viewport gutters. Longform's hardcoded narrow-essay 680px shell is overridden via inline `max-width: none` in full mode so the admin's setting actually lands.

### Added — Draft / archived blog posts are previewable on the public URL when signed in

`blog_post_detail` was filtering candidates through `_blog_visible_query()`, so signed-in editors hitting `/blog/<draft-slug>` got a 404 — they had to publish first to verify how a post would actually render. The view now bypasses the visibility filter when `current_user.can_edit()` is True, walking the full query in those cases (still ordered by pinned + published-at desc). Anonymous visitors still get the 404 path — nothing about the public surface changed for them. A new `templates/frontend/_blog_preview_banner.html` partial is included at the top of all four blog detail templates (classic / cover / modern / longform) and stamps an amber banner with a "Draft preview" or "Archived preview" tag, a short explanation of why a regular visitor wouldn't see this page, and a one-click "Edit post →" link straight to `/tspro/blog/<id>`. Visible only when `is_preview` is True (the view sets it for any unpublished state when `can_preview` resolved to True), so published posts get zero extra chrome.

The View on Frontend admin button in `blog_edit.html` used to be hidden whenever `_p.is_draft` or `_p.is_archived` was True (the link would have 404'd). Now it always shows when the Web Frontend module is on, and the label flips to **Preview draft ↗** / **Preview archived ↗** / **View on Frontend ↗** based on state so the editor knows what they're about to open.

### Changed — Hyperlist permanently dark + week starts Sunday

`templates/frontend/hyperlist.html` was a light-by-default template with a `@media (prefers-color-scheme: dark)` block flipping it to a near-black palette under the OS preference. The whole `@media` block was removed and every light-mode declaration in the base stylesheet was rewritten to the dark palette (body bg `#0a0a0a`, ink `#f5f5f5`, cards `#131313`, links `#8ab4ff`, focus rings `#ffd700`, live region `#2a2400 / #ffd700`). The template is now decoupled from the site's light/dark toggle AND from the visitor's OS preference — it's deliberately, permanently black. The header doc comment was updated to match.

The week ordering was rotated so Sunday renders first. The underlying `MeetingSchedule.day_of_week` enum stays the project-wide 0=Mon..6=Sun convention; only the rendered section order changes. After per-day buckets are populated and sorted, `day_buckets = [day_buckets[6]] + day_buckets[:6]` shifts Sunday to the front so the template renders Sunday → Saturday — same ordering pattern the `meetings_list` view already uses.

Also: the search-hint text "Filter is optional — without JavaScript every meeting stays visible." was removed from the search row. The `/`-key and Escape-key shortcuts are still documented inline.

### Added — Visual drag-and-drop blog post body editor

The blog admin's body field flipped from a single Markdown textarea to a visual block editor mounted in `app/templates/blog_edit.html` and powered by a new `app/static/js/post_body_editor.js` (~700 lines). State lives in a `blocks` array of `{id, type, data}` dicts; every mutation re-renders the canvas and writes the JSON-serialised tree (sans ephemeral ids) to a hidden `body_blocks_json` input via the `commit()` helper, so a normal form submit round-trips the latest state without any "did the editor flush?" race. Ten block types ship out of the gate — paragraph, heading (H2/H3/H4), image, button, list (bulleted / numbered with Enter-to-add + Backspace-to-remove), quote, callout (info / success / warn / danger), separator, video (YouTube / Vimeo URL → auto-detected iframe embed, or self-hosted MP4 → `<video>`), and code. Each block carries a left drag handle (HTML5 native DnD), a top toolbar (type chip + move-up/down/duplicate/delete), and a per-type editor body. The floating "Add block" pill reuses the existing `.fe-page-palette-floating` chrome from the page builder — same FAB → expanding panel animation, click-to-append OR drag-to-position semantics, animated insert-marker that shows the exact drop slot. The legacy Markdown `body` column stays on `BlogPost` as a fallback so unconverted posts keep rendering identically until the writer re-saves with blocks; the public render path in the four blog detail templates (classic / cover / modern / longform) now branches on `post.body_blocks` and falls back to `(post.body or '')|markdown`. Storage is a new `body_blocks_json TEXT` column on `blog_post` (additive migration in `_migrate_sqlite`), sanitised on save through `_sanitize_blog_body_blocks` in `app/routes.py` — unknown block types are dropped, string fields are length-capped, and the list is hard-capped at 200 blocks so a forged form post can't smuggle arbitrary HTML or oversized payloads into storage. Output renders through a new `app/templates/_blog_blocks.html` partial that emits `.bb-*`-scoped markup with frontend CSS styles appended to `frontend.css`. The image block carries an inline file-library picker — the same `/tspro/files/images.json` modal as the page-builder image block — so writers can drop an existing upload into a block without re-uploading; the picker callback now hands the entire `MediaItem` dict back to consumers so both the body image block AND the new featured-image picker (see below) can pull the id when they need it.

### Added — Refactored blog edit page — two-column layout with merged settings sidebar

The edit page split into a flex grid: a main column (Post + Body cards) that expands to fill every pixel between the app sidebar and the metadata column, and a metadata column (~280–340px) that holds publish state + author + taxonomy + featured image in one merged "Post settings" card. The metadata column collects four sub-sections separated by hairline dividers + section headings so the four groups feel discrete without fragmenting into separate cards. Categories ditched the pill UI for a vertical checklist (one row per category, color swatch on the left, scrollable when the list gets long, brand-tinted highlight when checked); tags got the same treatment so the two taxonomy widgets read as siblings. Both ship with an inline "Add" affordance — a text input + button row that POSTs to new `blog_category_quick_add` / `blog_tag_quick_add` JSON endpoints, which mint (or dedupe by case-insensitive name) the row and return the new id/name; the JS appends a pre-checked row to the list and clears the input so the writer can stack several new categories / tags in a row without leaving the editor. Author input flipped from a free-form text field to a `<select>` whose options come from the IntergroupOfficer roster (Settings → Global) — each option renders "Name — Role" so two members with the same first name stay distinguishable. The stored value remains the resolved name string (compatible with `BlogPost.author_name`), so legacy posts and the public templates need zero changes; posts whose `author_name` doesn't match a current officer surface a "(legacy)" option in the dropdown so a Save round-trip doesn't silently drop the previously-saved byline. The author bio textarea was removed (column stays so legacy posts keep their bios). Featured-image control gained a "Browse library" button next to "Upload" — opens the same `pbeOpenImageBrowser` modal the body image block uses, stamps the chosen `MediaItem.id` into a hidden `featured_image_media_id` field, and shows a "Will use: <filename>" indicator until save; the server reads the id only when no fresh file upload is present and reuses the existing `stored_filename` (no disk duplication). A new "View on Frontend ↗" button in the top action bar mirrors the announcement / event editor — opens the public `/blog/<slug>` URL in a new tab whenever the Web Frontend module is enabled and the post isn't a draft or archived. Live title → slug sync was ported from the post editor: typing the title rewrites the slug field in real time with the same `_normalize_slug` rules the server uses, with a brand-tinted highlight on each keystroke. A defensive form-level Enter guard intercepts Enter on every single-line text input *except* the title so pressing Enter inside the tag / category / new-tag fields no longer accidentally publishes (the title still submits on Enter for muscle memory).

### Removed — Blog post comments feature

The `allow_comments` checkbox is gone from the post editor, the `BlogPost.allow_comments` form-read in `blog_save` and the `allow_comments=src.allow_comments` carry in `blog_duplicate` are gone, and no UI, public renderer, or downstream consumer references the value anywhere. The underlying SQLite column is preserved as a vestigial NOT-NULL-defaulted attribute on the model (a comment in `app/models.py` flags it as inert) because SQLite can't drop a column in-place without rebuilding the table — a destructive op that the safety rule rightly blocks. A future schema migration that rebuilds `blog_post` can delete the model attribute in the same change.

### Changed — Classic blog detail template — Primary card chrome + featured-image hero + configurable rail

The main post card, the two sidebar widgets (Related / Categories), and the author-bio aside now carry the `fe-card-primary` design-token class, so their bg / border / border-radius / shadow / transition timing / hover lift + accent border swap all come from the central token aggregator in `frontend.css` instead of per-instance overrides; the template's inline CSS keeps only the layout-specific bits (padding, flex, etc.). The featured image now leads the post card (above the category chips, title, and byline) and bleeds to the card's left / right / top edges via negative margins matching the card's `clamp(1.5rem, 4vw, 3rem)` responsive padding — same edge-to-edge look the blog-list cards have. The card's own `overflow: hidden` clips the image to the rounded top corners; `box-shadow` paints outside the box and isn't affected, so the hover lift still reads cleanly. Two new toggles in the customize panel (gated to `blog_post` → `classic`) — Show *Related* widget / Show *Categories* widget — let admins turn off either or both. When both are off the entire `<aside>` is omitted and the grid switches to a single full-width track so the post body expands to the container width. Saved as explicit `False` values in `frontend_template_settings_json`; missing keys mean "shown" so the JSON stays lean and legacy installs default to the original look.

### Fixed — Template background settings now apply on the classic blog detail

The `.fe-blog-post-classic` article was painting its own background from `--blog-bg`, which never read `--tpl-bg` (the variable that carries the admin-chosen template background through `tpl_style`). Chained `--blog-bg` through `--tpl-bg` first in both light and dark mode so the admin's solid colour / gradient / image setting flows in; the existing surface-token fallback kicks in only when nothing's set. For dynamic animated backgrounds the article now renders transparent so the canvas shows through — the inner card still has its own solid surface so the prose stays readable.

### Fixed — Mesh-gradient randomize toggles now actually randomize on the classic blog detail

`tpl_dynbg_config` was being passed to `frontend/_dynbg_apply.html` (which emits the dynbg children) but the host element's `style` attribute never received the CSS variables that `--fe-dynbg-mesh-*-x/-y/-angle` consume. Resolved `dynbg_resolve_colors` + `dynbg_resolve_positions` into the inline CSS var string at the top of `classic.html` and stamped it onto the host alongside `tpl_style` — same pattern `meetings_list.html` uses. The "randomize colors" + "randomize positions" toggles now repaint the palette / mesh anchor + angle on every page load.

### Changed — Blog list cards (cards / sidebar / magazine / mosaic layouts) inherit `.fe-card-primary` tokens

Added `fe-card-primary` to the card root in `app/templates/frontend/blog_list/{cards,sidebar,magazine,mosaic}.html` and stripped each layout's hardcoded `background` / `border` / `border-radius` / `transition` + per-card `:hover` declarations so the design-token surface + the shared token-aggregator hover (lift + accent border swap) take over. Only structural rules survive per-layout — `overflow: hidden` for the bleeding featured image, `break-inside: avoid` for mosaic's masonry columns, and the `is-pinned` / `is-featured` accent overrides. Gazette + minimal layouts are text-row layouts with no card chrome, intentionally left alone.

## [1.10.4] — 2026-05-15

### Fixed — Visitor recorder now respects the frontend gate (no more phantom traffic when the public site is disabled)

`_record_visitor_event` in `app/frontend.py` is mounted as a `before_request` on the `frontend` blueprint. Flask runs blueprint `before_request` hooks BEFORE the route handler itself runs — which means a request to `/`, `/meetings`, `/events`, etc. would write a `VisitorEvent` row *before* the route's `_frontend_gate(site)` call had a chance to return a 302 to login. With `frontend_enabled` off, scanner / crawler hits at common frontend paths were getting redirected to login as designed but still appearing in the dashboard's Visitor Metrics widget as "real" page views. The recorder already filtered authenticated users (admin/editor previews) and obvious bot UAs, but anything with a plausible browser UA that didn't match the `_BOT_TOKENS` list slipped through.

`visitor_metrics.record_visit()` now reads the `SiteSetting` row up front and short-circuits when `frontend_module_enabled` is False OR `frontend_enabled` is False — same precondition the route handlers' `_frontend_gate` enforces. Verified end-to-end via a `unittest.mock.patch` against the SiteSetting query: gate-off → recorder writes zero rows; gate-on → recorder writes one row per legitimate visit. Login-page traffic was never affected (login lives on the `auth` blueprint, which the recorder hook isn't wired into).

Historical rows from before this fix are left intact — there's no audit log of when `frontend_enabled` was toggled, and any retroactive scrub would have to guess at which rows were legitimate.

## [1.10.3] — 2026-05-15

### Added — Defensive 404 short-circuit for known attacker probe paths

Production was seeing the usual scanner traffic (`.env`, `.env.backup`, `.git/config`, `wp-admin/`, `phpmyadmin/`, `xmlrpc.php`, `.aws/credentials`, `credentials.json`, `backup.zip`, etc.) hitting the heavy 404 template — a ~25 KB render that reflects site branding back at the scanner. New `_block_known_probes` `before_request` handler in `app/__init__.py` matches paths against a suffix tuple (filenames) and prefix tuple (directories) of well-known recon targets, returns `("", 404, {"Cache-Control": "no-store"})` — zero body, no template render — and emits a single `app.logger.info("probe-block %s from %s", path, ip)` line so operators see attack patterns without filling logs with full request dumps. Fast structural pre-filter (`/.` / `/wp-` / `phpmyadmin` / etc. substring check) keeps the per-request cost of the more expensive tuple scan off the legitimate-traffic hot path. Confirmed: `/.env`, `/.env.backup`, `/.git/config`, `/wp-admin/setup-config.php`, `/phpmyadmin/`, `/xmlrpc.php`, `/server-status`, `/.aws/credentials`, `/.ssh/authorized_keys`, `/credentials.json`, `/backup.zip` all return `HTTP 404 size=0` after the patch.

### Changed — `request.referrer` fallbacks now route through a same-origin validator

Every flash-and-bounce handler in `app/routes.py` used to fall back to `request.referrer` when no explicit target was set (`redirect(request.referrer or url_for("main.index"))` — 85 occurrences across the file). `Referer` is browser-set and steerable by an attacker hosting a page that links into a protected route: a victim clicking that link would get permission-denied and then redirected off to `https://attacker.example/`, opening a phishing pivot. Added a small helper `_safe_referrer()` near the top of `app/routes.py` that returns `request.referrer` only when its parsed netloc matches `request.host_url`'s netloc (so cross-origin Referer values fall through to `None`, and callers land on whatever explicit `url_for(...)` they intended). Bulk replaced all 85 call sites — three multi-line ones patched individually. No other Python files use `request.referrer`, so the audit is complete.

### Added — SVG `<script>` / `on*=` / `javascript:` sanitization on every upload, not just custom icons

`_save_upload()` in `app/routes.py` already ran SVG dimension normalisation but never the existing `_sanitize_svg()` regex stripper — that was wired only into the Custom Icons admin path. SVG uploads are admin-only (`ADMIN_ONLY_UPLOAD_EXTENSIONS = {".svg"}`) so the practical risk is low, but defence-in-depth is cheap: an admin uploading a vector logo handed off by a designer shouldn't become a vector for stored XSS against other admins / visitors who later navigate to the file directly (browsers execute inline `<script>` in standalone SVGs). `_save_upload` now calls `_sanitize_svg(data)` before `_normalize_svg_dimensions(data)` for `.svg` uploads. Test confirms `<script>...</script>` and `onclick=...` are stripped from the persisted bytes.

### Changed — Fernet decrypt failures now log a warning instead of silently returning `""`

`app/crypto.py::decrypt()` used to swallow all exceptions and return an empty string. The intent was graceful degradation — a stored encrypted column that fails to decrypt (key rotation, corrupted bytes) wouldn't crash the request — but the failure mode is hostile to operators: rotating `TSP_SECRET_KEY` or replacing `zoom.key` makes every Zoom / OTP password disappear from the UI with no clue in the logs. Replaced the bare `except Exception: return ""` with a logged warning ("Fernet decrypt failed — encrypted column unreadable. Most likely cause: TSP_SECRET_KEY or zoom.key was rotated after this value was stored. Re-enter the affected credential to re-encrypt under the current key.") behind a nested try so a missing app context can't bubble out of `decrypt()`. Still returns `""` to callers (preserves the no-crash contract); the difference is the operator now sees one warning per affected column in container logs.

### Changed — Refuse to seed `admin/admin` in production

`_seed_admin()` in `app/__init__.py` defaulted `TSP_ADMIN_PASSWORD` to literal `"admin"` when the env var was unset. The bundled installer always supplied a value, but anyone bringing the image up manually (hand-written compose, ad-hoc `docker run`) silently got `admin/admin` on a public-internet `/tspro/auth/login` — a takeover in one request. Now: if `TSP_ADMIN_PASSWORD` is empty AND `TSP_DEBUG` is unset, `_seed_admin` raises `RuntimeError("TSP_ADMIN_PASSWORD is required on first boot. …")` and the container fails to start. `TSP_DEBUG=1` falls through to a warning + the legacy `admin/admin` for local dev. Same pattern `_seed_admin` already used for `TSP_SECRET_KEY`. `docker-compose.deploy.yml` and the installer's embedded compose template both flip `${TSP_ADMIN_PASSWORD:-admin}` → `${TSP_ADMIN_PASSWORD:?TSP_ADMIN_PASSWORD must be set in .env (used only on first boot to seed the admin account)}` so the compose layer also short-circuits.

### Changed — Installer generates a random admin password instead of defaulting to `admin`

`install.sh` previously defaulted `ADMIN_PASSWORD="${TSP_ADMIN_PASSWORD:-admin}"`. Same logic as the new `TSP_SECRET_KEY` generation: when the operator doesn't supply a value, `openssl rand -base64 24 | tr -d '\n/+=' | cut -c1-24` produces a strong random password, persists it to `${INSTALL_DIR}/.env` (`chmod 600`), and the end-of-install banner prints it once. Reruns read the existing password back from `.env` so the banner still surfaces the correct credential after a re-install. Combined with the previous change, this closes the path where a fresh install ships with publicly-guessable credentials.

### Added — Cross-Origin-Opener-Policy + Cross-Origin-Resource-Policy headers

`@app.after_request` `_security_headers` now sets `Cross-Origin-Opener-Policy: same-origin` and `Cross-Origin-Resource-Policy: same-origin` on every response. COOP keeps any window we open (or that opens us) in a separate browsing-context group so `window.opener` attacks can't reach across origins; CORP blocks other origins from embedding our responses as resources (image hot-linking, external `<link rel="stylesheet">`, etc.). Both scoped to our own origin — Caddy, Cloudflare, and our `/pub/` asset URLs all live on the same host so nothing legitimate breaks. Pairs with the existing CSP `frame-ancestors 'self'`.

## [1.10.2] — 2026-05-14

### Added — Per-page Open Graph on every public detail page + a Page-level OG section

The public site now emits per-entity Open Graph / Twitter Card metadata on every detail surface: `/meetings/<slug>` uses `Meeting.name` + `Meeting.description` + `Meeting.logo_filename` (served via the existing `public.public_meeting_logo` route); `/event/<slug>`, `/announcement/<slug>`, and `/archive/<slug>` use `Post.title` + `Post.summary or Post.body` + `Post.featured_image_filename` (`public.post_featured_image`); `/stories/<slug>` uses the corresponding Story columns (`public.story_featured_image`); `/blog/<slug>` uses BlogPost (`public.blog_post_featured_image`). New `Page` columns `og_title` / `og_description` / `og_image_filename` (with `_migrate_sqlite` entries) — set them from a new **Open Graph / Link Previews** section on the page-edit form, sitting under Background image. A `og_present` hidden marker gates the assignment so partial sub-form submits can't wipe values. Page OG image is served on `/pub/page-og-image/<page_id>` with a 1-day public cache header. Anything left blank — per-entity AND per-page — falls back to the site-wide `frontend_og_*` defaults set under Web Frontend → Branding & SEO; the site-wide `frontend_og_enabled` master toggle still gates the entire block.

Implementation: a new `frontend.py::_page_og(site, title, description, image_url)` helper produces the `page_og_title` / `page_og_description` / `page_og_image_url` triplet that `frontend/base.html` consumes. Descriptions are HTML-stripped, whitespace-collapsed, and clipped to 280 characters with a Unicode ellipsis — comfortably under Facebook's 300-char hard ceiling and a hair above Twitter's classic 200-char sweet spot. Image URLs are emitted as absolute (`_external=True`) because crawlers (Slack / iMessage / Facebook) skip relative-path previews. Every detail route was updated to splat `_page_og(...)` into `render_template(...)` alongside the existing context, including the homepage `index()` (which already renders a Page).

### Added — Apple Home Screen icon + display name for admin (/tspro) and public site

Two new SiteSetting column pairs: `apple_touch_icon_filename` / `apple_touch_icon_name` (backend) and `frontend_apple_touch_icon_filename` / `frontend_apple_touch_icon_name` (frontend), all additively migrated. Two new public serve routes — `/site-branding/apple-touch-icon` and `/site-branding/frontend-apple-touch-icon` — so iOS can fetch the icon anonymously when a visitor taps "Add to Home Screen." `base.html` and `frontend/base.html` swap their hardcoded static `apple-touch-icon_tspro.png` / `apple-touch-icon_dccma.png` links for the uploaded version when one is set (falling back to the bundled static asset otherwise), and emit `<meta name="apple-mobile-web-app-title">` when a display name is configured. The backend control sits in **Settings → Appearance**, paired in the right column of the same grid row as Open Graph; the frontend control lives under **Web Frontend → Branding & SEO** as its own card. Both panels carry a live icon + label preview that updates as the admin edits, with the same `?v={{ app_build_id }}` cache-busting suffix the favicon already uses so iOS picks up new artwork on the next home-screen add.

### Changed — Event / announcement / archive detail cards switched to Primary card tokens

`.fe-event-detail-card` (Schedule / Location / Online / Contact panels on the public event, announcement, and archive detail pages) used to read from the Secondary card design tokens — the soft panel surface used by feature cards and FAQ items. Switched to Primary card tokens (the elevated meeting-card style) so the detail panels read as a coherent card family with the meeting-detail cards. Standalone rule's `background` / `border` / `border-width` declarations swapped to `--fe-color-card-primary-*`; the per-card `:hover` block was removed in favour of the shared primary aggregator selector at the bottom of the file (which now includes `.fe-event-detail-card`); the Secondary aggregator no longer references it. (Dark-mode overrides at `html[data-theme="dark"] .fe-event-detail-card` still read from the Secondary dark tokens — pending a follow-up.)

### Added — View on Frontend ↗ button on the post-edit page

The announcements / events admin edit page (`/tspro/announcementsevents/<id>`) gains a `View on Frontend ↗` button in the top-action row. Uses the existing `post_url` Jinja global so the link routes to the right public URL (`/event/<slug>`, `/announcement/<slug>`, or `/archive/<slug>`) based on the post's state. Gated on `frontend_module_enabled`; hidden on pending-review submissions, drafts, and brand-new unsaved posts.

### Changed — Announcements list cards drop the "View details ↗" CTA; GSR titles become links

The announcement card partial used to render a separate `View details ↗` link at the bottom. Removed — the card title was already a link to the same URL. The card title's `:hover` now underlines (was no underline at any state) so the click affordance is still clear. On the GSR Summary view, each title is now wrapped in an `<a href="{{ post_url(ann) }}">` so the printed-digest layout is also navigable; styled to inherit the surrounding text colour (no link blue, no underline at rest) with a subtle hover underline so the printed-digest aesthetic stays intact.

### Changed — Meetings + Events blocks: mobile self-padding restored

Earlier removing the inner `.fe-container` wrapper from `frontend/blocks/meetings.html` and `frontend/blocks/events.html` (so they wouldn't double-pad inside page-builder containers on desktop) accidentally left those blocks flush on mobile when their parent container carried explicit `0 0 0 0` mobile padding. Added a `@media (max-width: 768px)` self-padding rule reading `--fe-container-pad-mobile` (default `5vw`) — same `.fe-faq--bare` pattern. Desktop is untouched (parent container still controls), so the admin's homepage layout doesn't gain a double gutter.

### Changed — Events Magazine "More events" grid: cover image at the top, max 3 per row

The secondary tiles inside the More events grid (rendered on the events Magazine layout + Omni layout's Magazine panel) now show their featured image above the title (was previously hidden via `display: none`). Tile layout reshaped via `grid-template-areas` so the cover bleeds to the card edges with a 16/9 aspect ratio + rounded top corners, the date drops to a small inline chip, and the body sits below. Grid switched from `repeat(auto-fill, minmax(280px, 1fr))` to a fixed `repeat(3, minmax(0, 1fr))` cap (drops to 2 columns at ≤1024 px and 1 column at ≤640 px) so each tile stays wide enough to host a thumbnail at a sensible size.

## [1.10.1] — 2026-05-14

### Changed — Announcements + Events list templates now sort by post date (newest first)

Both `/announcements` and `/events` list pages used to order by `Post.created_at` (announcements) or `Post.event_starts_at` ascending (events, via the shared `filtered_events` helper). Switched both to `coalesce(published_at, created_at) desc` so the cards land newest-published first regardless of when each event runs. Back-dated posts surface in the right slot; rows with NULL `published_at` (legacy imports) still sort sensibly via creation time. The events list keeps its "upcoming only" filter (past events go to /archive); the homepage Upcoming Events block still uses `filtered_events` with chronological ordering — that helper is unchanged. The GSR Summary panel inside the announcements omni layout is a sub-render of the same `all_announcements` list, so it picks up the new sort automatically. GSR Summary subheading trimmed to "Fellowship news, in brief."

### Changed — Event website URL field accepts relative paths

The post-edit page's Event website URL input was `<input type="url">`, which the browser validated against the URL spec — rejecting relative paths like `/about-us`. Switched to `<input type="text" inputmode="url">` (mobile URL keyboard preserved) so admins can point at internal pages on the same domain as well as full external URLs. Placeholder + label updated to hint both shapes (`https://example.org/event or /page-slug`). No server-side / render-side changes needed: the save endpoint already only length-bounds the value, and browsers resolve relative `href`s against the current domain.

### Changed — Frontend meeting detail: description column caps at 75% above 1024 px

The description prose on the public meeting-detail page used to stretch the full container width on every viewport, producing uncomfortable line lengths on widescreen monitors. New `max-width: 75%` cap above 1024 px (and `max-width: 100%` at 1024 px and under, so tablets / landscape phones / split-screen still get the full width). Applied across all four detail templates (Classic, Minimal, Card Stack, Magazine) via their respective description-container classes (`.fe-meeting-detail-desc`, `.fe-meeting-min-desc`, `.fe-meeting-stack-prose`, `.fe-meeting-mag-prose`) so the column reads consistently regardless of which template is selected.

### Changed — Frontend export bundle: posts excluded, verbatim coverage tightened

The frontend bundle is now strictly look-and-feel (settings, navigation, layouts, fonts, icons, design tokens, pages, stories, intergroup officers, media). Three coordinated changes:

- **Posts dropped from export.** The `posts` collection (every `Post` row) and the `slug_history` collection (which only carried `post` entries) no longer appear in the payload. Per-post asset scan removed. The import side keeps its backwards-compat path so old bundles that DO contain posts still restore them; new bundles produced by this function omit them. Posts are per-deployment editorial content — shipping them silently overwrote the destination's editorial state.
- **Homepage padding bug fixed on import.** Found the cause of "frontend export keeps resetting the side padding on the homepage": the page-import path used `int(p.get("pad_x") or 16)` which silently rewrote any explicit `0` to the default (because `0 or 16 == 16` in Python). Switched every integer column on Page (`pad_x`, `pad_top`, `pad_bottom`, `section_gap`, `block_margin_y`, `max_width`, `full_padding_pct`, `bg_tile_scale`) to the existing `_opt_int` helper, which only falls back to the default when the key is missing or non-numeric. Full-bleed pages with `full_padding_pct: 0` now round-trip verbatim.
- **Setting scope widened for module gates.** Added `posts_`, `stories_`, `blog_` to the prefix list in `_frontend_setting_keys`, capturing the 6 module-gate columns (`*_enabled` + `*_required_role`) that control whether the public Events / Announcements / Stories / Blog surfaces serve at all. They're frontend behaviour even though they don't carry a `frontend_` prefix in the schema.

### Fixed — Auto-stamped Post / Story `published_at` honours the site timezone

`Post.published_at` (and `Story.published_at`) is stored as a naive datetime that the form parser (`_parse_post_dt`) reads as the admin's local wall-clock time, and that the display layer renders straight through `.strftime()` — so the storage convention is "naive = site-local". But the auto-stamp paths used `datetime.utcnow()`, writing UTC into the same column. Display then rendered UTC as if it were local, producing wrong wall-clock times offset by the admin's tz from UTC (e.g. 5 PM PDT showing as 12 AM next day).

New helper `app/timezone.py::now_local_naive(site)` returns the current site-local datetime with `tzinfo` stripped. Wired into:
- `post_save` route — the draft → publish stamp + the default `published_at` for newly created posts.
- `post_publish` route — the inline draft → publish flip from the list page.
- `story_save` route — same pattern, fixed prophylactically so the same bug doesn't surface on stories.

Form-entered values were already correct (naive site-local). Existing rows with UTC-stamped `published_at` will keep showing at the wrong time until republished — re-saving the post writes a fresh local-naive value into the column.

### Fixed — Publish / Move-to-Drafts buttons on the post-edit page now save in-progress edits

The `Publish` button on a draft (and the `Move to Drafts` button on a published post) used to POST to the dedicated `post_publish` / `post_unpublish` state-flip routes, which never saw the post-edit form's fields — so clicking either without first clicking `Save draft` / `Save post` threw away every edit the admin had made. Both buttons now submit the post-edit form with `action=publish` / `action=draft`. `post_save` already handled both values to flip `is_draft` AND save the form fields AND (with the recent draft → publish change) stamp `published_at = now`, so the buttons now do exactly what the labels suggest. The standalone `post_publish` route stays in place for the per-row inline `Publish` button on the list page where there's no form to save.

### Changed — Drafts and pending submissions don't log URL redirects on slug changes

Renaming a draft used to insert a row in `EntitySlugHistory` for every slug change, polluting the redirect table with mappings from URLs the public never saw. Captured `_was_public = (not creating) and (not is_draft) and (not is_pending_review)` before mutating the post and gated the `EntitySlugHistory` insert on it.

- Editing a draft and renaming it → no redirect (URL was never public).
- Publishing a draft (with or without a slug change during the same save) → no redirect from the old draft slug; the post starts its public life cleanly at the new URL.
- Renaming a published post → redirect logged as before.
- Moving a published post back to drafts → no new redirect; subsequent slug changes don't log either until the post is republished.

### Added — Live title → slug sync on the post-edit page with highlight pulse

Every keystroke in the **Title** field now rewrites the URL field client-side using the same `_normalize_slug` rules the server runs on save (lowercase, non-alphanumeric runs collapse to `-`, leading/trailing hyphens stripped, 200-char cap). The URL row picks up an accent-tinted background + brand-coloured border + a soft brand-coloured ring; the slug text shifts to the brand colour. Highlight fades out ~1.4 s after the last edit (animation restarts on each keystroke so it stays visible while typing).

### Changed — Draft → publish transition stamps `published_at` with the current time

Both publish paths (the dedicated `post_publish` route AND `post_save` when the form's `action=publish` button is clicked) now overwrite `published_at` with `datetime.utcnow()` whenever the post was actually a draft on the way in. Matches the principle that "Posted on …" should reset to "now" the first time a piece of content actually goes live, regardless of whatever date the admin had keyed into the form for back-dating earlier. No-op when the post is already published or when the save doesn't flip draft status.

### Changed — Post slug auto-derives from title when the title changes

`post_save` previously trusted the slug input regardless of whether the editor touched it — and the slug input is pre-populated from the database, so renaming a post left the public URL pinned to the old title. Reworked the slug-resolution branch:

- **Title changed** (or creating a new post) → re-derive the slug from the new title and ignore the slug input. The existing `_unique_post_slug` sweep appends `-2` / `-3` / … on collision; flash message surfaces the suffix when it had to disambiguate ("URL auto-derived to "test-event-2" to avoid collision with another post").
- **Title unchanged** → respect the editor's explicit slug input (existing behavior preserved). Editors can still rename the URL without touching the title.

Slug-history redirect logging continues to fire on any `public_slug` change, so the previous URL keeps working via the existing 301 fallback even when the title-driven auto-derive flips the slug.

### Added — Announcements & Events admin: Duplicate button surfaced

The `post_duplicate` route already existed (clones a post into a fresh Draft with a `(copy)` title suffix, redirects to the Drafts tab) but the UI didn't expose it — the Drafts empty-state message even read "Duplicate an active post to start one" without offering anywhere to do so. Surfaced the action in two places:

- **List page (`/tspro/announcementsevents`)** — every row gets a `Duplicate` button between `Edit` and `Publish` / `Drafts`. Hidden on pending-review submissions.
- **Edit page (`/tspro/announcementsevents/<pid>`)** — top-action row gets a `Duplicate` button between Archive/Restore and Delete. Hidden on brand-new posts and pending-review submissions.

Featured-image filename is shared on the duplicate (uploads are content-addressed, so two rows pointing at the same stored file is fine — the cleanup helper sees the reference).

### Changed — Homepage Meetings + Events blocks: dropped inner `.fe-container` wrapper

The `frontend/blocks/meetings.html` and `frontend/blocks/events.html` partials wrapped their content in `<div class="fe-container">`. After flipping `--fe-container-pad-desktop` to `5vw`, that token padding was being added on top of whatever the page-builder container providing the block also set — squeezing the meeting cards grid into too-narrow columns at intermediate desktop viewports and crushing the events list. Both partials now skip the `.fe-container` wrapper entirely so the surrounding page-builder container is the sole source of width + horizontal padding.

- Both blocks are page-builder-only (only included from `frontend/page.html` after the 1.9.0 homepage retirement), so dropping the wrapper has no other consumers to worry about.
- Width clamping moves to the parent container (admins set `max-width` per container as part of the page-builder); blocks render at 100 % of the surrounding container's content width.

### Changed — Container padding desktop default flipped to 5vw

`container_pad_desktop` shipped at `0` in 1.10.0 on the assumption that the boxed `max-width: 1160px` cap would always provide a desktop gutter — but at intermediate viewport widths (~768–1160 px) the cap doesn't engage and content runs to the viewport edge. Theme defaults flipped to `5vw` (matches mobile), so every block that wraps in `.fe-container` (meeting detail, event detail, meetings list in boxed mode, hero/CTA/inclusion blocks) now carries a visible left/right gutter at all desktop widths. Admin can still override per-deployment under Site → Design → Layout.

### Added — Meetings list (Sidebar template) — location name + address in column 3 for in-person / hybrid

The 3-column expanded meeting card on the Sidebar layout now renders a location pane at the top of column 3 — above the Zoom credentials, Get Directions, and Add to Calendar buttons. Bold location name + muted address lines (street, then city/state/zip) when the meeting's free-text location resolves against a saved Location row; falls back to the bare free-text string for custom locations that don't match.

- Server-side resolver batches the `Location.query.all()` lookup once per page request, builds a `meeting_locations` dict keyed by meeting id, and passes it to the template — no N+1 follow-ups.
- Online-only meetings skip the pane entirely.
- The Directory and Week-board layouts already render location info in column 2; this change only affects the Sidebar 3-column render.

### Added — Meetings list (Sidebar template) — admin-curated custom links rail

A new "Sidebar custom links" fieldset under **Frontend → Templates → Meetings list** lets admins add internal or external links that render below the day filters under a divider line in the Sidebar layout's rail. Internal links get a chevron-right at the far right; external links get an external-link icon and an optional "Open in new tab" toggle.

- Per row: Label, URL, Internal/External chip-style toggle, Open-in-new-tab checkbox.
- Storage: new `SiteSetting.frontend_meetings_list_sidebar_links_json` column (TEXT, nullable, additive migration).
- Resolver `meetings_list_sidebar_links_resolved(site)` clamps unknown link types to `internal` and drops rows missing label OR URL.
- Public links inherit the rail's text colour at every state (no link-blue, no underline) and only the background tints on hover.

### Changed — Backend meeting detail: View on Frontend button gate + placement

The "View on Frontend ↗" button on `/tspro/meetings/<slug>` was gated on `frontend_enabled` (public visibility) so it disappeared whenever public access was off — even though signed-in editors can preview the page either way. Switched to the `frontend_module_enabled` gate (module on/off). Also reordered so Edit comes first and View on Frontend sits immediately to its right at the top of the action row, ahead of Archive/Restore + Delete.

### Changed — Frontend meeting detail Files & Readings: drop file description text

`_resources.html` no longer renders the muted `<span>` carrying `f.description` beneath each link. Each row is now just the title + the trailing `↗` arrow, applied across all four meeting templates (Classic, Magazine, Card Stack, Minimal) since they share the same partial.

### Added — Settings → About: Release notes section above the Changelog

A new release-notes data source ships alongside the changelog, displayed first in the About tab inside an open `<details>` (changelog moves into a closed `<details>` underneath). New file `app/templates/_release_notes.html` (HTML partial) + `RELEASE_NOTES.md` (markdown mirror) at the repo root. Friendly per-version summaries cover every version bump from 1.0 → 1.10.0 — patch versions grouped under their parent (e.g. "1.7.0 – 1.7.17") to keep the section scannable.

- Both `<details>` blocks get a tinted card chrome with a custom rotating chevron caret.
- About-pane outer `padding: 24px` removed (`padding: 0`) so the new chrome sits flush against the modal panel edges.

## [1.10.0] — 2026-05-14

### Added — Hero block buttons: icon picker + design-token colour pickers

The hero block edit modal's per-button "Advanced — icons + custom colours" panel rewired to use the same shared chrome the rest of the admin uses. The two icon fields (`icon_before`, `icon_after`) are now icon-picker triggers — click the dashed tile to open the global Lucide / custom-uploads picker (search, size slider, the lot); the trigger fills with a live SVG preview and a small `×` clear button. Wired through `[data-open-icon-picker]` + `data-icon-target` against per-row hidden inputs minted with random unique IDs so multiple button rows in the same modal don't collide.

The four colour fields (`icon_before_color`, `icon_after_color`, `custom_bg_color`, `custom_text_color`) gained the full colour-cluster UI — editable hex text input + native `<input type="color">` swatch + auto-attached 🎨 design-token-palette button + read-only hex caption + matched-token chip (◈ Brand). The 🎨 button comes for free from the global `_design_token_picker.html` MutationObserver — every dynamically-injected `<input type="color">` picks up the chrome on insert. Two-way binding everywhere: editing hex syncs the swatch, picking a swatch updates the hex, picking a token writes both.

### Changed — Dynamic background modal "Save" → "Done"

The footer button on `#dynbg-picker-modal` (Choose a dynamic background) said **Save**, but the modal doesn't actually save — it commits the chosen preset back to the parent form's hidden inputs and the parent form is what eventually saves on its own submit. Renamed the button text to **Done** so the verb matches what the click actually does.

### Added — Hover-background tokens for primary + secondary buttons

Two more colour tokens — `color_btn_primary_hover_bg` and `color_btn_secondary_hover_bg` — drive the background colour applied on `:hover`. Rendered in their respective Buttons admin column right between bg and text, so admins can tune the hover wash from one place. Defaults approximate the previous `color-mix(in srgb, <bg> 88/92%, black)` auto-darken (`#0a51e0` / `#e4e6e8` for Classic; `#0a51e0` / `#e0e3e7` for Recovery Blue), so existing button hover visuals stay essentially the same. The CSS keeps the `color-mix` recipe as a fallback inside the new `var(...)` so unstyled environments still get auto-darken behaviour. Live preview button repaints hover bg in real time.

### Added — Surface — Darkmode token + per-style button border tokens (8 new)

A new colour token **Surface — Darkmode** (default `#0b1026`) under Site → Design → Colors becomes the source of truth for the dark-mode page background. Wired by replacing the hard-coded value in `--fe-dm-page-bg` with `var(--fe-color-surface-dark, #0b1026)` so every consumer that reads `--fe-dm-page-bg` (body bg, force-dark footer, etc.) tracks the token.

The Buttons section gains **eight per-style border tokens** — for each of Primary and Secondary: border colour, border width, hover border colour, hover border width. Border widths flow through the existing `BORDER_WIDTH_SCALE` (0/1/2/3/4 px); colour fields use the standard hex picker. Defaults preserve current visuals: primary borders match the bg colour (visually invisible until the admin picks a contrasting value), secondary uses `color_border` at rest and `color_btn_secondary_text` on hover (the legacy `.fe-btn-ghost` recipe).

- `.fe-btn-primary` / `.fe-btn-ghost` switched from shorthand `border:` declarations to longhand `border-width` + `border-style` + `border-color` so each can read its own token without fighting cascade order. Hover rules read the hover token with the resting token as fallback (so half-configured borders don't flicker between widths).
- The four new fields per kind render in their respective Buttons column (Primary on the left, Secondary on the right) right after `bg` + `text`, and the live preview button stamps `--fe-btn-<kind>-border-width` + `--fe-color-btn-<kind>-border` (resting + hover) so the preview repaints in real time as the admin edits any field.
- Existing dark-mode hardcoded `.fe-btn-ghost` border overrides (e.g. `border-color: #334155`) remain at higher specificity — these light-mode tokens drive light mode only.

### Added — Buttons section: two-column layout with per-style live preview

Mirrors the Card styles layout. Buttons now lays out as Primary on the left, Secondary on the right, each column carrying its own preview button at the top followed by the settings stack underneath. Drops to single column under 900 px. Shared structural settings (radius, padding-x, padding-y, weight, text-transform, decoration) live in a dedicated **Shared button settings** block below both columns with a one-liner clarifying they apply to every button regardless of style.

- Each preview button is a self-contained `.fe-btn-style-preview-button` that re-implements just enough of the public `.fe-btn` recipe to render on the admin page (admin chrome doesn't load `frontend.css`). Reads the same `--fe-btn-*` + `--fe-color-btn-*` custom properties so the live JS can stamp tokens directly on the element.
- New live preview JS block listens on form `input` / `change` and resolves every Buttons token (radius scale, padding text values, on/off effect toggles for `btn_shadow` / `btn_hover_transform` / `btn_hover_glow`) through the same recipes the Python emitter uses, so the preview matches the public render exactly.
- Three primary-only effect tokens (`btn_shadow`, `btn_hover_transform`, `btn_hover_glow`) render only inside the Primary column.

### Added — Card styles: two-column layout + per-card hover-border tokens

The Card styles tab restructured into two side-by-side columns matching the new Buttons layout: Primary on the left, Secondary on the right, each with its preview card directly above its full settings stack so the visual + the controls that drive it stay grouped. Drops to single column under 900 px. The shared `data-card-preview` attribute moved to the wrapper so the existing live-preview JS still finds both target cards in one query.

Two new colour tokens — `color_card_primary_hover_border` and `color_card_secondary_hover_border` — control the border colour applied on `:hover`. Defaults preserve current visuals: secondary cards (feature, FAQ, quick-link, inclusion, etc.) keep accent-on-hover, primary cards default to their resting border colour (no visual shift unless the admin overrides). Wired into the shared `.fe-card-primary:hover` / `.fe-card-secondary:hover` rules so every primary or secondary card surface picks them up. The legacy hardcoded `.fe-feature-card:hover` accent border now also reads the secondary token. Mirrored in each column with the existing colour-token mirror system; the live preview repaints hover-border in real time.

### Changed — Button padding tokens wired through to `.fe-btn`

`btn_padding_x` and `btn_padding_y` existed in the schema and emitted CSS variables but no rule consumed them — `.fe-btn` had a hardcoded `padding: 14px 28px`. Rewrote the `.fe-btn` rule to read `var(--fe-btn-padding-y, 14px) var(--fe-btn-padding-x, 28px)`, switched the field type from a fixed scale (`xs/sm/md/lg/xl`) to a free-form text input so admins get pixel-precise control, and updated theme defaults to `"14px"` / `"28px"` so existing button visuals are preserved bit-for-bit. Labels reworded to "Vertical padding (top/bottom)" / "Horizontal padding (left/right)" so the role of each axis is unambiguous; placeholder hints suggest legal CSS lengths (`14px`, `0.875rem`, `1vw`).

### Added — Container padding design tokens (`container_pad_desktop` / `container_pad_mobile`)

A 1.8.4-era CSS rule — `@media (max-width: 560px) { .frontend-body .fe-container { padding: 0 5vw; } }` — was lost in a later refactor, leaving every block that wraps in `.fe-container` sitting flush against the viewport on phones. Restored as two free-form text design tokens under Site → Design → Layout: **Container padding — desktop** (default `0`) and **Container padding — mobile** (default `5vw`, applied at ≤768 px). Accept any CSS length: `0`, `24px`, `2rem`, `5%`, `5vw`. Wired into `.fe-container` (used by hero/cta/inclusion/etc. blocks) and the page-builder shell `.fe-pp-shell`, with the per-page `pad_x` setting still winning on desktop and the mobile token acting as a single global lever at ≤768 px.

Page-builder full-bleed pages emit their `full_padding_pct` as a `--fe-pp-pad-x-full` custom property instead of inline `padding-left/right`, so the mobile media query can override without an inline-style war. The bare FAQ block (`.fe-faq--bare`, used inside page-builder containers that drop the `.fe-section` + `.fe-container` chrome) gets a surgical mobile-only horizontal padding rule that reads the same token, so FAQ accordions inside zero-padding containers still get a phone-friendly gutter without forcing a margin around the whole page.

### Changed — Frontend Features block: per-card buttons + section CTA + cleaner hover

The features block stopped wrapping each card in an `<a>`. Cards are always `<article>` now; when a card has a link, it renders an inline `.fe-btn` (Primary or Secondary, admin-selectable) inside the card with an editable label (defaults to "Learn more" if blank). Removes the global `.fe-page a:hover` underline that was being applied to the card title + body whenever the whole card was the link target.

- Two new per-card fields in the Features modal (`button_label`, `button_style`); modal layout adds a "Button label / Style" row beneath the existing link URL row. JS extends the default item shape so missing inputs still serialise cleanly. `_normalize_features` carries the new keys and clamps `button_style` to the allowlist (`primary`/`ghost`).
- A section-level bottom CTA (`cta_label` / `cta_url` / `cta_style` / `cta_new_tab`) renders as a single centred `.fe-btn` under the cards when both label + URL are filled — matches the `.fe-events-foot` / `.fe-meetings-foot` pattern. `4rem` of space above the button at desktop widths (`@media (min-width: 768px)`); mobile keeps the tighter `28px` shared rule.
- Card now uses flex column + `margin-top: auto` on the actions row so per-card CTAs align across rows even when bodies differ in length. Dead `.fe-feature-card--linked` selector + `cursor: pointer` rule removed (no longer needed).

### Added — Container padding: per-side fields with unit selector

The container block's Padding control used to be a single free-form text input accepting CSS shorthand (`1rem`, `24px 16px`, etc.) — readable only if you already think in CSS. Replaced with a box-style diagram: four numeric inputs positioned around a centre "Padding" tag, labelled **Top / Right / Bottom / Left** on the outer ring so the role of each input is unambiguous. Each input is a chip combining a `<input type="number">` with a `<select>` dropdown for the unit — admins can pick **px / rem / em / vh / vw / %** per side independently. Same layout repeats for the mobile-override row (centre tag reads "Mobile"; any side left blank inherits the matching desktop value at ≤720 px).

- Storage shifts from a bare integer to a full CSS-value string (`"16px"`, `"2rem"`, `"5%"`). The first time a saved container with the legacy `padding` shorthand is opened, a one-shot parser seeds the four per-side fields with the equivalent values *preserving the original unit* — so a saved `padding: "1.5rem"` becomes four `1.5rem` fields, not a px equivalent.
- Renderers (`_blocks.html`, `frontend/page.html`) read the new fields through a `_pad_side(v)` helper: empty/null → `0`, integer → `<n>px` (legacy compat), string → unchanged. The four sides assemble into `--block-cont-padding: T R B L`. When all four are empty, the legacy `d.padding` CSS shorthand still applies, so containers saved before the per-side editor split keep their look.
- CSS for the box: 3×5 grid with axis labels on the outer ring + four input chips on the inner cross + a dashed-border "Padding" tag in the centre. Native number-input spinner suppressed; unit `<select>` borderless and muted so it reads as secondary chrome.

### Added — Card styles design-token group + per-container card option

A new **Card styles** tab under Frontend → Design houses every knob that drives the look of card surfaces site-wide. The eight existing colour tokens for primary + secondary cards (bg/border light + dark) are mirrored into this tab; the canonical inputs still live on the Colors tab, with bidirectional JS sync (dashed border + "Synced" badge on the mirror so admins know editing either copy updates both). On top of the colour tokens, ten new structural tokens — five per card kind — control **border width**, **shadow**, **hover shadow**, **transition**, and **hover transform**. Three new scales back the new fields: `BORDER_WIDTH_SCALE` (0 / 1 / 2 / 3 / 4 px), `TRANSITION_SCALE` (none / fast 120 ms / normal 200 ms / slow 320 ms), `TRANSFORM_SCALE` (none / lift-sm -1 px / lift-md -2 px / lift-lg -4 px), all on a custom cubic-bezier easing.

- **Live preview pane** at the top of the tab — two sample cards (primary, secondary) styled by the current form values. Inline CSS custom properties are stamped onto each preview card on every form input / change, so the swatch + border-width + shadow + lift + timing update instantly without a save round-trip. Hover the cards to see the configured `hover_shadow` + `hover_transform`.
- **Aggregator CSS** appended to `frontend.css` wires every existing card class (`.fe-meeting-card`, `.fe-meeting-detail-card`, `.fe-meeting-extended-card`, `.fe-recovery-threeup-card` — primary; `.fe-feature-card`, `.fe-quick-card`, `.fe-faq-item`, `.fe-inclusion-card`, `.fe-meeting-mag-side-card`, `.fe-event-detail-card` — secondary) to the new tokens for shadow / transition / hover behaviour. Border-width is patched on each card's own `border:` declaration (so the shorthand still wins over inline overrides), border-colour comes from the existing colour tokens.
- **Opt-in classes** — `.fe-card-primary` / `.fe-card-secondary` turn any block into a card surface using the same tokens (bg + border + shadow + hover lift, in both light and dark modes).
- **Container builder option** — every container block gains a new "Card style" panel in its settings modal with a select (`None / Primary card · meeting-card look / Secondary card · feature-card look`). The selection writes `d.card_style` onto the block; the public renderer (`_blocks.html`) emits the matching `fe-card-primary` / `fe-card-secondary` class on the rendered `<div>`. Per-block inline styles (bg / border / shadow) still layer on top, so admins can fine-tune one container without unlinking it from the global card style.
- **Editable hex chip** — the colour-token rows (both Colors and Card styles tabs) replace the read-only `<code>` hex caption with an `<input type="text">`. Type or paste a hex value and the swatch updates, the Override checkbox ticks itself, the field gets the overridden styling, and the save bar lights up — same effect as opening the native colour dialog. Invalid input shows a red border (via `:invalid:not(:placeholder-shown)`) and rolls back to the picker's current colour on blur.

### Added — Secondary card colour tokens (feature-block style propagated site-wide)

Four new colour design tokens — `color_card_secondary_bg`, `color_card_secondary_bg_dark`, `color_card_secondary_border`, `color_card_secondary_border_dark` — with defaults derived from the homepage features-block visual (Classic: `#f4f7fb` panel-soft / `#e2e8f0` border / `#131a33` dark bg; Recovery-blue: `#f1f5f9` / `#cbd5e1` / `#131a33`). Every card matching that style — `.fe-feature-card` (the source), `.fe-quick-card`, `.fe-faq-item`, `.fe-inclusion-card`, `.fe-meeting-mag-side-card`, `.fe-event-detail-card` — now resolves its bg + border through the new tokens in both light and dark mode, with the previous hard-coded value retained as the fallback so existing installs render identically until the admin overrides anything. Tweak a secondary-card colour once and the homepage features block, quick-access cards, FAQ items, inclusion block, meeting-magazine sidebar, and event-detail panels all update uniformly.

### Added — Primary card colour tokens (meeting-card style propagated site-wide)

Four new colour design tokens — `color_card_primary_bg`, `color_card_primary_bg_dark`, `color_card_primary_border`, `color_card_primary_border_dark` — with defaults derived from the existing meeting card visual (`#ffffff` bg in light / `#131a33` dark; theme-accent border in light / `#1f2a44` dark). Applied to every card that shares the meeting-card style: `.fe-meeting-card` (the source), `.fe-meeting-detail-card`, `.fe-recovery-threeup-card`, `.fe-meeting-extended-card`. The previously-named `color_card_dark` token (which only fed the fellowships card dark surface + sort `<select>` background + `<option>` background) was removed and its three sites converted to `--fe-color-card-primary-bg-dark` — one token for "dark elevated card surface" instead of two redundant ones. Saved overrides for the removed key are silently ignored on load by `resolve_design`'s unknown-key guard, so no migration is needed.

### Fixed — Block payloads no longer reset when moved between containers

Dragging a heading (or any block) out of a nested container in the page builder was silently losing its text and other in-modal edits. Each structure-card pill stored its block data in a `data-block-payload` attribute set once at server render. When the user opened the modal block editor and edited a heading's text, that change lived only in the BlockEditor's internal `state.sections` — the pill's DOM attribute stayed stale. Then when the user dragged the block out of its container, `syncStateFromDom` rebuilt the hidden `blocks_json` field by reading those stale pill payloads, quietly clobbering the modal edits.

Fix: keep pill payloads in sync with editor edits in real time. Two new helpers exposed from `page_structure.js`:

- `window.tspSyncStructurePayloadsFromState(stateSections)` — walks an entire BlockEditor state, refreshing every matching pill's `data-block-payload` + `data-preview` and merging container settings into the live `containerPayloadById` map (preserving each container's `.data.blocks` since the structure card stays canonical for composition). Called from the editor modal's `input` listener on every keystroke.
- `window.tspSyncStructurePayloadOne(id, payload)` — single-block variant for the dedicated modals (hero / meetings / events / features / FAQ). Called from each modal's `persistModalToBlock` after writing to `blocks_json`, so the in-session view also reflects edits without waiting for a save round-trip.

Drag a heading out of a container after editing it in the modal — the text + every other setting now travel with the pill.

### Added — Block + container duplication in the page builder

Every block pill gains a `⧉` icon button next to the existing `×`, and every container row gains a "Duplicate" action alongside Settings + Remove. Clicking duplicate deep-clones the payload (re-uid'd top to bottom — nested container children get fresh ids too) and inserts the copy immediately after the original.

- Top-level leaf pills are wrapped in a `.fe-page-structure-row--single`; duplicating them produces a fresh row at the same level rather than a sibling pill that would collide inside the original's single-block zone. Nested + orphan pills duplicate as straight sibling pills in the same drop zone.
- Container duplication uses `makeRowFromPayload(clone)` so a duplicated container renders as a full row (with its own column cells, drop zones, and recursive children).
- Wired through `bindRemoveButton` + the existing MutationObserver + delegated click handler so duplicate buttons on freshly-minted pills (palette drops, row-factory output, the duplicate itself) pick up the same behaviour automatically. The "open editor modal" pill-click guards now skip clicks on the duplicate buttons too, so duplicate doesn't double-fire as an edit.

### Changed — Flex containers render as single-zone flow in builder

Flex containers in the page builder used to split into N column cells (one per child) whenever `direction: row` — which misrepresented how flexbox actually works: children are siblings inside one container, not isolated tracks. Now every flex container renders as a single drop zone in the structure card, regardless of `direction`. The zone gets a flex-flow class (`fe-page-structure-block-list--flex-{row|column|row-reverse|column-reverse}`) that matches the configured direction, so pills inside lay out exactly how they will on the public site. Grid containers keep the N-cell visualisation (the public CSS Grid layout actually does map children to discrete tracks).

- **Wording** — flex containers now label themselves "Flex row container" / "Flex column container" (matching the configured `direction`) in both the inline-edit placeholder and the chip below. Grid containers keep the existing "N-column container" wording.
- **Column flow pills stretch full-width** — `align-items: stretch` on `.fe-page-structure-block-list--flex-column` + `width: 100%` on each pill, so vertical-flow containers read as a stack of equal-width pills (the way they'll render on the public site).
- **Row flow pills size to content** — `width: auto; flex: 0 0 auto`, so several pills can sit side-by-side in a horizontal row.
- **Auto-provisioning** — the showcase pattern (one inner-container shell per cell) only applies to multi-column GRID containers now. Flex containers hold their direct children flat.

### Fixed — Nested container layout adapts on narrow viewports

When containers were nested inside other containers, the inner row's 130-px label gutter (which holds the row-num chip + Settings + Remove + Duplicate buttons) at ≥720 px was eating the drop zone — three deep the zone collapsed to nothing at typical admin viewports. Nested rows (any `.fe-page-structure-row` inside a parent's `.fe-page-structure-col`) now always stack the label + action buttons above their columns grid, with the label laid out as a horizontal strip (input + chip + Settings + Duplicate + Remove) so the gutter stays compact above the full-width drop zone. Top-level rows are unaffected.

### Changed — Block pills hover-expand so edit/delete stay reachable

In narrow nested cells, the "Edit" hint chip + × remove button at the right edge of clickable pills used to clip against the cell border, making them unreachable. On hover (or keyboard focus-within), the pill now grows to `min-width: max-content` and lifts above neighbouring content with `position: relative; z-index: 5` + a soft drop shadow — so every control is visible and clickable no matter how tight the column. Cells aren't `overflow: hidden`, so the pill simply paints beyond its column without disturbing the surrounding layout.

### Added — Collapsible sidebar sections

The labelled sections in the main admin sidebar (Intergroup / External / Admin) collapse + expand independently. Each section's divider is now a `<button>` with an aria-expanded toggle + a chevron that rotates -90° when collapsed; the items wrapper hides via `[hidden]`. Per-section state persists in `localStorage` under the `tsp-sidebar-collapsed` key, and is re-applied after the AJAX nav refresh triggered by Settings saves so collapse state survives module-toggle round-trips. The unlabelled "main" section (top items) stays always-visible.

### Changed — File browser: thumbnails, grid view, pagination, lightbox prev/next

The File Browser (`/tspro/files`) is now a usable visual library instead of an opaque table:

- **List view** — every row leads with a 48×48 thumbnail. Images render the actual file (lazy-loaded, `object-fit: cover`); PDFs / docs / video / audio render a typed icon + extension badge fallback. Clicking the thumbnail (or filename link, as before) opens the lightbox for previewable types.
- **Grid view** — toggle in the top actions switches to a responsive `auto-fill, minmax(180px, …)` card grid with square thumbnail surfaces and filename + size below. Each card has hover-lift + brand-coloured border. The toggle's "List" / "Grid" preference persists in the existing `view-media` cookie alongside sort + direction.
- **Lightbox** — collects every previewable item on the page and lets you step prev/next via on-screen chevron buttons or ← / → arrow keys, with a "3 / 17" counter in the header. Works for both views and the picker preview button. Image and PDF previews unchanged from before; other types fall back to opening in a new tab.
- **Server-side pagination** — `/tspro/files` now paginates at **100 records per page**. The route builds a single SQL query that pushes the hidden-filename + pending-uploads + search filters and the chosen sort (with a SQL `CASE` for the `type` bucket so it groups by extension globally) before `.offset().limit()`, returning exactly one page's worth of rows regardless of catalog size. A pagination footer below the list/grid shows "Showing X–Y of N" + First / Prev / Page / Next / Last buttons (disabled at the ends).

### Fixed — Frontend FAQ block fills its container in the page builder

The shared FAQ partial (`frontend/blocks/faq.html`) always wrapped itself in `<section class="fe-section"><div class="fe-container">` — which on the page-builder render path was capping the accordion to the partial's own 1160-px `.fe-container` regardless of the surrounding builder container's width. New `faq_no_chrome` flag, passed from `frontend/page.html`'s FAQ branch, drops both wrappers in builder context and forces the inner `.fe-faq-list` to its full-width mode. The accordion now fills whatever container width the admin set on the parent. New `.fe-faq--bare` class zeroes section padding and the auto-centring margin (only horizontal — vertical rhythm on the list + section head is preserved); only kicks in on the builder path, so the homepage's full-section FAQ is unchanged.

### Changed — Removed hidden 28 px / 5 vw padding on `.fe-container`

The `.frontend-body .fe-container` selector had a baked-in `padding: 0 28px` (and `padding: 0 5vw` at ≤560 px) that admins couldn't see or override from the page-builder. The container now enforces only `max-width: var(--fe-container-max)` + horizontal centring; every gutter / horizontal padding decision lives in the per-section / per-container builder settings.

### Added — Stories admin bulk actions

The `/tspro/stories` admin page gains the same multi-select / bulk-action UI the Posts admin has had since 1.8: a row of checkboxes (per row + select-all in the header), a hidden pill-shaped action bar that slides in once you've selected at least one story, and one POST handler that processes the whole batch in a single transaction.

- New `story_bulk` route (`POST /tspro/stories/bulk`) accepts `action` ∈ `{archive | unarchive | draft | publish | delete}` and a repeated `ids` field. Mirrors `post_bulk`'s shape exactly — id-parse with silent skip on stale ids, single `Story.id.in_(...)` lookup, action-specific commit. Delete path snapshots featured-image filenames + inline `/pub/` body image paths *before* row removal so `_cleanup_retired_asset` can run after commit with the row no longer pointing at the files (otherwise the residual-reference check would keep the asset alive forever).
- Activity log writes a single `story.bulk_<action>` row per batch with the count and label, so the User Log shows "Bulk archived 12 stories" rather than 12 separate events.
- Bulk-action bar adapts to the current tab — no `Archive` button while viewing Archived (would be a no-op), no `Move to drafts` on Drafts, no `Publish` on Published. `Delete` and `Clear` are always present.
- Per-row action buttons (Edit / Publish / Drafts / Archive / Delete) now reference sibling `<form id="single-story-...">` stubs via `form="..."` so a row's individual archive/delete button can sit inside the bulk form without nested-form warnings.
- Selected rows pick up a subtle brand-tinted background via `tr[data-story-row]:has(input:checked)` so it's obvious at a glance which rows are about to be bulk-actioned.
- Inline JS (same shape as `posts.html`): row-check listeners refresh the counter and reveal the bar, select-all toggles every visible checkbox with proper indeterminate state when partially selected, each `[data-bulk]` button writes its action name into the hidden field and submits with an optional confirm prompt (count interpolated into the message — "Delete 7 selected stories permanently?").
- Toolbar + bulk-bar styles (`.posts-toolbar`, `.posts-bulkbar`, `.posts-bulkbar-count`, `.posts-th-check`, `.posts-check-wrap`) were previously defined inline in `posts.html` and `blog_list.html`. Lifted into `stories.html` so the bulk pill chrome renders correctly on this page. `margin-bottom: 1rem` on the stories toolbar gives the "Showing N stories" line breathing room above the table — Posts and Blog keep their existing 0.85rem.

### Added — FAQ block: 1/2-column layout, boxed/full-width, side-padding control

The per-page FAQ block (page-builder modal `#page-faq-edit-modal`) gains three layout knobs above the items list. All three default to the historic single-column / boxed / no-extra-padding render, so unedited FAQ blocks are byte-for-byte identical post-upgrade.

- **Columns** — `1` (default) or `2`. The 2-column variant splits items into two independent flex stacks at template render time (`ceil(N/2)` on the left, the remainder on the right) so each column is its own stacking context. Critical: a single CSS Grid would share row heights between columns, so a taller card on one side would push the other side's items down by inflating the shared row — separate stacks mean the right column's heights can never reach across and affect the left's. Both columns sit flush to the top of the FAQ list; items pack to the top of each column via the flex column's natural flow.
- **Width** — `boxed` (default, 760px column on 1-col / 1080px on 2-col) or `full` (lifts the cap so the accordion bleeds to the parent container's edge — useful when paired with a wide page or the 2-column layout).
- **Side padding** — integer-pixel slider (0..200px) that adds inner horizontal padding on the FAQ block's `.fe-container`. Lets the admin tuck the accordion inside a gutter without nesting it in a wrapper container block.
- **Storage** — three new optional keys on the FAQ block's `data`: `columns`, `width_mode`, `pad_x`. Modal inputs carry `data-faq-field="<key>"` so the existing two-way binding in `page_faq_modal.js` picks them up alongside heading/subheading — generalised `readModal()` / `populateModalFromBlock()` so the JS walks every `[data-faq-field]` element rather than hardcoding each key.
- **Pill preview** — the block-list pill's subtext now shows `N items · 2 col · full-width` (or `· 1 col` for the default) so you can see the layout at a glance without opening the modal.

Public render lives in `frontend/blocks/faq.html`: applies `.fe-faq-cols-{1|2}` + `.fe-faq-w-{boxed|full}` classes; injects inline `padding-left/right` on `.fe-container` when `pad_x > 0`. The 2-column markup is two `.fe-faq-col` divs wrapping the item lists; CSS lays them out as a flex row with `align-items: flex-start` so each column sizes to its own content (grid's default `align-items: normal` was resolving to `stretch` in some browsers and stretching the shorter column, leaving its cards visually centered in the column). On phones (≤720px) the row wraps to a single-column stack.

### Fixed — Nested page-builder containers were inheriting the parent container's shadow / bg / border / hover

CSS custom properties inherit by default. When the outer container's inline style set `--block-cont-shadow: <value>`, that variable cascaded to every descendant — and any nested `.block-container` read it through `box-shadow: var(--block-cont-shadow, none)`, with the inherited value winning over the `none` fallback (which only applies when the variable is truly unset, not when inherited). Same latent leak affected `--block-cont-bg`, `--block-cont-border-color`, `--block-cont-border-width`, every `--block-cont-hover-*`, and the grid/flex layout vars.

Fix: reset every container-scoped variable to its default at the top of the `.block-container` rule. Inline styles on the same element still win (specificity 1,0,0,0 > 0,0,1,0), so a container that DOES declare its own values keeps them intact — but inherited values from ancestors no longer leak through. Each container now starts from a clean slate, so a nested container with no shadow configured stays shadow-free even if its parent has one.

### Added — Frontend visitor metrics (anonymous page-view analytics for the public site)

A new admin-only analytics surface that tracks real human traffic to the public web frontend. Signed-in users (admins, editors, intergroup members, viewers) are excluded from every count — the metrics page reflects actual visitors only.

**Schema:**

- New `VisitorEvent` model (`app/models.py`) — one row per anonymous page view. Columns: `created_at`, `day` (UTC `YYYY-MM-DD` for cheap date-bucketed aggregations), `path`, `endpoint`, `referrer_host` (origin only — full referer URLs never persisted), `device` (`mobile`/`tablet`/`desktop`/`other`), `browser`, `os`, `visitor_hash`. Indexed on `(day, path)` and `(day, visitor_hash)` so the metrics-page rollups scan a small slice rather than the whole table.
- **Privacy:** no IP, no User-Agent string, no full Referer URL is ever stored. `visitor_hash` is a daily-rotating BLAKE2b of `(SECRET_KEY, UTC date, IP, UA)` — the salt rotates at midnight UTC, so a hash is a stable identifier within a single day but a different hash the next day. Uniques are estimated from `COUNT(DISTINCT visitor_hash)` per day.
- New `User.dash_show_visitor_metrics` boolean column (default true, migration entry added to `_migrate_sqlite`) — drives the per-user dashboard customize toggle.

**Recording pipeline (`app/visitor_metrics.py`):**

- Mounted as a `before_request` hook on the `frontend` blueprint so admin traffic is never recorded.
- Drops requests that are: authenticated (`current_user.is_authenticated`), non-GET, asset fetches (any of `/static/`, `/pub/`, `/site-branding/`, `/favicon` or extension `.png|jpg|jpeg|gif|webp|avif|svg|ico|css|js|woff|woff2|ttf|otf|eot|mp4|webm|mp3|ogg|m4a|pdf|zip|json|xml|txt|map`), browser prefetches (`Sec-Purpose: prefetch`, `Purpose: prefetch`), empty UA, or bot UA (~30-token allowlist covering Googlebot, Bingbot, Facebook/Twitter/LinkedIn link previews, Discord/Telegram/WhatsApp previews, Yandex/Baidu/DuckDuck, SEO crawlers Ahrefs/Semrush/MJ12/Petal, monitoring bots Pingdom/UptimeRobot, headless Chrome / Lighthouse / PageSpeed, and common HTTP libraries curl/wget/requests/axios/okhttp/go-http-client).
- Cross-blueprint guard: even if a future change accidentally registers the hook elsewhere, the recorder bails when `request.endpoint` doesn't start with `frontend.` — admin traffic can never leak into the table.
- User-Agent parsing is a small dependency-free lookup (`_BROWSER_PATTERNS` / `_OS_PATTERNS`). Edge/Brave/Vivaldi/Opera are matched before Chrome (they all carry "chrome" in the UA); iPads masquerading as Macs are routed to `tablet` via the touch-event tiebreaker.
- Defensive at every step — any exception in the recorder is swallowed (with a session rollback) so a flaky write can't break the public page render.

**Admin metrics page** (`/tspro/frontend/metrics`, admin-only, inside the Web Frontend subnav under Overview):

- Five top-line summary tiles — Views in window (with inline 14-day sparkline), Unique visitors in window (+ derived views-per-visitor), Today (with `↑/↓` delta vs yesterday), Yesterday, Last 7 days.
- Full-width inline-SVG time-series chart — filled area for total views (brand gradient) overlaid with a dashed purple→cyan stroke for unique visitors. Horizontal grid lines + tick labels on the Y axis; adaptive X-axis label density (every 1/3/7 days depending on window length). One `circle` per day wires up a hover tooltip that shows the day + both counts.
- Hour-of-day distribution — 24 vertical bars showing average traffic per hour (UTC, last 30 days).
- Three donut charts — Devices, Browsers, Operating systems. Each donut renders as concentric `circle` arcs with `stroke-dasharray` slices (no external chart library), centered with the total view count, alongside a legend list with swatch / label / count.
- Two top-N tables — Top pages (links to the public URL, opens in new tab) and Top referrers (`Direct / bookmark` for null referrers, external link icon otherwise). Each row carries an inline bar gauge showing its share of the top result.
- Window selector top-right (`7 / 14 / 30 / 90 days`); the route's `_resolve_metrics_window` only accepts those four values so hand-crafted query strings can't widen the scan.
- Page renders inside `fe-admin-layout` with `_frontend_subnav.html` so the Visitor Metrics entry highlights as active and the page reads as part of the Web Frontend module.

**Dashboard widget** (admin-only, draggable, "Frontend Visitor Metrics"):

- Three stat tiles — Today, Last 7 days, Unique · 30d — with the Today tile in brand-tinted accent style.
- Inline-SVG 14-day sparkline (filled area + stroke). When there's no traffic yet, shows a friendly "No visits yet — once the public site sees real traffic, the chart will populate." message instead of a flat line.
- "Open metrics →" link in the card header navigates to the full metrics page.
- Widget participates in the existing dashboard drag-drop reorder; per-user toggle in the Customize Dashboard modal (admin-only section, default on).
- New JSON endpoint `/tspro/frontend/api/visitor-metrics/summary` returns the summary numbers + sparkline series — wired for future polling refresh, currently used as the canonical shape definition.

**Sidebar wiring:**

- The Web Frontend subnav (`_frontend_subnav.html`) gains a "Visitor Metrics" entry right under "Overview" (Lucide `bar-chart` icon). Active-state highlight matches when `request.endpoint == 'main.visitor_metrics_page'`.
- No entry in the top-level admin sidebar — the page is conceptually part of the Web Frontend module and lives entirely within its URL space (`/tspro/frontend/metrics`) and its admin layout.

**CSS** — ~200 lines added under `/* ===== Visitor metrics admin page ===== */`. Tile grid responsive 5→3→2→1 columns; chart hover dots animate radius on `:hover`; donut slices animate `stroke-width` on container hover; tooltip uses absolute-positioned `position: absolute` inside the chart wrapper so SVG↔HTML coordinates line up; dark-mode-aware trend arrows (`#16a34a` light / `#4ade80` dark for up; `#dc2626` / `#f87171` for down).

Verified end-to-end on the live install: hit the public site as Chrome/macOS, Safari/iOS, Firefox/Windows, Chrome/Android — all four recorded with correct device/browser/OS parsing; Googlebot UA and `/static/*` asset hits correctly skipped; admin metrics page and dashboard widget both render with live data including the chart, donuts, and top-pages tables.

## [1.9.1] — 2026-05-13

### Fixed — Frontend export/import now produces a verbatim 1-to-1 copy (bundle v3 → v4)

Two gaps in the frontend bundle were silently dropping per-page customisation on every restore. Both fixed; bundle format version bumped 3 → 4 (v3 bundles still import — the new fields fall back to defaults).

- **Per-page spacing columns** — `pad_top`, `pad_bottom`, `pad_x`, `section_gap`, `block_margin_y` (added during the page-builder cycle, ~80/96/16/32/12 defaults). Previously NOT exported and NOT imported — every restored page reverted to the model's defaults. Both sides now carry them. The import side falls back to the same defaults via a local `_opt_int` helper when a v3 bundle predates the change, so older bundles continue to import without surprises.
- **Homepage designation** — `SiteSetting.homepage_page_id` is a Page FK, and page IDs aren't portable across installs. Export now resolves the FK → page slug as `settings.homepage_page_slug` in the payload. Import side runs after pages are restored, looks up the page by slug, and writes the new id back to `SiteSetting.homepage_page_id`. When the slug is missing (v3 bundle) or doesn't match any imported page, the destination keeps whatever its own `_seed_homepage_page` wrote — `/` stays 200 either way.

Manifest scope note rewritten to call out the v4 additions and the v3 backwards-compat path. Format version bumped in both `manifest.json` (the zip header) and the inner `frontend.json` payload's `format_version` constant.

**No code changes needed for** the rest of the v1.9.0 surface area that lives inside `blocks_json` — Container per-side borders, hover border-width, mobile direction / padding, height / min-height, dark-mode colours; Hero dark-mode gradient + sub colour; Features / FAQ heading + subheading + items list; Meetings / Events filter + display toggles. These all ride along byte-for-byte inside the TEXT `blocks_json` column. The whole-site bundle (verbatim SQLite copy) likewise needs no changes — the new `homepage_page_id` column rides along with the raw `.db` file.

Verified by round-trip test on the live install: tweaked a page's spacing to `42/137/7`, exported, cleared the destination state, re-imported with `confirm=REPLACE`, confirmed the page's spacing was restored verbatim and `SiteSetting.homepage_page_id` was correctly re-pointed at the new page row (id changed from 11 → 23 due to the wholesale delete/replace; the FK followed via slug).

## [1.9.0] — 2026-05-13

### Changed — Homepage is now a Page (the legacy homepage admin + public renderer are retired)

The public `/` root is now driven by whichever `Page` row the admin designates as the homepage. The legacy homepage admin editor (`/tspro/frontend/homepage`) and its custom render pipeline are gone — the homepage uses the same page-builder editor as every other content page, with the same modals, the same per-block data shape, and the same `frontend/page.html` public render.

**Schema:**

- `SiteSetting.homepage_page_id` — new nullable `Integer` FK to `Page.id` (`ON DELETE SET NULL` so deleting the page doesn't break the column). Migration added to `_migrate_sqlite`.
- New `_seed_homepage_page(app)` runs in the boot sequence after `_seed_page_layouts`. Idempotent — if `homepage_page_id` is already set to a valid Page, no-op. Otherwise: adopts an existing `slug='home'` Page if one exists, or creates a fresh "Home" page (`slug='home'`, single hero block with welcoming default copy — `"You are not alone."` / `"Find meetings, connect with your community…"` — `published=True`, `layout_key='page-blank'`) and writes the ID. Every install — fresh or existing — has a homepage Page after first boot following this release.

**Public render:**

- `frontend.py::index()` loads the homepage Page and renders it through the same pipeline as `page_detail`: parses `blocks_json`, collects heading TOC, hydrates per-instance meetings groups + events lists, and renders `frontend/page.html`. The legacy hero / blocks / homepage-template chain is gone. When `homepage_page_id` is null (shouldn't happen post-migration), `/` renders an empty placeholder page rather than 500.

**Admin UI:**

- **Sidebar** (`_frontend_subnav.html`) — "Homepage" link now routes to `/tspro/frontend/pages/<homepage_page_id>/edit` (falls back to the Pages list if the column is unset). Active-state highlight tracks whether the admin is on the homepage's edit screen specifically vs any other page.
- **Pages list** (`frontend_pages.html`) — the current homepage row picks up an `is-homepage` class (subtle brand-tinted row background), a `chip-homepage` badge next to the title (`{{ icon('home') }} Homepage`), its slug column shows `/` rather than `/<slug>`, the View link points at the public `/`, and both Delete and Make-Homepage actions are hidden for that row (can't delete the active homepage; can't make a page its own homepage). Every other row picks up a Make-homepage button.
- **Page-edit screen** (`frontend_page_edit.html`) — banner reads `"Editing homepage"` instead of `"Editing page"`, slug shows as `/`, and gets the `chip-homepage` badge. The Make-homepage button sits inline with the status pills for non-homepage pages.
- **New route** `POST /tspro/frontend/pages/<id>/set-homepage` (`frontend_page_set_homepage`) — flips `SiteSetting.homepage_page_id` and, in the same transaction, publishes the page if it wasn't already published (admins shouldn't have to flip status separately just to designate a homepage).
- **CSS** — new `.chip-homepage` rule + `.tbl tr.is-homepage td` row tint (both brand-tinted via `color-mix` against `--brand`).

**Legacy retirement (473 lines deleted from `routes.py`):**

- `frontend_save` (legacy homepage content POST)
- `frontend_hero_save` (legacy hero settings POST)
- `frontend_hero_button_new` / `_edit` / `_delete` / `_buttons_reorder` (legacy hero CTA CRUD)
- `frontend_homepage` (the admin editor view itself)
- `frontend_homepage_template_save` (legacy homepage layout picker POST)
- `site_hero_bg_image` / `site_hero_bg_video` (legacy public asset routes)

**Templates deleted:** `frontend_homepage.html` (1,400+ line legacy editor), `frontend/index.html` (legacy public render), `frontend/_hero.html`, `frontend/homepages/classic.html`, `frontend/homepages/recovery-blue.html`, `frontend/homepages/_custom.html`, and the now-empty `frontend/homepages/` directory.

**Updated `url_for` callers** in `frontend_dashboard.html` (Web Frontend dashboard's Homepage card now points at `frontend_page_edit` with the current `homepage_page_id`) and `frontend_templates.html` (the explanatory note about "layouts vs templates" no longer references the legacy Homepage URL).

**Data left in place** for forward / backward compatibility:

- `SiteSetting.frontend_hero_*` columns (~25), `frontend_blocks_json`, `frontend_homepage_template`, and the `FrontendHeroButton` table stay on disk. No code reads them now, so they're inert — but keeping them lets the export bundle continue to serialise pre-retirement values and lets a future tooling pass migrate any custom legacy homepage content into the new Page model.
- `CustomLayout(kind='homepage')` rows (the homepage's drag-drop layout presets) stay in the DB. Inert in the new world; the page builder uses `kind='page'` layouts. Same export-bundle reasoning.

Verified by test client on fresh boot: `/` → 200 rendering the seeded Home page, `/tspro/frontend/homepage` → 404, `SiteSetting.homepage_page_id` populated with the seeded page's ID, Pages admin shows the badge + Make-homepage forms on non-homepage rows, edit screen shows "Editing homepage" banner, sidebar Homepage link targets the right page.

### Added — Hero edit modal — dark-mode controls for the heading gradient + subheading text

Three new colour inputs in the modal's Typography column: **Gradient start (dark)** + **Gradient end (dark)** under the Heading group, and **Text colour (dark)** under the Subheading group. The existing inputs were relabelled "(light)" so the pairs read clearly. Defaults match the existing hardcoded dark hero CSS (`#ffffff → #94a3b8` gradient, `#94a3b8` sub colour), so unedited blocks render identically in dark mode to before the controls existed. `_hero_block_modal_proxy` carries the three keys (`frontend_hero_heading_grad_start_dark` / `_end_dark` / `frontend_hero_subheading_color_dark`); `hero_block.html` emits matching inline CSS vars `--fe-hero-h-grad-s-dark` / `--fe-hero-h-grad-e-dark` / `--fe-hero-sub-color-dark`. The existing `html[data-theme="dark"] .fe-hero-heading` and `.fe-hero-sub` rules now read those vars (with the historic hex colours as fallbacks).

`page_hero_modal.js::syncPreview` stamps the same dark vars on the preview heading + sub, so the live preview reflects the admin's dark-mode choice when the admin theme is set to dark.

**Two subsequent fixes for the same feature:**

- **Dark-mode wins over dynamic-text** — when "Dynamic text colors" was enabled on the block, the `.fe-hero-text-light/dark .fe-hero-heading { … !important }` rule hardcoded light-mode colours regardless of theme, so the dark vars set inline never resolved. Added `!important` to the new dark-mode rule (with higher specificity from `html[attr] .class`) so dark-mode wins over dynamic-text under dark theme. Light theme keeps the dynamic-text behaviour unchanged.
- **Glyph clipping preserved** — first cut of the dark-mode override used `background:` shorthand with `!important`, which reset `background-clip` to `border-box` (also `!important`) and made the heading paint as a solid gradient rectangle instead of clipping to glyph shapes. Switched to `background-image:` (the same trick the dynamic-text rule uses) so the base rule's `background-clip: text` stays in effect.

### Fixed — Inclusion-style list pills (`.fe-pp-list-pills`) didn't obey dark mode

The dark-mode rule for the page-builder `list` block's pill style only matched `html[data-theme="dark"]` and missed `body.fe-frontend-force-dark`; and worse, it computed its background via `color-mix(var(--fe-color-surface, …) 70%, …)` — `--fe-color-surface` is a *light-mode* design token (usually near-white), so the resulting fill landed on a light grey even in dark mode. Refactored to read `--fe-dm-surface` / `--fe-dm-border` / `--fe-dm-text` directly (the same tokens every other dark surface uses — FAQ, meeting cards, contact cards), and paired the selector with `body.fe-frontend-force-dark` so both system-driven and admin-locked dark modes engage. Pills now sit on the same dark-navy + dark-slate family as the rest of the page.

### Changed — Page-builder pages drop the auto-divider between adjacent `.fe-section` blocks

The site-wide rule `.fe-section + .fe-section { border-top: 1px solid var(--fe-border); }` added a hairline between consecutive section blocks — fine on the homepage (Features → divider → CTA → divider → FAQ), but a surprise on admin-composed page-builder pages where every block (FAQ, Features, Meetings, Events) emits its own `<section class="fe-section">`. Two adjacent blocks inside the same `.fe-pp-section` got an uncontrollable hairline that admins couldn't see in the editor and couldn't remove from the container settings. Suppressed inside `.fe-pp` via `.fe-pp .fe-section + .fe-section { border-top: 0 }`; the homepage (no `.fe-pp` wrapper) keeps the original behaviour. Container borders are now the only border driver on page-builder pages — wrap blocks in a container if you want a visible divider.

### Fixed — Mobile `.fe-pp` padding + section-gap now honour admin's per-page settings

Two hardcoded mobile overrides defeated the per-page spacing controls (`pad_top` / `pad_bottom` / `section_gap` from the page-edit form):

- `@media (max-width: 640px) .fe-pp { padding: 56px 0 72px }` discarded the inline `--fe-pp-pad-top` / `--fe-pp-pad-bottom` variables — an admin who set `pad_top: 0` from the page-settings panel still saw 56 px on phones. Rule now reads from the same custom properties as desktop with tighter fallback values (56 / 72) so unset pages keep the historic look but explicit `0` actually flushes to the header.
- `@media (max-width: 640px) .fe-pp-section { margin-top: 24px }` pinned every section after the first to 24 px regardless of the admin's `section_gap`. Removed — desktop's `var(--fe-pp-section-gap, 32px)` carries through, so `section_gap: 0` produces zero margin on mobile too.

### Fixed — Icon picker modal opens behind the hero / features / FAQ edit modals

Both modals lived at the default `.modal` z-index 100; whichever opened later won the DOM-order tiebreaker. Per-page edit modals are included AFTER the icon picker in `frontend_page_edit.html`, so the picker was getting layered behind. Bumped `.icon-picker-modal` to `z-index: 200` so it always stacks above the standard `.modal` chain — same approach the `.fe-save-bar` already uses for "stays above any open modal". Sits below the dynbg picker (max-int z-index) so the more-modal-than-modal hierarchy stays intact. Affects every consumer of `[data-open-icon-picker]`: hero CTA editor, features card editor, FAQ item editor, nav-megamenu link editor.

### Added — Hero / Meetings / Events blocks available in the page builder

Three homepage section types are now first-class blocks the admin can drop onto any content page from the floating "Add blocks" palette. Each one shows up alongside the existing primitives (heading, paragraph, image, container, …) with its own Lucide icon and a server-side preview popover.

- **Hero** — per-instance content + background block. Mirrors the homepage hero's full surface area (heading, subheading, eyebrow + tagline toggle, heading typography with font / size / gradient, subheading typography with font / size / colour, dynamic-text contrast, desktop + mobile height sliders, all 7 background styles — Frosty / Solid / Gradient / Image / Sinewave / Video / Dynamic — particle overlay with effect + speed + size, and a rich CTA-button list with per-button icons + custom colours). Every field is independent of `SiteSetting.frontend_hero_*` — each page's hero is fully customisable on its own.
- **Meetings list** — live filtered card grid. Carries its own filter (today / next 24h / next 7 days / this week / all) + max-count + display toggles (group by day, type chip, schedule lines) + animation + stagger + heading + intro. Hydrated server-side per block instance via `blocks.filtered_meetings(d)` and rendered through the existing `frontend/blocks/meetings.html` partial.
- **Upcoming events** — same shape as the meetings block, hydrated via `blocks.filtered_events(d, site=…)`, rendered through `frontend/blocks/events.html`. Per-row toggles for featured image / summary / location.

**Wiring**:
- **`app/routes.py`** — `_PAGE_LAYOUT_BLOCK_TYPES` gains `hero` / `meetings` / `events`; `_PAGE_BLOCK_CATALOG` gains catalog entries (icon + description, surfaced in the palette); `_block_preview` handlers emit meaningful hover-popover text per block ("Today's Meetings · upcoming_today · max 6 · grouped by day", etc.); new `_hero_block_modal_proxy(data)` helper builds a `SimpleNamespace` mirroring `SiteSetting.frontend_hero_*` so the page-hero modal partial can reuse the homepage's markup verbatim.
- **`app/static/js/block_editor.js`** — three new `BLOCK_TYPES` entries; `blankBlock` defaults for each (Hero defaults match the homepage shape, Meetings + Events copy `blocks.MEETINGS_DEFAULTS` / `EVENTS_DEFAULTS`); `renderHeroBody` / `renderMeetingsBody` / `renderEventsBody` editor builders; dispatch in `renderBlockBody`.
- **`app/static/js/page_structure.js`** — `BLANK_DATA` factories for the three types (mirrors `block_editor.js`'s defaults so palette drops produce identical payloads regardless of entry point); `tspBlockLabels` entries; `makePillEl` routes hero pills to the dedicated `#page-hero-edit-modal` instead of the generic BlockEditor modal.
- **`app/templates/_frontend_structure_card.html`** — `page_pill` macro routes `pill.t == 'hero'` to `page-hero-edit-modal` while every other block type keeps using the generic modal.
- **`app/templates/frontend_page_edit.html`** — adds `_PAGE_BLOCK_LABELS` + `_editable` entries for the three new types; includes the new `_page_hero_modal.html` partial; loads `login_fx.js` (powers the hero's particle / sinewave engines) + the new `page_hero_modal.js`.
- **`app/frontend.py::page_detail`** — recursively scans `sections` for `meetings` / `events` blocks (incl. nested under containers), pre-fetches each instance's data via `filtered_meetings` / `filtered_events` keyed by block id, passes both maps to the template.
- **`app/templates/frontend/page.html::pp_block`** — three new branches: hero includes `frontend/blocks/hero_block.html` (a per-block-data sibling of `_hero.html`); meetings + events use Jinja `{% with %}` to scope `block_content` + `meetings_groups` / `events_list` per block instance before including the homepage section partials.
- **`app/templates/frontend/blocks/hero_block.html`** — new partial. Drives the same `.fe-hero` CSS recipe the homepage hero uses but reads every value from block data (heading, subheading, eyebrow, fonts, sizes, gradient + solid + image + sinewave + video + dynamic backgrounds, particle overlay, per-button icons + custom colours) so the public render matches the homepage's visual fidelity.

### Added — Hero block edit modal — verbatim copy of the homepage modal, wired to per-page data

The Hero block opens a dedicated `#page-hero-edit-modal` (defined in **`app/templates/_page_hero_modal.html`**) whose markup is copy-paste of the homepage's hero edit modal — live preview pane at the top, three-column layout (Text / Background / Buttons), every original control. The only adaptations:

- reads from a Python `SimpleNamespace` proxy (`_hero_block_modal_proxy`) instead of `site` directly, so the same Jinja can drive either context;
- no `<form action>` (values save with the parent page-edit form via `blocks_json`);
- the FrontendHeroButton table is replaced with a JS-driven button-list editor (per-block buttons live inside `data.buttons`, not a separate DB table);
- the bg-image / bg-video CRUD hits `/files/upload` (the standard media endpoint) instead of the hero-specific save endpoint.

**Two-way data binding** lives in the new **`app/static/js/page_hero_modal.js`** (deferred to `DOMContentLoaded` because the partial includes after the script tag), with these behaviours:

- Pill click → captures the active block id, reads `data-block-payload`, populates every `[data-hero-field]` input from the block's data, renders the buttons list, syncs image / video previews, paints the live-preview pane.
- Document-level capture-phase `input` + `change` listeners → write back to `blocks_json` AND directly mark the save bar dirty (`#fe-save-bar.hidden = false` + dispatched `input` event on `#page-edit-form`), so the save-bar reveal is decoupled from the persistence path.
- Live-preview pane re-renders on every edit (`syncPreview` ported from the homepage's `heroFullPreview` IIFE — heading / subhead / eyebrow text, font class swap, size + colour CSS vars, bg-style class + per-style paint, frosty blob hue vars, dynamic-text contrast class, particle FX lifecycle via `initLoginFX`).
- Synthetic `name="be-hero-<field>"` stamped on every radio at init time — the verbatim copy dropped the homepage's `name="frontend_hero_…"` in favour of `data-hero-field`, but radios still need a `name` to form a group (otherwise clicking Sinewave doesn't uncheck Frosty and `:checked` queries return stale state).
- Submit-restore listener — the BlockEditor in `#page-layout-edit-modal` auto-mounts on every pill click (via `page_structure.js`), and its inline submit handler in `frontend_page_edit.html` overwrites `hidden.value` with `editor.serialize()` right before submit. That serializer only knows about server-loaded data, so hero edits would be wiped without intervention. Tracked in a `heroEdits` Map; a late-fire `submit` + `formdata` listener on the page-edit form walks the just-overwritten JSON and patches every hero block's data back in.

### Added — Per-page Meetings list edit modal (`#page-meetings-edit-modal`)

The meetings-list page-builder block now opens a dedicated modal that's a verbatim copy of the homepage's `editor_meetings()` macro markup (lines 903-989 of `frontend_homepage.html`). Same 11 fields the homepage exposes — Section heading, Intro line, Filter (6 options: today / upcoming-today / next 24h / next 7 days / this week / all), Max meetings (1-30 slider), Schedule lines per card (1-7 slider), Animation (fade / slide / none), Stagger (0-200ms slider), Group by day toggle, Show meeting type chip toggle, Show schedule lines toggle, Empty-state message — bound through `data-meetings-field="<key>"` instead of `name="meetings_<key>"` so values flow into `block.data` and save with the parent page-edit form via `blocks_json`. New `_meetings_block_modal_proxy(data)` in `routes.py` returns `{**MEETINGS_DEFAULTS, **block_data}` as a dict shim so the homepage macro's `_ms.<key>` access pattern works character-for-character. Pill routing in `_frontend_structure_card.html::page_pill` + `page_structure.js::makePillEl` opens `page-meetings-edit-modal` for `meetings` pills, sticky Done footer at the bottom of the scrolling panel. **`page_meetings_modal.js`** handles two-way binding: pill click → `populateModalFromBlock` reads `block.data` into the inputs (slider readouts refresh live); document-level capture-phase input/change listener walks `[data-meetings-field]`, rebuilds the data shape, replaces the active block inside `blocks_json`, and flags the save bar dirty. Late-fire submit + formdata listener patches `meetings_modal_edits` back over `editor.serialize()` output so the BlockEditor's stale-state serialize can't wipe modal edits.

### Added — Per-page Upcoming Events edit modal (`#page-events-edit-modal`)

Identical pattern to the meetings modal for the upcoming-events block. Same dedicated modal verbatim-copied from the homepage's `editor_events()` macro (lines 992-1058 of `frontend_homepage.html`). 9 fields — Section heading, Intro line, Max events (1-24 slider), Animation (fade / slide / none), Stagger (0-200ms slider), Show featured image toggle, Show summary text toggle, Show location / online tag toggle, Empty-state message — bound through `data-events-field="<key>"`. New `_events_block_modal_proxy(data)` returns `{**EVENTS_DEFAULTS, **block_data}`. Pill routing updated to send `events` pills to `page-events-edit-modal`. **`page_events_modal.js`** mirrors `page_meetings_modal.js` but with one extra wrinkle: the three visibility toggles (`show_image` / `show_summary` / `show_location`) default to `true` when undefined to mirror the homepage's `is not defined or` Jinja guard — `populateModalFromBlock` treats `null` as `true` for those keys specifically so a fresh events block doesn't appear to have everything off until the admin ticks the boxes.

### Added — Per-page Features cards block (`#page-features-edit-modal`)

Verbatim copy of the homepage Features section's editor surface AND public render. Modal markup mirrors `editor_features()` + `_feature_card_row()` macros (lines 629-735 of `frontend_homepage.html`) — heading + subheading at the top, drag-to-reorder list of up to 6 cards, each card carrying icon (via shared `[data-open-icon-picker]` trigger), title, Markdown body with side-by-side live-preview MD editor, optional URL + new-tab toggle. Each top-level field bound through `data-features-field`; each per-card field through `data-features-card-field`. **`page_features_modal.js`** clones the empty `<template data-features-card-template>` once per saved item on pill click (template's `__IDX__` placeholder gets a unique counter so the icon picker's `#feat-card-<idx>-icon` ID selectors stay collision-free); `tspInitMdEditors(node)` wires up the freshly-cloned card's markdown preview tabs. Add / remove / pointer-driven drag-reorder; on every change `readModal()` walks the DOM cards in order and rebuilds `block.data.items[]`. **Public render** in `frontend/page.html::pp_block` re-shapes the per-page block's data as `{'features': d}` and `{% include "frontend/blocks/features.html" %}` — the same partial the homepage uses — so the page-builder render is byte-for-byte identical (same `.fe-features-grid`, same on-brand icon colour, same markdown body rendering).

Icon-preview helper exposed: `window.tspRenderIconHtml(ref)` in `app.js` lets the features (and FAQ) modal repaint the icon preview from saved data — the picker only paints when it changes the input, so without this helper a card cloned from saved data would show a blank icon spot while the hidden input still carried the saved ref.

### Added — Per-page FAQ accordion block (`#page-faq-edit-modal`)

Verbatim copy of the homepage FAQ section's editor + public render. Modal mirrors `editor_faq()` + `_faq_item_row()` macros (lines 1075-1156 of `frontend_homepage.html`) — drag-to-reorder list of up to 20 accordion items, each carrying icon (with optional size override), question text, side-by-side Markdown answer editor. Per-item fields bound through `data-faq-card-field` (question / answer / icon / icon_size); the homepage version had no top-level heading or subheading override (its public partial carried a hardcoded section title "Frequently asked questions" + intro), so the page-builder version **adds heading + subheading inputs** at the top of the modal — empty values fall back to the homepage's hardcoded strings, so unedited blocks still produce a valid section-head. `frontend/blocks/faq.html` now reads from optional `block_content.faq_heading` / `block_content.faq_subheading` keys with the original strings as fallbacks; homepage doesn't pass those keys so its render is byte-identical. **`page_faq_modal.js`** mirrors the features modal — clone-template pattern, MD editor init, drag-reorder, late-fire submit/formdata patch — adapted for the simpler 4-key item schema. The accordion toggle handler in `frontend/base.html` is document-level (`[data-faq-toggle]`), so the per-page FAQ block's accordion animates exactly like the homepage's without any extra wiring.

### Added — Container — per-side border-width controls + hover border width

The container editor's Visual panel now exposes four "emptyable" number inputs — `border_w_top` / `border_w_right` / `border_w_bottom` / `border_w_left` (each 0-16, blank = inherit the uniform `border_width` set above). The existing "Border width" control was relabelled "Border width (all sides)" with a hint explaining the overrides below. Empty / 0 / explicit-number all carry distinct meanings: blank = inherit; 0 = explicit "no border on this side"; any positive int = explicit width. A new `emptyableNumInput()` helper inside `renderContainerBody` keeps the empty-vs-0 distinction (the existing `numInput()` coerced NaN to 0). When the four resolved widths are all equal, the renderer keeps the legacy `border: <w>px <style> <color>` shorthand (zero diff for containers that haven't customised the new fields). When they differ, it switches to `border-style: <style>` + `border-width: <T>px <R>px <B>px <L>px` four-value shorthand + `--block-cont-border-color: <colour>` variable (the colour is moved into a CSS variable so the existing `:hover` rules can swap it).

**Hover border width** added as a fifth control under the Hover panel — `hover_border_width` (0-16, blank = no hover change). Pairs with `border_width: 0` at rest + non-zero hover to make a border appear only on hover. Renderer emits `border-style: solid` + `border-width: 0px 0px 0px 0px` rest declarations even with zero rest-state widths (so the hover swap has a `border-style` to paint with — default `border-style: none` would keep the hover-width invisible). `border-width` itself joins the transition list (180 ms ease) so the rest→hover swap animates instead of jump-cutting. New `.block-container--hover-border-width:hover { border-width: var(--block-cont-hover-border-width); }` CSS rule.

### Changed — Container hover effects — variable-driven, win over inline rest state

The container's hover-bg / hover-border-colour / hover-shadow rules weren't applying because the rest state was emitted as **direct inline properties** (`background-color: #fff; border: 4px solid #000; box-shadow: var(--block-cont-shadow); …`), specificity 1,0,0,0, defeating the `.block-container--hover-*:hover` rules at 0,0,2,0. Refactored the renderer (both `_blocks.html` for the admin/editor preview and `frontend/page.html::pp_container_styles` for the public render) to emit those three properties as **inline CSS variables** only — `--block-cont-bg`, `--block-cont-border-color`, `--block-cont-shadow`, `--block-cont-border-width` — with a global `.block-container` rule consuming them for the rest state via `var(--block-cont-bg, transparent)` etc. The existing `:hover` rules now win on the cascade since inline no longer declares the property directly; admin's hover overrides (background / border colour / border width / shadow / lift) all visibly apply now. Existing dark-mode rules (`[style*="--tsp-bg-dm"]` + `!important`) keep working unchanged.

### Changed — Hero block edit modal — polish pass (sticky Done footer, symmetric padding, true-token preview, debug outline gone)

Four small refinements to the per-page hero edit modal added earlier in this release:

- **Sticky Done footer** — the unified action row now pins to the bottom of the scrolling panel with a frosted-glass background, top border, and soft drop-shadow so the Done button is reachable at any scroll depth, especially when the buttons list grows tall. Negative horizontal margins pull the footer through the card's 2 rem padding to span panel edge-to-edge; the negative bottom margin eats `padding-bottom` so the footer pins to the panel's true bottom edge (no empty strip below). Dark-mode variant tunes the panel mix + shadow for low-light surfaces.
- **Symmetric horizontal padding** — `.fe-page-edit-modal-panel > .card` was carrying a `padding-right: 56px` override left over from when the close button was `position: absolute` (it reserved room so the visibility toggle in `.card-head` wouldn't sit under the button). The close button has since switched to `position: sticky` with its own clearance, and `.card-head` carries its own `padding-right: 64px`, so the card-level override was creating an asymmetric body (32 px left / 56 px right) that made every input row look off-centre. Override removed; body content is now centred inside symmetric 2 rem horizontal padding, and the sticky-footer margins were retuned (`-2rem` on both sides) to match.
- **Live preview now resolves design tokens** — `.fe-btn-primary` reads through `var(--fe-color-btn-primary-bg, var(--fe-ink))`; those tokens are inlined as CSS custom properties on the public `<body>` style via `design_css_vars(site)`, but the admin context has none of them, so the preview button was falling through to the fallback (`var(--fe-ink)`, which is itself undefined in admin) and rendering a generic dark fill instead of the admin's chosen brand colour. Stamped the same `design_css_vars(site)` string onto the preview's `.frontend-body` wrapper in `_page_hero_modal.html` so the preview button, ghost button, and yellow button now resolve to the same colours, shadows, hover lifts, and radii the public render uses.
- **Debug outline removed** — the dashed `1px outline` I had stamped on `.hero-full-preview .fe-hero-inner` to visualise the 820 px max-width bound during development was still shipping; it read as a stray dotted rectangle inside the preview. Outline + dark-mode variant removed.

### Added — `/homepage-v2` — homepage cloned as a regular Page

Per-page hero / meetings / events blocks make it possible to recreate the homepage as a content Page that lives under the standard page editor. A one-shot script seeded `/homepage-v2` as a **draft** Page (id=11) by reading `SiteSetting.frontend_blocks_json` and translating each homepage section into Page-builder primitives:

- `features` (3 items) → section container → heading + subhead → 3-col grid of card-containers (icon + title + body + optional CTA each).
- `cta` → section container → heading + body + row-container holding primary + secondary buttons.
- `stats` (4 items) → 4-col grid of card-containers (big-number heading + label paragraph).
- `quick_links` (4 items) → 4-col grid of card-containers (glyph + title + body + Open button).
- `_meetings` / `_events` → placeholder containers documenting the carried-over config (filter, max_count, animation, etc.). Now that the live data-driven blocks exist, the admin can swap each placeholder for a real `meetings` / `events` block via the palette.
- `testimonials` (3) → 3-col grid of card-containers (quote + bold attribution, `space-between` justify so attribution pins to the bottom — uses the new container Height field).
- `faq` (4) → single column of Q+A pair-containers.
- `inclusion` → section container → icon + heading + body + pill-style list of 7 tag chips.

Every container that visually wants a "card" surface gets `height: 100%`, `shadow: sm`, `border_radius: 16`, and `bg_color_dark: var(--fe-color-card-dark)` so dark-mode just works. Each container also carries a friendly **Label** so the editor's structure tree reads as "Section · Features", "Quick links grid", etc. instead of a wall of unlabeled rows. Live homepage at `/` is untouched — `SiteSetting.frontend_blocks_json` is byte-for-byte identical.

Deferred to a follow-up: a `SiteSetting.homepage_page_id` column + route flip at `/` so the admin can promote a Page row to be the homepage once they're done iterating on it.

### Added — Container — Height + Min-height fields for stretching to fill grid cells

Two new free-form CSS length fields in the container's **Spacing & width** panel: **Height** and **Min height**. Both blank by default (auto-size to content, today's behaviour). The Height field unblocks the common pattern where a 3-column grid of cards uses `justify-content: space-between` on each card's flex column to pin a button to the bottom edge — the grid stretches every cell to the tallest sibling's height by default, but a nested container inside the cell still sizes to its own content unless it explicitly opts in. Setting Height to `100%` makes the inner container fill the cell, which gives `space-between` somewhere to distribute children.

- **`app/static/js/block_editor.js`** — `container` blank-block gains `height: ''` + `min_height: ''`. `renderContainerBody` appends two new rows under Max width: Height (placeholder `auto — e.g. 100%, 400px`) and Min height (placeholder `none — e.g. 320px, 50vh`). Both accept any CSS length so `min(50vh, 600px)` / `calc(...)` round-trip cleanly.
- **`app/templates/_blocks.html`** + **`app/templates/frontend/page.html`** — both container renderers append `height: <value>` / `min-height: <value>` to the inline style only when the field is non-empty, so unset fields don't paint a redundant `height: auto` rule.

Existing containers are unaffected (both fields default to blank).

### Added — Container — Mobile direction + mobile padding overrides (with visual divider in the editor)

Two new optional fields on every container that target the ≤720 px breakpoint:

- **Mobile direction** (Layout panel, flex-only) — overrides the historic "all flex containers collapse to column on mobile" default. Options: `Auto` (today's behaviour), `Column`, `Column reverse · bottom child first`, `Row · keep side-by-side`, `Row reverse · keep side-by-side, swap order`. Lets admins keep a row layout on phones, or surface the right/bottom child first when a row collapses.
- **Padding (mobile)** (Spacing panel) — free-form CSS-shorthand override applied at ≤720 px. Blank inherits the desktop padding so existing containers don't shift.

Mobile rows sit under a subtle dashed divider in the editor so the "desktop value / mobile override" pairs read as related controls rather than blending into the rest of the panel.

- **`app/static/js/block_editor.js`** — `container` blank-block gains `mobile_direction: ''` + `padding_mobile: ''`. New select + text rows added to the Layout (inside flexBox) and Spacing panels respectively; both rows pick up a new `be-container-row--mobile-section` modifier class.
- **`app/templates/_blocks.html`** + **`app/templates/frontend/page.html`** — padding now emits as a CSS custom property (`--block-cont-padding`) instead of a direct `padding:` rule so the mobile media query can override it without an inline-style specificity war. `--block-cont-padding-mobile` and `--block-cont-flex-dir-mobile` only emit when the admin set them; unset values fall back to today's behaviour.
- **`app/static/css/frontend.css`** — desktop reads `padding: var(--block-cont-padding, 1rem)`; the existing `@media (max-width: 720px)` block now reads `padding: var(--block-cont-padding-mobile, var(--block-cont-padding, 1rem))` and `flex-direction: var(--block-cont-flex-dir-mobile, column)`. Grid containers continue to collapse to a single column on mobile (unchanged).
- **`app/static/css/app.css`** — new `.be-container-row--mobile-section` rule (dashed `border-top` + extra top spacing) applied to both mobile-override rows for visual grouping.

Existing containers are unaffected — both new fields default to blank.

### Fixed — Uploaded SVGs with `width="100%" height="100%"` collapsed to 0×0 inside flex / grid items

Affinity Designer, Serif, and several other SVG editors export with `width="100%" height="100%"` on the root `<svg>` (only the `viewBox` carries the pixel size). When loaded through an `<img>`, such files have no intrinsic dimensions — only an aspect ratio — so placing them inside a flex item without a definite parent width collapses them to 0. 29 of 30 uploaded SVGs on the live deployment had this defect; the heart graphic in `/for-family-and-friends`'s right-hand container was the visible symptom.

- **`app/routes.py::_normalize_svg_dimensions`** — new helper next to `_sanitize_svg`. Conservative regex rewrite that only fires when the root `<svg>` has BOTH `width="100%"` AND `height="100%"` AND a parseable `viewBox`. Replaces the percentages with the viewBox's width + height values so the SVG carries real intrinsic pixels. Inner `<svg>` elements, partial-percent values, and pixel-valued files are left untouched. Whole-number values format without trailing `.0` to keep diffs minimal.
- **Upload paths wired in** — `_save_upload` (library + media via `_apply_file_upload`), `media_upload` (the `/files/upload` endpoint the page builder's image picker hits), and `frontend_custom_icon_upload` (which already runs `_sanitize_svg`). Normalization runs **before** the SHA-256 dedup hash so re-uploading the same broken SVG dedupes against the already-fixed copy rather than the pre-fix bytes.
- **One-shot backfill** — walked every `*.svg` in `UPLOAD_FOLDER` through the same helper; 29 files rewritten in place, 1 left alone (already had pixel dims).

### Fixed — Page-builder Save bar reloaded the page out from under any open modal

The yellow save bar's "stay open after save" branch only kicked in when every dirty form lived inside a modal — but the page-builder's BlockEditor lives inside `#page-layout-edit-modal` while the outer `#page-edit-form` is rendered in the main page chrome. Editing blocks inside the modal re-dispatches `input` events to the outer form (so the bar lights up), but hitting Save then reloaded the whole page, dismissing the modal mid-edit.

- **`app/static/js/app.js::feSaveBar`** — `stayOpen` now ALSO returns true when any `.modal.open` is currently visible, not just when the dirty form itself lives inside a modal. Matches the intent of the existing in-code comment ("the visitor opened the modal to edit one block and would be jarred by it disappearing on save"). On save, the bar animates out, the modal stays in front, and the BlockEditor keeps its in-memory state for the next round of edits.

### Added — `/for-family-and-friends` Page seeded via the content-page builder

New public Page at `/for-family-and-friends` carrying the verbatim copy from the matching page on dccma.com. Built entirely from existing block types (no new ones) and grouped via `container` blocks per the page-builder convention.

- **Page row** — title "For Family and Friends", `is_published=True`, `is_private=False`, `template=standard`, `layout_key=custom`. One section (no `sec.title` — content is grouped via containers per the project's "containers only, never section titles" rule).
- **Structure** — three top-level containers: an intro container (H2 "Is someone you care about suffering from addiction?" + 4 verbatim paragraphs), a mid container (H3 pull-quote heading + 2 verbatim paragraphs), and a Resources container (H2 + 3 paragraphs with **bold** leads via markdown for CM-Anon / Alanon / Nar-Anon).
- **No images** — text only, matching the request to skip image import.

Verified: `GET /for-family-and-friends` returns 200; all three headings render with the expected hierarchy (H2 / H3 / H2) and slug-anchor ids.

### Added — `/newcomer` Page seeded via the content-page builder

New public Page at `/newcomer` matching the structure of the original DC CMA newcomer landing page. Built entirely from the existing block library (no new block types) so the admin can refine every section through the standard page editor.

- **Page row** — title "New to CMA?", `is_published=True`, `is_private=False`, `bg_image_filename` set to the cloud-splash hero so the page sits over the same atmospheric backdrop as the source. 10 sections: New to CMA? (hero with parachute graphic + Find a Meeting + Helpline CTAs), What is CMA?, Anonymity · Love · Connection (cards-styled list), Am I an addict?, There is a solution, One day at a time, Ninety meetings in ninety days, People places and things, Together we can, and Newcomer Resources (3-column container with the PDF thumbnails). Each section uses some combination of `heading`, `image`, `paragraph`, `list`, `button`, and `container` blocks.
- **Assets** — 20 SVG / JPG image assets pulled from the source site into `/data/uploads` with UUID-prefixed stored filenames and registered as `MediaItem` rows (sha256, size, mime). Blocks reference them via the anonymous-readable `/pub/<original_filename>` route.
- **Body copy** — section headings, button labels, and links match the source page; body paragraphs are seeded with brief original framing copy the admin can replace through the rich-text editor with their preferred wording.

Verified: `GET /newcomer` returns 200 with all 10 sections rendered and every image asset resolving via `/pub/<filename>` (200 each).

### Added — Fellowships Index — admin-curated list of sister recovery fellowships, public `/fellowships` page, searchable

New top-to-bottom feature for surfacing peer recovery fellowships (Crystal Meth Anonymous, AA, NA, In The Rooms, etc.) on the public site. Edited from Settings → Global as a repeatable row table; rendered publicly at `/fellowships` through one of two admin-selectable layouts; auto-included on `/siteindex` and in the global `Cmd/Ctrl+K` search.

**Data model.** New `Fellowship` table — `name`, `is_virtual`, `country`, `state_region`, `url`, `sort_order`, timestamps. Virtual rows are online-only fellowships (no geography); regional rows carry a country + state/province/region. `db.create_all()` covers fresh installs; existing installs pick the table up on next boot too.

- **`app/models.py`** — new `Fellowship` model alongside `IntergroupOfficer`. Ten new `SiteSetting.frontend_fellowships_*` columns control the public surface: enable toggle, template key, container width / max-width / padding-%, heading + subheading, default sort mode (`name-asc` / `name-desc` / `country-asc` / `newest` / `oldest`), and dynbg key + config JSON.
- **`app/__init__.py::_migrate_sqlite`** — ALTER TABLE entries for every new `site_setting` column so existing deployments upgrade cleanly. The new `fellowship` table itself rides on the existing `db.create_all()` boot step (idempotent CREATE TABLE IF NOT EXISTS).

**Admin section (Settings → Global).** Repeatable row table mirroring the Intergroup Officers pattern (`app/templates/locations.html`). Each row: name (required), a Virtual/Regional `mode-toggle` switch, country, state/province/region, website URL, and a remove button. Toggling Virtual hides the country/region cells via JS and keeps a hidden `fellowship_is_virtual` input in lockstep with the visual checkbox — exactly one value per row, so the server-side parallel-array reconciliation never shifts when virtual/regional rows are mixed.

- **`app/templates/locations.html`** — new section card under Intergroup Officers, with `+ Add fellowship` / remove-row JS and the Virtual toggle's visibility sync. Hidden template row stays in the DOM for cloning; server-side blank-name drop guards against the stray empty row.
- **`app/routes.py::fellowships_save`** — POST handler at `/tspro/fellowships/save`. Reconciles parallel form arrays (`fellowship_id` / `_name` / `_is_virtual` / `_country` / `_state_region` / `_url`), drops blank-name rows, deletes existing ids that aren't in the submission, and wipes country/region on virtual rows so a toggle back to regional starts clean. Gated by the existing `_can_edit_locations()` permission.
- **`app/routes.py::locations`** — now also loads `Fellowship` rows ordered by `sort_order` and passes them through to the template.

**Frontend templates page.** New "Fellowships list (/fellowships)" card on `/tspro/frontend/templates` — same chrome as every other list template (Stories, Blog, Archive, Site Index).

- **`app/frontend.py`** — new `FELLOWSHIPS_LIST_TEMPLATES` catalog with two entries: `sidebar` (sticky rail with search + Virtual/Regional toggle + per-country pills + sort selector, default) and `compact` (top filter strip over a dense single-column list).
- **`app/routes.py`** — `frontend_templates` route imports the new catalog, passes it + the active key + the per-template settings (`template_settings(s, "fellowships_list", key)`) into the template; `_TEMPLATE_KINDS` + `catalog_map` in `frontend_template_settings_save` extended so the shared Customize panel (background, fonts, sizes, dynbg) works for fellowships too. New `/tspro/frontend/fellowships-list-template` POST handler persists layout / publish toggle / width mode + max-width + padding-% / heading + subheading / default sort mode / dynbg key + config.
- **`app/templates/frontend_templates.html`** — new card before the templates-page footer with a layout picker (thumb mocks for both variants), the standard `tpl_customize_panel`, a Page heading fieldset, the standard Container width fieldset, a Default sort fieldset (5 options), a Publish toggle (`/fellowships` 404s when off), and a Preview link that shows up only when published.

**Public `/fellowships` page.** `@bp.route("/fellowships")` in `app/frontend.py`, decorated with `@public_section("Fellowships", gate=…)` so it auto-appears on `/siteindex` and is searchable, with the same `frontend_fellowships_enabled` gate the route enforces.

- **`app/frontend.py::fellowships_list`** — pulls Fellowship rows ordered by `sort_order`, applies the configured initial sort, buckets by country (Virtual gets its own bucket), builds per-row punctuation-stripped search blobs, resolves the chosen layout partial + dynbg, and renders the dispatcher.
- **`app/templates/frontend/fellowships_list.html`** — dispatcher template. Ships the shared filter + sort engine (search input, country pills, type-toggle checkboxes, sort `<select>`) as a single inline `<script>` keyed off `data-fellowships-*` attributes, so any new layout that drops the same hooks gets the same UX for free. Keyboard `/` focuses the search input (matches `/archive`).
- **`app/templates/frontend/fellowships/sidebar.html`** — default layout. Sidebar rail (header, search, Show: Virtual/Regional checkboxes with counts, Sort dropdown, country-pill list) on the left; main column groups cards under country headings with a chip per row (`Virtual` chip is green-tinted, `Regional` is accent-tinted). Each card carries name, region line, and a "Visit website ↗" link when set.
- **`app/templates/frontend/fellowships/compact.html`** — second layout. Top filter strip (search + chips + sort) over a dense single-column list — one row per fellowship with the region line inline and the website link at the right edge.
- **`app/static/css/frontend.css`** — appended `.fe-fellowships-*` styles: card recipe with the same `translateY(-2px)` + `0 8px 28px` hover lift the rest of the meeting-shaped cards use, chip colours (regional = accent-tint, virtual = green-tint), `.fe-mlist-sort` styles for the sort selector, and the compact-list grid. Admin `.fellowships-tbl` row styles included.

**Search index + `/siteindex`.** Fellowships join every other public content type as a first-class search source.

- **`app/search.py`** — new `_fellowships_source` self-registers at module import; only emits items when `frontend_fellowships_enabled` is on. Each result anchors to `/fellowships#fellowship-<id>` so opening a result scrolls to the matching card.
- **`app/templates/frontend/base.html`** — `KIND_LABELS` / `KIND_ICON` / `KIND_ORDER` extended with the `fellowship` kind (Lucide-style two-figure icon, ordered between Pages and Sections). Modal hint copy updated to mention fellowships.
- **`/siteindex`** — already auto-picks the new public page up via the `@public_section` registry built in the prior `/siteindex` work; no template changes needed.

**Verified end-to-end on the live container**: `/fellowships` returns 200 with 7 cards across 5 country buckets (incl. Virtual) after the save-handler test seeded + re-saved data; `/api/search-index` now reports 7 `fellowship`-kind items; `/siteindex` renders a "Fellowships" entry in the Sections group when the publish toggle is on; the admin save handler correctly handles mixed virtual/regional rows, drops, renames, and inserts via the parallel-array reconciliation.

### Added — Auto-discovered top-level sections on `/siteindex` (Hyperlist, Archive, Blog filled in)

`/siteindex`'s Sections group is now driven by a `@public_section` decorator on each top-level template route, registered into a `_PUBLIC_SECTIONS` list. The previous hardcoded list was missing `/hyperlist`, `/archive`, and `/blog`; with the decorator on every top-level public surface (Home, Meetings, Hyperlist, Events, Archive, Announcements, Stories, Blog, Library, Print list, Submit, Contact) the index now lists all 12 and stays in sync automatically whenever a new top-level page is added.

- **`app/frontend.py`** — new `public_section(title, gate=...)` decorator + `_PUBLIC_SECTIONS` registry near the top of the file. Each top-level route carries the decorator under `@bp.route`, paired with the same feature-flag predicate the route uses for its own 404 (so the index never advertises a page that would 404). `_site_index_groups()` iterates over the registry instead of two hardcoded lists; `url_for` failures are caught quietly so a misregistered endpoint can't 500 the whole page.

### Added — Frontend-wide search now covers every public content type

The `Cmd/Ctrl+K` search modal previously only indexed meetings + upcoming events. It now indexes the entire public surface — live announcements, archived posts (past events + archived announcements together, the same union /archive renders), recovery stories, blog posts (incl. category + tag names), public libraries + their items, custom Pages (body content walked out of `blocks_json`), and every top-level section page from the `@public_section` registry above. Each result row routes to the correct detail URL (e.g. `_post_url` flips between `/event/<slug>` and `/archive/<slug>` based on archive state).

- **`app/search.py`** — seven new sources self-register at module import: `_announcements_source` (live announcements), `_archive_source` (past events + archived announcements), `_stories_source`, `_blog_source`, `_library_source`, `_pages_source`, `_sections_source` (reads `_PUBLIC_SECTIONS`). Each source mirrors the route's own feature-flag gate (`posts_enabled` / `stories_enabled` / `blog_enabled`) so the search results match the visible site. New helpers `_text_blob`, `_strip_html`, and `_blocks_text` build punctuation-stripped search blobs from titles / summaries / bodies / blocks JSON consistently across sources.
- **`app/templates/frontend/base.html`** — `KIND_LABELS` and `KIND_ICON` extended with friendly labels + Lucide-style SVGs for `announcement`, `archive`, `story`, `blog`, `library`, `page`, and `section`. New `KIND_ORDER` map controls group stacking order in the result list (meetings → events → announcements → archive → stories → blog → library → pages → sections); unknown kinds fall to the end via a fallback rank so a future source without a label entry still renders. Hint copy updated to reflect the broader scope.

### Added — `/api/search-index` gzip-compressed when the client accepts it

Follow-on to the search-index expansion above: indexing every public surface grew the response from ~22 items to ~400+, pushing the raw payload to ~377 KB. The endpoint now ships gzip when the client's `Accept-Encoding` advertises it. Browsers always do, so the typical wire payload lands at ~88 KB (a 76% reduction). The handler short-circuits to plain JSON when gzip isn't accepted so curl / older clients still work.

- **`app/frontend.py::api_search_index`** — uses stdlib `gzip.compress` on the JSON body; sets `Content-Encoding: gzip`, `Content-Length`, and `Vary: Accept-Encoding`. No new runtime dependency. Compression level 6 (the gzip default — best speed/ratio trade).

### Added — Per-item hover tooltips on the utility bar

Every leaf row (link / button / text / icon) in the utility-bar admin editor now carries a new **Tooltip** input (optional, capped at 200 chars). When set the public renderer stamps it as the rendered element's `title=` attribute so visitors see the admin-defined text on hover. For icon-only items the tooltip also takes precedence on `aria-label`, so screen readers get the richer hover text instead of just the icon name.

- **`app/utility_bar.py`** — `_coerce_leaf` accepts / strips / length-caps a `tooltip` field; `parse_form_items` legacy parser pulls `tooltip[]` for symmetry. Round-trips through `parse_items` / `serialise_items` because both call into `_coerce_item`.
- **`app/templates/_utility_bar_item_row.html`** — new `<label>` with `data-utility-field="tooltip"` placed under the URL row, gated to the same `data-utility-show-for` set so the field hides automatically when the admin flips an item to a singleton kind that doesn't need it.
- **`app/templates/_frontend_utility_bar_admin.html`** — `readLeaf` in the JSON-payload builder reads the `tooltip` field via the existing `get()` helper so the saved JSON carries it through.
- **`app/templates/frontend/_utility_bar.html`** — `render_leaf` macro emits `title="<tooltip>"` on every leaf kind when set; icon-only items additionally use it as the `aria-label` (with the existing label/icon-name as fallback).
- Singletons (`theme_toggle`, `search_trigger`, `gsr_summary`) keep their built-in `title=` attributes and are intentionally not admin-editable.

### Changed — Meeting-card hover signature unified across the public site

Every meeting-shaped card on the public site now lifts the same way on hover so the homepage, the `/meetings` list, the meeting detail grid, the Files & Readings panel, and the extended Files & Readings card all share one motion language. Single recipe applied:

```
transform:  translateY(-2px);
box-shadow: 0 8px 28px rgba(15, 23, 42, 0.10);
transition: 200ms ease (transform + box-shadow + border-color);
```

- **`.fe-meeting-card`** (homepage Upcoming Meetings tiles) — reference recipe; the rest of the selectors below were tuned to match it.
- **`.fe-mlist-card`** (every meeting card on the `/meetings` directory across sidebar / directory / weekboard / dense layouts) — hover lift bumped from `translateY(-1px)` + `0 6px 18px rgba(15, 23, 42, 0.08)` to the shared `-2px` + `0 8px 28px rgba(15, 23, 42, 0.10)`; transition lengthened from 160 ms → 200 ms. Border-color intentionally stays put on hover so the card doesn't visibly recolour under the cursor.
- **`.fe-meeting-detail-card`** (Schedule / Location / Zoom blocks on the Classic meeting detail template) — also flipped to a pure-white light-mode surface (`var(--fe-color-surface, #ffffff)`, was `var(--fe-panel-soft)`) with an accent border at rest (`1px solid var(--fe-accent)`, was `var(--fe-border)`). Redundant hover border-colour swap removed since rest is already accent.
- **`.fe-meeting-detail-grid > .fe-meeting-resources`** — the Files & Readings panel that drops into the Classic grid alongside the detail cards now matches their rest + hover recipe so the row reads as true siblings instead of one stylistic outlier.
- **`.fe-meeting-extended-card`** — the standalone Files & Readings card every non-Classic meeting template uses. Hover bumped from `translateY(-1px)` + `0 6px 18px rgba(15, 23, 42, 0.08)` to the unified `-2px` + `0 8px 28px rgba(15, 23, 42, 0.10)`; transition lengthened from 160 ms → 200 ms so the lift animates in lock-step with the cards above it.

Dark-mode rules underneath each selector (deep-navy surface, indigo hover border-tint) keep their existing behaviour — only the light-mode appearance and the shared hover transform/shadow were touched.

### Added — Container-width admin panel on the Contact Us template

`/tspro/frontend/templates` now ships a "Container width" fieldset inside the Contact (`/contact`) card with the same boxed/full + max-width + side-padding shape every other list/detail admin surface uses (Events list, Announcements list, Stories list, Blog list, Archive). Boxed caps the contact section at the configured max-width and centers; full-bleed spans the viewport with the configured padding-% as `vw` gutters.

- **New `SiteSetting` columns** — `contact_form_width_mode` (`VARCHAR(16) NOT NULL DEFAULT 'boxed'`), `contact_form_max_width` (`INTEGER NOT NULL DEFAULT 1160`), `contact_form_padding_pct` (`INTEGER NOT NULL DEFAULT 5`), with matching `_migrate_sqlite` entries so existing installs upgrade additively.
- **Save handler clamps inputs** — mode validated against `boxed`/`full`; max-width clamped to 640–2400 px; padding clamped to 0–20 vw. Out-of-range values fall through to the model default rather than blanking the column.
- **`frontend/contact.html` honors the settings** — the outer `<section>` now carries `fe-mlist--w-<mode>`; inner wrapper switches between `.fe-container` (boxed, inline `max-width: Npx`) and `.fe-mlist-fullwrap` (full, inline `padding-left/right: Nvw`). Default values (boxed/1160/5) match the legacy layout exactly so existing sites render identically until an admin opens the panel.

### Added — 80 / 100 vh floor on every public-detail surface

Every event / announcement / archive detail, meeting detail, story detail, blog detail, and the literature library list now floors at a generous fraction of the viewport less the header stack so short posts don't leave a strip of footer floating mid-page. Shared CSS rule near the top of `frontend.css`:

```
/* events: classic / timeline / minimal / poster */
.fe-event-detail, .fe-event-time, .fe-event-min, .fe-event-poster,
/* meetings: classic / minimal / card-stack / magazine */
.fe-meeting-detail, .fe-meeting-min, .fe-meeting-stack, .fe-meeting-mag,
/* stories: paper / anthology / letter / journal / magazine */
.fe-story-paper, .fe-story-anth, .fe-story-letter, .fe-story-journal, .fe-story-mag,
/* blog: all four detail templates share .fe-blog-post as the root */
.fe-blog-post {
  min-height: calc(80vh - var(--fe-header-full-h, 108px));
}
```

The literature library list (`.fe-mlist.fe-library`) floors at the **full** viewport less the header — it's the canonical public-literature landing surface, so a one-section result still fills the browser. Compound selector beats the generic `.fe-mlist { min-height: 50vh }` floor lower in the file on specificity (0,2,0 vs 0,1,0) without relying on source order. Header math reads `--fe-header-full-h` (the full header stack including utility bar + alert band, already maintained by the header chrome) so the calc subtracts the actual visible header — not just the brand row.

### Added — Web Frontend quick-jump buttons above the sidebar search bar

The admin sidebar now carries two pinned buttons directly above the Search bar so admins can hop into the Web Frontend without scrolling through the nav: **Web Frontend** (opens the admin panel at `main.frontend_dashboard`) and **View site** (opens the public `frontend.index` in a new tab). The canonical "Web Frontend" entry under the Admin section of the nav stays put — the quick-jump cluster is in addition to it, not a replacement.

- **Role-gated** with the same condition as the existing Web Frontend nav entry — `site.frontend_module_enabled` AND `current_user.can_edit_frontend()`. Viewers and non-frontend editors don't see the cluster at all.
- **Live status indicator** — a small dot on the Web Frontend button reflects `site.frontend_enabled`: **green with a gentle 2.4s pulse** when the public site is live to anonymous visitors, **muted grey** when it's in editor-only preview mode. Hover tooltip spells out which state ("Public site is LIVE — visible to everyone" vs. "Public site is OFF — visible only to signed-in admins and frontend editors"). Pulse animation respects `prefers-reduced-motion`.
- **Active-route highlighting** — the Web Frontend button picks up a brand-tinted background when the current route is anywhere under `main.frontend_*` (same prefix the canonical nav entry's active rule uses).
- Two-column grid layout (`grid-template-columns: 1fr 1fr`) so the cluster fits the sidebar's width without forcing a wider rail; long labels truncate with ellipsis on narrow viewports.

### Fixed — `/tspro/meetings` 500'd with `TypeError: 'function' object is not iterable`

The shared `_meeting_modal.html` partial (used by both the meetings list and the meeting-edit page) loops `{% for lib in all_libraries %}`. `all_libraries` is registered in `app/__init__.py` as a Jinja global pointing at the underlying `_all_libraries` **function** (not its return value), and the meeting-edit route happens to shadow that global with a real list via render context. The meetings list route never did — so when an admin opened `/tspro/meetings` the loop tried to iterate the bare function and raised a TypeError. Now passes `all_libraries=Library.query.order_by(Library.name).all()` alongside the existing `meetings` / `zoom_accounts` / `locations` context, matching the pattern the edit route uses.

### Fixed — Page-builder two-column block now stacks on phones

The page-builder's container block was rendering `style="grid-template-columns: 1fr 1fr; …"` (or whatever `grid_columns` the admin chose) as inline CSS, which beat every class-rule attempt to override it at smaller viewports. The `/chat` page in particular surfaced this — two side-by-side blocks squeezed into half-width strips on phones instead of stacking. Both renderers (`app/templates/_blocks.html::render_container_block` and `app/templates/frontend/page.html::pp_container_styles` — turns out there are two duplicate container renderers, one for admin previews / wiki pages and one for public pages) now emit `--block-cont-grid-cols: <value>` and `--block-cont-flex-dir: <value>` custom properties instead of writing the layout properties directly; new CSS rules in `frontend.css` consume the variables with `repeat(2, 1fr)` / `column` fallbacks and collapse to `1fr` / `column` at the `≤720px` mobile breakpoint. Row-direction flex containers stack the same way; column-direction containers and `flex-wrap: wrap` opt-ins are unaffected.

### Fixed — Design tokens page color rows overflowing

Each color tile on `/tspro/frontend/design` was packing six elements into a tight flex row (`[Override checkbox] [color picker] [🎨 button] [hex caption] [matches-token chip] [↺ reset]`) because the site-wide design-token picker (`_design_token_picker.html`, included once via `base.html`) auto-injects three of those elements (🎨 / hex / chip) next to every `<input type="color">` on every page. On the design tokens page itself the chip was also tautological (matching a "Brand" token to itself) and the elements collectively overflowed the 260px tile minimum.

- **Suppress shared auto-picker** on this page only — `data-no-token-picker` stamped on each color input opts out of the site-wide attachment pass without touching any other page that benefits from it.
- **Native hex caption** added inline after the swatch — reads the picker's current value live via the existing color-input listener, so admins still see the hex string at a glance without opening the colour-picker dialog.
- **"Override" label** wraps the gating checkbox so the toggle reads as a deliberate control instead of stray decoration.
- **Wider tiles + flex-wrap** — grid minmax bumped from 260px → 300px; field padding from 12×14 to 14×16; control row carries `flex-wrap: wrap` so on a narrow column the reset button drops to the next line gracefully instead of squeezing out. Swatch grew to 48×32 (was 36×28); reset button auto-anchors right via `margin-left: auto` so wide rows align consistently regardless of how many controls landed inline.

### Fixed — Story detail pages 500'd with `NameError: name 'tpl_dynbg_config' is not defined`

Every `/stories/<slug>` request was raising a `NameError` because `app/frontend.py:story_detail` was passing `tpl_dynbg_config=tpl_dynbg_config` into `render_template` without ever assigning the variable. The route only built `tpl_dynbg_overlay` / `tpl_dynbg_colors` from the decoded `_story_cfg`; the richer config dict the story templates iterate (`paper.html`, `journal.html`, `anthology.html`, `letter.html`, `magazine.html` — every one of them reads `tpl_dynbg_config` in the section's inline style + threads it through `frontend/_dynbg_apply.html`) was never materialised. Now built with the same shape `archive_detail` uses: flat `SiteSetting.frontend_story_bg_dynbg_config_json` wins per-dimension (overlay, scope, size, intensity, randomize-colors / randomize-positions, animate), falling through to per-template-settings leaf keys (`bg_dynbg_overlay_scope`, etc.) for anything not set on the flat picker. So the noise + motion knobs the admin saved actually take effect on the public story render.

### Added — WordPress importer auto-maps ACF custom fields onto event / announcement columns

The importer now pulls ACF (Advanced Custom Fields) data from every WP REST post and auto-maps recognised field names onto the matching Post columns (event start/end times, location, Google Maps link, event website, Zoom credentials, contact info, summary override). Announcement-targeted and event-targeted imports share the same column set — both lifecycle states live in one `Post` model and the public `/archive` mixes them in the same year sections, so a post should pick up every populated ACF field regardless of which side of the toggle it lands on.

- **ACF capture** — `_normalize_rest_post` reads the `acf` key off the standard `/wp/v2/posts` REST response (modern ACF ≥5.11 with `show_in_rest=true` on each field group exposes it by default). When the bulk endpoint returns no ACF on any post, `_acf_fallback_fetch` probes the legacy `/wp-json/acf/v3/posts/<id>` namespace once per post (so sites still running the standalone ACF-to-REST plugin work without admin intervention). CSV imports accept `acf_<name>`, `acf:<name>`, `meta:<name>` columns plus any bare column whose name matches the alias set.
- **Field aliasing** — `ACF_FIELD_ALIASES` lists 70+ candidate names per target column so `venue` / `event_location_name` / `place_name` all resolve to `location_name`; `event_website_url` / `register_url` / `rsvp_url` all resolve to `website_url`; `zoom_meeting_passcode` / `zoom_password` / `meeting_password` all resolve to `zoom_passcode`; etc.
- **Prefix-stripping index** — `_build_acf_index` also stamps every ACF key under its prefix-stripped form (`event_`, `announcement_`, `evt_`, `ann_`, `story_`, `post_`, `wp_`, `field_`). So a future site that namespaces every ACF field under `event_*` automatically resolves against the plain alias list without code changes — `event_contact_name` matches the `contact_name` alias, `event_address` matches `address`, etc.
- **Date + time composition** — `_resolve_event_datetime` builds a real `datetime` from whatever the site provides: full-datetime alias wins outright when present; otherwise composes a `datetime` from separate date alias + time alias via `datetime.combine`. Handles `YYYY-MM-DD HH:MM:SS`, `YYYYMMDD` (legacy ACF save format), Unix timestamps, ISO, `M/D/YYYY`, `B D, Y` for dates; `HH:MM:SS`, `I:M %p`, `6pm` shorthand for times. Date-only with no companion time defaults to midnight so the row still gets a real `event_starts_at`.
- **Boolean coercion** — `is_online` accepts `1` / `true` / `yes` / `online` / `virtual` truthy strings and `0` / `false` / `no` / `in-person` / `physical` falsy strings.
- **Summary override** — `announcement_summary` / `event_summary` / `summary` ACF fields beat the WP-rendered excerpt when present, so the rich admin-authored field is what surfaces on the public site instead of the auto-generated post-content snippet.
- **Length-capped string columns** — each Post column has a max length matching its schema column (`location_name` 255, `zoom_passcode` 128, `contact_name` 120, etc.) so an oversized ACF value can never blow up the insert.
- **Dry-run value preview** — each event/announcement row on the dry-run page renders an **ACF · N fields** disclosure under the title; clicking it expands a `column → value` table showing exactly what will land (`event_starts_at: Jan 27, 2026 8:30 PM`, `zoom_url: https://us02web.zoom.us/j/…`, etc.). Datetimes render in friendly format, long strings truncate at 80 chars. The Plan-summary counts card adds a purple "ACF fields" tile (`{N} across {M} posts`) so the global total is visible at a glance.
- **Stale-stash banner** — wizards opened against a pre-ACF token (post stash where every post has no `acf` payload) now surface a yellow alert on both the Map and Dry-run pages: "Stale wizard — ACF data not captured" with a one-click Reconnect button. Prevents reopening an old wizard URL from silently producing ACF-less imports, which was the original symptom that prompted the auto-mapping work.

### Added — Pagination on the public `/archive` page (infinite scroll or numbered pages)

The unified archive page now paginates its card list — default is infinite scroll, 20 cards per batch, loading the next batch when the visitor reaches the end. Admins can switch to numbered pagination (with ‹Prev / 1 / 2 / 3 / … / N / Next› controls) or adjust the page size (1–200) from the Templates admin page.

- **New `SiteSetting` columns** — `frontend_archive_pagination_mode` (`VARCHAR(16) NOT NULL DEFAULT 'infinite'`), `frontend_archive_page_size` (`INTEGER NOT NULL DEFAULT 20`), with matching `_migrate_sqlite` entries.
- **Client-side pagination** — every card renders into the DOM on first load (so the existing search / year / type filters keep working without a round-trip). The shared JS in `archive.html` slices the filtered set by current page (numbered) or current shown-count (infinite) and toggles `hidden` on every card. Year-section headings auto-collapse when no cards from that year remain on the current slice.
- **Infinite-scroll loader** uses `IntersectionObserver` with a 200px-rootMargin so the next batch starts loading just before the visitor scrolls into the sentinel. Newly revealed cards stagger-animate in via the existing `is-entering` class without restaging the already-visible ones.
- **Numbered paginator** renders a compact 1 / current±1 / last window with `…` ellipses, hides itself when the filtered set fits on one page, and scrolls the top of the results column into view on each page click.
- **Filter changes reset paging** — pill click, kind-toggle change, and search input all reset to page 1 / 20 shown so a filter never strands the visitor mid-list.

### Added — Archive page template picker (Year Sidebar / Timeline / Compact List / Magazine)

`/archive` now ships four selectable layouts, picked from a new card in the admin Templates page. The default (**Year Sidebar**) preserves the existing chrome — sticky left rail with search + type checkboxes + year pills, year-grouped card stack on the right. Three new layouts surface the same data through different visual languages:

- **Timeline** — vertical centerline spine with year markers stamped along it; cards alternate left/right of the spine; compact filter strip at the top instead of a sidebar. Collapses to a single left-aligned column on phones.
- **Compact List** — dense single-column rows (date block · kind chip · title · summary · arrow). No thumbnails. Top filter strip. Best for fellowships with many archived items.
- **Magazine** — 3-up grid of editorial tiles with the very first tile spanning two columns as a feature card; cover image + kind chip + date + title + summary per tile; hover lift + cover image scale on hover.

Architecturally `archive.html` is now a thin dispatcher: it resolves dynbg config, includes the chosen layout partial (`frontend/archive/<key>.html`), and owns the shared filter + pagination JS at the bottom. Every layout drops the same data-attribute hooks (`data-archive-rail`, `data-archive-results`, `data-archive-year-section`, `data-archive-search`, `data-archive-kind-toggle`, `data-archive-filter`, `data-archive-load-sentinel`, `data-archive-pagination`) so the same JS drives every variant. New `ARCHIVE_TEMPLATES` catalog in `app/frontend.py`; new `frontend_archive_template` column on `SiteSetting`; per-template appearance overrides ride through the existing `frontend_template_settings_json` JSON column under the `archive` kind (registered in `_TEMPLATE_KINDS` + `catalog_map`); per-page dynbg via `frontend_archive_bg_dynamic_key` / `frontend_archive_bg_dynbg_config_json`. Admin picker cards ship pure-CSS layout thumbnails in `app.css` (`fe-tplgrid-thumb-archive-*`).

### Fixed — Archive page year buckets / sort use `published_at`, not `created_at`

Imported announcements were piling up under the current month because the route was bucketing them by `Post.created_at` (the row-insert timestamp). The WP importer correctly stores the original WP publish date in `Post.published_at`, so the route now prefers that (`p.published_at or p.created_at`) for both the `sort_at` and the `year` of each announcement entry. Events were already correct (they use `event_starts_at`, which the importer sets from the original date). The announcement card's "Posted …" line also now uses `Post.display_posted` so the per-card date matches the year bucket it lives under.

### Added — Inline body image cleanup on post / story / blog delete

Deleting a post / story / blog row now retires the inline `<img src="/pub/…">` images embedded in the row's body, not just the featured image. WP-imported posts often carry several inline screenshots / photos; previously those copies stayed on disk + in the `MediaItem` catalog as orphans after the parent row was deleted.

- **`_extract_body_pub_originals(html)`** regex helper pulls every `/pub/<filename>` token out of a body HTML chunk (covers `<img src>`, `srcset`, `<a href>`, plain-text URLs).
- **`_collect_body_inline_stored(html)`** resolves those original filenames to current `MediaItem.stored_filename` values (de-duped) so callers pipe each through the existing `_cleanup_retired_asset` helper.
- **`_cleanup_retired_asset` reference-count extended** — the helper now also LIKE-scans `Post.body`, `Story.body`, and `BlogPost.body` for the file's `/pub/<original_filename>` token. So if you delete post A but post B's body still embeds the same inline image, the helper sees B's reference and keeps the file. Symmetric with the existing column-reference checks (`featured_image_filename`, MeetingFile, LibraryItem, etc.).
- **Wired into every delete path** — `post_delete` (single announcement/event), `post_bulk` delete branch, `story_delete`, `blog_delete`, `blog_bulk` delete branch. Order in each path: snapshot the body's inline stored filenames BEFORE the row is deleted (need the body text intact to scan), commit the delete, then run cleanup on each captured filename after commit (so the helper's body scan no longer sees the dying row's own body).

### Changed — Admin Templates section heading renamed to "Announcements / Events / Archive detail"

The detail-template card on `/tspro/frontend/templates` now reads **Announcements / Events / Archive detail** with the blurb mentioning `/archive/<slug>` so admins know the same template drives archived-post detail pages too — not just the live `/event/<slug>` and `/announcement/<slug>` URLs.

### Added — Site-wide design-palette colour picker with hex caption + token chip on every colour input

Every `<input type="color">` across the admin now sits next to a one-click 🎨 button that opens the same design-palette popover the content-page editor uses. The popover is rendered once in `base.html` (via the new `_design_token_picker.html` partial) and auto-attaches a picker, a live hex caption, and a token-match chip to every colour input on the page.

- **Shared partial** at `app/templates/_design_token_picker.html` renders the popover DOM, populates `window.tspDesignColorTokens` (key → hex) plus a new `window.tspDesignColorTokenLabels` (key → display name), and ships its own self-contained `<script>`/`<style>` so it's drop-in safe.
- **Auto-attach scan** wires every `<input type="color">` on the page with three siblings: the 🎨 button, a monospace hex caption (e.g. `#1f4e79`) that updates live on `input`/`change`, and a "Token: <Name>" chip that lights up the moment the input's value matches a palette colour. Selecting a token from the popover writes the resolved hex into the input and dispatches `input`/`change` so any live-preview JS picks up the change.
- **Skip rules** prevent double-wiring where richer token-aware controls already exist: inputs marked `data-no-token-picker`, wrappers carrying `data-token-pair` (content-page editor), and block-editor `.be-color-cluster` elements all keep their existing pickers.
- **Token-aware text fields** that store `token:<key>` get a stronger ◈ Bound: <Name> chip with a separate tooltip explaining that palette edits propagate live. The passive ◈ <Name> chip on plain hex inputs uses a clear tooltip so admins know the value is a frozen snapshot of the palette, not a live binding.
- **MutationObserver** rescans dynamically-injected colour inputs (modal content, lazy form sections) so the homepage hero modal, footer modal, and other on-demand surfaces pick up the picker without per-screen wiring.

### Added — Homepage hero subheading typography (font, size, colour) with mobile-aware scaling

The hero edit modal split the typography section into two side-by-side groups, **Heading** and **Subheading**, each with its own font (Fraunces serif / Inter sans), size (50–200% slider with live readout), and colour (gradient pair for the heading, single colour for the subheading). The subheading colour and font are independent of the heading so admins can mix-and-match without one overriding the other.

- **New `SiteSetting` columns** — `frontend_hero_subheading_font` (`VARCHAR(32) NOT NULL DEFAULT 'inter'`), `frontend_hero_subheading_size` (`INTEGER NOT NULL DEFAULT 100`), `frontend_hero_subheading_color` (`VARCHAR(16)`), with matching `_migrate_sqlite` entries so existing installs upgrade additively. Defaults preserve the legacy look exactly.
- **Modal layout** uses CSS grid with `repeat(auto-fit, minmax(min(100%, 320px), 1fr))` so the two groups sit side-by-side on desktop and stack to a single column on phones without any per-element media queries. Font-family pillgroups wrap to one pill per line at ≤540px viewport.
- **Mobile scaling** — both `.fe-hero-heading` and `.fe-hero-sub` now multiply a `clamp(min, fluid, max)` baseline by the admin's unitless `--fe-hero-h-size` / `--fe-hero-sub-size` factor. The same 150% setting reads as a smaller absolute size on phones and a larger one on desktops, so admins get sensible scaling on every device.
- **Live preview** at the top of the modal reflects font / size / colour edits in real time — font class swap, CSS variable updates, and reset-checkbox handling all wired through `input`/`change` listeners.
- **Save endpoint** clamps size to 50–200%, sanitises the colour via the existing `_sanitize_icon_color`, and honours a "Reset subheading colour to default" checkbox.

### Added — Lightbox-compatible images in blog detail templates

Every `<img>` in the four blog detail templates (Modern / Longform / Classic / Cover) is now zoomable — clicking opens a self-contained, dependency-free lightbox modal. Featured images and inline body images both work.

- **New shared partial** at `app/templates/frontend/_lightbox.html` ships the modal markup, CSS, and JS in one drop-in `{% include %}`. Auto-discovers every `<img>` inside a `data-lightbox-scope` container.
- **Click to open** with fade-in transition; multiple images get prev/next arrows; arrow-key + Escape navigation; click backdrop or × to close. Body scroll locked while open. Honours `prefers-reduced-motion`.
- **Caption** auto-fills from `alt` text when present.
- **`data-lightbox-src`** lets a thumbnail show small but expand to a full-resolution original — used on featured images so the hero shows a `?thumb=` thumb but the lightbox renders the unscaled `blog_post_featured_image`.
- **Smart skip** — images wrapped in `<a>` are intentionally excluded so card thumbnails still navigate. Per-image `data-lightbox-skip` opts out individually.
- **Wired into** all four blog detail templates: Modern, Longform, Classic on hero + body images; Cover on body images only (the hero is a CSS background with the title overlaid, which would conflict with the title link area). Inline body images use whatever `src` they were imported with, which after the WP importer's image rewriter is the local `/pub/<filename>` path.

### Removed — Summary rendering from blog detail templates

The post summary is no longer rendered as a deck/lede on the Blog Modern / Longform / Classic / Cover detail templates. The summary still appears in list cards and link previews — only the detail page no longer shows it. Existing CSS rules for the now-unused `.fe-blog-*-deck` classes are retained as dead code; trivial to clean up later.

### Added — WordPress importer rewrites inline body images to local copies

The importer now walks every `<img>` in the post body's HTML and downloads each unique `src` / `srcset` URL via the same image-download path the featured image uses, then rewrites the attribute values to point at `/pub/<filename>` so imported posts no longer depend on the source WordPress site staying online.

- **Sha256 content-hash dedupe** — re-importing the same image across many posts only stores one copy on disk (mirrors the featured-image behaviour).
- **`srcset` responsive variants** get rewritten in place with size descriptors (`300w`, `2x`, etc.) preserved.
- **Skip** for `data:`, `blob:`, `javascript:`, `#`, and already-local `/pub/…` URLs.
- **Per-batch URL cache** so two posts referencing the same image only hit the network once.
- **Failures are non-fatal** — original URL stays put (broken image vs. lost reference) and a per-row warning is surfaced so admins can chase 404s.
- **Wizard counts** — new "Inline images" tile (cyan) on the dry-run preview and Done page, plus an "Inline failed" tile if any downloads errored. The dry-run heuristic walks `src` + `srcset` the same way the commit phase does so the totals match.
- **Applies to all four import targets** — Stories, Announcements, Events, and Blog.
- **`image_cb` contract refactor** — `_download_image_full(url)` now returns `(stored_filename, original_filename)` so the inline rewriter can build public URLs while the featured-image path keeps using the stored filename. `download_image_to_uploads` is preserved as a single-string shim for the legacy callsite.

### Added — Bulk action toolbar in the Blog admin list

Per-row checkboxes + select-all on `/tspro/blog` with a sticky bulk action bar that surfaces only when something's checked. Status flips (Archive / Restore / Move to drafts / Publish / Feature / Unfeature / Pin / Unpin), per-category and per-tag bulk operations, and a delete action all routed through a single `/tspro/blog/bulk` endpoint.

- **Category ops** — pick a category from a dropdown, then `+ Cat` (add to existing), `− Cat` (remove that one), or `↦ Cat` (replace all categories with the picked one, with a destructive-action confirm).
- **Tag ops** — same pattern: `+ Tag` / `− Tag` after picking from a tag dropdown.
- **Bulk form layered correctly** — the bulk form lives standalone with the checkboxes wired via `form="blog-bulk-form"` so per-row action `<form>`s can stay inline without HTML's nesting prohibition.
- **Stale ids silently skipped** — if someone deletes a post in another tab, the rest of the batch still applies.
- **ActivityLog** entry per batch (`blog.bulk_<action>`).

### Added — Per-post archive override on WordPress import dry-run + bulk select-all

The WP importer no longer auto-archives by status — admins now flag each post for archiving directly on the dry-run preview screen via a checkbox in a new rightmost "Archive" column. Three bulk buttons in the section header:

- **All** — flip every visible row's checkbox on.
- **None** — clear all.
- **From WP status** — only flag rows whose original WP status was `trash` or contained `archive` (preserves the auto-detection behaviour as an opt-in shortcut).

A live counter under the IMPORT prompt shows "*N posts will land in the Archived tab*" so the admin knows what's about to happen before typing IMPORT. Selections survive a failed POST (e.g. forgot to type IMPORT) because they're persisted to the stash on submit and re-applied on re-render.

- **Auto-classifier simplified** — `_classify_wp_status` now only returns `is_draft` (for `draft` / `private` / `pending`); archived state is purely admin-driven via the dry-run checkboxes.
- **`apply_plan` accepts `archive_keys`** — a set of post keys to flag as archived. Threaded through all three target types (Story / BlogPost / Post).
- **Bug fix** — preview rows now carry the post `key`, so the form submission can correctly map archive checkboxes back to their source posts. Previously the missing key meant every archive checkbox submitted as `name="archive:"` (empty key) and the route couldn't match anything, causing an entire 300-post import to land active.
- **Dark-mode fix** — the WP import wizard templates (`wp_import_map.html`, `wp_import_dry_run.html`, `wp_import_done.html`) were using `var(--surface, …)` / `var(--surface-alt, …)` / `var(--text-soft, …)` token names that don't exist in this app's theme system, so the light fallback hex/rgba values leaked through in dark mode. Mapped to the real tokens (`--panel`, `--panel-2`, `--muted`) so post rows, category cards, filter bar, target pillgroup, post thumbnail, slug code, summary text, skipped-list, and the dry-run / done count cards all flip with the theme.

### Added — WordPress importer Blog target + category + tag preservation

The WP importer now supports the new Blog module as an import target alongside Stories / Announcements / Events. WordPress categories and tags carry over: matching ones (by slug first, case-insensitive name fallback) are reused; net-new rows are created on commit.

- **REST fetcher** harvests `/wp/v2/categories` with `{name, slug, description}` and a parallel `/wp/v2/tags` call (non-fatal if the site has tags disabled). Authenticated status list now includes `trash` with a fallback retry without it for older / hardened installs that reject the value.
- **CSV parser** separately recognises a `Tags` column when present; legacy "Tags as Categories" fallback preserved for old CSVs that store everything in one column.
- **`apply_plan`** routes WP categories → `BlogCategory` and WP tags → `BlogTag` via slug-first / case-insensitive-name fallback matching. Net-new rows added with auto-disambiguated slugs.
- **Counts** include `blog`, `blog_categories_created`, `blog_tags_created`, `blog_categories_matched`, `blog_tags_matched`.
- **Wizard UI** — Blog target pill (rose palette) on the map page hidden when the module is off (with an in-page hint pointing to Settings → Modules). Tag chips alongside category chips on each post row. Dry-run preview gets a "Categories & tags" column and a summary block (matched vs would-create). Done page gets a Blog count card linking to `/tspro/blog`, post-import created summary with deeplinks to the manage pages, and Edit → links for blog rows.
- **WP date preservation** — REST grabs the full ISO datetime (`date`/`date_gmt`). CSV preserves time when the Date column carries it. The full timestamp parses into `published_at` on every imported row (Story, BlogPost, Post), so a 2018 WP post lands showing "Mar 15, 2018, 2:30 PM" in the admin list instead of being stamped with today's date.

### Added — Blog module: long-form editorial posts with categories + tags + multiple frontend layouts

Full new module sitting alongside Stories and Announcements & Events. The same data table serves many distinct frontend "blogs" by filtering each page-block embed on a category or tag, so a fellowship can host one blog per committee or group without parallel tables.

- **Models** — `BlogPost` (title, slug, summary, body, featured_image, author byline, `published_at`, `is_featured`/`is_pinned`/`is_draft`/`is_archived`, `allow_comments`, `reading_minutes`), `BlogCategory` (name, slug, colour, position, description), `BlogTag` (name, slug), plus M2M `blog_post_categories` / `blog_post_tags`.
- **Migration** — all new `SiteSetting` columns (`blog_enabled`, `blog_required_role`, list/post template keys, width/padding, dynbg config) added to `_migrate_sqlite` so existing DBs upgrade cleanly.
- **Module gating** — `blog_enabled` toggle + `blog_required_role` dropdown in Settings → Modules (mirrors Stories). Sidebar entry shows when enabled and role passes; `_require_blog_enabled()` gates every admin route.
- **Backend** — CRUD for posts (filter by category/tag/status/search, sort by published/title/updated/author), categories, tags, plus duplicate / publish / unpublish / archive / unarchive / delete. Auto-create new tags inline from the post editor. `/blog-image/<id>` public endpoint with thumb support.
- **Admin templates** — `blog_list.html` with filter rail, `blog_edit.html` with category pill checkboxes + tag multi-select + free-text auto-create + featured image + author + publish date + reading time + pin/feature/comments toggles, `blog_categories.html` with inline edit form + colour picker, `blog_tags.html` with tag cloud + inline edit.
- **Frontend** — `/blog` and `/blog/<slug>` plus pretty-URL aliases `/blog/category/<slug>` and `/blog/tag/<slug>`. Slug history honoured for redirects.
- **Six list layouts** — Magazine (default, hero + grid), Cards (uniform 3-up), Gazette (newspaper broadsheet), Minimal (image-light single column), Mosaic (masonry CSS columns), Sidebar (main column + sticky filter rail).
- **Four detail layouts** — Modern (default), Longform (Medium-style with drop-cap), Classic (sidebar + related), Cover (full-bleed parallax hero).
- **Page block** `blog_list` — scopes by category OR tag, three styles (cards / list / headlines), per-block knobs for columns, sort, max items, only-featured/pinned, and which metadata to surface.
- **Templates admin** — new Blog list and Blog detail picker sections appear when the module is enabled, with width/heading controls and the same per-template Customize panel as the other modules.

### Added — Posted-on timestamp field across Posts / Blog / Stories with sort + WP date preservation

Every admin list page that surfaces posts now shows a "Posted" column with the editable timestamp, and clicking the column header sorts by it. WordPress imports preserve the original publish date.

- **Models** — `Post` and `Story` gained `published_at` DateTime columns (BlogPost already had one). All three carry a `display_posted` property that falls back to `created_at` for legacy rows so nothing renders blank.
- **Edit forms** — `post_edit.html` and `story_edit.html` got a "Posted on" `datetime-local` field. Empty input keeps the existing value; new posts default to `now()` if blank. `blog_edit.html` already had its "Publish date" field.
- **Admin lists** — Announcements/Events, Stories, and Blog all now show date + time in a sortable "Posted" column. Sort options include `posted_asc` / `posted_desc` and (for Stories) Title / Author / Story date / Posted.
- **WP importer** — REST grabs the full ISO datetime from `date`/`date_gmt`; CSV preserves time when the Date column carries it. The full timestamp parses into `published_at` on every imported row.

### Added — Bulk action toolbar + sorting + pagination on Announcements & Events admin

Per-row checkboxes + select-all on `/tspro/announcementsevents` with a sticky bulk action bar (Archive / Restore / Move to drafts / Publish / Delete — buttons hide when they wouldn't make sense for the current tab). Selected rows pick up a brand-tinted background. Single POST to `/announcementsevents/bulk` does the work; stale ids skipped silently.

- **Sortable column headers** — Title, Type, When (or Submitted on the pending tab), Posted, Edited. First click sets the default direction; second click flips it. Active column shows an arrow. Sort survives across pagination and tab changes.
- **Hard cap at 100 per page** with Prev / Next bookends, "Page N of M · 100 per page" footer, and "Showing 1–100 of N · sorted by …" toolbar caption.

### Added — Blog module page block for embedding filtered post lists

New `blog_list` block type for custom Pages. Scopes by category OR tag, picks a display style (cards / list / headlines), and surfaces presentation knobs (columns 1–4, gap, max items, sort, only-featured/pinned, per-item display: image / summary / categories / date).

- **Block editor JS** registers `blog_list` in the type catalog with sensible defaults.
- **Block renderer** at `app/templates/_blocks.html` walks the block data, queries via `blog_block_data` Jinja global, and renders the chosen style.
- **Server-side data helper** (`blog_block_data(category_id, tag_id, sort, max_items, only_featured, only_pinned)`) handles filtering / sorting / capping; mirrored `all_blog_categories` / `all_blog_tags` helpers expose the taxonomy lists to the block-editor picker dropdowns.
- **"View all → " link** auto-appends to each block, pointing at the matching category / tag landing page when scoped, or the main `/blog` index otherwise.

### Added — Hero block vertical-height (vh) controls for desktop + mobile, header-aware

The hero block on the homepage gained two new sliders in its edit modal — **Desktop height** and **Mobile height**, both 0–200 vh in steps of 5 — alongside a live readout that displays "Auto" at 0 and `<n>vh` otherwise. The sticky header is automatically subtracted from the calc so a `100 vh` setting fills *exactly* the visible viewport below the header instead of overshooting by a header's worth and forcing visitors to scroll to clear the hero.

- **New `SiteSetting` columns** — `frontend_hero_height_vh_desktop` and `frontend_hero_height_vh_mobile` (`INTEGER NOT NULL DEFAULT 0`) with matching `_migrate_sqlite` entries so existing installs upgrade additively. `0` = "auto" (the existing padding-derived height), keeping every untouched install rendering byte-for-byte the same.
- **Save route** — `frontend_hero_save` clamps both values to `0–200 vh` via `_clamp_int`.
- **CSS** — `.fe-hero` now reads `min-height: var(--fe-hero-min-h, auto)`, plus `display: flex; flex-direction: column; justify-content: center` so content sits in the middle when the section stretches. The mobile breakpoint reads `--fe-hero-min-h-mobile`, falling back to the desktop var, then to auto.
- **Header-subtraction calc** — the hero template emits `min-height: max(0px, calc(<N>vh - var(--fe-header-full-h, <configured-header-h>px)))`. `--fe-header-full-h` is already measured live in `frontend/base.html` (resize + scroll observer) and reflects the full sticky stack (utility bar + alert bar + header). The fallback uses the server-rendered header-height SiteSetting so the hero doesn't render too tall on first paint before JS measures the live value. `max(0px, …)` floors small admin values on tall-headered installs so the calc never goes negative.
- **Inline emission only when non-zero** — the template only writes the CSS custom properties when the admin has dialled a non-zero value, so installs that never visit the field stay on the original padding-based layout with zero diff.

### Added — Sticky title bar + close button inside every page-edit modal

Every block editor on the homepage admin (Hero + the eleven block-editor modals) now keeps its title strip and the X close button visibly anchored to the top of the modal panel as the form scrolls.

- `.fe-page-edit-modal-panel` is now `display: flex; flex-direction: column` so the close button can `align-self` to the right edge as a sticky child without restructuring existing markup.
- `.fe-page-edit-modal-panel > .card > .card-head` becomes `position: sticky; top: 0` with full-width bleed (`margin: 0 -2rem`) so the title strip stays anchored to the panel's visible top.
- `.fe-page-edit-modal-close` switched from `position: absolute` → `position: sticky; top: 12px`, with `margin-bottom: -44px` so the button doesn't reserve a 44px empty strip above the title. `z-index: 6` keeps it layered above the sticky head (`z-index: 4`).

### Changed — Save bar opts-in to modal forms + layers above modal backdrop + keeps modal open on save

The yellow save bar at the bottom-left of the Web Frontend admin now works for the homepage hero modal (and any other modal that opts in), surfaces above any open modal's backdrop blur instead of behind it, and no longer reloads the page when the dirty form lives inside a modal so the visitor isn't kicked back to the page each time they save.

- **Modal-form opt-in** — `feSaveBar`'s `trackable()` previously rejected any form inside a `.modal` outright. New rule: modal forms are opt-in via `data-fe-savebar`. The hero form (`<form id="hero-save-form">`) carries the attribute so the bar tracks its dirty state. Other modals across the admin (footer editors, user edit, settings, etc.) keep their existing skip behaviour because they don't carry the attribute.
- **Save bar moved out of `.fe-subnav`** — `.fe-subnav` is `position: sticky` which (per CSS spec) creates its own stacking context, trapping the save bar's `z-index: 110` inside the parent's local stack. Since `.modal` has explicit `z-index: 100` at root level, it always painted *above* the auto-z-indexed subnav's children. The save bar is now a sibling of the subnav (still inside `.fe-admin-layout`) so its `z-index: 110` competes directly with the modal's `100` at the root stacking context, lifting the bar above the backdrop's `backdrop-filter: blur(6px)` so it stays sharp AND clickable while a modal is on focus.
- **Save bar z-index bumped 50 → 110** — high enough to clear modals (`z-index: 100`).
- **No reload on modal save** — the save handler branches on whether every dirty form lives inside a `.modal`. If yes, the bar animates out, resets its label/button, and clears the dirty set without reloading; the modal stays in front and the visitor can keep editing. Subsequent field changes immediately re-arm the bar. Non-modal forms still reload (server-normalised values like clamps / sanitisation flow back into rendered fields, which the modal-stay path skips because the user can see their typed value already).

### Changed — Header utility bar item + container icon picker uses the shared icon-modal chooser

The leaf-row "Icon" `<select>` and the container "Collapsed icon" `<select>` on the Web Frontend → Header → Utility bar admin both became chooser buttons that open the same icon-picker modal the nav mega-menu and homepage feature-card editors already use. The legacy 24-icon whitelist (`utility_bar_icon_choices`) is no longer referenced — admins now have the full Lucide catalog plus their own Custom uploads available.

- **Saver contract preserved** — the hidden inputs still carry `data-utility-field="icon"` and `data-utility-field="collapsed_icon"` so the existing JSON payload shape is unchanged. No saver, validator, or public-renderer changes were needed; the public renderer's `icon()` helper already handles both Lucide names and `custom:NN` refs.
- **Picker generalised for unstable IDs** — utility-bar rows are cloned at runtime from a `<template>` so each row can't carry stable global IDs. `openPicker` now falls back to `[data-icon-input]` inside the `[data-icon-field]` wrapper when `data-icon-target` is absent. The clear handler uses the same fallback. This unblocks any future call site that wants the picker without minting per-instance IDs.
- **Icon-picker modal include** — added to `frontend_header.html` (it wasn't loaded on this page before), wiring the same Lucide catalog / custom-icon list / upload / delete URLs as the homepage and templates pages.
- **CSS** — new `.utility-bar-icon-field` rules wrap the trigger button + clear chip into the row's grid column, with `has-icon` toggling preview / placeholder / clear visibility consistently with the existing `.nav-megalink-icon-field` pattern.

### Added — 50vh floor + sidebar-style filter animation on every list page

The literature-library, meetings, events, announcements, and unified archive pages all now floor at `min-height: 50vh` so a sparsely-populated list still gives visitors a page-shaped surface instead of collapsing to a thin strip beneath the header. Beyond that, the smooth slide-in entrance animation that fires when the meetings-list rail filter changes is now consistent across every list page so filter clicks read as transitions, not jumps.

- **Min-height** — single CSS rule covering `.fe-mlist` (meetings + library + archive), `.fe-events-list-omni/cards/calendar/timeline/magazine`, and `.fe-announcements-list`.
- **Animation extended** — the existing `.fe-mlist-card.is-entering` keyframe / cubic-bezier was generalised to also cover `.fe-library-item`, `.fe-events-archive-card-wrap`, `.fe-events-card`, and `.fe-announcements-card`, with a matching reduced-motion override.
- **Library** (`literature_library.html`) — `applyFilter` gained an `animate` arg; pill clicks fire the animation, pure search keystrokes skip it (typing doesn't restage the list every character).
- **Archive** (`archive.html`) — same `animate` arg pattern; year-pill clicks AND Events/Announcements checkbox toggles fire the animation.
- **Events omni** (`events_list/omni.html`) — tab switches between Overview / Cards / Calendar / Timeline animate the cards in the new panel. Initial localStorage restore is silent.
- **Announcements omni** (`announcements_list/omni.html`) — same treatment for Cards ↔ GSR Summary tab switches; initial hash + localStorage restore is silent.

### Changed — Frontend export bundle covers pages, officers, stories, posts, slug history (format v3)

`/tspro/settings/frontend-export` is now content-complete for everything 1.8.x has added to the public-frontend authoring surface. Bundles bumped to `format_version: 3` and round-trip cleanly through the matching `/tspro/settings/frontend-import` ingest path.

- **Settings prefix selector broadened** — `submission_form_*` and `contact_form_*` columns now ride with the bundle (Forms admin copy / toggles / success messages). Recipient `*_to` columns are explicitly excluded as deployment routing — shipping them would silently re-route mail to the source's recipients on the destination.
- **Pages** — every `Page` row exports with `blocks_json`, `layout_key`, full background config (colour with light/dark/auto modes, image + tile / cover + scale, dynbg key + config JSON), width formatting (`width_mode` / `max_width` / `full_padding_pct`), and per-page hero typography overrides (`heading_color` / `heading_align` / `heading_font` / `subheading_*`). Import replaces by slug so an existing page on the destination is overwritten rather than duplicated.
- **IntergroupOfficer roster** — replaces wholesale on import with **source ids preserved**, so the `intergroup_member` and `officer_roster` page blocks (which store `officer_id` verbatim) keep working after the round-trip.
- **Stories** — `Story` rows including drafts and archives ride along. Author byline, sobriety / story dates, summary, body, featured image, and the `is_featured` flag are all carried.
- **Posts** — events + announcements, drafts + archives included. Pending submissions (`is_pending_review=True`) are skipped — the holding tank is per-deployment workflow state, not content. Source ids are preserved so the matching slug-history rows still resolve to the right entity.
- **Slug history** — `EntitySlugHistory` rows for `entity_type='post'` ride along so renamed posts keep their 301-redirects on the destination. Meeting slug history stays out of the frontend bundle (meetings live in the broader content scope this export deliberately avoids).
- **Asset collection extended** — page `bg_image_filename` + dynbg config JSON, story / post featured images, and embedded references inside page `blocks_json` and story / post markdown bodies are all scanned and bundled into `assets/`.

The whole-site export (`/tspro/settings/export`, the SQLite `VACUUM INTO` + `uploads/` + `zoom.key` archive) was already complete by definition — every new table since 1.8.6 is captured automatically — so no code change there, just verified the export still produces a healthy archive against the live data.

### Added — Library import wizard for bulk multi-file uploads

The library detail page gained an **Import Multiple** button (next to **+ Add File** in both the page header and the Files card foot) that opens a staging modal accepting any number of files at once. Drop them onto the dashed drop-zone or pick them via the inline label-wrapped picker; each file lands in a row with an editable title input pre-filled by the wizard's filename-to-title heuristic, the filetype badge, the original filename, and a per-row remove button. The footer shows a live "*N files ready to import*" count and keeps the **Import** button disabled until at least one file is staged. New backend route `POST /libraries/<slug>/readings/import` (`main.library_import`) consumes parallel `files`/`titles` arrays plus optional `category_ids`, creates one `LibraryItem` per file via `_save_upload` (so sha256 dedup applies — re-uploading identical bytes reuses the existing `MediaItem` row), and re-checks the Intergroup `categories_required` gate so a tampered POST can't bypass it.

- **Title derivation** — `_derive_title_from_filename` (Python) and the matching JS helper both strip the extension, replace `_-.` with spaces, split camelCase boundaries, collapse whitespace, and Title Case. Examples: `meeting_minutes_2024.pdf` → "Meeting Minutes 2024", `BigBook_PersonalStories.pdf` → "Big Book Personal Stories", `step-12-essay.pdf` → "Step 12 Essay". Empty filenames fall back to "Untitled". Server-side derivation is the fallback for any row whose title input was left blank.
- **Title row is nameless in the DOM** — only the live file input is `name="files"`; per-row title `<input type="text">` carries no name. On submit, the JS strips any prior `data-import-title-hidden` carriers and appends fresh hidden `<input name="titles">` elements in the same order as `picker.files`, so Flask's `request.files.getlist("files")` and `request.form.getlist("titles")` line up index-for-index.
- **DataTransfer-based file list** — `picker.files` is the live source of truth for what gets submitted; the wizard mirrors its `staged[]` JS state onto the input via a fresh `DataTransfer` on every add/remove so users can drop a batch, remove a wrong pick, drop more, and submit cleanly.
- **Soft de-dup** — same filename + size in the same wizard session is silently skipped client-side (defensive against double-clicking the picker); content-level dedup happens server-side via the existing sha256 check in `_save_upload`.
- **Modal-close reset** — closing the modal (× button, backdrop click, Cancel) clears the staged list so the next open starts fresh; without this the next session would replay stale `File` handles whose underlying disk content might have changed.

### Added — Library page block: max items + Load More + sort

The Library block gained two new controls in its settings panel: a **Sort items by** dropdown (Custom order · Name A→Z · Name Z→A · Date added newest · Date added oldest) and a **Max items** number input. When `max_items > 0` and the rendered count exceeds it, the renderer marks excess items with `block-library-hidden` and emits a centered pill-shaped **Load more (N more)** button below the items. Clicking it reveals the next batch (`data-lib-block-step` items, defaulting to `max_items`), updates the inline "(N more)" count, and removes itself once nothing's left to show. A single delegated click handler binds once per page (window-flag guard, IIFE) so multiple library blocks on the same page coexist without double-binding.

- **Sort plumbed through `library_block_data`** — accepts a fourth `sort` argument applied AFTER the granular hand-pick filter so curated subsets honour the chosen order. Recognised values: `manual` (default — library position then id), `name-asc`, `name-desc`, `date-desc` (newest first), `date-asc`. Unknown values fall back to manual.
- **Renderer integration** — all three styles (bulleted / list / cards) use Jinja's `loop.index0 >= _max_items` to mark hidden items. The wrapper carries `data-lib-block-max` and `data-lib-block-step` so the Load More handler knows the page step. CSS rule `.block-library .block-library-hidden { display: none !important }` beats the inline grid/flex declarations the wrapper rules emit.
- **Editor defaults preserved** — `sort: 'manual'` and `max_items: 0` are set as defaults, so existing library blocks keep their original look until an admin opts into a different sort or sets a non-zero max.
- **Mobile-aware Load More** — the button styling uses `color-mix(in srgb, var(--brand) 10%, var(--panel-2))` for the hover tint and rides design-token brand colours so it inherits the active theme. The `:active` state translates 1px down for tactile feedback.

### Added — Add to Calendar (.ics) downloads on meetings + events

Visitors can now save any meeting or event to their personal calendar with one click. New endpoints `GET /meetings/<slug>/calendar.ics` and `GET /event/<slug>/calendar.ics` emit RFC-5545 VCALENDAR payloads with proper line-folding (75-octet wrap), text escaping (`\,`, `\;`, `\\`, `\n`), and `Content-Disposition: attachment; filename="<slug>.ics"` so the file saves rather than opens in the browser.

- **Meetings** — one weekly-recurring `VEVENT` per `MeetingSchedule` row, joined by `RRULE:FREQ=WEEKLY;BYDAY=<MO|TU|WE|TH|FR|SA|SU>`. `DTSTART`/`DTEND` are computed from the next occurrence of the schedule's day + start time in the site's configured timezone, then converted to UTC for the serialised value. UID is stable per `(meeting_id, schedule_id)` so each weekly slot is its own calendar entry. `SUMMARY`/`DESCRIPTION`/`LOCATION` carry the meeting name, full body + Zoom join link / ID / passcode + canonical "Details:" URL, and a resolved address (matched through the `Location` table when available, falling back to raw text or `Zoom · <link>` for online-only).
- **Events** — single `VEVENT` (no `RRULE`) sourced from `event_starts_at` / `event_ends_at`. Stored datetimes are tz-naive but represent the site's local wall clock; the helper anchors them to the site timezone before UTC conversion so the wall-clock the admin typed survives DST shifts. Defaults to a 1-hour duration when `event_ends_at` is blank.
- **Buttons live under the schedule / When block** in every detail layout: meetings use `classic.html` / `magazine.html` / `card_stack.html` / `minimal.html`; events use `classic.html` / `minimal.html` / `poster.html` / `timeline.html`. The meetings list card (`_meeting_card.html`) gained a third pill alongside Join Zoom / Get Directions in both the 3-column day-grouped mode and the default directory/weekboard mode. Each link uses Lucide's `calendar-check` icon and the HTML5 `download` attribute so the file lands as `<slug>.ics` instead of opening in-browser.
- New module `app/calendar_export.py` exposes `meeting_to_ics(meeting, site, base_url)` and `event_to_ics(event, site, base_url)`. Both go through helpers `_escape`, `_fold`, `_fmt_utc`, `_next_occurrence` so future calendar exports (announcement series, classes, etc.) can reuse the same primitives.
- `Cache-Control: no-store` on both endpoints so an admin schedule edit propagates to the next download immediately.

### Added — Library page block

New **Library** block in the floating palette renders any Library's items in three configurable styles: **Bulleted** (UL with markers, title-only), **Plain list** (bordered card with hairline-separated rows; title + description excerpt + category chips), **Cards** (CSS Grid with rounded-corner cards, hover lift, optional 16:9 thumbnail strip, title + body excerpt + category chips). Cards mode adds column-count toggle (1/2/3) and gap input.

The block stores `library_id`, `mode` (`'all'` | `'granular'`), `item_ids[]`, `style`, `columns`, `gap`, plus three field toggles (`show_description`, `show_thumbnails`, `show_categories`) and an optional `title` heading. New `library_block_data(library_id, mode, item_ids)` Jinja global resolves to `(library, filtered_items)` at request time so admin edits to the library propagate to every page using it without re-saving. Granular mode exposes a checklist of every item in the chosen library with **Select all** / **Clear** quick actions; switching libraries invalidates the previous picks. Items with `stored_filename` link via `public.public_file`, items with `url` link externally, body-only items render as plain text. `window.tspLibraries` injected on the page-edit screen drives the editor's picker without an AJAX round-trip.

Mobile breakpoint at 720 px collapses the cards grid to a single column regardless of admin's chosen count.

### Added — Intergroup Officer roster + page blocks

New **Settings → Global → Intergroup Officers** section (the "Meeting Locations" tab was renamed **Global** since it's now the catch-all for site-wide rosters and singletons) hosts a repeatable contact table with position / name / phone / email columns. Add/remove rows inline, save persists; blank rows are silently dropped. Storage lives on a new `IntergroupOfficer` model (separate from the legacy `IntergroupAccount` which holds IMAP credentials, so officer roster edits don't churn email-server config).

Two new page blocks consume the roster:

- **Intergroup Member** — references one officer row by id and renders their contact card (position chip + name + phone link + email link) with four `show_*` toggles to gate which fields display. Editor dropdown lists every officer by their position name first, with the personal name in parens for context. Live preview card mirrors the public render. Renderer looks the row up at request time so officer edits propagate without re-saving consuming pages.
- **Officer Roster** — loops every officer into a configurable card grid. 2 or 3 column toggle, configurable gap, same four field toggles applied uniformly. Each card has shadow + rounded corners + hover lift. Mobile collapses to single column.

`intergroup_officers()` and `intergroup_officer(id)` Jinja globals expose the roster to templates; `window.tspIntergroupOfficers` carries the same data into the page editor for instant dropdown / live-preview without AJAX.

### Added — Lottie animation page block with hover playback

New **Lottie** block in the floating palette embeds Bodymovin / Lottie JSON animations. Vendored `lottie-web@5.12.2` lives at `app/static/vendor/lottie/lottie.min.js` (300 KB, self-hosted, no CDN dependency). The block stores `src` (URL or `/pub/<filename>` path), `loop`, `autoplay`, `speed` (0.25–3×), `max_width_pct`, `align`, `bg_color`, `renderer` (`svg` | `canvas`), and `playback` (`auto` | `hover`).

- **Editor settings panel** — file upload (accepts `.json` / `.lottie`) reuses the existing `/tspro/files/upload` endpoint. Live animated preview inside the modal uses lottie-web on-demand-loaded so admins see the actual animation playing while tweaking settings. Width slider, alignment toggle, playback dropdown (Autoplay / Play on hover), Loop checkbox, Autoplay checkbox (auto-hides in hover mode since it's implicit), speed slider, renderer dropdown (SVG sharp / Canvas faster), background-colour input.
- **Hover playback mode** — animation parks at frame 0; on `mouseenter` it plays forward, on `mouseleave` it reverses back to frame 0 with an `enterFrame` watcher that pauses on reaching frame 0 so it doesn't loop in reverse forever. A `click` handler toggles play/reverse for touch devices. CSS adds `cursor: pointer` and a subtle scale on hover to telegraph interactivity.
- **Aspect-ratio detection** — the public init script and editor preview both listen for lottie-web's `DOMLoaded` event, read `anim.animationData.w` / `.h`, and stamp `--lottie-ratio: <w>/<h>` onto the wrapper. The stage's CSS reads this var via `aspect-ratio: var(--lottie-ratio, 1 / 1)` so non-square animations get the right shape instead of being letterboxed inside a forced square.
- **Conditional script include** — `frontend/page.html` only loads `lottie.min.js` and the init script when at least one Lottie block exists on the page (detected server-side via the new `_sections_have_block_type` walker). Pages without Lottie content skip the 300 KB asset entirely.

### Added — Three-panel row primitive in the block palette

Companion to the existing **Two-panel row**: **Three-panel row** mints a 3-column grid container (`grid_columns: "1fr 1fr 1fr"`, `gap: 2rem`) with three inner containers ready to host child pills. The drop handler in `page_structure.js` was generalised to `splitCols = type === 'split' ? 2 : (type === 'split3' ? 3 : 0)` so adding a `split4` later is one ternary branch. Catalog tile uses the `layout-grid` Lucide icon to differentiate visually from the 2-panel `columns` icon.

### Added — Container labels (admin-only) editable from the structure tree

Containers gained a new `data.label` field surfaced exclusively in the page-edit structure card — public renders ignore it. The Settings panel's first group is now a **Label** input ("Optional admin-only name (e.g. 'Officers')"); typing in it shows up immediately in the structure tree row's title.

The structure card now renders the row's label as a normal-cased title (instead of the all-caps "CONTAINER" tag) and a small "container · single column" / "N-column container" subtitle for context. **Inline editing** — the row label area is a transparent `<input type="text">` that admins can click and edit directly without opening the modal; on input, `findContainerPayload(blockId).data.label` updates and `syncStateFromDom()` writes the new value to the hidden form input. Sortable's drag-handle filter excludes the label input so clicking it doesn't kick off a row reorder. The popover/modal flow round-trips: editing the label in the structure card updates the editor modal on next open (via `remountPageBlockEditor`), and editing it in the modal persists back through the standard form save.

### Added — Floating, collapsible block palette

The **Add blocks** palette is no longer a static card pinned at the bottom of the page tree. It floats in the lower-right corner of the page-edit screen as a collapsible FAB → panel:

- **Collapsed** state shows a pill-shaped **+ Add block** button with brand-colour fill, drop shadow, and a hover-lift. Clicking it scales the FAB out and slides the panel up from the same bottom-right anchor with a `cubic-bezier(0.2, 0.8, 0.2, 1)` ease (280 ms scale+translate, 220 ms opacity).
- **Expanded** state hosts the full tile grid in a rounded card with header + close × + drag-instruction copy. Click outside, hit `Escape`, or click × to collapse. Click-outside is suppressed while a tile is mid-drag (with a 100 ms grace window after `dragend` for the synthetic click some browsers fire after a drop) so the panel stays open across drops — admins can drag several blocks before manually collapsing.
- Drag-drop wiring is unchanged: tiles still carry `data-be-block-{type,name}` and the grid still has `data-be-palette` so the existing handlers attach without modification. The panel wrapper has `pointer-events: none` so its empty area doesn't block underlying clicks; children re-enable.

### Added — Page background colour with Light / Dark / Auto modes + design-token palette

Pages gained a **Background colour** section in the Page Settings card sitting between the Dynamic background and Background image sections. Three new columns on the `Page` model (`bg_color`, `bg_color_dark`, `bg_color_dark_mode`) — additive `_migrate_sqlite` entry so existing deployments survive the upgrade. The light value goes on `background-color`; the dark value rides `--tsp-bg-dm` which the existing `html[data-theme="dark"] [style*="--tsp-bg-dm"]` rule swaps in (same pattern containers use).

The dark-mode mode field gates how the dark variant resolves:

- **Same as light** — no `--tsp-bg-dm` emitted (light value applies in both modes).
- **Auto-derive dark variant** — the existing `derive_dark_color()` HLS helper produces a dark-mode-friendly variant from the light hex.
- **Manual** — admin sets `bg_color_dark` explicitly (with auto-derivation as a fallback when the field is left blank).

**Token-aware values** — `bg_color` / `bg_color_dark` accept either a hex literal (`#fef3c7`) OR a design-token reference (`token:color_brand`). Tokens stay live: the renderer emits `var(--fe-color-<key>)` so updating the token under Settings → Design retints every page using it without re-saving. Both inputs have a 🎨 **Tokens** button next to the existing swatch + hex pair; clicking opens a popover (`position: fixed`, anchored under the trigger, viewport-edge-clamped) listing every color token with its label + current resolved hex as a clickable swatch. Selecting a token writes `token:<key>` to the text input and updates the swatch to the resolved hex so the visual preview stays accurate. The `<input type="color">` always shows the resolved hex, even when the stored value is a token reference. Save endpoint validates `token:<key>` against `DESIGN_FIELDS_BY_KEY` so only real color tokens land in storage.

### Added — Token picker on every block-editor color input

The 🎨 token picker is now woven into every color UI in the block editor. New `attachTokenButton(textInput, swatchInput)` helper in `block_editor.js` adds the button to a color cluster and shares a single lazily-built popover (`_ensureTokenPopover` / `_openTokenPopover`) that any picker can trigger. Click-outside / Escape / × all dismiss; toggling the same anchor closes it.

- `colorPair` (used by container bg, border, button bg/hover/text/border, and several misc inputs) — gained the 🎨 button between text and Clear; text input now accepts `token:<key>` without flagging as invalid; swatch always shows the resolved hex (looked up from `window.tspDesignColorTokens`).
- `colorPickerWithDarkMode` (typography color, list card colors, icon block) — same upgrades on both Light and Manual-dark rows.

New `css_color` Jinja filter translates stored color values into CSS-emitable strings: `'#fef3c7'` → `#fef3c7`, `'token:color_brand'` → `var(--fe-color-brand)`, blank → empty string. Applied at every inline-style color emission point in `_blocks.html` and `frontend/page.html` (container bg/dark, container border + dark, container hover-bg / hover-border, list card bg / border / number bg + color, image bg, image caption color, icon color + dark, button bg / hover-bg / text / hover-text / border / hover-border / shadow, typography color + dark, page heading_color + subheading_color). `_norm_color` (page-edit save validator for heading/subheading) also accepts `token:<key>` for any registered color token.

### Added — Card Dark design token

New **Card Dark** color token (`color_card_dark`, default `#1f2937`) under Settings → Design → Colors. Emits as `--fe-color-card-dark` on `<body>` so any block or stylesheet can reference it via `var(--fe-color-card-dark)`. Theme defaults updated on both `classic` and `recovery-blue` themes; `design_css_vars()` includes the new key in its emission tuple.

### Added — Container removal: two-choice safety modal

When deleting a container that holds blocks, the structure tree now opens a custom modal instead of the bare `confirm()` that auto-parked everything to the orphan bin. Two card-style buttons: **Move blocks to "Unplaced blocks"** (neutral styling, current behavior — children survive in the bin) and **Remove everything** (red title + red hover, recursively flags every descendant id into `intentionallyRemovedIds` so the safety net doesn't sweep them back). Cancel / × / backdrop / Escape all dismiss. Empty-container removals stay a one-line `confirm()` (nothing to ferry).

### Added — GUI-friendly grid-column editor

When a container's Display flips to Grid, the Layout panel now exposes a column-count stepper (`[−] N columns [+]`, clamped 1–12), quick-preset chips (`2 equal`, `3 equal`, `4 equal`, `Sidebar + main`, `Main + sidebar`, `1:2`, `2:1` — active preset highlights in brand colour), per-column track selectors with common values (`1fr / 2fr / 3fr / auto / min-content / max-content / 80px–320px / 25–75% / Custom value…`), and a live preview bar where each segment scales to the track's relative weight (1fr → 1, 200px → 2, auto → 1, % → fraction).

An **Edit raw CSS instead** escape hatch flips the panel into a single text field for `calc()`, `minmax()`, `fit-content()`, named lines, etc. Round-tripping: `repeat(N, X)` ↔ N tracks of X; `1fr 2fr 1fr` ↔ three explicit tracks; anything containing `(` auto-flips to advanced mode so we never silently mangle a value. The serializer collapses N identical tracks back to `repeat(N, X)` for cleanliness on save.

### Changed — Settings tab "Meeting Locations" renamed to "Global"

The Settings modal tab now reads **Global** to reflect that it hosts every site-wide roster + singleton (Meeting Locations + the new Intergroup Officers section). The `data-tab="locations"` slug stayed the same so all existing wiring (the iframe loader, the footer admin's "Edit in Settings" deeplinks) keeps working.

### Changed — Page Settings card: Visibility fieldset removed

The Visibility radio fieldset (Draft / Published / Private) was redundant with the status pills at the top of the page-edit screen, which post directly to `/frontend/pages/<id>/status`. The fieldset is gone; a hidden `status` field reflecting the current state preserves visibility on a normal Save round-trip so the form doesn't accidentally drop a published page back to Draft.

### Changed — Container blocks: round-robin distribution + auto-fit / auto-fill detection

The structure-tree builder for grid containers had two issues that the **Officer grid** on `/intergroup` exposed: (1) overflow children (more items than columns) all dumped into the last cell because of the `cells[i % n_cols] if i < n_cols else cells[-1]` clause; (2) `repeat(auto-fit, minmax(260px, 1fr))` parsed as 3 columns by token-count even though the rendered count varies with viewport.

Fix: `_grid_col_count()` now treats any `auto-fit` / `auto-fill` grid as 1 column so the structure tree shows the children as a flat stack (the public render still flows them as a wrapping grid). The distribution loop simplified to `cells[i % n_cols]` for every child, mirroring CSS grid's default `grid-auto-flow: row` — a 3-column grid with 6 items now distributes 2/2/2 across columns instead of 0/0/6. Same auto-fit detection mirrored in `page_structure.js`'s `gridColCount` so client-side re-renders match.

### Changed — Edit modal opens at the top + drops the focused block's own head

`focusBlock` in the page-edit script now resets `modal-body.scrollTop = 0` instead of calling `target.scrollIntoView({ block: 'center' })` — with focus-mode hiding every sibling, centering the lone visible target only nudged the scroll a few pixels for no benefit. In `.is-focus-mode`, the focused block's own `.be-block-head` (drag handle, type label, × remove button) is now `display: none` and its outline / border / padding / background are zeroed out. The settings panels (Label, Layout, Spacing, etc.) start right at the top of the modal body — the modal reads as a clean settings sheet for the clicked block, not a floating draggable card.

### Changed — Grid controls row gap

Added `display: flex; flex-direction: column; gap: 0.5rem;` to `.be-container-grid-controls` so each row inside the grid editor (column count, quick presets, per-track selectors, preview, advanced toggle) sits with 0.5 rem of breathing room.

### Changed — `/intergroup` page: standard containers + admin labels

The seeded `/intergroup` page replicating dccma.com's content was rebuilt to use **only standard Container blocks** instead of section-titled wrappers (the latter weren't editable from the structure card). The whole page lives in one untitled section containing 9 labeled top-level Container blocks — each former section title became:

- the container's admin-only `label` (e.g. **Officers**, **Meeting Resources**) so the structure tree reads at a glance.
- a fully-editable `<h2>` heading block as the container's first child so the public-facing section title is still there.

Inner containers (the meeting card, meeting actions row, officer grid, individual officer cards) all carry their own labels too: "Meeting card", "Meeting actions", "Officer grid", "Officer · Chair", and so on.

### Fixed — Mass-delete container loses nested empty containers to orphan bin

When the user picked **Remove everything** on a container with nested containers + leaf blocks, the leaf ids were flagged but nested-container ids were not — the safety net then "rescued" the empty wrappers into the Unplaced bin. The walk now hits three sources: leaf-pill payloads (`data-block-payload`), every nested `[data-be-row-block-id]` row inside the container being removed, and the parent container's full payload tree from `findContainerPayload`. All descendant ids get flagged before the row is removed so the safety net leaves them alone.

### Fixed — Container Flex → Grid swap blanked the modal

Flipping a container's Display from Flex to Grid in the settings panel called the editor's top-level `render()`, which wiped `sectionsEl.innerHTML` and rebuilt the editor — but the focus-mode CSS hides every `.be-block` that doesn't have `.be-block-focused` (or an ancestor `.be-block-focused-path`). Class assignments live on DOM nodes, not data, so the rebuild dropped focus and the modal went blank.

`render()` now captures the currently focused block's `data-id` before clearing the DOM, then re-applies `.be-block-focused` to the new node and walks up its ancestors to re-stamp `.be-block-focused-path`. The logic mirrors `focusBlock` in `frontend_page_edit.html`. Same fix benefits any other in-place re-render (list item add/remove, section delete, etc.).

### Fixed — Update toast covered by the floating block palette

Bumped `.version-update-banner`'s `z-index` from `400` to `2147483647` (the CSS z-index ceiling — max signed 32-bit int) so it sits above the floating palette (`1000`), modals (`100`), the wp-fetch overlay (`9999`), and anything future code might add. Both elements still anchor to bottom-right; the toast now sits visually on top of the FAB instead of behind it.

### Fixed — Token popover not appearing (off-screen positioning)

The page-bg token popover was opening but landing off-screen because it was `position: absolute` with top/left computed in form-relative coords, while its nearest positioned ancestor was the section (since the section had `position: relative` set). Switched to `position: fixed` with viewport coords from `getBoundingClientRect()`, no offset math. Also added a right-edge clamp so the panel can't slip past the viewport on narrow windows. `z-index: 1100` so it sits above the floating block palette but stays below the update toast.

### Changed — Mega menu builder: "Override size" label clarified

The per-link size-override checkbox in the mega menu builder (`_nav_megalink.html`) was labelled simply **Override size**, which sat ambiguously next to the other size controls (icon size, image size, etc.). Renamed to **Override font size** so it's unmistakably the link-text scale, not anything geometric.

### Changed — Mega menu: external links swap chevron for an external-link glyph

The trailing icon next to each mega menu link now reflects whether the link leaves the site:

- **Internal links** (relative paths like `/meetings`, anchors like `#section`, etc.) keep the existing `chevron-right` glyph.
- **External links** (URL starts with `http://`, `https://`, `mailto:`, or `tel:`) render Lucide's `external-link` icon — the box-with-arrow-exiting-top-right shape — so visitors can tell at a glance which links open something off-site.

Detection is purely template-side via `link.url.startswith(...)` on the four prefixes above; no schema or model change. Same 20px sizing, same `currentColor` stroke, same hover slide. Both megamenu themes (Recovery Blue + Classic) get the swap, and a `--external` modifier class is stamped on the wrapper so future styling can differentiate further if needed.

### Changed — Mega menu chevrons: always visible, real chevron, sized + tinted to match label

Three small changes to the trailing arrow on each mega menu link, applied to both `recovery-blue.html` and `classic.html`:

- **Always visible.** The chevron used to be `opacity: 0` until hover, with a 6px slide-in animation — a "gotcha" affordance that hid the link's clickable nature on first view. Now the chevron sits at full `opacity: 1` at rest, with the slide compressed to a subtle 3px nudge on hover for a touch of motion.
- **Real chevron, not an arrow / glyph.** Recovery Blue was using `icon('arrow-right')` (a straight arrow), Classic was rendering a literal `→` text glyph. Both now use `icon('chevron-right')` — Lucide's actual chevron — so the visual matches the rest of the UI's chevrons (the dynbg-trigger caret, calendar nav, etc.) and renders cleanly at any DPI.
- **20px square + matches text colour.** Both chevron containers now declare `color: inherit` and `opacity: 1` so the SVG's `currentColor` stroke paints in exactly the link label's colour (white-on-blue on Recovery Blue, dark-on-light on Classic, or any per-link override). The icon itself was bumped from 16×16 to 20×20.

### Added — Image block: corner roundness + drop-shadow with mobile-aware scaling

The image block grew two style controls in the BlockEditor and a matching pair of inline-style outputs in every public renderer:

#### BlockEditor controls

- **Corner roundness** — a 0–50px slider live-updates the in-modal preview's `border-radius`. Default of 0 (sharp). The slider's px value is written into the block's `data.border_radius` and surfaced as a CSS custom property (see render-side details below).
- **Drop shadow** — a `<select>` with five presets: **None** / **Subtle** / **Soft** / **Pronounced** / **Dramatic**. Each preset maps to a pre-baked `box-shadow` recipe (e.g. `Soft` → `0 4px 6px rgba(0,0,0,0.08), 0 2px 4px rgba(0,0,0,0.06)`). The preview img inside the modal applies the recipe live so admins see the saved render before clicking Save.
- Both controls slot into the existing image-block form between Alignment and Caption colour, alongside the existing Width / Alignment / Caption fields.

#### Public render

- **Two renderers updated** so the new fields take effect everywhere the image block is used: `_blocks.html` (admin / Zoom Tech surfaces, generic block macro) AND `frontend/page.html` (the page-detail-specific image renderer). The latter is what `/<slug>` pages use; without updating it, settings appeared to save but didn't render — caught when corner roundness on `/marcma` had no visible effect.
- **Inline shadow recipes** are stamped directly on the `<img>` (`box-shadow: ...`) so the shadow tracks the actual visual bounds of the image rather than the surrounding `<figure>`. Recipes match the JS preview's `SHADOW_RECIPES` map exactly so the modal preview equals the live render.

#### Mobile-aware corner-radius scaling

A 32px corner radius reads cleanly on a desktop hero image but looks comically rounded on a 320px-wide phone screen. To get proportional softening without a second admin field, the renderer emits `--img-radius: <n>px` as a CSS custom property (instead of a hardcoded `border-radius` declaration), and `frontend.css` consumes it:

  ```css
  .fe-pp-figure img,
  .block-image img { border-radius: var(--img-radius, 0); }
  @media (max-width: 560px) {
    .fe-pp-figure img,
    .block-image img { border-radius: calc(var(--img-radius, 0) / 2); }
  }
  ```

  So 32px on desktop → 16px on phones, 24px → 12px, 8px → 4px, etc. The 560px breakpoint matches the convention used elsewhere in `frontend.css`.

  The existing `.block-image img` rule in `app.css` (admin / Zoom Tech surfaces) was migrated to `border-radius: var(--img-radius, 6px)` so legacy unedited blocks keep their 6px default while admin-set values override via the inline custom property.

### Fixed — Page editor: orphan × button now actually deletes

Two bugs were stacked on top of each other so that clicking × on an Unplaced-blocks pill did nothing useful — it either popped a blank Edit-layout modal or appeared to delete the block only for it to re-spawn on the next sync.

- **Modal-open click was beating the × handler.** Orphan pills carry `data-open-modal="page-layout-edit-modal"` for the click-to-edit flow. `app.js` binds a per-element bubble-phase click listener on every `[data-open-modal]` element that calls `openModal(...)` unconditionally — without checking for clicks on inner buttons. Clicking × bubbled through that listener BEFORE `page_structure.js`'s document-level remove handler ran, so the editor popped open empty and the confirm dialog appeared on top of it.
  - Fix: bind a click listener directly on every `[data-be-remove-block]` / `[data-be-remove-row]` element. Listeners on the target element fire BEFORE bubble-phase listeners on ancestors, so the parent pill's modal-open listener never sees the click. The handler does `stopImmediatePropagation` + runs the remove logic. A capture-phase document delegate stays as a fallback for dynamically-minted × buttons; a `MutationObserver` picks up new × buttons (palette drops, BlockEditor mutations) so they get the per-button binding too.
- **Safety net was rescuing deliberate deletes.** `syncStateFromDom` snapshots every block id before reconstructing from the DOM and re-stamps any "lost" ids into the Unplaced bin — meant to catch drag-drop reconstruction bugs. It couldn't tell a deliberate × delete apart from a dragged block that fell off the rails, so every orphan delete was undone in the same call: pill removed → safety net sees the id missing → safety net stamps a fresh pill back.
  - Fix: introduced an `intentionallyRemovedIds` set. `handleRemoveBlock` and `handleRemoveRow` register the deleted block's id (plus all descendant ids — a container delete cascades) before calling `syncStateFromDom`. The diff skips any id in the set, then the set is consumed at the end of each sync so future drag-drop bugs still trigger normal rescue behaviour.

### Changed — BlockEditor: deleting a container preserves its children + closes empty focus modal

Two related fixes to the modal-based block editor when removing a block that's the focus of the modal:

- **Container delete dumps children to Unplaced blocks (no refresh required).** The modal's × on a block did `parentBlocks.splice(bi, 1)` and re-rendered. For container blocks holding children in `data.blocks`, those children disappeared with the container — no rescue, no orphan rescue, just gone on save. Now the × handler detects a non-empty container, confirms with the count ("Its X blocks will move to 'Unplaced blocks' so nothing is lost"), splices the container out, and dispatches a `blockremove` CustomEvent carrying the children's payloads on `detail.liftedChildren`. `page_structure.js` listens for the event on `#page-editor-root`, stamps each child as a pill via the existing `makeNodeFromPayload` helper, appends to the orphans zone, removes the `is-empty` class, and re-syncs the hidden field — all without leaving the modal or reloading the page.
- **Empty modal after focused-block delete.** When the admin opened the modal focused on a block then clicked × inside, the block was deleted but the modal stayed open in focus mode showing a blank panel. Added a `blockremove` listener on the modal that checks for the absence of `.be-block-focused` and clicks the modal's `[data-close]` to dismiss it. Non-focused deletes (× on a sibling block while the modal is open in full-editor mode) leave the modal as-is.

### Changed — Pages list: 3-status visibility, sortable columns, multi-row bulk actions

Pages got a real Draft / Published / Private state machine and a backend list that lets admins flip multiple at once. The single-checkbox `is_published` toggle is gone; in its place a three-way visibility model:

- **Draft** — `is_published=False`. Hidden from public — anonymous visitors get 404, signed-in editors / admins can preview by visiting the URL.
- **Published** — `is_published=True`, `is_private=False`. Visible to everyone, listed on the Site Index.
- **Private** — `is_published=True`, `is_private=True`. Only signed-in editors / admins can open the URL — anonymous visitors get the same 404 they'd see for a draft. Hidden from the Site Index and any future public navigation.

#### Schema

- **New `Page.is_private` boolean column** (default `False`) with a `_migrate_sqlite` entry so existing deploys add the column without touching `is_published`. Combined with the existing `is_published` column to encode the three states above.

#### Public gating

- **`frontend.page_detail`** — gate widened: published-and-not-private for anonymous, published-and-anything for signed-in editors. The 404 path is identical for both Draft and Private viewed by anon, so a Private page's existence isn't leaked.
- **`frontend.site_index`** — Pages section now filters `is_published=True, is_private=False` (Site Index never advertises Private pages).

#### Admin: page edit screen

- **Visibility fieldset** replaces the single Published checkbox in `frontend_page_edit.html`. Three-way radio with a one-liner description for each state.
- **Status pill row** sits under the title banner — Draft / Publish / Make Private. Clicking a pill **selects the matching radio** in the page-settings form and dispatches a `change` so the shared save bar lights up "Unsaved changes". No auto-submit, no separate quick-action endpoint round-trip — same form lifecycle as editing any other field. Pills mirror the radio's state live; flipping the radio directly inside the fieldset keeps the pills in sync.
- **Status chip in the title banner** — Draft / Published / Private with the matching `.post-chip-*` colour.

#### Admin: pages list

- **Sortable columns** — Title, URL, Layout, Status, Updated. Click a header to sort; click again to reverse. Default sort is Title ascending. Sort is purely client-side: each `<tr>` carries `data-sort-*` keys the click handler reads, and the tbody re-orders in place. The Updated column carries an epoch-timestamp data attribute for proper numeric ordering.
- **Checkboxes per row + select-all** in the header. Selecting at least one row reveals a bulk-action toolbar above the table.
- **Bulk-action toolbar** — Draft / Publish / Private buttons posting to the new `frontend_pages_bulk` endpoint. Single commit applies the same status flip to every selected row.

#### Endpoints

- **`POST /tspro/frontend/pages/<id>/status`** — single-page quick-action endpoint (kept for direct callers, no longer used by the edit-screen pills since those go through the normal save flow now).
- **`POST /tspro/frontend/pages/bulk`** — multi-row bulk action. Accepts `page_ids[]` + `status`. Unknown ids are silently dropped; unknown statuses flash an error.
- **`frontend_page_save`** — accepts the new `status` field (draft / published / private) with a fallback to the legacy single-checkbox `is_published` + `is_private` form for older callers.
- **`frontend_page_create`** — accepts an initial `status` from the New-page modal (still defaults to `draft` if omitted, matching the existing modal flow).

#### CSS

- **`.post-chip-private`** — purple variant alongside the existing online / draft / announcement / event / warning chips, with a dark-mode parity rule.
- **`.fe-pages-list-card .tbl thead th.sortable`** — cursor + hover background + bidirectional arrow indicators (filled when active, faded when inactive).
- **`.fe-pages-bulk-bar`** — brand-tinted toolbar that animates in via the `[hidden]` attribute toggle, hosting the count + action buttons.
- **`.fe-page-status-fieldset`** + **`.fe-page-edit-status-actions`** — the edit-screen visibility fieldset and its companion pill row.

### Added — Site Index frontend template (`/siteindex`)

A new auto-populated table of contents page that lists every public surface on the site — pages, meetings, events, announcements, stories, library items — picked up automatically as content is added. Two layouts plus the same Customize machinery (Background / Fonts / Sizes / dynbg + overlays + custom colours + randomize) every other template gets.

#### Public render

- **`/siteindex`** (route lives in `app/frontend.py`) — gated by the `frontend_site_index_enabled` toggle so the URL 404s until an admin publishes it. Originally shipped at `/site-index`; renamed to `/siteindex` to match the existing flat-slug convention (`/submissionform`, `/printlist`, etc.).
- **Two layouts under `app/templates/frontend/site_index/`**:
  - **Grouped** — sections by content type with an eyebrow heading + count chip per group. Items inside each group sort alphabetically.
  - **Alphabet** — single A–Z list flattened across all kinds, each row tagged with a brand-tinted kind chip so admins still see what they're looking at without needing the group structure.
- **`_site_index_groups(site)` helper** — pulls from `Page` (published, non-private), `Meeting` (active), `Post` (published, non-archived events / announcements), `Story` (non-draft, non-archived), `Library` + `LibraryItem` (public-visible). Each item carries `{title, url, kind, subtitle, date}` so layouts can render flexibly.
- **Sections group at the top** — the Grouped layout's first section lists the top-level template pages: Home, Meetings, Events, Announcements, Stories, Library, Print list. Each entry is gated by its respective feature flag (events / announcements respect `posts_enabled`; stories respects `stories_enabled`) so the index never points at a 404.

#### Schema

- **13 new `SiteSetting` columns** with `_migrate_sqlite` entries: `frontend_site_index_enabled`, `_template`, `_heading`, `_subheading`, `_sort_mode`, six `_show_*` per-section toggles (pages / meetings / events / announcements / stories / library), `_bg_dynamic_key`, `_bg_dynbg_config_json`. Per-template style overrides reuse the existing `frontend_template_settings_json` JSON column keyed by `(kind, key)` — same shape every other template uses, no per-section column explosion.
- **`siteindex` reserved slug** — added to `frontend_page_create` and `frontend_page_save` slug-uniqueness sets so admins can't claim it as a Page slug and shadow the index route.

#### Admin

- **New section on `/tspro/frontend/templates`** — card grid for the two variants, the standard `tpl_customize_panel` (Background / Fonts / Sizes), heading / subheading inputs, sort-order radio (Grouped / A–Z), six per-section visibility toggles, and the Publish toggle that gates the public route. Posts to a new `frontend_site_index_template_save` endpoint. Bonus cleanup: removed a stray duplicate `if`/dead `from .frontend import _post_in_archive` line in `_site_index_groups()`.
- **`site_index` added to `_TEMPLATE_KINDS`** + the `catalog_map` in `frontend_template_settings_save` so per-template settings round-trip through the same dispatch table as every other kind.

#### CSS

- **`.fe-site-index*` classes in `frontend.css`** — page heading + blurb, group eyebrow + count chip, row pill recipe (brand-tinted hover background, arrow that translates on hover, `:focus-visible` outline), kind chip on the alphabet variant matching the meeting-card schedule pill recipe, dark-mode parity tweaks.
- **`.fe-tplgrid-thumb-site-index-*` classes in `app.css`** — picker thumbs for the two layouts (eyebrow bars + row stripes for grouped, centered title + flat row stack for alphabet).

### Changed — Templates admin: uniform Customize panel on every template card

Every template card on `/tspro/frontend/templates` now exposes the same Background / Fonts / Sizes 3-column Customize dropdown — no matter the section. Previously only Meeting / Event detail (which used the `tpl_section` macro) had this panel; every other section had its own bespoke controls and admins had to hunt for settings that were present on one card but missing on another.

#### Reusable customize-panel macro

- **Extracted `tpl_customize_panel(kind, active_key, settings, name, scope_label)`** from the existing `tpl_section` macro. Drops in below any section's style cards. Background fieldset always carries both an override-page-background-colour toggle AND the dynamic-background trigger; Fonts has heading + body font selects; Sizes has heading + body size sliders with override toggles.
- **Open by default** — `<details>` element now ships with the `open` attribute unconditionally, replacing the conditional `{% if settings.bg or … %}open{% endif %}` that previously expanded only when the section already had saved overrides. Admins land on the page with all panels visible so they don't have to discover the toggle.
- **`Customize ""` empty-quotes bug fixed** — `_active_name = ''` from `{% set %}` inside `{% for %}` (Jinja loop scope doesn't leak) replaced with `templates | selectattr('key', 'equalto', active_key) | list | first` which actually returns a value the surrounding template can read. Summary heading now renders e.g. `Customize Sidebar` instead of `Customize ""`.
- **Sections alphabetical** — both the cards within each section AND the section blocks themselves now sort alphabetically. The `frontend_templates` route wraps every catalog in a `_by_name()` sort before rendering; `tpl_customize_panel` is rendered the same way on every card so the on-page experience reads as a single shape.

#### List-section form split

Each list section's single form (cards + per-section settings + one Save button) is split into:

  - **Form 1** — cards-only with a `Save layout` button.
  - **Customize panel** — own form posting to `frontend_template_settings_save`.
  - **Form 2** — page-heading copy + container width + pro-tips + dynbg / per-section settings + `Save Section settings` button.

Both forms post to the same per-section URL. Each save handler was refactored to use field-presence checks (`if "<field>" in request.form:`) so a layout-only POST doesn't clobber the heading / subheading / max_width / padding / dynbg fields and vice versa. Refactor applied to: announcements list, events list, stories list, meetings list, story detail, literature library. Printlist (no card variants) gets the customize panel directly under the section heading; Contact us gets it between its single "Split — intro + form" card and the existing PIC-toggle form.

#### Schema + dispatch additions

- **`_TEMPLATE_KINDS` extended** to all ten kinds (`meeting / event / story / meetings_list / events_list / announcements_list / stories_list / literature_library / printlist / contact`). Single dispatch table in `frontend_template_settings_save` maps each kind to its catalog (or one-key sentinel `default` / `split` for the single-rendering sections).
- **No new columns** — every section reuses the existing `frontend_template_settings_json` JSON column, keyed by `(kind, key)`.
- **`template_settings()` pass-through** — earlier the function silently dropped every dynbg-related leaf key (`bg_dynamic_key`, `bg_dynbg_overlay`, `bg_dynbg_colors`, `bg_dynbg_overlay_scope/size/intensity`, `bg_dynbg_randomize_colors/positions`, `bg_dynbg_animate`), copying only `bg / heading_font / body_font / heading_size / body_size` out of the leaf — so saves succeeded but the customize panel re-opened with `Choose…` as if nothing was persisted. Fixed by passing every dynbg key through alongside the existing five.

#### Standalone dynbg fieldsets removed

Each list section's redundant standalone "Dynamic background" fieldset was stripped — the customize panel's Background column owns the dynbg picker now. Each list shell template was updated to read dynbg from the per-template settings JSON first (`template_settings(site, kind, key).get('bg_dynamic_key')`) and fall back to the flat-field columns for back-compat with installs that already saved through the old standalone control.

#### Render-side wiring for entity-detail templates

- **`tpl_dynbg_config` plumbed through every entity-detail render call** in `app/frontend.py` — meeting, event, story, archive event, archive announcement. Each route now builds a complete dict (`overlay`, `colors`, `overlay_scope`, `overlay_size`, `overlay_intensity`, `randomize_colors`, `randomize_positions`, `animate`) from the per-template settings leaf and passes it to the partial.
- **13 entity-detail partials updated** (4 meeting + 4 event + 5 story) — switched from a hand-built `{overlay, colors}` dict to `tpl_dynbg_config`, and the inline-CSS-vars stamp now goes through `dynbg_resolve_colors(...)` + `dynbg_resolve_positions(...)` so the randomize flags actually take effect per-render. Two consecutive reloads of the same meeting / event / story page now produce different `--fe-dynbg-c1` and `--fe-dynbg-blob-a-top` values when randomize is on.

#### `_dynbg_picker.html` pseudo-cfg fix

The customize-panel call site previously built `_tpl_pseudo_cfg = {'overlay': …, 'colors': …}` and passed it to the dynbg trigger. Every other dimension (randomize_colors, randomize_positions, scope, noise_size, noise_intensity, animate) was missing from the pseudo-cfg, so opening the modal showed those controls in their default state even when persisted in JSON, and Save would clobber them with the empty defaults. Fixed by carrying every dimension `template_settings()` exposes.

### Changed — Meetings-list cards: dark-mode dimmed background + uniform description colour

- **`.fe-mlist-card` had no dark-mode override** — kept its default `background: #ffffff` declaration and the cards rendered as either glaring white tiles or, when overridden upstream, fully transparent rectangles against the dark page. Added an explicit dark-mode rule with `background: rgba(5, 8, 15, 0.85)` (a few stops *below* the page bg so each card reads as a sunken/dimmed tile rather than a raised lighter one) plus matching `border-color: #1f2a44`. The 85% alpha lets any page-level dynamic background paint subtly through the cards instead of them reading as fully opaque blocks.
- **Description text matches title** — the meeting-card description renders with `<p class="fe-mlist-card-desc muted">`, and the global `.muted` utility paints text in `var(--muted)` (a dim grey). Result: title was bright, description faded out — a visual mismatch within the same card. Forced `.fe-mlist-card-desc` (incl. `.muted` variant) to `color: inherit` in dark mode so description copy reads at the same weight as the title.

### Added — Dynbg modal: overlays, custom colours, per-render randomize, noise tunables

A second pass on the dynamic-backgrounds primitive that promoted the inline picker to a popup modal and grew three new dimensions: a separate texture overlay layer, custom-colour overrides per surface, and per-render randomization for both colours and positions.

#### Modal-popup picker (replaces the inline grid)

- **One global modal in `templates/base.html`** (`#dynbg-picker-modal`) lives at body root on every admin page. The trigger macro emits a hidden `<input>` + a button; clicking the button opens the modal pre-populated with the trigger's saved state. Save writes the selection back via `change` events on the hidden inputs; Clear all wipes every dimension at once.
- **Tabs inside the modal** — `Background` / `Overlay` / `Colours`. Each tab is its own selection state; Save commits all three at once.
- **`dynbg_trigger(...)` macro in `templates/_dynbg_picker.html`** — drop-in form control for any admin form. Renders a hidden input + a button with the current preset's name + a small live thumbnail preview. The button's `data-dynbg-*` attributes carry every dimension's current value so the modal reads + writes them on open / save.
- **Lazy DOM lookup in the JS handler** — modal markup lives near the bottom of `<body>`, AFTER the `<script src="app.js">` tag, so caching DOM references at script-load time would resolve to null. Every reference is re-fetched inside the handlers so the IIFE is order-independent and survives templates moving the markup around.
- **Delegated trigger handler** so triggers added later in the page lifecycle (e.g. by the block editor when an admin opens a container's edit panel) pair up automatically.

#### Overlay layer

- **New `OVERLAYS` catalog in `app/dynbg.py`** — six presets at launch: `noise-grain` (the Hyprlab sandpaper recipe — SVG fractal-noise data-URL at 3% opacity, tiled), `scanlines` (2px horizontal stripes at 1.5% alpha), `linen` (two-direction stripe weave), `vignette` (radial darken from corners), `crosshatch` (diagonal stripe pair), `dot-weave` (tiny halftone lattice). Each has dark-mode parity and respects `prefers-reduced-motion`.
- **Render partial `templates/frontend/_dynbg_overlay.html`** — sister to the base `_dynbg.html`. Emits a `<div class="fe-dynbg-overlay fe-dynbg-overlay-<key>">` whose CSS rules paint the texture above the base dynbg AND above page content (`pointer-events: none`, `z-index: 10`). Compose with any base background or stand on their own.
- **Apply helper `templates/frontend/_dynbg_apply.html`** — single include any host can drop in to render base dynbg + overlay together. Reads the saved JSON config and threads overlay key / scope / noise size / intensity through the partials.
- **Stamping at the host** — every dynbg-using surface decodes the stored config, calls `dynbg_resolve_colors(cfg)` + `dynbg_resolve_positions(cfg, key)` to get the per-render CSS-vars string, and concatenates into the host element's inline `style="..."` so colours + positions ride alongside the existing base styles.

#### Scope toggle (per overlay)

- **`overlay_scope` config field** with two values: `all` (default — texture rides over backgrounds AND content, the Hyprlab feel) and `bg` (texture sits beneath cards / typography). The latter applies the `.fe-dynbg-overlay--bg-only` modifier which drops the overlay's `z-index` from 10 to 0 so the host's content (forced to `z-index: 1` by the host's `:where` rule) paints on top.
- **Modal UI** — radio pair under the Overlay tab → Scope fieldset.

#### Noise-grain knobs

- **Two admin-tunable parameters** for the noise-grain overlay: `overlay_size` (drives `feTurbulence baseFrequency`, range `0.1`–`2.0`, default `0.9`; lower = coarser film grain, higher = ultra-fine sand) and `overlay_intensity` (drives the SVG rect's `opacity`, range `0.005`–`0.5`, default `0.03`).
- **Server-side data-URL generation** — `dynbg.noise_grain_data_url(size, intensity)` bakes the chosen values directly into the SVG's `feTurbulence baseFrequency` and rect `opacity` attributes (the SVG can't read CSS variables — those parameters must be literal at parse time). The partial stamps the URL inline as `style="background-image: url('...')"` only when the values differ from the defaults; otherwise the static CSS class default takes over.
- **URL-encoded apostrophes (`%27`)** inside the SVG so they don't conflict with the surrounding `url('...')` wrapper after HTML decoding. Without this, the inner `'` from e.g. `viewBox='0 0 256 256'` would close the `url()` string early and the browser would discard the rest as invalid CSS — a previous regression where any custom-baked URL silently rendered as broken CSS (no noise visible).
- **Modal UI** — two range sliders + a "Reset to default" button, visible only when the noise-grain card is the active overlay.

#### Custom colours (3 slots per surface)

- **Up to three custom hexes** per surface override the brand-token colours each base preset uses. Each preset's CSS now defines `--_db-c1 / c2 / c3` shadow vars that resolve through `--fe-dynbg-c1 / c2 / c3` first (set by the host's inline-stamped style) and fall back to the brand accent / hand-tuned secondary mixes.
- **Modal UI** — Colours tab with three colour-picker rows (paired `<input type=color>` + hex text input + per-slot Clear button). Empty slots fall through to the brand default; filled slots take over instantly via the CSS-vars stamp on the host.
- **Server-side gating** via `dynbg.normalize_color()` (3/4/6/8-digit hex regex) so a tampered POST can't inject arbitrary CSS through the inline-style channel.

#### Two independent randomize toggles

- **`randomize_colors`** — when on, the saved colour slots are ignored and `dynbg.random_colors(3)` generates a fresh brand-friendly palette per render (HSL with random hue + capped medium saturation / lightness so the palette stays brand-friendly: no muddy browns, no eye-searing neons). Same surface re-tints on every visit.
- **`randomize_positions`** — when on, `dynbg.random_positions(key)` returns a dict of CSS-variable → value pairs that randomise the position-shaped properties of the active preset, stamped onto the host's inline style. Per-preset randomisation:
  - `aurora-blobs`: each blob's top / left / bottom / right corner anchor + size (220–460px)
  - `mesh-gradient`: each layer's conic origin (x / y) + starting angle
  - `aurora-bands`: each band's sweep angle (40–160°)
  - `spotlight`: each spot's corner anchor + width / height (50–100%)
  - Other presets (dotted-grid, diagonal-lines, noise-paper, starfield) ignore this flag — they have nothing positional to move.
- **CSS retrofit for the four randomization-supporting presets** — every position-shaped value reads through a `var(--fe-dynbg-...)` chain with the original hand-tuned value as the fallback, so when randomize-positions is off the surfaces look exactly as before.
- **Backwards-compat** — the legacy single `randomize` field maps to both flags during decode; `encode_config(... randomize=True)` still works for any older callers.
- **Modal UI** — Colours tab → Randomize on every page load fieldset, two checkboxes (Colours / Positions) that work independently.

#### Wired into every existing dynbg surface

The picker macro now carries nine hidden inputs (base key + overlay + 3 colours + scope + noise size + noise intensity + randomize_colors + randomize_positions). Every save handler routes them through the new `_dynbg_config_from_form(form, config_field)` helper which encodes them as a single JSON blob into the matching `<surface>_bg_dynbg_config_json` column.

- **Schema additions** — Page + 8 SiteSetting columns (`bg_dynbg_config_json` + `frontend_<surface>_bg_dynbg_config_json` × 8). All auto-migrate via `_migrate_sqlite`.
- **Per-template settings JSON (Meeting / Event detail)** absorbs the same dimensions as additional keys (`bg_dynbg_overlay`, `bg_dynbg_colors`, `bg_dynbg_overlay_scope`, `bg_dynbg_overlay_size`, `bg_dynbg_overlay_intensity`, `bg_dynbg_randomize_colors`, `bg_dynbg_randomize_positions`).
- **Container blocks (block editor)** — JS `dynbgTrigger({key, overlay, colors, scope, noiseSize, noiseIntensity, randomizeColors, randomizePositions, onChange})` builds nine hidden inputs dynamically, consolidates their `change` events into a single onChange callback (microtask drain — the editor only re-serialises once per modal save, not nine times), and round-trips every dimension into the block's data dict. Public-side `_blocks.html` and `frontend/page.html`'s `pp_block` macro stamp the colour + position vars onto the container's inline `style` and include the apply partial.
- **Layout-template normalizer (`_normalize_blocks`)** preserves all the new container fields through saves so a layout-template ship can carry pre-textured containers without losing the picks.

#### Bug fixes uncovered along the way

- **Modal not opening** — fixed `if (!modal) return` early-bail by switching to lazy DOM lookups; the script-load-time `getElementById` was returning null because the modal markup is in `<body>` after the script tag.
- **Overlay not saving** — call sites of `dynbg_trigger(...)` weren't passing `config_field`, so the hidden inputs were named `bg_dynbg_config_json__overlay` (the macro default) but each save handler was reading `frontend_<surface>_bg_dynbg_config_json__overlay`. Picker-macro call sites updated to thread the matching field name through.
- **Trigger button reverts to "Choose…" after save** — `{% set _entry = ... %}` inside a `{% for %}` loop doesn't leak outside the loop scope. Switched to `dynbg_catalog() | selectattr('key', 'equalto', current) | list | first` which returns a value the surrounding template can read.
- **Internal-server-error on dashboard load** — modal's overlay-card thumbnails included `_dynbg_overlay.html` without the new size / intensity / scope kwargs, and `is not none` tripped Jinja's StrictUndefined. Defaulted all three optional kwargs at the top of the partial via `|default(none, true)`.
- **Page-level dynbg invisible behind opaque section bgs** — `.fe-mlist { background: var(--fe-panel-soft); }` was painting on top of the dynbg. Added a CSS rule that forces the immediate child sections of `.fe-page-dynbg-host.fe-dynbg-host` to `background: transparent` so the dynbg shows through.

### Changed — Templates admin: alphabetical card + section ordering

- **Cards inside each section sort alphabetically by display name** — `frontend_templates` route wraps every catalog (Meeting / Event / Stories list / Stories detail / Events list / Meetings list / etc.) in `sorted(catalog, key=lambda t: (t.get("name") or "").lower())` before passing them into the template. The sort is admin-page-local; the underlying `*_TEMPLATES` lists keep their declared order so other call sites (lookups by key, "first available template" fallbacks) stay deterministic.
- **Section blocks themselves sort alphabetically by heading** — physically reordered the `<section>` blocks in `templates/frontend_templates.html` so admins now see Announcements / Events detail → Announcements list → Contact us → Events list → Literature Library → Meeting detail → Meetings list → Printlist → Stories list → Story detail. Previously Stories list / Story detail interrupted the alphabetical run between Announcements list and Events list.

### Added — Dynamic backgrounds library

A new visual primitive: a catalog of CSS-driven, optionally-animated backdrops that any frontend surface can opt into alongside its existing solid-colour / gradient / image options. Eight presets ship today; adding a ninth is one Python dict entry plus one CSS rule and every picker on the site lights it up automatically.

#### Catalog + render primitive

- **`app/dynbg.py`** — single source of truth for the catalog. Each entry is `{key, name, description}`. Helpers: `by_key(key)` for lookup, `normalize(key)` to coerce a possibly-tampered POST value to a known key or `None` (every server-side save path routes user input through this gate). Eight presets at launch: `aurora-blobs` (the original contact-page backdrop), `mesh-gradient`, `aurora-bands`, `starfield`, `dotted-grid`, `diagonal-lines`, `noise-paper`, `spotlight`.
- **`templates/frontend/_dynbg.html`** — render partial. Caller passes `dynbg_key` (via `with` block or render-context) and the partial emits a `<div class="fe-dynbg fe-dynbg-<key>" aria-hidden="true">` with the right inner spans / SVG nodes for that recipe. Unknown / blank keys produce no output, so consumers can include the partial unguarded.
- **CSS recipes in `static/css/frontend.css`** — every preset uses brand-design tokens (`--fe-accent`, `--fe-color-bg`, `--fe-color-surface`) so the same key produces a brand-coloured backdrop on every install. Animations honour `prefers-reduced-motion: reduce` globally. Each preset has explicit dark-mode rules (`html[data-theme="dark"]` + `body.fe-frontend-force-dark` selector pair) so the backdrop stays legible when the visitor flips the theme toggle.
- **`fe-dynbg-host` host class** — small CSS helper that gives a host element `position: relative; isolation: isolate;` plus promotes its non-dynbg children to `z-index: 1` so the dynbg paints under content. Consumers add this class alongside an `.fe-dynbg` child to host a dynamic backdrop without rewriting their existing stacking context.
- **Catalog as Jinja global** — `dynbg_catalog()` registered in `app/__init__.py::create_app` so any template can enumerate the available presets without importing Python.

#### Modal-popup admin picker (shared across every surface)

- **One global modal in `templates/base.html`** — `#dynbg-picker-modal` lives at body root on every admin page. It carries the full preset grid (rendered via the same `_dynbg.html` partial as the public site, so the thumbnails are live previews of what the visitor will see) plus Save / Clear / Cancel buttons.
- **`dynbg_trigger(field_name, current, button_id)` macro** in `templates/_dynbg_picker.html` — drop-in form control that any admin form uses to add a "Pick a dynamic background" affordance. Renders a hidden `<input>` (so a normal form POST submits the key) plus a button that opens the global modal pre-selected to the trigger's current value. Save writes back via `change` event on the hidden input + bubbles to listeners.
- **Delegated trigger handler in `static/js/app.js`** — clicks on `[data-dynbg-trigger]` are caught at the document level so triggers added later in the page lifecycle (e.g. by the block editor when an admin opens a container's edit panel) pair up automatically. One trigger is "active" at a time; the modal stashes a reference on open and consumes it on Save / Clear / Cancel.
- **Trigger button styling in `static/css/app.css`** — small thumbnail tile + display name + chevron, matches the rest of the admin's row-style controls. Hover lift + focus-visible outline.

#### Surfaces wired up

Every surface where a frontend background is definable now exposes the picker. Plumbing pattern is consistent across surfaces: column / JSON field on the model, `dynbg_trigger(...)` macro in the admin form, `fe-dynbg-host` + `_dynbg.html` include in the public render.

- **Pages (`/<slug>`)** — `Page.bg_dynamic_key` column added (auto-migrates via `_migrate_sqlite`). Saved by `frontend_page_save` (validated through `dynbg.normalize`). Picker rendered in the page-edit form's Background section. `frontend/page.html` adds `fe-dynbg-host` to the article wrapper and includes the partial when a key is set.
- **Hero (Homepage admin)** — `SiteSetting.frontend_hero_bg_dynamic_key` column. New `dynamic` mode added to `frontend_hero_bg_style` (joins the existing `frosty / solid / gradient / image / sinewave / video` set). Picker in a new "Dynamic" panel under Background → Style. Rendered in `frontend/_hero.html` when the active style is `dynamic`.
- **Container blocks (block editor)** — JS helper `dynbgTrigger(currentKey, onChange)` added to `static/js/block_editor.js` that builds a trigger button + hidden input dynamically inside the container's "Background & border" panel. `bg_dynamic_key` round-trips through `blocks_json` (Page block storage preserves arbitrary keys, no whitelist needed). Rendered by both `_blocks.html`'s `render_block` macro (for zoom-tech / shared block contexts) and `frontend/page.html`'s `pp_block` macro (for content pages) so the dynbg appears wherever containers paint.
- **Per-template customize panels (Templates admin)** — `bg_dynamic_key` stored alongside the existing per-template `bg` colour override inside `SiteSetting.frontend_template_settings_json`. Picker added to the customize panel's Background fieldset for every template kind (meeting / event / story). `tpl_dynbg_key` plumbed through every `render_template(...)` call site in `app/frontend.py`; each entity-detail partial adds `fe-dynbg-host` to its root `<section>` and includes the partial: 4 meeting templates (`classic`, `card_stack`, `magazine`, `minimal`), 4 event templates (`classic`, `poster`, `timeline`, `minimal`), 5 story templates (`anthology`, `journal`, `letter`, `magazine`, `paper`).
- **Contact page** — refactored to consume the same primitive from the start. Replaced ~50 lines of bespoke `.fe-contact-bg` / `.fe-contact-blob` CSS with `fe-dynbg-host` + `aurora-blobs` include. Proves the abstraction by deleting all the duplicated blob CSS.

### Added — Contact Us page (frontend) + Contact Form admin

A complete public `/contact` flow: visitor-facing page with a Cloudflare-Turnstile-protected form, server-side validation + email notification, and an admin inbox for the persisted submissions.

#### Public surface

- **`/contact` route in `app/frontend.py`** — gated on `SiteSetting.contact_form_enabled` (404s when off). Reuses the existing site-wide Turnstile config; no separate keys needed.
- **`/contact/submit` route** — validates required fields, runs the Turnstile check, persists a `ContactSubmission` row, and sends the message to the configured recipient. Recipient resolution falls through `contact_form_to` → `pic_email` → `access_request_to` so an install with only the dashboard PIC email set still routes mail somewhere sensible.
- **`Reply-To` header set to the visitor's email** — admins reply to the notification from their inbox and the reply goes straight to the form submitter without copy-pasting addresses. Implemented via `_send_with_reply_to()` (lightweight twin of `mail.send_mail` that supports custom Reply-To); falls back to `send_mail()` on transport error so a customised mail layer doesn't lose the email path.
- **Honeypot field** — hidden `name="website"` input. Non-empty submission silently redirects with the success flash (so bots can't tell their submission was rejected) and skips both the DB write and the email.
- **`templates/frontend/contact.html`** — two-column hero on desktop (eyebrow + heading + Markdown intro + auto-populated PIC contact channels on the left, glassy form card on the right). Single column on mobile. Reuses the `.fe-submission-form` field chrome so inputs stay visually consistent with `/submissionform`. Per-channel PIC visibility toggles let admins surface email-only / phone-only combinations without clearing the dashboard PIC fields they still want elsewhere in TS Pro admin.

#### Schema + migrations

- **`ContactSubmission` model** — `name`, `email`, `phone`, `subject`, `message`, `ip_address`, `is_read`, `is_archived`, `archived_at`, `email_sent`, `email_error`, `created_at`. Mirrors `AccessRequest`'s read/archive pattern so the admin UX feels familiar.
- **New `SiteSetting` columns** — `contact_form_enabled`, `contact_form_to`, `contact_form_heading`, `contact_form_subheading`, `contact_form_intro`, `contact_form_success_message`, `contact_form_submit_label`, `contact_form_subject_required`, `contact_form_show_phone`, plus three granular PIC visibility toggles (`contact_form_show_pic_name` / `_email` / `_phone`). All auto-migrate via `_migrate_sqlite`.
- **`/contact` added to the page-creation reserved-slug set** so an admin-authored Page can't shadow the public route.

#### Admin

- **Sidebar entry** — `Contact Form` under the Admin section (admin-only). Live unread count badge that mirrors the dashboard widget.
- **`/tspro/contact-form`** — Active / Archived tabs (matches Access Requests UX). Each row shows the message inline with mailto/tel links, email-delivery status badge, and Mark read/unread / Archive / Restore / Delete actions. Unread rows highlight with a brand-blue left edge.
- **Forms admin integration** — Contact Form registered in `app/forms_registry.py`. Settings page at `/tspro/frontend/forms/contact` (lives under Web Frontend → Forms alongside the existing Submission Form). Page heading / subheading / Markdown intro and granular PIC toggles moved to the Templates admin's Contact-us section so form mechanics (recipient, fields, success message, bot protection) and look-and-feel (page copy, PIC panel) live on their respective surfaces.

### Added — Sidebar unread badge + Contact Form dashboard widget

- **Live unread count in the global context-processor** — `unread_contact_count` computed once per request alongside `pending_access_count`. Sidebar badge in `_sidebar_nav.html` mirrors the Access Requests pattern (warn-tinted bubble with the count).
- **Dashboard widget `contact-form`** — list of up to 6 unread submissions with the `dash_show_contact_form` per-user toggle (default on). Quiet "No unread messages — inbox is clear" empty state when the inbox is empty; warn-tinted count badge in the heading when there's something to read.
- **`User.dash_show_contact_form` column** added (auto-migrates). `DASHBOARD_WIDGET_KEYS` extended to include the new key so drag-reorder honours it.

### Changed — Standardised dashboard widget chrome

- **New `templates/_dash_widget.html` macro** — single source of truth for the draggable card / `card-head` / "View all →" recipe used by every list-style dashboard widget. Caller does `{% call dash_widget(key='foo', title='Foo', view_all_url=…, badge_count=count) %} <ul class="list">…</ul> {% endcall %}` and the wrapper chrome is identical to every other widget. Optional kwargs: `view_all_label`, `badge_count` (warn-tinted nav-badge in the heading), `badge_title` (tooltip), `wide` (full-row variant).
- **Five widgets retrofitted** to use the macro: `meetings`, `libraries`, `files`, `deletions`, and the new `contact-form`. Three structurally-bespoke widgets (`server-metrics` 2-column panel, `currently-online` external partial, `access-requests` 2-block grid) deliberately stay on their own layouts; the macro doc-comment notes when to opt out.
- **Visual standardisation prevents future drift** — adding a new list-style widget now picks up the canonical chrome by construction. The contact-form widget originally invented its own bespoke `.contact-form-card` / `.contact-form-card-alert` classes; that CSS was deleted in favour of the macro so every widget reads as part of the same family at rest.

### Changed — Stories detail polish

- **Summary stripped from every detail template** — `paper`, `letter`, `journal`, `anthology`, and `magazine` no longer render `story.summary`. The summary stays scoped to list templates as the at-a-glance excerpt; detail pages now read title → byline → body without a redundant deck paragraph repeating what the body's first line already says.

#### Magazine detail — full restructure

- **Smooth hero gradient** — the previous bottom-anchored overlay panel left a visible seam where the gradient met the untouched image. Replaced it with a separate `<span class="fe-story-mag-hero-shade">` covering the *entire* hero with a multi-stop ramp (`rgba(0,0,0,0)` at 0–35% → `.15` at 55% → `.55` at 80% → `.85` at 100%). The upper image area is now genuinely transparent and the fade into dark is continuous rather than stepped.
- **Sidebar removed** — dropped `.fe-story-mag-aside` entirely. Body is a single 720px column for an editorial-magazine reading flow rather than a marketing-card layout. The author bio (when set) renders as an inline brand-blue-bordered `<aside>` near the bottom of the article.
- **"All stories" link moved into the body** — out of the hero overlay (where it sat on top of the photo) and into the top of `.fe-story-mag-room` styled in page text color. Reads as part of the article chrome, not overlaid signage.
- **Byline + published date moved into the hero** — under the title in `.fe-story-mag-hero-meta` (e.g. "By Joe S. · March 1, 2025"), with a subtle `text-shadow` so it stays legible over any featured image. The body's old meta-bar now only carries "Clean since" when present.
- **Hero image upgraded to thumb=1080** — uses the new thumbnail pipeline at the highest allowed size, so even the hero-bleed image is content-cached rather than the multi-MB original.

#### Stories list magazine

- **"Stories of recovery" eyebrow removed** from the page header — title stands on its own.
- **Hero card eyebrow** — `Now reading` → `Latest` for non-featured top stories. `Featured story` is still used when the row's `is_featured` is set.

### Added — Server-side thumbnail pipeline for story featured images

Pages that show story featured images in lists (admin stories table, public `paper-stack` / `manuscript` / `broadsheet` / `magazine` layouts) used to load the multi-MB hero original on every reload. Wired up a lazy-generation thumbnail pipeline so list views fetch fitted-into-`<size>x<size>` JPEGs / PNGs / WebPs instead.

#### `app/thumbnails.py`

- **`ensure_thumb(filename, size)`** — lazy-generates a thumbnail next to the source file in `UPLOAD_FOLDER` (filename convention: `<base>_thumb_<size>.<ext>`) and returns its path. Subsequent calls hit the cached file. Allowlisted sizes: `(120, 240, 400, 720, 1080)` so abusive query strings can't fill the disk with arbitrary sizes.
- **Pillow integration** — honors EXIF rotation via `ImageOps.exif_transpose` so portrait photos don't render sideways. Flattens RGBA / LA / palette-indexed sources onto white when re-encoding to JPEG. JPEG quality 82 progressive; WebP quality 82; PNG `compress_level=6`. SVG / GIF sources are skipped (caller falls back to the source).
- **`cleanup_for(filename)`** — deletes every cached thumb across all allowlisted sizes when a source image is retired. Wired into `_cleanup_retired_asset` in `routes.py` so replacing or deleting a featured image takes its thumbnails with it.
- **Threading** — a module-level `_LOCK` serialises generation across concurrent gunicorn workers so two requests for the same `(filename, size)` don't write the same file twice. Half-written thumb files are unlinked on exception so a poisoned cache doesn't defeat the file-existence check on the next request.
- **`Pillow==11.0.0`** added to `requirements.txt` (was previously available transitively via WeasyPrint, but pinning it explicit prevents a silent regression if a future dependency drops it).

#### Image route + template wiring

- **`/story-image/<sid>?thumb=<size>`** — the existing `public.story_featured_image` route now lazy-generates and serves a thumbnail when the query param matches the allowlist; falls back to the source for unknown sizes. Sets `Cache-Control: public, max-age=86400` since the (uuid-prefixed) source filename is content-addressed — any change to the featured image rolls the URL anyway.
- **Reference-counting** — `_cleanup_retired_asset` extended to count `Story.featured_image_filename` references too (was missing — would have eagerly deleted images still referenced by stories).
- **List templates** switched to thumb URLs:
  - admin `stories.html` row thumbs → `?thumb=120`
  - public `paper-stack.html` card images → `?thumb=400`
  - public `manuscript.html` floated thumbs → `?thumb=240`
  - public `magazine.html` hero → `?thumb=720`, grid cards → `?thumb=400`
  - public `broadsheet.html` hero → `?thumb=720`, column thumbs → `?thumb=400`
  - All also got `loading="lazy"` so off-screen images defer fetching.
- **Detail templates** keep using full-size sources — single hero per page, so the bandwidth cost is one image per visit, not N.

### Changed — Story edit also opens in the modal

- **Modal renamed** `story-new-modal` → `story-edit-modal`. One modal handles both creating and editing.
- **`openModal` extended** in `app.js` with optional `srcOverride` + `titleOverride` args (consumed from the trigger element's `data-modal-src` / `data-modal-title` attributes). The same `[data-open-modal]` handler now repoints a shared modal at per-trigger URLs, which means + New story and per-row Edit buttons all open the same iframe modal pointed at different URLs.
- **Iframe selector loosened** — `openModal` / `closeModal` previously matched `iframe[data-src]` for lazy-load, but the story modal repoints its iframe per-trigger via `data-modal-src` (no static `data-src` on the element). The selector is now `iframe` with a guard that only sets `src` when a target can be resolved (`srcOverride || data-src`); closeModal resets by id.
- **Stories list triggers** — `+ New story` / per-row `Edit` buttons / the title cell (now a `posts-title-btn` `<button>` styled as a hyperlink) all use `data-open-modal="story-edit-modal"` plus a per-row `data-modal-src` and `data-modal-title`.
- **Per-row state-change forms** — Publish / Unpublish / Archive / Restore / Delete forms inside the new-story modal pass through hidden `embed=1` inputs so the post-action redirect lands back inside the embed iframe rather than navigating the modal to the full admin chrome.
- **Routes** — `_story_embed()` / `_story_embed_kwargs()` helpers thread `embed=1` through every story state-change route. Delete from inside the modal renders a tiny `templates/story_modal_close.html` stub that auto-postMessages the parent so the modal closes cleanly even when there's no row left to redirect to.
- **postMessage type** renamed from `story-new-close` to `story-modal-close` (the parent listener still accepts the legacy type for in-flight iframes so the rename doesn't break already-loaded modals).

### Added — New-story popup modal

- **Modal in `stories.html`** — added `<div id="story-new-modal" class="modal modal-lg">` (later renamed to `story-edit-modal` once the same modal handled editing too) with an `<iframe class="settings-frame">` whose `data-src` points at `/tspro/stories/new?embed=1`. The iframe lazy-loads on first open and resets to `about:blank` on close so reopening always starts at a clean form.
- **Launch button** — `+ New story` switched from `<a href="/tspro/stories/new">` to `<button data-open-modal="story-new-modal">`. Modal panel uses `height: calc(100vh - 10vh); max-width: 1080px;` and the iframe takes `flex: 1 1 auto` so the form has room to render without the wrapper collapsing.
- **`story_edit.html` is embed-aware** — the entire `top_actions` block was moved into a content-resident `<div class="story-edit-header">` so the action buttons render in both standalone and embed modes. The header uses `position: sticky; top: 0;` so Save / Publish / Archive / Delete stay reachable while the form scrolls. In embed mode the `← All stories` link becomes a `Cancel` button with `data-story-close` that postMessages the parent.
- **Embed propagation in routes** — `story_new` / `story_edit` / `story_save` / `story_publish` / `story_unpublish` / `story_archive` / `story_unarchive` / `story_delete` all check the request's `embed=1` (URL or form body) and preserve it on every redirect. After save → redirect to the edit page in embed mode so the admin can keep iterating; after delete → render the `story_modal_close.html` stub that auto-postMessages the parent.
- **Parent-side handler in `app.js`** — new `message` listener catches the close type, closes the story modal, and reloads the underlying stories page so any saved/deleted row reflects in the list.
- **base.html embed detection widened** — was `request.args.get('embed') == '1'`, now also accepts `request.form.get('embed') == '1'` on POSTs since the dry-run commit (and now the story-save flow when it renders the next page directly) carries `embed=1` in the form body rather than the URL. Without this, post-save renders would have leaked the full admin chrome back into the iframe.

### Changed — WordPress importer is now a modal

A second pass on the importer that took it from a separate full-page wizard to a modal dialog launched from the Settings → Data tab, with a much more polished sticky-header / sticky-footer flow and a loading spinner on every long-running step. Backend logic is unchanged; this is a UX rework on top of the existing wizard.

#### Modal launch + embed mode

- **Modal in `base.html`** — added `<div id="wp-import-modal" class="modal modal-lg">` containing an `<iframe class="settings-frame" id="wp-import-frame">` whose `data-src` points at `/tspro/settings/wp-import?embed=1`. The iframe lazy-loads on first open and resets back to `about:blank` on close, so reopening always starts at step 1.
- **Launch button** — converted from `<a href="...">` to `<button data-open-modal="wp-import-modal" data-close-modal="settings-modal">`. Also added a generic `data-close-modal="<id>"` companion attribute to the existing `[data-open-modal]` click handler in `app.js` so any modal trigger can close a sibling modal first; used here to dismiss the Settings modal cleanly as the importer opens (otherwise they'd stack).
- **Modal sizing** — `#wp-import-modal .modal-panel { height: calc(100vh - 10vh); max-width: 1180px; }` and `#wp-import-frame { flex: 1 1 auto; ... }` so the iframe gets a tall canvas to render the wizard without the wrapper collapsing to its content height (the symptom that originally made the modal appear as a thin sliver).
- **`openModal` / `closeModal` extensions** in `app.js` — set iframe `src` from `data-src` on first open, blank `wp-import-frame` on close. Plus a new `postMessage` listener that catches `{type: 'wp-import-close'}` from inside the iframe and closes the modal — wired up by the Done page's primary button (`data-wp-close`) so finishing an import dismisses the modal cleanly.
- **Embed-mode propagation** — `_wp_embed_kwargs()` helper threads `embed=1` through every wizard redirect (Connect → Map → Dry-run → Done) so the chromeless render persists across the POST/302/GET dance. Each form also carries a hidden `<input type="hidden" name="embed" value="1">` and internal nav links append `embed=1` via `url_for(..., embed=1 if embed else None)`.
- **Embed detection in `base.html`** — widened from `request.args.get('embed') == '1'` to also accept `request.form.get('embed') == '1'` on POST requests, since the dry-run commit POSTs `embed=1` in the form body and renders `wp_import_done.html` directly (no redirect to a `?embed=1` URL). Without this, the Import-complete page would leak the full admin chrome (sidebar + header) back into the modal.

#### Sticky header

- **`.wp-wizard-header`** wraps the action bar (back / cancel / continue buttons) and the step indicator on every wizard step. Uses `position: sticky; top: 0; z-index: 20` with a panel background, hairline bottom border, and a soft shadow so it pins to the top of the iframe / page while the post list or preview table scrolls underneath.
- **Embed-mode bleed** — `body.embed .wp-wizard-header { margin: -20px -20px 1.25rem; padding-left: 20px; padding-right: 20px; padding-top: 20px; }` pulls the sticky header out to the iframe edges so its background covers the full top strip rather than leaving 20px gaps from `embed-content`'s padding.
- **Action bar relocation** — every wizard template's action bar moved out of the (chrome-only) `top_actions` block into a content-resident `.wp-actionbar` sitting inside the new sticky header, so the same buttons render in both standalone and embed modes.

#### Sticky footer (dry-run commit row)

- **`.wp-confirm-card`** is now `position: sticky; bottom: 0; z-index: 15` on the dry-run page, so the IMPORT confirmation field + Run-import button stay glued to the bottom of the iframe while the admin scrolls the preview table.
- **Embed-mode bleed** — `body.embed .wp-confirm-card { margin: 0 -20px; ... border-top: 4px solid var(--brand); }` pulls the sticky footer to the iframe edges, drops the side / bottom borders, and re-adds the brand accent as a top border (since the data-card's left-border accent isn't visible once the side borders go).
- **Inline confirm row** — the `<label>Type IMPORT to confirm</label>` now uses `display: flex; flex-direction: row; align-items: center; gap: .75rem;` so the prompt text sits flush left of the input on a single line. The form is a 2-column grid (input on the left, Run-import button on the right). Collapses to stacked at ≤640px.
- **Padding** — `.wp-confirm-card { padding-top: 2rem; padding-bottom: 1.1rem; }` and `.wp-confirm-card .data-card-head { margin-top: 2rem; }` give the sticky footer enough breathing room above the orange "Ready to import" header that it doesn't read as cramped.

#### Loading spinner on every long-running step

- **Shared partial** — overlay markup + JS extracted into `app/templates/_wp_fetch_overlay.html`. CSS lives in `app.css` (`.wp-fetch-overlay`, `.wp-fetch-overlay-card`, `.wp-fetch-spinner` with a `wp-fetch-spin` keyframe). Each wizard step that has a slow form includes the partial.
- **Per-mode messages** — forms opt in via `data-wp-fetch-form` and an optional `data-wp-fetch-mode` attribute; the JS picks a tailored title + message:
  - `mode="rest"` → "Connecting to WordPress…" with the parsed host inline
  - `mode="csv"` → "Parsing CSV…" with the chosen filename
  - `mode="map"` → "Compiling the import plan…" (Continue to dry run)
  - `mode="import"` → "Running the import…" with a "please don't close this window" hint
- **Submit-button locking** — disables both the submitting form's button and any external buttons that target it via `form="<id>"` (e.g. the sticky-header "Continue to dry run" button submits `wp-map-form` from outside the form), so a double-click doesn't fire two requests.

#### Skip pill colour

- **Active Skip pill is now sky-blue** (`#e0f2fe` / `#075985` light, `#0c2a45` / `#bae6fd` dark) instead of muted grey. Reads as a deliberate selection that matches the colour-coded target system instead of a disabled / muted state — distinct from the deep-blue Announcements pill.

#### Other polish

- **Plan summary tile font** — `.wp-count-num` switched from `Fraunces` (serif) to `Inter` (sans-serif) at `font-weight: 700`, `letter-spacing: -.02em`, with `font-variant-numeric: tabular-nums` so digits align across tiles. Applied on both the dry-run preview and the Done page.
- **Image status label** — chip text changed from "Would download" to "Will download" — after the IMPORT confirmation it really will, and the new wording removes the conditional ambiguity.
- **`.data-card` chrome generalised** — un-scoped from `.settings-pane[data-pane="data"]` so the same brand-blue-left-border / icon-header / lead-paragraph / actions-row pattern is reusable; the dry-run "Ready to import" card now uses it (with an orange `data-card-head` override since it's a destructive confirmation, not a routine action).
- **Activity log entry** — every commit logs `wp_import.commit` with a one-line summary of the counts (e.g. "Imported 14 stories, 3 announcement(s), 0 event(s) from rest").

### Removed — Legacy WP-CSV-to-Library importer

- Deleted the inline "WordPress posts → Library" form from the Settings → Data tab in `base.html` and its backing `data_wp_import_posts` route from `routes.py` (~130 lines of CSV parsing + attachment downloading + LibraryItem creation). The new wizard's CSV path covers the same use case via the broader Stories / Announcements / Events targets, so the dedicated Library-only path was orphaned. The `/tspro/settings/wp-import-posts` endpoint now returns 404.

### Changed — Settings → Data tab refactored into uniform cards

Every section of the Data tab now wraps in a `.data-card` (a `.card` plus a 4px brand-blue left border, Lucide icon header, lead paragraph, optional inner two-column grid, and a trailing actions row):

- **All data** (`{{ icon('database') }}`) — full-archive Import (file + REPLACE confirm + danger button) and Export (download button) side-by-side inside the card.
- **Frontend bundle** (`{{ icon('layout-grid') }}`) — frontend-scoped Import / Export side-by-side.
- **WordPress importer** (`{{ icon('globe') }}`) — copy + Launch importer button, opens the modal.
- **Database snapshots** (`{{ icon('save') }}`) — daily-snapshot list + Snapshot now button.

The two-column inner grid (`.data-card-grid` / `.data-card-col`) inherits the legacy `.data-grid`/`.data-col` shape but lives inside the card padding instead of fighting it. Removed all the old `<hr class="settings-rule">` separators since each card now stands on its own with `margin-bottom: 16px`. CSS for `.data-card*` lives in `app.css` (later un-scoped from `.settings-pane[data-pane="data"]` so the wizard could reuse it).

### Added — WordPress importer wizard

A guided multi-step importer that pulls posts out of an existing WordPress site or a CSV export and lands them in the right place — Stories, Announcements, or Events — with a dry-run preview before anything is created.

#### Backend (`app/wp_importer.py`)

- **REST fetcher** (`fetch_wp(site_url, user, app_password)`) — paginates `/wp-json/wp/v2/categories` and `/wp-json/wp/v2/posts?_embed=1` with a 500-post cap. HTTP Basic auth with WordPress **Application Passwords** is the recommended path; anonymous fetches return only public posts. Resolves featured images via `_embedded.wp:featuredmedia` and authors via `_embedded.author`. Surfaces concrete error strings (auth failure, 404, network) so the wizard can show them without a stack trace.
- **CSV parser** (`parse_csv(file_obj)`) — accepts WP All Export's column names (`Title`, `Categories`, `Content`, `Date`, `Featured Image`, `Author`, …) or raw WordPress columns (`post_title`, `post_content`, `post_category`, …). Splits multi-value categories on `|` / `;` / `,`, parses several date formats, decodes UTF-8 with BOM and Latin-1 fallback. Caps at 2000 rows.
- **Stable post shape** — both fetchers normalize to one dict: `{key, wp_id, title, slug, summary, body_html, categories, author_name, date, featured_image_url, is_draft, url}`. Body stays as the WP-rendered HTML — Stories / Announcements / Events all already pass body through the `markdown` Jinja filter, which routes HTML through bleach, so WP markup round-trips to the public site without a separate HTML-to-Markdown pass.
- **Stash store** — wizard state lives in `$TSP_DATA_DIR/wp_import/<token>.json`, where `token` is a uuid hex (validated with a strict regex on every read). `stash_purge_old()` drops files older than 24h on every wizard entry so abandoned sessions don't accumulate.
- **Plan compile + apply** — `compile_plan(posts, mapping)` walks each post, resolves the target table via the per-post mapping (with category-default fallback handled in the route), and reports per-target slug clashes. `apply_plan(actions, dry_run)` is the single code path for both the preview and the commit; `dry_run=True` returns the same `{counts, rows, warnings}` summary without touching the DB. Slug clashes auto-suffix `-2`, `-3`, … via an in-process `used_slugs` set so a single import batch can't write two rows with the same slug either.
- **Featured-image download** (`download_image_to_uploads`) — grabs the binary, sha256-hashes, and reuses the existing `MediaItem` row when the hash matches. Falls back to Content-Type when the URL has no usable extension. Failures are caught per post and reported in the result's `warnings` list rather than aborting the whole import.

#### Routes (`app/routes.py`)

- `GET /tspro/settings/wp-import` — step 1, source picker. Calls `stash_purge_old()` opportunistically.
- `POST /tspro/settings/wp-import/connect` — step 2a, REST fetch. On success persists the stash and redirects to the map page; on failure flashes the error and stays on step 1.
- `POST /tspro/settings/wp-import/upload-csv` — step 2b, CSV parse. Same redirect shape as `connect`.
- `GET/POST /tspro/settings/wp-import/<token>/map` — step 3. GET renders the map page (with a precomputed `cat_counts` dict so the template doesn't need Jinja list comprehensions). POST resolves the effective per-post mapping by combining the per-post overrides with the per-category defaults — explicit per-post value wins, otherwise the first non-skip category match wins, otherwise `skip`.
- `GET/POST /tspro/settings/wp-import/<token>/dry-run` — step 4. GET runs `apply_plan(dry_run=True)`. POST requires the literal `IMPORT` confirmation, runs `apply_plan(dry_run=False)` with the image download callback, logs to the activity feed, deletes the stash, and renders the done page.
- `POST /tspro/settings/wp-import/<token>/cancel` — wipes the stash and bounces back to step 1.

All five routes are admin-only. Breadcrumb labels added for `wp_import_start` / `_map` / `_dry_run` so the global breadcrumb resolver names them properly.

#### Wizard chrome

- **Stepper** — four-card horizontal progress indicator at the top of every wizard page: Source → Review &amp; map → Dry run → Import. Active step gets the primary-color treatment; completed steps get a green checkmark.
- **Source picker** (`wp_import_start.html`) — two side-by-side cards (`Connect to WordPress` / `Upload a CSV`) plus a four-step "How this works" explainer. Forms wired straight to the connect / upload-csv endpoints.
- **Map page** (`wp_import_map.html`) — three sections:
  1. **Map by category** — every WP category gets a row with post count + a target pillgroup (Story / Announcement / Event / Skip) styled with target-coded colors (gold / blue / green / grey).
  2. **Posts list** — one card per post: thumbnail, title with Draft chip, byline / date / "View on WP" link, summary excerpt, category chips, and a vertical pillgroup with `From category` (default, shows the resolved target as italic muted text that updates live) plus the four explicit targets.
  3. **Filter bar** — title/summary/category text search + category dropdown + count readout, plus four bulk-apply buttons (Map all visible to Story / Announcement / Event / Skip) that respect the active filter.
- **Dry run** (`wp_import_dry_run.html`) — large count cards for each target plus skipped / renamed / image-failed warning cards. Per-row table calls out renamed slugs with a chip and shows the image status (`Would download` / `—`). A collapsible `details` element groups all skipped posts. The commit form requires typing `IMPORT` (HTML5 `pattern="IMPORT"` on the input).
- **Done page** (`wp_import_done.html`) — same count chrome with the cards now linking into the destination admin pages (Stories / Posts). Per-row table with Edit links into each created row's edit screen so the admin can immediately tune anything that came across awkwardly.

#### Settings → Data

- New **WordPress importer** launcher card replaces the inline "WordPress posts → Library" form on the Data tab. Card chrome: blue-to-purple left accent bar, globe icon, two short paragraphs explaining the wizard, and a primary `Launch importer →` button. The original CSV-to-Library importer was renamed to "Quick CSV → Library" and kept below the launcher for the legacy use case (Intergroup Minutes archive).
- CSS (`app/static/css/app.css`) — `.data-wp-launch` rules add the accent bar, single-row layout (collapses to stacked at 720px), and primary CTA alignment.

### Added — Stories module

A full long-form recovery-story CMS, off by default, with its own admin section, public list + detail pages, and a catalog of paper / editorial layouts.

#### Model + module gating

- **`Story` model** (`app/models.py`) — `title`, `slug`, `summary`, `body` (Markdown), `featured_image_filename`, `author_name`, `author_bio`, `sobriety_date`, `story_date`, `is_featured`, `is_draft`, `is_archived`, plus timestamps and `created_by`. Has its own `public_slug` (explicit slug if set, else slugify(title)) and a `display_date` helper that prefers `story_date` and falls back to `created_at`.
- **`SiteSetting` columns** — `stories_enabled` (default off), `stories_required_role` (default `admin`), `frontend_stories_list_template` (default `paper-stack`), `frontend_stories_list_width_mode` / `_max_width` / `_padding_pct` / `_heading` / `_subheading`, and `frontend_story_template` (default `paper`). Both the new `story` table (via `db.create_all()`) and the SiteSetting columns (via `_migrate_sqlite`) are picked up on existing installs without a manual migration.
- **Settings → Modules toggle + role picker** — new row alongside Announcements & Events. The same `module_role_picker` macro and `_DYNAMIC_SECTION_ITEMS` map are extended so the sidebar entry's section (Main vs Admin) follows the configured required role.
- **`_require_stories_enabled()`** — the same shape as `_require_posts_enabled`: 404 when the toggle is off OR the user's role doesn't satisfy the configured requirement. Wraps every admin route.

#### Admin (`/tspro/stories`)

- **CRUD routes** — `stories` (list with active / drafts / archived tabs), `story_new`, `story_edit`, `story_save`, `story_publish`, `story_unpublish`, `story_archive`, `story_unarchive`, `story_delete`. Slug edits gated to admins + frontend editors and uniqueness-resolved via a new `_unique_story_slug` helper that mirrors `_unique_post_slug`. Slug renames append rows to `EntitySlugHistory` so the public detail route can 301 old URLs forward.
- **`stories.html`** — table view with thumbnail, title + summary, author, story date, and chip column for Draft / Archived / Featured states. Per-row actions: Edit, Publish/Move-to-Drafts, Archive/Restore, Delete.
- **`story_edit.html`** — blog-style form: Title, Public URL slug (admin-only), Summary, Markdown body (18 rows), Author byline + bio, Story date + Sobriety date (HTML5 date inputs), Featured-this-story checkbox, Featured image upload with the same clear / replace semantics as Posts. Top-of-page action bar carries Save-as-draft / Publish / Save / Move-to-Drafts / Archive / Restore / Delete depending on current state.
- **`public.story_featured_image`** route serves uploaded hero images so the public list + detail templates can render them without auth.
- **Sidebar entry** — added to `_MAIN_CATALOG` with `prefix:main.story` active-kind matching; visibility wired into `_is_visible` so it follows the same toggle + role gate as the routes.

#### Public site (`/stories`, `/stories/<slug>`)

- **`/stories`** — lists every published story (drafts + archives filtered out), featured stories first, then by `story_date` desc. Layout picked from `STORIES_LIST_TEMPLATES`; container width / heading / subheading configurable via the admin Templates page. Admin's chosen layout's built-in copy is used when the heading + subheading fields are empty.
- **`/stories/<slug>`** — single-story detail. Old slugs 301-redirect via `EntitySlugHistory`. Layout picked from `STORY_TEMPLATES`. Per-template appearance overrides flow through the existing `template_settings` / `template_css_vars` pipeline so the global Design tokens still cascade.

#### Six list-page layouts (all `frontend/stories_list/<key>.html`)

Serif-forward typography throughout; each layout ships its own scoped CSS with light + dark variants.

- **`paper-stack`** (default) — creased index-cards on a warm paper backdrop. Featured-image thumb on the left (or an ornament tile when no image is set), serif title + italic byline + summary on the right. Subtle per-card rotation, soft drop shadow, edge-fray, and a sepia-tinted image filter for an archive-of-letters feel. Featured stories get a vermilion "Featured" pin and a warmer card gradient.
- **`ledger`** — hand-bound ledger book aesthetic: cream paper sheet ruled with hairline blue lines, brown-banded spine on the left, marginalia-style date block (DD / MON / YYYY stack) per entry, roman-style entry numbers (`№ 1, № 2, …`), and double-rule masthead.
- **`manuscript`** — single column on textured cream stock inside a double-bordered sheet, drop-cap initial on each story preview (the first letter of the title, vermilion italic), italic byline, ❦ ornaments on the rules, and a small thumbnail floated right.
- **`broadsheet`** — two-column newspaper layout on aged newsprint with a halftone-style dot overlay. Big condensed serif headlines, double-rule masthead with vol / edition / date, a featured story spanning the top in a 1.5fr / 1fr grid, then a 3-column body (`column-count: 3`) with hairline column-rules. Featured images are grayscaled for that newsprint feel.
- **`minimal-serif`** — centered, generous whitespace, italic serif title, fine-print bylines, no images, no cards. Stories flow down the page like a literary index. Reads through `--tpl-bg` / `--tpl-heading-font` / `--tpl-body-font` so it inherits the global design tokens cleanly.
- **`magazine`** — modern editorial: featured story as a 1.2fr / 1fr hero card with a 16:11 cover image, then a 3-up grid of illustrated cards. Sans-serif chrome, serif headlines.

#### Five detail-page layouts (all `frontend/stories/<key>.html`)

- **`paper`** (default) — creased-paper sheet on a warm backdrop. Tipped-in featured-image plate (slightly rotated, with a caption), `— A Recovery Story —` eyebrow, italic serif title, italic deck, byline + display date + clean-since meta row, drop-cap on the first body paragraph, ❦ rule between the body and an "About the author" block.
- **`letter`** — typewriter / serif hand-typed letter on lined stock. Date in the upper-right, centered title in `Special Elite` / `Courier Prime`, "Dear reader," opener, indented body paragraphs, "Yours in fellowship," sign-off, the author's signature in `Caveat` (rotated −2deg in vermilion), and a dashed "Clean since DD MON YYYY" stamp rotated −3deg. No featured image — the focus is the writing.
- **`journal`** — ruled-paper journal page. Brown leather backdrop, two-column ruled margin (red verticals), 32px ruled body lines, big serif title, sobriety date as a hand-stamped triple-bordered seal in the upper-right (rotated 7deg), and a small Polaroid-style photo (rotated −1deg) when a featured image is set.
- **`anthology`** — literary anthology layout. Eyebrow line ("A Recovery Story · 2025"), centered italic serif title, thin rule, italic byline + meta row, single column of body copy with a drop-cap. Centered blockquotes; no featured image.
- **`magazine`** — full-bleed featured-image hero with the title overlaid in a dark gradient, then a meta-bar and a `1fr / 280px` two-column reading layout: body copy on the left, sticky `Author` card on the right with byline, Clean since / Story published facts, bio, and a "More stories →" link. Falls back to a no-hero header when there's no featured image.

#### Admin Templates page

- **Stories list picker** — same chrome as the Events / Announcements pickers. Six layout cards with thumbnails, page-heading copy override, and a container-width fieldset (boxed / full + max-width / side-padding). Saves via a new `frontend_stories_list_template_save` endpoint. Hidden when the Stories module is off so the page doesn't surface dead UI.
- **Story detail picker** — five layout cards (paper / letter / journal / anthology / magazine) with their own thumbnails, saves via `frontend_story_template_save`.
- The route still emits `STORIES_LIST_TEMPLATES` / `STORY_TEMPLATES` and the active keys to the template even when the module is off (just the markup hides), so flipping the toggle on resurfaces the picker without a refresh of the templates context.

### Added — Icon block

- **New block type `icon`** in the page builder — drag from the "Add blocks" palette like any other block. Registered in `_PAGE_LAYOUT_BLOCK_TYPES`, `_PAGE_BLOCK_CATALOG`, `_blank_page_block`, `_block_preview`, plus the JS counterparts in `block_editor.js`, `page_structure.js` BLANK_DATA, and the structure card's `_PAGE_BLOCK_LABELS` so it round-trips through layout presets, drag-drop, the orphan bin, and the structure tree like every other content block.
- **Edit modal fields** — Icon picker (opens the shared `icon-picker-modal` already used by nav-link / footer / homepage icons; full Lucide catalog + custom uploads + search), Size slider (8–256 px), Alignment toggle (Left / Center / Right), Colour picker with the standard Same / Auto / Manual dark-mode triplet, optional click-through Link URL + "Open in new tab" checkbox.
- **Live visual preview in the edit modal** — renders the actual SVG (or `<img>` for `custom:N` icons) at the chosen size + colour. Lazy-loads the Lucide catalog from `vendor/lucide/icons.json` (cached at module scope so multiple icon blocks share one fetch) and re-renders on every relevant change: picker save, size slider drag, picker modal's own size slider, colour picker save / clear / mode switch. Shows a checkered transparency backdrop so soft-coloured icons stay visible. Below the visual, a monospace meta line shows the exact stored values (`<icon-name> · <size>px · <color>`). Stale refs surface as "Unknown icon: …" so deleted custom icons don't render as a silent blank.
- **Public render** — both `_blocks.html` and `frontend/page.html` emit `<div class="block-icon block-icon--<align>">` with `font-size` + `color` + `--tsp-color-dm` inline styles. The icon's SVG inherits size from `1em` on `.icon`, so size scales correctly and the existing global dark-mode rule swaps in the dark variant under `html[data-theme="dark"]`.
- **Icon-picker modal embedded in the page-edit template** — the modal lives at the bottom of `frontend_page_edit.html` (was missing entirely) so the BlockEditor's "Pick an icon…" trigger has a target to open. Same `data-catalog-url` / `data-custom-list-url` / `data-custom-upload-url` / `data-custom-delete-url` wiring as the other 4 templates that already host their own copy.

### Added — Lucide catalog more than doubled (125 → 256 icons)

Eight new categories appended to `vendor/lucide/icons.json`, all using the same `viewBox="0 0 24 24"` + `currentColor` stroke convention as the existing set so they layer in seamlessly via `_load_catalog()` + the picker modal grid:

- **Technology (26)** — laptop, smartphone, tablet, monitor, server, cloud, cloud-upload, cloud-download, database, cpu, hard-drive, wifi, wifi-off, bluetooth, battery, battery-charging, power, plug, terminal, package, box, mouse, keyboard, printer, scan, qr-code.
- **Weather & Nature (17)** — cloud-rain, cloud-snow, cloud-lightning, cloud-sun, snowflake, umbrella, droplet, droplets, wind, thermometer, sunrise, sunset, leaf, flame, sparkles, tree-pine, mountain.
- **Travel & Transport (14)** — plane, plane-takeoff, plane-landing, train-front, car, bike, bus, ship, rocket, anchor, fuel, navigation, route, tent.
- **Food & Drink (10)** — coffee-cup, utensils, pizza, wine, beer, ice-cream, apple, cake, cookie, salad.
- **Editing & Format (17)** — bold, italic, underline, strikethrough, align-{left,center,right,justify}, list-ordered, indent, outdent, quote, scissors, rotate-cw, rotate-ccw, undo, redo.
- **Shapes & Symbols (15)** — triangle, hexagon, octagon, diamond, pentagon, asterisk, slash, percent, equal, divide, plus-circle, minus-circle, x-circle, hash, infinity.
- **Health & Activity (11)** — heart-pulse, pill, syringe, stethoscope, dna, activity, dumbbell, trophy, medal, footprints, running.
- **More UI (21)** — expand, shrink, maximize-2, minimize-2, trash-2, history, bookmark-plus, bookmark-check, lightbulb, sticker, ticket, puzzle, coins, wallet, hand-coins, calculator, calendar-clock, calendar-check, graduation-cap, school, newspaper.

The 6 "Content blocks" icons added in the prior pass (`heading`, `type`, `list`, `code`, `mouse-pointer-click`, `panel-left`) are also new — they were referenced by block-catalog entries but missing from the catalog, so the corresponding block tiles previously rendered blank.

### Added — New-page modal flow

- **"New page" button on `/frontend/pages` opens a modal in place** instead of navigating to a blank edit screen. Modal asks for the page title (required) + a starting layout (Custom by default, or any seeded preset / saved custom layout — same card grid the edit-screen layout picker uses). Submitting POSTs to a new `frontend_page_create` route which mints the row, stamps the chosen layout's blocks (or starts blank for Custom), generates a slug with the same RESERVED-set + uniqueness loop the save route uses, and redirects into `/frontend/pages/<id>/edit`. The active layout structure card is fully populated by the time the admin lands on the edit screen — no more "save first, then choose a layout" two-step flow.
- **Legacy `/frontend/pages/new` URL bounces back** to `/frontend/pages` so any old bookmark hits the modal flow.
- **`frontend_pages` route now passes `page_layouts`** to the template so the modal can render the layout-card grid.

### Fixed — New-page save 500 (`NOT NULL constraint failed: page.slug`)

- `frontend_page_save` was assigning `page.title` and `page.slug` AFTER its slug-uniqueness query, but `Page.query.filter(...)` triggers an SQLAlchemy autoflush BEFORE running. With a brand-new `Page()` already added to the session (via `db.session.add(page)`), the autoflush attempted to insert a row with NULL `slug` + NULL `title` and crashed on the NOT NULL constraint. Fix: assign `page.title` / `page.template` / `page.is_published` / `page.blocks_json` up front, then run the slug-uniqueness probe inside `db.session.no_autoflush:` (defense-in-depth so a future field addition can't re-introduce the race), assign `page.slug`, THEN add to the session. New pages now save cleanly on first submit.

### Added — Active layout structure card on new pages

- Removed the `{% if page %}` gate around the active-layout structure card, orphans card, and block palette in `frontend_page_edit.html` so they render on `/frontend/pages/new` too. Was originally moot because the New-page flow now uses a modal (above), but the change still benefits any admin reaching the legacy edit screen with an unsaved page.

### Added — Content Pages

A full content-page CMS, accessible via **Web Frontend → Pages** in the admin and served at `/<slug>` on the public frontend.

#### Page admin

- **`Page` model** (`app/models.py`) — `slug`, `title`, `blocks_json`, `template` (standard / wiki), `is_published`, plus the per-page settings listed below. Boot-time additive migrations cover existing installs.
- **CRUD admin** — list view, new-page form, edit form, delete with confirm. Slug auto-derives from title and is guarded against collisions with reserved frontend routes (`/meetings`, `/events`, `/library`, etc.).
- **Public render route** — catch-all `frontend.page_detail(slug)` resolves a published page and emits the showcase layout (or wiki layout with a TOC sidebar) via the shared `_blocks.html` macros.

#### Showcase rendering on `/<slug>`

- Two-column hero (image + title left, lead-paragraph card right) when the first section starts with an image; centered single-column hero otherwise.
- A new `regex_search` Jinja filter detects single-link paragraphs (`[text](url)`) and auto-promotes them to tokenized `.fe-btn-primary` CTA buttons — admins author CTAs as plain markdown.
- Unordered lists render as numbered step cards (`.fe-pp-steps`) with hover lift + accent-tinted border.
- Hero card is a flex column with a uniform `1rem` gap so lead → CTA → supporting copy reads at a consistent rhythm.

#### Per-page background

- Upload (PNG, JPG, WEBP, GIF, **SVG**) → served via `/pub/page-bg/<page_id>` (cache-busted by `updated_at`).
- **Cover** mode (full-bleed) and **Tile** mode with a 25-400 % scale slider — same 120 px base used in the live render and the admin live-preview pane so they read 1:1.
- Live preview with a checkered backdrop for transparent SVGs.
- Dark-mode dim — `.fe-pp-has-bg::after` paints a `rgba(0,0,0,0.55)` veil over cover backgrounds (`0.45` for tile) so admin-uploaded photos / patterns don't blow out the dark theme.

#### Per-page hero typography

- Main heading + sub-headings each take a color (color picker **with editable hex text input**, two-way bound, blank = inherit theme), alignment (Auto / Left / Center / Right), and font (any vendored or admin-uploaded `CustomFont`).
- Hex inputs accept `#rgb`, `#rrggbb`, or unprefixed forms — three-digit shorthand auto-expands; invalid input flags red without clobbering the saved value; blur snaps back so the field never lies.

#### Layout picker (homepage / footer pattern)

- Five seeded `kind='page'` layout presets — Blank, Article, Marketing landing, FAQ, Two-column showcase. Selecting a preset copies fresh blank content blocks of the preset's types into `page.blocks_json`.
- "Custom layout" tile opens the same drag-and-drop builder the homepage and footer use; reuses `frontend_custom_layout_save / update / delete`.
- **Active layout structure card** — pills for every block in the page's content, each opening the **Edit layout** modal scrolled to the matching block (block IDs propagated through `data-page-block-id`; clicked block flashes with a soft yellow halo via `.be-block-flash`).
- Page settings, Background, and Hero typography sit in their own cards below the structure card.

### Added — Block Editor

- **Button block** (`type: 'button'`) — first-class CTA with label, URL, "Open in new tab", alignment toggle, and a Style toggle (**Primary / Secondary / Custom**). Custom mode reveals a panel with bg / hover bg / text / hover text / border / hover border / shadow color pickers; partial configurations fall back to the theme's `.fe-btn` token recipe.
- **Container block** (`type: 'container'`) — recursive layout primitive holding nested children. Settings (collapsible `<details>` panels):
  - **Layout** — Display (Flex / Grid), Direction, Wrap, Grid columns (`grid-template-columns` syntax), Justify, Align, Gap.
  - **Spacing & width** — Padding (CSS shorthand), Width (Boxed / Full), Max width.
  - **Background & border** — Background color, Border width / style / color, Rounded corners, Box shadow preset (None / Subtle / Medium / Large / Dramatic).
  - **Hover** — Background, Border color, Shadow override, Hover lift. Each is opt-in via per-property classes (`block-container--hover-bg`, `--hover-border`, `--hover-shadow`, `--hover-lift`) so untouched hover values don't revert resting styles.
- **Recursive editor** — refactored `renderBlocksList(blocks, parentId)` shared between sections and containers; cross-parent drags resolved via `data-blocks-parent` IDs and a `findBlocksById` walker. Sortable groups blocks across the whole tree.

### Changed

- Block-editor toggles (button-block style/align, container width-mode, page heading-align, page bg-mode) now carry the existing `view-toggle` class so the active pill picks up the accent-filled visual feedback.
- Style / align / color-clear actions dispatch a bubbling synthetic `input` event from a relevant element so the sticky `#fe-save-bar` dirty-tracker (which listens for native `input`/`change` on the form) flips to "Unsaved changes" on click-only state mutations.
- Sticky save bar's `new FormData(form)` path now picks up the editor's serialized JSON via a `formdata` event listener — companion to the existing `submit` listener that handled the in-form Save button.

### Fixed

- **Color pickers were unclickable** on initial load — split into a hidden `name=` input (form payload) and a separate visual swatch + editable hex text input that stay clickable always; the visible inputs are never disabled.
- **Saving with the bg upload wiped page content** — the route only updates `blocks_json` when the form carries a non-empty, valid value; mount/serialize failures leave the existing column untouched and surface a `console.warn` so the path stays diagnosable.
- **Style / align toggles in button blocks weren't pressing** — class-toggling worked, but `.btn.active` only had visual styling inside `.view-toggle`. Toggle divs now carry that class and use event delegation for resilience after re-renders.
- **Hex var() fallbacks were invalid** — container hover styling now gates on per-property classes instead of empty `var(…, )` fallbacks, so unset hover values don't revert the resting style to `initial`.

### Internal

- New Jinja globals — `font_stack(key)` (resolves a font key to its full CSS family stack), `regex_search` filter (used by the showcase rendering's link-only-paragraph detection).
- Public `/pub/page-bg/<page_id>` route serves page backgrounds; `Page.is_published` gates access.
- Admin block-editor styles (`.be-button-*`, `.be-container-*`, `.page-bg-*`, `.page-typo-*`) live in `app.css`; public-facing showcase + container styles in `frontend.css`.

### Changed — Page admin polish

- **Pages list view** (`/tspro/frontend/pages`) — switched the `<table>` from the unstyled `data-table` class to the project's standard `.tbl` (sets `width: 100%`, gives every cell `12px 8px` padding with bottom borders, styles headers as small uppercase muted labels). Status pills now use `post-chip post-chip-online` (Published, teal) and `post-chip post-chip-draft` (Draft, slate) — the previous `pill` / `pill-success` classes had no CSS anywhere in the project, so everything was crammed flush-left as plain text. Layout column wrapped in `<span class="chip">`; URL slug + Updated cells get `nowrap`; date picks up `muted`. Removed the redundant inline `style="display:inline"` on the delete form (`.row-actions form` already handles it).
- **Page edit screen — title banner** above the first card so the admin always sees which page they're editing (eyebrow "Editing page" + title + slug code chip + Draft chip when unpublished). Eight backend tokens (`--panel`, `--text`, `--border`, `--muted`, `--panel-2`) so it adapts to dark mode automatically.
- **Hero typography card removed** — per-block typography lives on the heading / paragraph / container blocks themselves now; the redundant page-level color / alignment / font controls are gone, along with their JS handlers and CSS. The save route was also tightened to only touch `heading_color` / `subheading_color` / `heading_font` / `subheading_font` / `heading_align` columns when those fields are explicitly posted, so legacy values on existing pages survive a save round-trip from the slimmed-down form.
- **Active-layout structure card — graphical tree** (`structure_page_tree` macro in `_frontend_structure_card.html`) replaces the flat row of pills. A 2-column container in `page.blocks_json` renders as a real 2-column row with the per-column pills inside the right cell; a single-column container renders as a labeled "Container · single column" row with its child pills stacked; section titles render as soft uppercase dividers. Driven by `_page_active_tree(page)` in `routes.py`, which walks `blocks_json` and builds a `[{type:'columns'|'block'|'section_label', …}]` shape; `_container_columns` parses `grid-template-columns: repeat(N, …)` / whitespace-separated tracks and inlines one level of nested-container children so a 2-col outer container with two inner containers shows the inner blocks per column instead of opaque "Container" pills.
- **"Edit layout" button at top-right of the structure card** now opens the layout PICKER (the prebuilt grid + Custom-layout tile) instead of the drag-drop builder. The structure-card macro grew an optional `picker_modal_id` arg; when supplied, the button uses `data-open-modal` (the standard modal handler) instead of the `data-edit-layout` shortcut. Also added a dataset fallback in the layout-builder JS handler (`feLayoutBuilder` in `app.js`) so the standalone-button path works when no `.template-card` ancestor is present — matches the fallback the footer's handler already had.
- **Per-block focus modal** — clicking any pill in the structure card opens the BlockEditor modal in **focus mode**: only the clicked block (and its container ancestry) is visible, with a "← View all blocks" button in the modal head to escape back to the full layout editor. The bottom redundant "Edit layout" button is gone — pills cover the per-block path, the top-right button covers the layout-switching path. CSS-driven via `.fe-page-edit-modal.is-focus-mode` which hides every `.be-block` not on the focused-path; path containers drop their head + settings panels so the focused descendant is the only thing the admin sees.

### Changed — Layout system

- **Layout-apply is non-destructive AND idempotent.** `frontend_page_layout_save` now stamps each top-level layout entry as its OWN untitled section in the page (so a layout `[split, container]` produces two sections — a 2-column hero + a single-column block area). Existing UNTITLED (structural) sections at the top of the page are stripped and replaced with the fresh shell — re-clicking "Use this layout" yields the same shape, no more duplicating 2-column rows. TITLED sections (admin's content like "Chat Conduct Policy") are always preserved, ordered after the shell. Convention: untitled = layout/structural, titled = user content.
- **`split` block is a universal layout primitive** — added to `_PAGE_BLOCK_CATALOG` so the same Two-panel-row block the homepage offers is now in the page admin's layout-builder palette. When applied to a page, `split` expands into a real 2-column `container` (`display: grid`, `grid_columns: "1fr 1fr"`) holding two child containers, one per panel. New `_instantiate_preset_entry(entry)` helper in `routes.py` handles the expansion + recurses into `container` children so a layout authored with a Container holding e.g. a Heading + Paragraph stamps that exact tree onto the page.
- **Container is a real drop-zone in the layout builder** — drag any other block into it; the chrome shape mirrors split (head + drop-zone), one full-width drop area instead of two side-by-side panels. Serializer + hydrator round-trip the nested `blocks` array. `_normalize_blocks(allowed_types)` recurses into `container.blocks` with the same whitelist as the parent. Splits are blocked from being placed inside a container's drop-zone (keeps the tree shallow); container-inside-container is allowed.
- **Two-column showcase preset rebuilt** — was a flat `[image, paragraph, button, paragraph]` that relied on the (now-deleted) `pp_hero_split` renderer auto-magic to look like 2 columns. Now `[split{left:[image], right:[heading, paragraph, button]}, container{blocks:[heading, paragraph, list]}]` so it stamps a real 2-column hero + a single-column area underneath ready for a guidelines / cards / policy block.
- **Custom layout save accepts `kind=page`.** `frontend_custom_layout_save` and `_update` were rejecting page-kind layouts with "Unknown layout kind: page" because they only knew `homepage` / `footer`. Added a `page` branch + `_PAGE_LAYOUT_BLOCK_TYPES` whitelist; parameterised `_normalize_blocks(allowed_types=...)` so the same shape-recursing function serves all three.

### Changed — Public page renderer (`frontend/page.html`)

- **No more auto-injected page title.** Removed every site that auto-rendered `page.title` into the public page: the `pp_hero_split` macro (deleted), the wiki-mode header `<h1>` (deleted), the empty-page fallback `<h1>` (deleted). Page now renders ONLY the blocks the admin placed in the layout — every visible element traces back to a block in `blocks_json`. The page title remains in the `<title>` browser tab and the admin's edit screen.
- **No more auto-split-into-hero magic.** The `pp_hero_split` macro used to detect an image in the first untitled section and rewrite the section into a fake 2-column hero with auto-promoted lead paragraph + auto-injected `<h1>`. With the new layout system using explicit `container` blocks for columns, that auto-magic is redundant and confusing — the structure card couldn't see through it. Stripped along with the `_link_only_re` CTA-detection regex (paragraphs whose entire content was a single markdown link no longer auto-promote to primary buttons; admins use a Button block).
- **No more auto-numbered-step-card promotion.** Unordered list blocks used to render as a numbered `<ol class="fe-pp-steps">` with hover lift + accent-tinted border. Now they fall through to the standard `_blocks.html` renderer which honours `d.ordered` — `<ul>` for unordered, `<ol>` for ordered.
- `pp_section` is now a straightforward "render section title (if set) + blocks in order"; the `pp_block(b, is_lead=False)` parameter is gone.

### Fixed — Dark mode

- **15 sites in `app.css` referenced undefined CSS variables** (`var(--surface, #fff)`, `var(--surface-alt, #f8fafc)`, `var(--surface-2, #f8fafc)`, `var(--ink, #0f172a)`, `var(--ink-muted, #64748b)`) with hardcoded light-mode hex fallbacks — `--surface*` and `--ink*` are not defined in any theme, so the fallbacks always rendered, leaving the BlockEditor / focus modal / page-bg preview / button colour pickers / container colour pickers / meeting-list filters / location lines / etc. with light backgrounds + dark text under the dark theme. Replaced every instance with the real theme tokens (`--panel`, `--panel-2`, `--text`, `--muted`).
- **BlockEditor visual hierarchy reworked** so blocks read as elevated cards in both light + dark mode: `.be-section` uses `--panel-2` (slightly tinted from modal panel), `.be-block` uses `--panel` (clean elevated card), `.be-block-head` uses `--panel-2` (sub-zone tint). Inputs / textareas / selects in `.be-body` now explicitly set `--panel` background + `--text` color + `--border` border + 6px radius + 6/10px padding so they stop rendering with browser-default white-on-white in dark mode. `.be-section-title` becomes a proper inset input with the same chrome.
- **`is-invalid` colour states** (container colour text, button colour val) use `var(--danger)` with `color-mix(in srgb, var(--danger) 12%, transparent)` for the tint, instead of hardcoded `#ef4444` / `rgba(239, 68, 68, 0.08)` / `#b91c1c`.

### Added — Tooling

- `scripts/restore_chat_page.py` — one-shot recovery for the seeded `/chat` page if a destructive layout-apply (or any other event) wiped its content. Rebuilds `page.blocks_json` to match the showcase layout's stamped shape with the original WhatsApp content filled in: section 1 (untitled, 2-column hero) gets the WhatsApp logos image + intro paragraph + "Join us on WhatsApp" CTA + community-chats follow-up; section 2 (untitled, single-column container) gets the Chat Conduct Policy heading + intro + bulleted guidelines + closing paragraph with the privacy link. Mirrors `_blank_page_block("container")["data"]` so re-applying the showcase layout in the admin is a no-op for the structural shape. Idempotent. Run from the host: `python3 scripts/restore_chat_page.py`.

### Added — Page width formatting

- **Boxed / Full-width toggle on every page**, with a slider for max-width when boxed (640–1600 px) and a side-padding % when full-width (0–20% viewport gutter). Three new `Page` columns (`width_mode`, `max_width`, `full_padding_pct`) with matching `_migrate_sqlite` entries. The form lives in a new "Page width" card directly beneath Page settings; sliders show their live value via `<output>`; the inactive control's label hides when toggling so the panel stays focused. Public renderer applies the selected mode as inline style on `.fe-pp-shell` (max-width or padding-left/right vw). The hardcoded `max-width: 760px` on `.fe-pp-shell` was also removed — it was overriding the new inline style.

### Changed — Wiki mode is now a layout, not a page setting

- **Standard / Wiki layout-style toggle removed** from the page edit form. Every page is `template = 'standard'` — the column is kept for back-compat but the save route always writes that value. Public renderer's wiki branch deleted; `frontend/page.html` has a single render path now.
- **`toc_sidebar` block** — new universal block type that renders a sticky on-page table of contents, built at request time from every Heading block on the page (`_collect_page_headings` walks containers too). Settings on the block: title (default "On this page"), max heading level to include (h2..h6), sticky toggle, sticky top-offset px. Heading blocks now stamp `id="<slug>"` so the TOC links work; duplicate heading text gets `-2`/`-3` suffixes. Hides on viewports under 880 px to avoid sticky-on-mobile UX.
- **Wiki layout preset** (`page-wiki`) — seeded prebuilt: a `split` with two heading+paragraph pairs on the left and a `toc_sidebar` on the right. The legacy wiki-template path renders identically by selecting this preset.

### Added — Per-block typography

- **Shared typography panel** in the BlockEditor exposing Font family, Font size, Weight (Theme default / 400 / 500 / 600 / 700 / 800), Colour (swatch + hex + clear), Alignment (Auto / Left / Center / Right / Justify), Line height. Wired into Heading, Paragraph, and List blocks. Each setting saves to the block's `data` and renders as inline `style` on the public element — empty values short-circuit so unedited blocks stay clean HTML.
- **Heading levels expanded to H2..H6** (was H2..H5).
- **List block — Marker style** dropdown (Theme default / Disc / Circle / Square / Numbered 1. / Lower-alpha a. / Upper-roman I.) — applied as `list-style-type`. Plus the shared typography panel.
- **Image block — Width slider** (20%–100%), Alignment toggle (Left / Center / Right), Caption colour, Caption size. Caption styling applies as inline style on the `<figcaption>`.
- **Font dropdown options** are populated from `window.tspFonts`, injected by the page-edit template at boot from `frontend_fonts()` + `font_stack(key)` — new admin-uploaded `CustomFont` rows show up automatically.

### Added — Drag-drop composition in the main view

- **Block palette** (`structure_block_palette` macro) sits below the active layout structure card. Each tile (Two-panel, Container, Heading, Text, Image, Button, List, Callout, Video, Code, Divider, Wiki sidebar) is HTML5-draggable. Drop into any structure-card zone → mints a fresh block from the catalog's blank defaults with a new `id` and inserts it. The Two-panel tile expands into a 2-column grid container with two empty inner containers (matches the showcase preset's stamping logic).
- **Sortable.js zones throughout the structure card** — every column cell, single-block row, and the orphan bin is a drop target (single shared group `be-zone`). Drag any pill within a zone to reorder, between zones to move (column → orphan, orphan → column, column-A → column-B, etc.). On every drop, JS walks the DOM and reconstructs `sections[]` from each pill's `data-block-payload`, respecting which zone it landed in (round-tripping inner-container `data.blocks` per column for the showcase pattern). The new JSON writes to `#page-blocks-json` and dispatches an `input` event so the sticky save bar lights up.
- **Top-level drag-drop** — the rows container (`.fe-page-structure-rows`) is itself a drop target (`data-be-zone="root"`). Dropping a Container or Two-panel palette tile at the top level mints a new row at the cursor position; dropping a leaf-type tile creates a `row-single` section. Drop position is computed from `event.clientY` against existing rows so the new row lands above whichever row's midpoint is below the cursor (or appended if past the last row). An empty-state placeholder ("Drop a Container or Two-panel here…") appears when the active layout has no rows.
- **Row reorder** — separate Sortable instance on the root zone (group `be-rows`, `pull: false`, `put: false`) so pill drags never trigger row drags and vice versa. Drag handles: `.fe-page-structure-row-label` (multi-column rows) and a new `.fe-page-row-handle` grip (row-single rows). On drop, `syncStateFromDom` rebuilds `sections[]` in the new row order.
- **Hover preview popover** on every pill (active layout + orphan bin). Server-side `_block_preview(b)` produces a typed payload (`{kind: 'text'|'image'|'list'|'code', label, text, src, subtext}`) stamped onto each pill as `data-preview`. Floating fixed-position card renders text excerpts, image thumbnails, item counts, button label/URL — auto-positioned, viewport-clamped, auto-hides on mouseout/focusout.
- **Always-expanded settings panels** in BlockEditor — every `<details>` (Layout / Spacing & width / Background & border / Hover / Typography) opens by default so settings are visible without an extra click.
- **Container/2-col Settings buttons** in each row's label gutter — opens BlockEditor focused on that container so flex/grid/spacing/visual/hover panels are reachable in one click.

### Added — Orphan bin

- **Layout switch is now non-destructive of edited content**. When applying a new layout, blocks displaced from the previous layout's untitled (structural) sections aren't wiped — they're swept into a special `_orphans=true` section and surfaced in the editor as a separate "Unplaced blocks" card. The admin drags them back into the new layout's columns or rows when ready. `_block_has_content` filters out empty placeholders so the bin doesn't collect noise. Existing orphan-bin contents survive across multiple layout switches (orphans of orphans). Orphan sections never render publicly.

### Added — Remove buttons (with auto-orphan)

- **× delete on every pill** (subtle by default, fades in on pill hover/focus, turns red on its own hover). Click → `confirm("Remove this block?")` → DOM removal → `syncStateFromDom`. The pill markup changed from `<button>` to `<div>` so the × can be a real nested `<button>` (avoids invalid HTML), and a delegated click handler keeps the click-to-edit/modal-open path working for both server-rendered and dynamically-added pills.
- **Remove on container / 2-col rows** — sits in the row-label gutter alongside Settings. If the row holds child blocks, the confirmation message shows the count and the children move to the orphan bin (preserving full payloads, no data loss); if empty, simple confirm + remove. Row-single rows get a square × icon-button on the right.
- **Click forwarding** — page-edit IIFE exposes `window.focusPageBlock` + `window.remountPageBlockEditor`; `page_structure.js` calls them after every structural mutation so the modal-based BlockEditor always mounts against the latest tree on next open. Server-rendered pills stamp `data-pill-bound="1"` once their per-element handler is attached so the delegated fallback in `page_structure.js` doesn't double-fire.

### Internal — Structure tree wiring

- **`structure_page_tree` macro** consumes `_page_active_tree(page)` which now returns `{tree, orphans}`. `tree` entries: `{type:'block'|'columns'|'section_label', …}`. `orphans` entries: flat `{t, block_id}` pills. `_container_columns` parses `grid-template-columns: repeat(N, …)` / whitespace-separated tracks AND inlines one level of nested-container children so the visualisation matches the public render.
- **`structure_orphans_card` macro** renders the orphan bin (hidden when empty via `.is-empty`); JS toggles it as orphans come and go.
- **`structure_block_palette` macro** renders the always-on draggable source.
- Each pill carries `data-block-payload` (full JSON of the block) — `syncStateFromDom` walks the DOM and reconstructs `sections[]` purely from the pill payloads + zone context attributes (`data-be-zone`, `data-be-parent-block-id`, `data-be-col-index`, `data-be-row-block-id`).

### Changed — Layout picker polish

- **"Edit layout" button → "Change layout"** on the structure card — matches what it actually does (open the layout picker to switch layouts).
- **Custom layout is now a regular radio option** in the picker grid (top of the layout list), not a separate tile that opens the drag-drop builder modal. Selecting it submits with `layout_key=custom` → existing route records the choice without stamping → user is back on the edit page where the structure card's drag-drop + block palette let them build the layout in place. The drag-drop builder is still reachable via a smaller secondary "Build a reusable layout template…" button below the picker grid; helper text clarifies it's for designing saved templates that any page can pick from this list.
- **`(Customized)` badge on the structure card heading** — when the page's structural shape has been edited away from what the active prebuilt layout would stamp (added / removed / rearranged blocks, or anything in the orphan bin), the heading reads "Active layout — Two-column showcase (Customized)". `_page_is_customized(page, active_layout)` builds a structural-shape signature from both the page and a fresh stamp of the layout (ignoring user-content fields like text / md / src / items / IDs) and compares. Customized = structural-only changes; pure content edits don't trigger the badge.
- **Prebuilt layout templates can ship styling overrides** — `_instantiate_preset_entry` extended to merge a `data` dict from each entry on top of the type's blank defaults (containers, splits, leaves all supported). Splits also accept `data_left` / `data_right` for per-panel styling so a layout can independently style each column. Updated showcase + wiki seeds to ship structural choices (gap, grid_columns) as overrides; the user inherits these at apply time and can edit them via the block's settings panel.

### Added — Image block media browser

- **Browse library / Upload new buttons** next to the Image source URL input. Browse opens a dedicated picker modal showing a thumbnail grid of every image in the MediaItem catalog (PNG / JPG / WEBP / GIF / SVG / AVIF / BMP). Auto-loads from new `/tspro/files/images.json` endpoint (paginated 200 max, optional `?q=` substring filter against original filename). Click a tile → sets the block's `data.src` to `/pub/<filename>`, closes modal, live preview updates. Search field in the modal head filters client-side as the admin types.
- **Drop-zone uploader** at the top of the picker modal — accepts file-picker click OR drag-and-drop (multiple files supported). Streams to existing `/tspro/files/upload` endpoint with the page's CSRF token; on success the grid auto-refreshes. If the picker was opened with a pending pick callback (admin clicked Browse to choose), the FIRST uploaded file gets auto-selected and modal closes — zero extra clicks for the "I'm uploading something fresh" path.
- **Upload new** on the block bypasses the grid: pops the OS file picker, uploads, immediately sets `data.src` to the new file's URL.
- Modal lazy-creates on first open. Lives at `<body>` level so it stacks above the per-block focus modal.

### Fixed — Save bar reliability + edit-modal rendering

- **Newly-dragged blocks vanished on save.** The form's submit + formdata handlers were unconditionally writing to the hidden `blocks_json` input from BlockEditor's serialised state. When the modal-based BlockEditor was never mounted (admin only edited via the structure card's drag-drop), `serialise()` returned null and the handlers wiped the hidden input — silently discarding everything `syncStateFromDom` had written there. Made both handlers no-op when the editor isn't mounted, since the structure card already keeps the hidden input authoritative on every drop.
- **Edit modal had no controls for newly-dragged blocks.** The delegated click handler in `page_structure.js` opened the modal and called `focusPageBlock` but never called `ensureEditor()` to mount the BlockEditor — so the modal body was an empty div. Exposed `window.ensurePageBlockEditor = ensureEditor` from the page-edit IIFE; the delegated handler now calls it before focusing. Two `requestAnimationFrame` ticks (matching the per-element handler): first to mount, second to scroll-and-focus.
- **Save bar didn't appear for drag-drop changes.** `syncStateFromDom` now dispatches `input` THREE ways for reliability: on the hidden input (canonical bubbling path), on the form directly (guarantees the form's listener fires even when bubbling is interrupted), and as a defensive last resort directly toggles `#fe-save-bar.hidden = false` if it's still hidden a tick after the events fire.
- **Save bar didn't appear for changes inside a block's edit modal.** BlockEditor's `notifyChange()` fires `input` on `#page-editor-root`, but that root sits inside the focused-edit modal which is rendered OUTSIDE the page-edit form — so the bubble never reached the form-level listener. Added a capture-phase `input` listener on the modal element that re-dispatches an `input` event onto the page-edit form (which the save-bar IIFE picks up + adds the form to its `dirty` set).
- **"Settings" button on container rows opened a blank modal.** The Settings button carries `data-page-block-id` (it's the entry point for editing the container), but the click handler's overly-broad guard `if (e.target.closest('button')) return;` matched the button itself and bailed before mounting the editor. Tightened the guard to skip ONLY when the click landed on an inner remove button (`[data-be-remove-block]` / `[data-be-remove-row]`). Settings buttons now fall through to `ensureEditor()` + `focusBlock(id)`.
- **Heading block had no visible text input.** Recent dark-mode CSS added `width: 100%` to all inputs/selects inside `.be-body`. Inside the heading's `.be-row` flex container, the level select also got `width: 100%`, squeezing the text input. Restructured the heading editor to two separate labeled rows ("Level" + "Heading text") instead of cramming both into one `.be-row`. Also patched the underlying CSS so any future side-by-side layouts behave: `.be-body .be-row > select { width: auto; flex: 0 0 auto; }` and `.be-body .be-row > input[type=text] { flex: 1 1 0; min-width: 0; }`.

### Changed — No invisible chrome (page styling traces to block data)

- **Container + image defaults are now fully unstyled.** `_blank_page_block("container")` ships with `padding: "0", gap: "0", width_mode: "full", max_width: 0` (was `1rem`/`1rem`/`boxed`/`1160`). A freshly-dropped Container behaves like a plain `<div>` until the admin styles it. Same in JS BlockEditor + `page_structure.js` BLANK_DATA. Image defaults: `align: ""` (was `'center'`) — figure inherits its container's text-align rather than auto-centering.
- **Stripped CSS-imposed chrome on the public page renderer:**
  - `.fe-pp-figure img { border-radius: 18px; box-shadow: var(--fe-shadow-lg, ...); }` — every image got 18 px rounded corners + drop shadow regardless of block settings.
  - `.fe-pp-figure { margin: 36px 0 32px; text-align: center; }` — every figure got vertical margin + center alignment baked in.
  - `.fe-pp-section { margin-top: 64px; padding-top: 56px; border-top: 1px solid var(--fe-border); }` — top hairline + padding chrome between sections.
  - `.fe-pp-section .fe-pp-prose { max-width: 640px; margin-inline: auto; } p { text-align: center; }` — every paragraph in a section auto-centered + clamped to 640 px.
  - `.fe-pp-section-title { text-align: center; }` — section titles auto-centered.
  - `.fe-pp-figure figcaption { color: var(--fe-ink-soft); font-size: 0.9375rem; }` — caption auto-styled with muted colour + smaller font.
  - `.fe-pp-has-bg .fe-pp-section { background: var(--fe-color-surface); border: 1px solid var(--fe-border); border-radius: 22px; padding: 40px 44px; }` (light + dark variants + mobile media queries) — pages with a bg image auto-wrapped every section in a white card with border, radius, padding, and a 50px box-shadow on dark.
  - All matching dark-mode + media-query overrides removed too.
- **`pp_container_styles` `max-width: 0px` guard** — added `_mw > 0` check so a freshly-flipped container in boxed mode without `max_width` set doesn't render with `max-width: 0px` and collapse.
- Mirrored to `_blocks.html` so the shared block renderer applies the same minimal defaults.
- **Memory rule saved**: `feedback_no_invisible_chrome.md` indexed in `MEMORY.md` — every visible style on a frontend page must trace back to either a Page setting or an explicit block setting; CSS in `frontend.css` cannot auto-apply backgrounds, borders, shadows, border-radius, text-align, auto-margins, or padding chrome the admin can't see in any edit modal. Reading-comfort defaults (font-size, line-height, theme colour) are explicitly carved out as typography rather than visual chrome.

### Added — Recursive nested-container rendering

- **For two-column blocks: containers can be nested inside each column.** Refactored the structure tree to be fully recursive — every container at any depth becomes a `'columns'` node with its own `block_id`, drop zones, and Settings + Remove buttons. Cells contain other tree nodes recursively. A 2-col container holding two inner containers (each with their own children) renders as `columns(outer)` → 2 cells → each cell holds `columns(inner)` → that cell's content. Goes as deep as the data nests.
- **Macro recursion** — `structure_page_tree` split into a self-referencing `render_tree_node` macro called from cell contents, so server-rendered output mirrors the block tree exactly.
- **Client-side recursion** — `reconstructBlocksFromZone(zone)` walks a cell's direct children: pills become block payloads, nested `.fe-page-structure-row--split` rows become container payloads (rebuilt via `rebuildContainerFromRow`). New `makeNodeFromPayload(payload)` returns either a pill (leaf) or a row (container) so cell hydration recurses too. `bindZones()` runs after every drop so newly-added nested zones become Sortable + drop targets immediately.
- **Drop handler nesting** — when a Container or Two-panel is dropped INTO a column cell (`data-be-zone="container-col"`), the new element is a row (not a flat pill) inserted at the cursor's vertical position, matching what the server would render on next page load. Visual state stays consistent without re-render.
- **`makeRowSplit` two-pattern hydration:** showcase pattern (all direct children are containers, count matches `nCols`) maps each cell to one inner container; flat pattern distributes children round-robin. Single-column containers no longer auto-provision an inner-container wrapper — they hold direct children flat, matching what "I just dropped a Container here, it's empty" expects.
- **Self-reference bug fix** — original `rebuildContainerFromRow` showcase branch wrote `innerContainer.data.blocks = [innerContainer]` (the cell zone now contains the inner-container's row, which reconstructs to the inner container itself). Created circular reference → `JSON.stringify` threw → save bar never fired → next drag attempt infinite-looped through `findContainerPayload`. Rewrote so each cell's reconstructed contents ARE the parent's direct child slot (showcase detection: every cell holds exactly one container payload).

### Added — Auto / manual dark-mode toggle on color settings

- **Reusable `colorPickerWithDarkMode({value, valueDark, mode, onChange})` helper** in BlockEditor — renders three rows: light swatch + hex + Clear (existing pattern); mode toggle `[Same | Auto | Manual]`; manual dark swatch + hex + Clear (visible only in Manual mode); auto-derived preview chip with swatch dot (visible only in Auto mode). `onChange(light, dark, mode)` fires on every state change; `dark` is `''` for Same, the auto-derived hex for Auto, or the picked hex for Manual — renderer doesn't have to know about modes, just emits `dark` as a CSS variable when non-empty.
- **`deriveDarkMode(hex)` algorithm** — parses hex → HSL, inverts the lightness component (1 - L), keeps hue + saturation intact, converts back. `#1a1a1a` → `#e5e5e5`, `#4a90e2` → similar mid-luminance blue. Returns `''` for invalid input.
- **Wired into Typography Color** (heading / paragraph / list) — `d.color`, `d.color_dark`, `d.color_dark_mode`.
- **Wired into Container Background + Border colour** — `d.bg_color`/`d.bg_color_dark`/`d.bg_color_dark_mode` and `d.border_color`/`d.border_color_dark`/`d.border_color_dark_mode`.
- **Server defaults extended** — `_blank_page_block` adds `_dark` (`''`) and `_dark_mode` (`'same'`) for these three fields. Existing pages without them fall through cleanly via `dict.get()`.
- **Renderer emits CSS variables** — `typo_style` + `pp_typo_style` emit `--tsp-color-dm: <hex>` when `color_dark` is non-empty. Container styles emit `--tsp-bg-dm` and `--tsp-border-dm` similarly.
- **Three global dark-mode rules** — `html[data-theme="dark"] [style*="--tsp-<prop>-dm"] { <prop>: var(--tsp-<prop>-dm) !important; }` for color, background-color, and border-color. The `[style*="--tsp-…"]` attribute selector keeps each rule narrow; `!important` is needed because inline styles otherwise win over any cascade rule on the same property.

### Changed — Dark-mode `.fe-btn-primary` defaults

- **Background:** `#e2e8f0` → `#052566` (deep navy).
- **Text:** `#0b1026` → `#e2e8f0` (off-white).
- **Hover bg:** previously flashed to `#fff` → now `color-mix(in srgb, #052566 80%, #fff 20%)` so the hover stays in the same colour family.
- **Hover text:** kept at `#e2e8f0` so contrast doesn't flip mid-hover.
- The two scoped overrides (`.fe-meeting-card-actions .fe-btn-primary` uses `#1e3a8a`; `.fe-hero-cta .fe-btn-primary` derives from the admin's per-button colour pickers via `color-mix`) are explicit per-context choices and were left intact.

### Added — List block: display styles + per-card style settings

- **`display_style` field** on the list block with five options: Plain (default `<ul>`/`<ol>` with the existing Marker style dropdown), Numbered cards (the original `.fe-pp-steps` look — circular numeral + soft card per item), Checklist (`✓` mark in a brand-tinted pill), Arrow list (`→` mark in a neutral pill), Inline pills (rounded chips that flow horizontally + wrap). UI dropdown auto-hides the Marker style row when a non-plain display style is selected. Existing list blocks (no `display_style` field) render through the plain branch unchanged.
- **Card style settings panel** appears in the list editor when Numbered cards is selected. Exposes: card background (with auto / manual dark-mode toggle), border colour (with dark-mode toggle), border radius (px), padding (CSS shorthand), gap between cards (CSS gap value), shadow preset (None / Subtle / Medium / Large / Dramatic), Hover lift checkbox (toggles the lift + shadow on hover), number circle background colour (with dark-mode toggle), number circle text colour (with dark-mode toggle). Renderer emits inline styles + CSS custom properties on `.fe-pp-steps` (gap), `.fe-pp-step` (bg / border / radius / padding / shadow + hover-lift vars), and `.fe-pp-step-num` (bg / colour). Dark-mode counterparts ride along as `--tsp-bg-dm` / `--tsp-border-dm` / `--tsp-color-dm` so the existing global rules swap them under `html[data-theme="dark"]`.
- **List card border style now mirrors `.fe-meeting-card`** — `border: 1px solid var(--fe-accent)` + `border-radius: 16px` (was `1px solid var(--fe-border)` + 14 px) and the same hover lift recipe (`translateY(-2px)` + `0 8px 28px rgba(15,23,42,0.10)` shadow). Dark mode pairs both card families on `#131a33` / `#1f2a44`.
- **List cards flush against neighbours** — stripped the 28 px top margin baked into `.fe-pp-steps` and the auto-spacing rules between cards lists and adjacent prose blocks (`.fe-pp-steps + .fe-pp-prose { margin-top + muted color + smaller font + center }` and `.fe-pp-section .fe-pp-prose:has(+ .fe-pp-steps) { margin-bottom: 28px }`). Container `gap` is now the only source of inter-block spacing.
- **Hover lift toggle wired through CSS variables** — `.fe-pp-step:hover` now reads `var(--fe-pp-step-hover-lift, 1)` and `var(--fe-pp-step-hover-shadow, 0 8px 28px rgba(15,23,42,0.10))`. The card-style settings panel sets these to `0` and `none` respectively when the admin unchecks "Hover lift", so the lift + shadow are suppressed without touching the default rule.

### Added — Markdown enabled in list items + Text blocks

- **List items support markdown links** — added a `markdown_inline` Jinja filter that runs the same markdown + bleach pipeline as `markdown` but strips the single outer `<p>` wrapper for single-paragraph inputs. Multi-paragraph inputs keep all their tags. Switched all 10 `item|markdown` usages in `_blocks.html` + `frontend/page.html` to `item|markdown_inline` so list items can carry inline markdown (links, bold, italic, code spans) without the wrapping paragraph fighting parent inline elements (`.fe-pp-list-text` is a `<span>` — invalid to nest a `<p>` there). Editor placeholder updated: "List item (supports markdown — e.g. `[link](https://example.com)`)".
- **Paragraph (Text) blocks support full multi-line markdown** — switched paragraph rendering from `|markdown` (which required users to insert blank lines before lists/headings to be parsed) to `|markdown_block` (auto-inserts those blank lines via `_markdown_block_breaks`). Authors can now write `**bold**`, `*italic*`, `[link](url)`, `# heading`, `> quote`, `- list`, `` ```code``` ``, tables, etc. — Python-Markdown parses them all without the admin having to think about blank-line spacing rules. Editor placeholder rewritten with concrete examples; textarea bumped 5 → 6 rows.

### Fixed — Drag-drop reconstruction edge cases

- **Newly-dragged Container into a cell vanished on save** (regression after recursive nesting). `findContainerPayload(blockId)` only walked `sections` (the pre-drag state), so a brand-new container minted by a palette drop wasn't findable — the reconstruction's row branch did `if (!containerPayload) return;` and bailed without recursing into the new container's cell or pushing the container itself. The container was lost; blocks dragged INTO it were rescued to the orphan bin by the safety net but the container chrome was gone. Fix: maintain a `containerPayloadById` Map seeded from `sections` at boot AND populated by every code path that mints a fresh container payload (`makeRowFromPayload`, `makeNodeFromPayload`, the drop handler). `findContainerPayload` checks the map first (O(1) lookup), falls back to walking sections. Map gets re-seeded after each `syncStateFromDom` so deleted containers fall out and don't accumulate.
- **Self-reference circular bug fix in `rebuildContainerFromRow`.** The showcase-pattern branch was double-recursing — `innerContainers[idx].data.blocks = reconstructBlocksFromZone(zone)` produced `[innerContainer1Payload]` from a cell that contained the inner container's own row, so we were assigning `innerContainer.data.blocks = [innerContainer]`. `JSON.stringify` threw on the cycle, the hidden input never updated, save bar never fired, and `findContainerPayload` infinite-looped on subsequent drags. Rewrote: each cell's reconstructed contents ARE the parent's direct child slot (showcase detection: every cell holds exactly one container payload).
- **Lost-block safety net** in `syncStateFromDom`. Snapshots every block id present BEFORE the reconstruction; after, walks the new sections and any missing id gets pushed to the orphan bin (with the original payload) instead of being silently lost. Empty containers don't get rescued; leaf blocks and non-empty containers do. Container nesting is flattened on the way to the bin (a lost container becomes an empty wrapper) since its lost children would already have been rescued individually. Console-warns when it fires so the regression is visible. The orphan card auto-reveals + count badge updates so the admin sees the rescued blocks immediately.
- **Orphan bin always reachable.** Was `display: none` when empty (so admins couldn't drag blocks INTO an empty bin to park them). Now `opacity: 0.6` + a "Drop blocks here…" placeholder message that hides as soon as a pill lands. Bin is a stable drop target; the safety net's rescued blocks have a clear destination.

### Added — Recursive nested-container rendering

- **Containers can be nested inside cells** — `_block_node` (replaces `_container_columns`) recursively walks blocks: every container becomes a `'columns'` tree node (single- or multi-cell) with its own `block_id`, drop zones, Settings + Remove buttons. Cells contain other tree nodes recursively. A 2-col container holding two inner containers (each with their own children) renders as `columns(outer)` → 2 cells → each cell holds `columns(inner)` → that cell's content. Goes as deep as the data nests.
- **Macro recursion** — `structure_page_tree` split into a self-referencing `render_tree_node` macro called from cell contents.
- **Client-side recursion** — `reconstructBlocksFromZone(zone)` walks a cell's direct children (pills become block payloads, nested `.fe-page-structure-row--split` rows become container payloads via `rebuildContainerFromRow`). New `makeNodeFromPayload(payload)` returns either a pill (leaf) or a row (container) so cell hydration recurses too. `bindZones()` runs after every drop so newly-added nested zones become Sortable + drop targets immediately.
- **`makeRowSplit` two-pattern hydration** — showcase pattern (all direct children are containers, count matches `nCols`) maps each cell to one inner container; flat pattern distributes children round-robin across cells, with both pills and nested rows rendered via `makeNodeFromPayload`. Single-column containers no longer auto-provision an inner-container wrapper — they hold direct children flat.
- **Drop handler nesting** — when a Container or Two-panel is dropped INTO a column cell (`data-be-zone="container-col"`), the new element is a row (not a flat pill) inserted at the cursor's vertical position, matching what the server would render on next page load. Visual state stays consistent without re-render.

### Added — Auto / manual dark-mode toggle on color settings

- **Reusable `colorPickerWithDarkMode({value, valueDark, mode, onChange})` helper** in BlockEditor — renders three rows: light swatch + hex + Clear; mode toggle `[Same | Auto | Manual]`; manual dark swatch + hex + Clear (visible only in Manual mode); auto-derived preview chip with swatch dot (visible only in Auto mode). `onChange(light, dark, mode)` fires on every state change; `dark` is `''` for Same, the auto-derived hex for Auto, or the picked hex for Manual — renderer doesn't have to know about modes, just emits `dark` as a CSS variable when non-empty.
- **`deriveDarkMode(hex)` algorithm** — parses hex → HSL, inverts the lightness component (1 - L), keeps hue + saturation intact, converts back. `#1a1a1a` → `#e5e5e5`, `#4a90e2` → similar mid-luminance blue.
- **Wired into Typography Color** (heading / paragraph / list), **Container Background + Border colour**, and the new **list card style fields** (card bg, card border, number bg, number text).
- **Server defaults extended** — `_blank_page_block` adds `_dark` (`''`) and `_dark_mode` (`'same'`) for these fields. Existing pages without them fall through cleanly via `dict.get()`.
- **Renderer emits CSS variables** — `typo_style` + `pp_typo_style` emit `--tsp-color-dm: <hex>` when `color_dark` is non-empty. Container styles emit `--tsp-bg-dm` and `--tsp-border-dm` similarly. List cards emit `--tsp-bg-dm` / `--tsp-border-dm` on `.fe-pp-step` and `--tsp-bg-dm` / `--tsp-color-dm` on `.fe-pp-step-num`.
- **Three global dark-mode rules** in `frontend.css`:
  ```css
  html[data-theme="dark"] [style*="--tsp-color-dm"]  { color: var(--tsp-color-dm) !important; }
  html[data-theme="dark"] [style*="--tsp-bg-dm"]     { background-color: var(--tsp-bg-dm) !important; }
  html[data-theme="dark"] [style*="--tsp-border-dm"] { border-color: var(--tsp-border-dm) !important; }
  ```
  The `[style*="--tsp-…"]` attribute selector keeps each rule narrow; `!important` is needed because inline styles otherwise win over any cascade rule on the same property.

### Changed — Edit modal polish

- **Removed "← View all blocks" button** from the focused-edit modal head. The associated JS (focus-clear button reference, click listener, hidden-toggle calls inside `clearFocus` / `focusBlock`) is gone. `clearFocus()` now also runs whenever any close affordance fires (`×` icon, Done button, backdrop) so the next pill click lands in a fresh focus regardless.
- **1 rem gap between modal title and × close button** — `.fe-page-edit-modal .modal-head { gap: 1rem; }` plus `.fe-page-edit-modal .modal-head > .icon-btn[data-close] { margin-left: 1rem; }` for the belt-and-braces case where browser flex `gap` doesn't honour cleanly.

### Changed — Page edit form: three cards merged into one

- **Page settings + Page width + Background → single `.fe-page-settings-card`.** Three subsections separated by 1 px hairline + an inline `<h3>` sub-heading paired with the muted helper text. First subsection's border is suppressed via `:first-of-type`. Sub-heading uses `flex` so the muted helper sits inline on wide viewports and wraps below on narrow. All form input names (`title`, `slug`, `is_published`, `width_mode`, `max_width`, `full_padding_pct`, `bg_image`, `clear_bg`, `bg_mode`, `bg_tile_scale`) unchanged — the save route's form parsing keeps working without changes.

[Unreleased]: https://github.com/hyprlab/trusted-servants-pro/compare/v1.8.6...HEAD
