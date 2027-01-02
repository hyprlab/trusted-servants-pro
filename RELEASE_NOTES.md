# Release Notes

User-friendly, scannable summary of every Trusted Servants Pro version
bump. The deeper, version-by-version implementation log lives in
[CHANGELOG.md](CHANGELOG.md).

The newest entry also appears in the app, in the dashboard's What's new
widget.

## Unreleased

## 6.21.1 — 2027-01-02 (latest)

Fixes:

- security flaws in Pillow, which resizes uploaded images

## 6.21.0 — 2027-01-01

Changes:

- Approve & create user, Reply and Delete buttons in each access request
- Mark handled and Archive removed from access requests
- Access requests marked as replied or approved
- Open and Closed tabs for access requests

Fixes:

- stray line at the end of side columns

## 6.20.1 — 2027-01-01

Changes:

- List pages highlight one row in the side panel; the other filters have radio buttons

## 6.20.0 — 2026-12-31

New features:

- Reset two-factor in Your Access, to move to a new phone or authenticator
- Admins can reset two-factor for someone who lost their authenticator, other admins included
- Help contacts in Settings > Global: one or two officers, admins or committees to show in Need help?
- Contact page can show the help contacts or any officer

Changes:

- Public Information Chair is an officer like any other, without a card of their own
- First-run setup asks who helps with TS Pro
- Contact page without its own subheading no longer mentions a public information committee

## 6.19.1 — 2026-12-31

Fixes:

- Markdown editor: numbered lists kept their old numbers when an item was removed, moved or pasted in
- Markdown editor: typing over whole lines in Firefox joined the next line to them

## 6.19.0 — 2026-12-31

New features:

- One editor for everything written in Markdown: the text looks finished while you write it, with the Markdown shown only where you type
- Tables, changed right in their cells
- Posts saved as HTML open as formatted text
- Announcements and events: date tags show the event's date while you write

Changes:

- No more separate preview beside announcements, events, stories, blog posts, readings, meeting descriptions, Zoom Tech Training, Email List updates and the Alert Bar

Fixes:

- Two-factor sign-in: someone with only an admin's password could skip the required setup
- Two-factor sign-in: a sign-in left open on the setup page could get in without a code
- Two-factor sign-in: the key being set up was readable in the browser's cookie

## 6.18.0 — 2026-12-31

New features:

- Run Book: every run book now has procedures for updating TS Pro from the terminal, automatic updates, managing the Docker containers, backups, restoring, TS Pro Relay and TS Pro Backup

Changes:

- Run Book: the outlines are listed by section
- Run Book: tables in procedures have lines, and less empty space around lists

Fixes:

- Run Book: the outline for restoring a backup named a screen that doesn't restore
- Run Book: lines to fill in looked like the rest in the PDF

## 6.17.0 — 2026-12-31

New features:

- Run Book: download the offline copy as a PDF

Fixes:

- Run Book: narrow columns in the offline copy beside a long note

## 6.16.0 — 2026-12-31

New features:

- Run Book: column with the website of each account and service

Changes:

- Run Book: Edit in the … menu of each row

## 6.15.0 — 2026-12-31

New features:

- Run Book: logos for accounts and services, found by name and sign-in page
- Run Book: icon chooser with app logos, Iconify and your own uploads
- Run Book: several two-factor methods for an account, each with its kind and icon

Changes:

- Yellow save bar in the bottom right corner of the window, and of Settings

## 6.14.0 — 2026-12-30

New features:

- Reset password: generate and assign a password for someone who can't open a link
- Run Book: Payment methods, assigned to the services they pay for
- Run Book: reminder before a card expires
- Run Book: switch for whether an account has two-factor authentication
- Run Book: Off option for the reminder of a service
- Login Screen: use an image as the background, uploaded or from the File Browser
- Login Screen: Warp, a transition that jumps through the stars

Changes:

- Run Book: Renewals are called Services, with what each is paid with
- Login Screen: Spectrum transition redone, with a different flow of colors each time
- Login Screen: Strata, Basalt and Stream transitions with other shapes and colors each time
- Login Screen: no transition on computers too slow for it, straight to the dashboard
- Login Screen: Warp is the transition of new installs
- Login Screen: Wave, Particles and the Lattice and Veil transitions are gone
- Run Book sidebar stays on its edit pages
- One search for the whole Run Book
- The yellow save bar of every edit page is above the account card

Fixes:

- the yellow save bar covered the end of a page, and the account card in the menu on phones

## 6.13.0 — 2026-12-30

New features:

- passwords are no longer emailed: people get a link that makes a strong one for them
- Reset password: get a link to pass on yourself, or stop the old password at once
- Watchtower: list of the password links sent

Changes:

- sign in with your email: no more usernames, but old ones still work
- password emails greet people by name
- new accounts get their first password from a link
- a new password signs the account out on every other device
- email of a new account: no list of what the role can do
- Run Book: people already in it come first under Link existing user
- the screen fades and slides in after every sign-in, also without a login transition

Fixes:

- reset link that skipped two-factor sign-in
- no reset emails with the email relay
- Recovery contacts form that did not open for editing

## 6.12.1 — 2026-12-30

Changes:

- Run Book: no made-up examples in empty fields

Fixes:

- "Leave without saving?" when saving a user, menu item, redirect or other edit panel

## 6.12.0 — 2026-12-30

New features:

- Run Book: choose a TS Pro user or Intergroup member when adding a person
- Run Book: people who are TS Pro users are labeled

## 6.11.1 — 2026-12-30

Fixes:

- no way to add someone to the Run Book without an account to sign in to

## 6.11.0 — 2026-12-30

New features:

- pick who can sign in to a Run Book account from a list of TS Pro users
- leaving a page with unsaved changes asks whether to save them

Changes:

- people and renewals in the Run Book are added on an account's page only
- Remove button instead of a checkbox for who can sign in to a Run Book account

## 6.10.0 — 2026-12-30

New features:

- Email Alerts in Settings: choose who gets each email about forms, access requests, backups and storage
- groups of people who get the same emails, such as Public information or Technical
- a switch for each email
- Run Book module for admins: procedures, accounts, renewals and people
- email reminders before a renewal is due
- list of the passwords to change when someone leaves
- who still needs a shared password after it changes
- offline copy of the run book to print or download

Changes:

- the yellow save bar goes away when the last change is undone
- "Send access requests to" and Storage Alert moved from Domain / Email to Email Alerts
- a form's Delivery tab has the same groups to choose from
- menu button that shows the sidebar while a side pane has taken its place

Fixes:

- no email about a recovery contact request reported as not theirs when sending through TS Pro Relay
- "Update available" and other messages beside a side pane instead of over it
- "Reload now" asks first when a side pane has unsaved changes

## 6.9.0 — 2026-12-30

New features:

- search in Settings that finds a setting as you type, by its name or a related word, and opens it

Changes:

- edit windows open as a side pane that moves the page over instead of covering it: users, passwords, locations, libraries, menu items, redirects, popups and the Customize lists
- Reset password opens inside the Edit user pane, with a back arrow

## 6.8.0 — 2026-12-29

New features:

- Phone and Computer switch for the preview in Website > Email style

## 6.7.1 — 2026-12-29

Changes:

- notification emails fit phone screens, with larger text and full-width buttons

## 6.7.0 — 2026-12-29

New features:

- email to admins when storage reaches 85%, on by default, with a switch in Settings > Domain / Email

## 6.6.2 — 2026-12-28

Changes:

- new default home screen icon for TS Pro admin

## 6.6.1 — 2026-12-28

Changes:

- Settings > Your Access lists only what your own role can do
- the Your role widget is gone from the dashboard

Fixes:

- first card came in late after a login transition on pages with dialogs
- heading above the table in Settings > Your Access was hidden

## 6.6.0 — 2026-12-28

New features:

- three new login transitions, Strata, Lattice and Basalt, in place of Prism

Changes:

- Stream is the login transition on new installs
- After a login transition, the sidebar and the page's cards slide into place one by one
- Slower motion in Veil and Stream
- The preview in Settings > Login Screen scrolls with the settings

Fixes:

- Settings stays on the same section after a page reload

## 6.5.0 — 2026-12-28

New features:

- three 3D login transitions: Prism, Veil and Stream
- the transitions play live in Settings > Login Screen, and full screen with a button

Fixes:

- the installer runs without a terminal, for example over SSH

## 6.4.0 — 2026-12-27

Changes:

- the Sign out question fades and slides in and out

## 6.3.0 — 2026-12-27

Changes:

- Sign out asks first

## 6.2.0 — 2026-12-27

Changes:

- the Marathon website moved to its own edition, the image `hyprlab/tspro:marathon`; an install that has it on should switch to that image before updating

Fixes:

- the dashboard's gauges still loading after you leave the page

## 6.1.3 — 2026-12-27

Fixes:

- people whose account waits for approval not being told how to claim a marathon

## 6.1.2 — 2026-12-27

Changes:

- marathons that aren't on around the clock say their daily hours and when they are on next
- marathon lists start with what is on now, then the next to start
- marathons with days off show on the calendar only on the days they have meetings
- the calendar file of a marathon over several days has an entry for each day

Fixes:

- marathons showing as live, and counting hours left, between meetings hours or days apart

## 6.1.1 — 2026-12-26

Fixes:

- the Claim it link on a marathon asking people to sign in instead of signing them up

## 6.1.0 — 2026-12-26

New features:

- fellowships can claim marathons an admin posted for them, and an admin hands them over

Fixes:

- a long site name running into the account button on phones on a Marathon website

## 6.0.3 — 2026-12-26

Fixes:

- the clock on the Night Shift homepage looking blank when no meetings are coming up

## 6.0.2 — 2026-12-26

Fixes:

- the Fellowships page of a Marathon website being visible to everyone while the website was turned off
- visits to pages at an address that both kinds of website use not being counted

## 6.0.1 — 2026-12-26

Fixes:

- the Request Access button showing on the sign-in page of a new install before setup is finished
- no message after a wrong password on the sign-in page when it was opened from a Request access link
- the TS Pro logo in the sign-in animation being all white and too large

## 6.0.0 — 2026-12-26

New features:

- a Marathon website module: a public site that lists marathon meetings from many fellowships
- search, filters and a day, week and month calendar for marathons
- marathon lists that keep loading as you scroll
- a marathon search that knows places worldwide: city, region, postal code or country, with misspellings forgiven
- online and in-person checkboxes on the marathon sign-up form, with city, postal code and country for groups that meet in person, and a home area for those that don't
- marathon meetings by the hour: pick one in the filters, or click it on the Night Shift clock
- a page with its own short address for each marathon, with the full schedule
- fellowship accounts: sign up, type the code sent by email, then post and update marathons without an admin
- sign-up settings for fellowship accounts: open to everyone, with approval or off, with a Cloudflare Turnstile check of its own
- password reset, unlock, editing and bulk delete of fellowship accounts by an admin, as for TS Pro users
- two-factor sign-in for fellowship accounts, turned on by the group or required by an admin for one account or all
- a Groups screen in TS Pro admin with the marathons of one group or fellowship at a time
- a Marathon website overview with visitor numbers and widgets you can pick and reorder
- a marathon schedule with every time slot laid out from the start to the end, ready to fill in
- online marathons on Zoom, Google Meet, Microsoft Teams, Discord, Room or any other link
- marathon schedules read from pasted text in any shape, or from a CSV file with a step to match its columns
- breaks between marathon meetings, such as 50-minute meetings that start every hour
- artwork and group logo uploads for marathons, saved as WebP with a JPEG version for link previews and older browsers
- adding and editing any marathon in TS Pro admin, for groups with or without an account
- ten themes for the Marathon website, each with a moving hero that follows the mouse
- a Marathon website that starts complete: the Night Shift theme, a logo, an icon, a link preview image, and Home, Post a marathon and About pages with their texts
- the meetings that are on, with Join buttons and a live ring of the time left, on the homepage and on a marathon's page
- marathon artwork that opens full screen, with zoom and pan
- pages that use the full width of the window on the Marathon website
- a favicon, home screen icon and link previews for the Marathon website, under Design & branding
- Marathon website logos for light and for dark backgrounds, the one that stands out picked on its own, in emails too
- a switch that keeps the Marathon website light or dark for every visitor
- Header and Footer screens for the Marathon website, with a Powered by link, mega menus, a utility bar, an alert bar, footer layouts and the page builder
- a donations section for the Marathon website: yearly costs, what has been given, what is still missing and who gets anything extra
- an About page for the Marathon website, with Points and Person elements in the page builder: what the site does, who makes it, their links and a donation button
- Design panels for the marathon elements in the page builder
- email styles that match every theme of the Fellowship and Marathon websites, under Email style
- a maintenance page that covers the public website while you work on it, with your own words and the time you expect to be back
- staging sync, website bundles and rollback snapshots for the Marathon website

Changes:

- The Header and Footer screens no longer say which layout the public site shows beside the page builder button
- The Web Frontend module is now called Fellowship website
- The page builder is labeled (alpha), and "Why alpha?" beside its button explains why
- Only one website can be on at a time, Fellowship or Marathon
- Customize on the Dashboard and the Fellowship website's overview opens as a drawer
- Emails name Trusted Servants Pro beside its icon in the footer
- Emails take the colors and fonts of the website that is on, unless another style is picked
- The logos in emails are inside the email, so they show in mail apps that block remote pictures; through TS Pro Relay this needs version 2.2.0
- a staging sync updates pages in place, so they keep their history
- a website bundle with only the Marathon website can't be imported by versions before 6.0.0
- a staging sync moves only the website that is on, and leaves the other one alone
- the link preview on the branding screen no longer has a thick gray edge
- the database reads and saves at the same time, so busy sites answer faster
- marathon pages many visitors ask for at once are sent from memory, and still change the moment something is saved
- TS Pro starts as many workers as the server has room for; `TSP_WORKERS` sets the number by hand
- going back to a page of the public website shows it at once; it loads again if anything on it changed
- the live meeting bar changes within 2 seconds of a meeting opening or ending, not 30
- pages load faster the first time: the Inter font is less than a third of its size, with every alphabet still there when a page needs it
- visits older than a year, or beyond the newest 500,000, are kept as daily totals

Fixes:

- custom icons and fonts could show another one, or nothing, after a staging sync or a website import
- temporary files of exports, decrypted backups and staging syncs stayed on the disk after the download
- Links in the page builder's text editor now look like links; click one to change its address, open it in a new tab or remove it
- The page builder no longer flashes a placeholder while you type or change a setting; the page updates as you go
- a new picture sometimes showing as broken to the first visitors
- the yellow save bar of the website screens staying away after a save, and text typed during a save getting lost
- Reload now on the update notice doing nothing; it now also asks first when there are unsaved changes, in the page builder too
- the live meeting bar dropping a meeting at midnight that was still going
- two meetings booked on one Zoom account at the same time going unnoticed when the first ran past midnight
- the bar for selected rows on list pages stacking its buttons instead of showing them in a line
- page builder sections, titles and column gaps keeping their desktop sizes on tablets and phones

## 5.3.1 — 2026-12-23

Fixes:

- the page builder using more memory than it needs

## 5.3.0 — 2026-12-23

New features:

- a warning on the backups page when a server is too small for large backups

Fixes:

- backups to TS Pro Backup using up the memory of a small server
- an interrupted backup restarting over and over

## 5.2.1 — 2026-12-20

Changes:

- The builder's Design color menu is now a popover that shows every design color

Fixes:

- pattern backgrounds slowing down or freezing the browser, most of all on long pages

## 5.2.0 — 2026-12-20

New features:

- A page's edit screen shows how the page looks as a Google search result

Changes:

- The Search and link previews tab is now Featured image and sharing on a page's edit screen, and Image and sharing on Branding
- The preview image on both is now called the featured image, and comes first on a page's edit screen
- Plain buttons in the TS Pro admin are white with a slight shadow, and turn light gray instead of blue when you point at them
- All buttons in the TS Pro admin, its sign-in page and the builder have the same corners
- No title above the Web Frontend menu

Fixes:

- the site's name twice in the browser tab and search results, on a page with the same name

## 5.1.2 — 2026-12-20

Changes:

- Info icons show their help when you point at them
- The Sharing tab of a page's edit screen and of Branding is now Search and link previews

Fixes:

- crowded fields and too much help text on a page's edit screen
- the Page URL named Address on its edit screen
- help text running off the side of a phone's screen

## 5.1.1 — 2026-12-20

Fixes:

- colors after a blank one in a dynamic background's palette moved up a place on the site
- the builder not offering back unsaved work made after a save, if it closed or crashed

## 5.1.0 — 2026-12-20

New features:

- Particles on any page, with eight effects and their speed, size, opacity and color
- Page settings in the builder, for a page's width, spacing and background, shown on the page as you change them

Changes:

- A page's Width and Background tabs move from its edit screen to Page settings
- Undo, redo and recovery of unsaved work cover a page's settings
- A page's background image is chosen from the File Browser
- The builder's animated backgrounds are named dynamic backgrounds

Fixes:

- a draft's new background or link-preview image lost on the next draft or on Publish
- images missing after restoring an older version of a page
- previews without a draft's or unsaved background image
- the old link-preview image's file deleted by previewing a page with a new one
- a page's background image deleted when a logo using the same file was replaced
- the dynamic background chooser previewing a Pattern tile in the wrong colors
- Pattern tiles fully saturated on the site instead of in the colors picked
- a Pattern tile's fourth color, background and gradient end ignoring dark mode

## 5.0.0 — 2026-12-17

New features:

- New page builder for pages and popups, with about a hundred new elements
- Design library of ready-made sections
- Entrance animations, custom classes, custom CSS and display conditions on any element
- Click a block in a page's preview to open it in the builder
- Make the site's header and footer in the builder, starting from an exact copy of the theme's
- Menu Builder and Header Builder elements for the header and footer: dropdown menus, a phone menu, a sticky or hide-on-scroll header
- Make mega menus in the builder, with their links, titles, buttons, section headings, search bar and sign-in buttons, and any other element
- Open a mega menu from the Site menu in the header's builder

Changes:

- Existing pages and popups open in the new builder unchanged
- Heading, Text, Image, Button, Icon, Video and Lottie blocks become the builder's own elements of those names, and look the same
- Container, Divider, List and FAQ blocks become the builder's elements of those names, Callout becomes Alert and Code becomes Code Block; a Style choice keeps the site's look or switches to the builder's own
- Builder colors offer the site's design colors and a dark-mode color: same, automatic or custom
- New default home screen icon for TS Pro admin
- Web Frontend is titled Web Frontend Admin in the sidebar button and at the top of its pages
- The Footer screen's row and column editor is replaced by the builder; custom footer layouts keep showing as they are and open in the builder unchanged
- Meeting, event and announcement pages show the same floating Edit button as pages and blog posts
- The Header screen's mega menu editor is replaced by the builder; existing mega menus open in it unchanged
- The Header screen's preview keeps the mega menu being edited open
- Watchtower shows one description beside its heading on every tab
- The builder shows animations, counters, sliders, marquees and moving backgrounds as they run on the site

Fixes:

- Video blocks with a YouTube or Vimeo link play in an embedded player
- Opening a Pro Tip on the meetings page no longer moves the tips in the other column
- The Header screen's mega menu preview opens with the site's animation and keeps the links' and buttons' hover effects

## 4.2.1 — 2026-12-14

Fixes:

- printed meeting list and contact list PDFs fetching their logo from the address a visitor's browser named
- reading PDFs failing when the text holds an image

## 4.2.0 — 2026-12-13

New features:

- Dynamic background style for the footer

## 4.1.1 — 2026-12-13

Changes:

- Settings top bar with the section name and close button

## 4.1.0 — 2026-12-13

New features:

- Custom favicon for TS Pro admin, with a reset to the default

Changes:

- Default sidebar logo spaced as in TS Pro Backup

Fixes:

- sidebar tool dock's Search tooltip cut off at the left edge

## 4.0.3 — 2026-12-13

Fixes:

- Web Frontend menu hover invisible in light mode

## 4.0.2 — 2026-12-13

New features:

- new installs start with a dynamic background on the sign-in screen; existing installs keep theirs

Changes:

- backup, import and email-sending progress cards no longer dim or blur the page behind them

## 4.0.1 — 2026-12-13

Changes:

- screens, emails and the installer say TS Pro or TS Pro admin where they said the portal
- Recovery Blue header links read Dashboard and Sign in, like the other headers

## 4.0.0 — 2026-12-12

New features:

- post-quantum encryption for off-site backups to TS Pro Backup (X25519 with ML-KEM-1024; needs TS Pro Backup 2.0 and a rotated keypair)
- post-quantum key exchange for SFTP backups when the server offers it, with an option to require it
- Test connection says whether a backup target is post-quantum

Changes:

- stored credentials re-encrypted with AES-256-GCM at first start (was 128-bit AES); 3.x cannot read them, and the database is copied to data/backups/tsp-before-4.0.db first
- passphrase-encrypted backup archives use AES-256-GCM and scrypt; older archives still restore
- sessions and forms signed with SHA-512; everyone signs in once more after upgrading

## 3.14.1 — 2026-12-12

Changes:

- sidebar Search, Notifications, Watchtower and Web Frontend as icon buttons in one card under the logo
- sidebar sections slide open and shut, with no divider lines

## 3.14.0 — 2026-12-12

New features:

- login screen backgrounds: linear, radial and conic gradients in any direction, and the dynamic backgrounds
- login screen particle color and opacity
- login screen text turns dark on a light background
- option to recolor the fellowship logo with the login screen text, in light mode, dark mode or both

Changes:

- new app icon
- rebuilt Login Screen settings, background first
- account card at the foot of the sidebar, with the light or dark button; Need help? moves to the Settings list
- Branding and Login Screen settings move from Appearance to their own sections under Administration
- fellowship logo at the top of the sidebar in place of the app name, no longer in the sidebar footer
- sidebar rows fade out above the account card, and under the logo once scrolled
- admin link preview settings say they cover TS Pro admin only, with a link to the Web Frontend's own
- new default link preview image for TS Pro admin, used until one is uploaded
- new default home screen icon for TS Pro admin
- Sidebar Logo preview shows a mock sidebar
- smaller update notice on one line, without the blue edge
- rebuilt Sidebar layout settings: rows and sections lift and slide as they are dragged, arrow keys move them, and A to Z or Z to A shows the sorted order
- Modules and Data settings descriptions moved behind info icons
- thicker field outlines on the sign-in screens
- Trusted Servants Pro at the foot of the sign-in screen links to gettspro.com
- wider Settings list, spaced like the sidebar
- Hyprlab icon removed from the sign-in screen
- fellowship logo in the middle of the sign-in panel, in its own colors; app name along the bottom

Fixes:

- solid login background color not saving
- login background ignored when particles are off
- two-step verification screens ignoring the login background
- Branding's remove boxes showing with nothing to remove
- copyright year start field showing in every year mode
- "Type REPLACE to confirm" breaking across three lines in Data settings

## 3.13.0 — 2026-12-10

New features:

- Report an issue button in Settings, About

## 3.12.0 — 2026-12-10

New features:

- Check for updates in Settings, About

Changes:

- simpler About page, with links to the release notes and source code on GitHub

Fixes:

- current page's bar in the sidebars sitting off center

## 3.11.3 — 2026-12-09

Fixes:
- edits to a submitted announcement or event lost when approving it
- multi-day events showing only their first day
- events list showing the furthest event first

## 3.11.2 — 2026-12-07

Fixes:
- Recovery Contacts email link opening the published list instead of new submissions
- access request email link opening the whole inbox instead of the request

## 3.11.1 — 2026-12-04

Changes:

- installer targets Ubuntu 26.04 LTS
- Currently online shows each person's name above their email

## 3.11.0 — 2026-11-26

New features:

- Edit page button on public pages for admins

Fixes:

- Edit post button label taking the site link color

## 3.10.0 — 2026-11-26

New features:

- revert button beside each changed block setting
- image and Lottie widths in %, px, rem, em or vw
- Lottie files chosen from the File Browser, which gains a Lottie filter

Changes:

- live previews update in place without greying out

## 3.9.0 — 2026-11-26

New features:

- popup preview and page builder: click a block to edit it
- page preview image chosen from the File Browser
- Pages, Popups, Forms and Page templates open on an index of cards with previews, or a list
- full-screen page builder: block library, structure, the page at desktop, tablet or phone size, and a toolbar on the selected block
- drag blocks from the library onto the page
- drag any block on the page to move it
- Hide main sidebar switch in the Web Frontend sidebar
- page builder settings per device: Desktop, Tablet and Phone

Changes:

- block settings help text behind info icons
- list items edited in boxes that expand for paragraphs

Fixes:

- container padding controls overflowing their panel, with blank unit boxes

## 3.8.1 — 2026-11-25

Fixes:

- utility bar items out of reach without swiping, e.g. on a zoomed-in desktop

## 3.8.0 — 2026-11-25

New features:

- Page structure as a collapsible tree with drag and drop and a right-click menu
- Undo and redo in the page and popup builders
- Copy and paste blocks between pages and popups
- Wrap blocks in a container, or unwrap one

Changes:

- Block settings open in a full-height drawer from the right
- Cleaner block settings with segmented controls, switches and one color field

Fixes:

- block settings checkboxes showing ticked when off
- dark-mode color fields showing when set to Same
- theme colors showing as black in block settings
- slow opening and closing of block settings
- admin pages using the processor while idle

## 3.7.0 — 2026-11-25

New features:

- Intergroup Elections page template

Fixes:

- in-page heading links landing under the sticky header

## 3.6.7 — 2026-11-25

Changes:

- Manual OTP inbox login collapsed on meeting pages

## 3.6.6 — 2026-11-23

Changes:

- Clearer Announcement and Event hints on the submission form

## 3.6.5 — 2026-11-13

Changes:

- Event contact phone accepts numbers only

Fixes:

- long contact emails overflowing the event contact card
- saves blocked without a message when a field on a hidden editor tab was invalid

## 3.6.4 — 2026-11-12

Changes:

- access requests first on Watchtower Requests, then pending and recent password resets
- site logo centered in notification emails

Fixes:

- Watchtower Requests columns squeezed by long email addresses: pills and dates wrapping, contact email split mid-word, table running off the side

## 3.6.3 — 2026-11-11

Fixes:

- library readings on the meeting edit page hidden behind an inner scrollbar

## 3.6.2 — 2026-11-06

Fixes:

- image janitor deleting a fresh pull during an auto-update, leaving the service missing
- SFTP backups not checking the server's identity

## 3.6.1 — 2026-11-01

Changes:

- no Reply button above a contact message, the reply box is on the page

## 3.6.0 — 2026-11-01

New features:

- reply to contact messages from the message's page
- a personal reply signature in Settings, filled in under contact replies

Changes:

- a spinner on the contact and access request send buttons while they send

Fixes:

- contact message notifications opening the inbox instead of the message
- a double click filing a contact message, access request or form submission twice
- contact form emails sometimes arriving twice

## 3.5.0 — 2026-10-27

New features:

- draft posts keep a posted date set by hand, including a past one

Changes:

- more room around the text of the cards under More events

Fixes:

- event cards showing their text twice
- the year in event date chips in a second color
- links in shortened event and announcement card text showing their HTML
- the Today button in the event editor not bringing up the save bar
- duplicated and draft posts opening with a posted time hours in the future

## 3.4.0 — 2026-10-27

New features:

- MCP server for AI agents to edit the web frontend, under Web Frontend → Agent access
- heading weight, letter spacing, case and link hover, text weight and line spacing for every page template

Fixes:

- linked headings on public pages drawn thinner than their template sets
- the next event's title on the events page underlined on hover

## 3.3.9 — 2026-10-25

Fixes:

- access requests and locked accounts counted twice, in the notifications modal and on Watchtower

## 3.3.8 — 2026-10-23

Fixes:

- security flaws in Pillow, which resizes uploaded images

## 3.3.7 — 2026-10-23

Changes:

- Plainer notification emails: site logo and time in the header, answers in a label and value table, no uppercase heading

## 3.3.6 — 2026-10-21

Changes:

- Every admin segmented control in the neutral raised-chip style

## 3.3.5 — 2026-10-21

Changes:

- Computer-only hosting notice in the Zoom panel of a meeting
- Full-width Launch Zoom Meeting (Guided) button

Fixes:

- passcode inbox details overflowing the Zoom Accounts sidebar

## 3.3.4 — 2026-10-16

Fixes:

- Announcements & Events list squeezing titles when the window is narrow

## 3.3.3 — 2026-10-16

Changes:

- Meeting page on a phone shows the Zoom details between the schedule and the files

## 3.3.2 — 2026-10-11

Changes:

- Generated passwords for new users default to 16 characters

Fixes:

- Create user button spinner sitting off center

## 3.3.1 — 2026-10-11

Fixes:

- Watchtower times shown in UTC instead of the site timezone

## 3.3.0 — 2026-10-10

New features:

- Access requests open on their own page, with the whole message

Fixes:

- Watchtower chart labels oversized on wide screens
- a stray line at the left edge of Watchtower charts

## 3.2.1 — 2026-10-10

Fixes:

- a security flaw in CairoSVG, which renders uploaded SVG logos (CVE-2026-107378)

## 3.2.0 — 2026-10-10

New features:

- Settings dialogs open as pages with a back button
- Add user opens as its own page
- Role cards in Add user and Edit user
- Reset password from Edit user
- Sidebar link preview while typing its title

Changes:

- Settings pages laid out in sections across the full width
- Sidebar link forms keep their own Create and Save buttons
- A failed Add user reopens with what was typed

Fixes:

- closing a sidebar link dialog closing all of Settings
- city, state and zip running past the location form

## 3.1.2 — 2026-10-08

Changes:

- More space between the featured image and the cards on event and announcement pages

## 3.1.1 — 2026-10-07

Changes:

- Spinner on the Users page Create button while the account is created

Fixes:

- the Settings close button vanishing over a scrolled section

## 3.1.0 — 2026-10-06

New features:

- JetBrains Mono and Space Grotesk in the font picker
- Sign-in and password reset links emailed when an existing account requests access
- Existing account shown on a Watchtower request, with Reset Password

Changes:

- Redesigned website themes, light and dark, styling every public page
- Quieter Classic theme with a deep ink dark mode
- Modern Dark theme with glass panels under aurora light
- Cyberpunk theme as a neon heads-up display with cut-corner panels
- Sanctuary theme, warm and bookish, with a candlelit dark mode
- Terminal theme with windowed panels and bracketed buttons
- Neobrutal theme with its own color for each part of the site
- Same access request reply for everyone, whether or not they have an account
- Email addresses as usernames for new accounts
- Username filled in from the email on Create user
- Changed usernames must be email addresses
- Usernames up to 255 characters
- First admin on a new install signs in with the admin email
- Pop-ups opened from Settings no longer dim the page behind

Fixes:

- the phone menu covering the logo in five site themes
- the email shown twice for accounts whose username is their email
- the Settings Users and Locations sections cut off below the close button

## 3.0.3 — 2026-10-06

Fixes:

- a security flaw in Werkzeug affecting servers on Windows (CVE-2026-102598)

## 3.0.2 — 2026-10-06

Changes:

- More space between a meeting's heading and its cards in the Classic layout

## 3.0.1 — 2026-10-06

Changes:

- Shorter 3.0.0 notes in About and What's new

Fixes:

- library items with no file breaking the Literature Library and meeting pages

## 3.0.0 — 2026-10-05

New features:

- File view in the File Browser with details, image zoom and arrow-key stepping
- Alert bar for signed-in users in Settings, Alert Bar
- Request access popup on the public site, beside Login
- Light and Dark admin looks per account, with Follow system
- Server card on the dashboard and site status strip on the Overview
- Site width setting on Design, Layout
- Email List history of sent updates with delivery status and Use again
- Zoom Accounts Calendar view and 15-second password reveal or copy
- Convert blog posts and Zoom Tech Training between Markdown and blocks
- Design tab for Zoom Tech Training
- Editable Contact form fields
- Featured images from the File Browser and WebP conversion for stories and blog posts
- Approve and Reject for submitted stories, showing the sender
- Custom order for library files by dragging
- Footer dark colors, built copyright line, icon picker and new-tab links
- Old page address redirected after a change, past addresses listed on blog posts
- Dynamic background can be turned off on Contact and Recovery Contacts pages
- Back button in a library's sidebar

Changes:

- One list layout with live search, filters, sort, List or Grid and bulk actions
- Meetings, Zoom accounts, libraries, posts and lists edited on their own pages
- One Markdown editor for posts, stories, blog posts and meetings, with live preview
- Web Frontend and Branding editors with a live preview beside their settings
- Header and Navigation merged into one Header page, menus edited in place
- Design page holds theme, fonts, mega menu and footer looks, with sliders and changed-setting dots
- Web Frontend menu regrouped, Pages, Popups and Forms open straight into their editor
- Simpler Caching, Privacy & cookies, Redirects, layout cards and Classic header
- Homepage locked public, layouts applied to a page's draft, privacy policy starts as a draft
- File Browser and file picker sidebar, column sort, one menu per file and readable sizes
- Zoom calendar at real hours in account colors, deleted accounts cleared from meetings
- Email List updates sent with Markdown, reach count and confirmation
- Settings with one save bar, card sections, reworked Users and Global, Public Information Chair there
- Uniform dashboard widgets, smoother rearranging, email list widget removed
- Watchtower tabs and request lists load in place
- Two-column meeting page with today marked in the schedule
- Blog posts and Zoom Tech Training written in Markdown, full-screen training photos
- Messages and form submissions open on their own page
- Recovery Contacts waiting items split into New, Update and Removal
- New users start as Viewer and join the Email List
- Neobrutal, Cyberpunk and Solarpunk admin themes removed
- Consistent admin spacing, full-width pages, icon sidebar, unified switches and highlights
- Search as you type everywhere, phone filters behind a button with chips
- Richer grid cards and merged meeting schedule days
- New meetings open in their editor, rename without reload, libraries optional
- Confirmation before deleting posts and meetings
- Bulk-deleted library files go to the Delete Log
- Darker light-mode hovers, faded unavailable buttons, amber dark-mode alerts, link-out icons
- Pro Tips and sidebar links removed from the Meetings list

Fixes:

- Download in the File Browser fetching the wrong file
- redirects able to take over /tspro, /static or /pub addresses
- pages flashing unstyled while loading, help pop-ups cut off
- turning a module off failing with "HTTP 404"
- saving form settings changing public forms or accepted file types
- the Footer page failing, footer gradient and color settings lost on save
- the mega menu Search block not opening site search
- the site description and link preview address sent to search engines and sharing
- Cookie Compliance "0 days" and the banner linking a deleted policy
- the Marketing landing layout missing its sections
- a blank built-in form address losing its usual address
- the Dots underline, Neobrutal fonts and green badges in light mode

## 2.20.2 — 2026-09-30

Changes:

- Featured image on announcement, event and archive pages takes the card shadow set under Design

## 2.20.1 — 2026-09-29

Changes:

- Every admin switch to the left of its caption

## 2.20.0 — 2026-09-27

New features:

- Password generator on Create User
- Checklist showing whether a typed password meets the rules
- All release notes on GitHub button in About

Changes:

- Reset password generates 20-character passwords
- Checkboxes and radio buttons to the left of their label in boxed options
- One Actions menu per Watchtower access request
- Watchtower requests as cards on phones
- Roles on access requests listed one per line
- Watchtower tabs in one swipeable row on phones
- Settings sections in a left sidebar, grouped under Account and Administration
- Settings opens to its section list on phones
- About release notes limited to the current version line
- Changelog section removed from About

## 2.19.10 — 2026-09-23

New features:

- Dates on search results for announcements, events, stories and blog posts
- Live preview beside the announcement and event Body
- Edit queued schedule changes
- Undo canceling a queued schedule change before saving
- Past-date warning when saving a duplicated draft

Changes:

- Queued schedule changes listed straight away, marked unsaved

Fixes:

- the meeting Save button skipping other unsaved edits after queuing a schedule change
- the library reading editor's Write and Preview tabs splitting into two columns

## 2.19.9 — 2026-09-17

New features:

- Axes, scales and dates on Watchtower charts
- Hover readout on Watchtower charts
- Keyboard readout on Watchtower charts
- View as table link under every chart

Changes:

- Chart scales end on readable numbers
- Solid gridlines on the Visitors chart

Fixes:

- Visitors chart labels stretching on wide screens

## 2.19.8 — 2026-09-16

New features:

- Top source IPs panel on the Watchtower 404s tab
- Scanning marker for an address hitting many dead URLs
- Block button on top source IPs
- Your IP marked in Watchtower

Changes:

- Warning before blocking your own IP, on every Block button

Fixes:

- misaligned bars and counts in the 404s ranked lists
- smaller text on the Watchtower sidebar button

## 2.19.7 — 2026-09-16

Changes:

- Pattern tile backgrounds start their repeat at a slightly different position

Fixes:

- faint hairlines across Pattern tile backgrounds
- uneven ribbon spacing in the Waves 15 motif

## 2.19.6 — 2026-09-16

Fixes:

- container block backgrounds ignoring the chosen pattern
- container block backgrounds dropping scale, line weight, rotation and dot settings
- Freeze movement having no effect on container block backgrounds

## 2.19.5 — 2026-09-16

New features:

- Shade lightness slider per mode for dynamic backgrounds
- Randomize pattern checkbox for dynamic backgrounds
- Roll button to pick and keep a random motif
- Shuffle sample to preview randomized patterns

Changes:

- Darker dark-mode random colors on existing surfaces
- Unused Shade lightness slider grayed out
- Roll colors and Shade lightness at the top of the Colors section
- Background and Gradient direction moved into the Colors section
- Preview and tabs fixed at the top of the dynamic background window
- Setting explanations behind an info icon in the dynamic background window

Fixes:

- the color randomizer giving dark mode light palettes

## 2.19.4 — 2026-09-16

New features:

- Hero particle color per light and dark mode
- Hero particle opacity per mode
- Markdown and inline HTML in the hero subheading
- Blue (filled) hero button style
- Roll colors button for dynamic backgrounds
- Roll positions and Reset layout for dynamic backgrounds

Changes:

- Hero particle controls in Light mode and Dark mode columns
- Particle Size slider grayed out when the effect ignores it
- Each randomize toggle with its own button
- Show tagline in hero explains an empty Tagline
- Token badges with hover text naming the control and token

Fixes:

- Green (filled) and Yellow (high-contrast) not darkening on dark-pinned heroes
- button icons showing as reference names in the hero preview
- long headings pushing buttons out of the hero preview
- the hero preview wrapping headings earlier than the live page
- turning Colors off overwriting the color slots
- broken outlines on color swatches
- color chips misaligned with the controls below them
- token badges describing a color the field no longer holds
- dashboard widget empty states in different sizes
- long settings labels cut off
- missing bottom border on the last card in a list
- the Web Frontend Status toggle cards sitting too close

## 2.19.3 — 2026-09-15

Changes:

- Admin text a step larger than in 2.19.2

## 2.19.2 — 2026-09-15

Changes:

- Admin text on one consistent, smaller scale
- Buttons a step below body text

Fixes:

- dashboard widget empty states and titles in mixed sizes
- the Auto-hide app sidebar row cut off in Web Frontend Status
- missing bottom border and cramped toggle cards in Web Frontend Status

## 2.19.1 — 2026-09-15

New features:

- Staging sync failure reason shown under the status
- Click the Staging sync status to check again

Fixes:

- Staging sync reporting Unreachable after one slow lookup

## 2.19.0 — 2026-09-15

New features:

- Separate light and dark mode dynamic backgrounds
- Shuffle preview button per mode
- Saturation, Brightness and Color fill sliders per mode
- Speed control for Aurora blobs
- Pattern tile background with 330 patterns
- Pastel wash slider on Classic backgrounds
- Editor reopens your pop-up after a reload

Changes:

- Existing backgrounds kept as Classic versions, switchable per surface
- Dotted grid and Diagonal lines marked Retiring
- Explanations behind an info icon across the admin
- Saving with the yellow bar keeps your place
- Save bar shown on pop-up editors
- Event posts archive by their end date

Fixes:

- Aurora bands removed, leaving pages without a background
- the live meetings bar colliding with its buttons on narrow windows
- Templates page card descriptions running into their titles
- empty background preview thumbnails
- background settings lost on save
- ragged utility bar editor rows
- the Open in new tab checkbox not looking like a checkbox

## 2.18.10 — 2026-09-14

New features:

- Archive and restore libraries
- Actions menu on Libraries and Meetings tables

Changes:

- One Actions menu on every admin list row
- Pending review tab turns amber when something waits
- One red bin delete button everywhere, with a tooltip

Fixes:

- the sidebar jumping to the top on every page load
- sidebar Forms links opening an empty Pending review tab
- published stories showing an empty Status
- broken row lines in the File Browser
- phones zooming in on Intergroup Officers and Fellowships Index fields

## 2.18.9 — 2026-09-14

Changes:

- PDF engine updated

## 2.18.8 — 2026-09-14

New features:

- Rename button on the Pages list
- Forward the old address when renaming a page
- Renamed marker in page History
- Drag to reorder List block items

Changes:

- Renaming a page back removes the old forward
- Page renames carry into unpublished drafts
- Page row buttons behind one Actions menu
- Pages as compact cards on phones
- Fellowships remove button matches the others
- Homepage row highlight removed

Fixes:

- admin lists running off the side of the screen
- Intergroup Officers and Fellowships Index unreadable on phones
- fields zooming the page on tap in Intergroup Officers and Fellowships Index

## 2.18.7 — 2026-09-01

Changes:

- Card styles columns stack on narrow windows

Fixes:

- the Secondary card styles column running off the page
- field titles sliding under the Synced badge

## 2.18.6 — 2026-09-01

New features:

- Submit button on the Events list
- Submission panel at the foot of announcement, event and archive pages

Changes:

- One Submit button setting controls every placement
- Live dot moved from Web to View in the sidebar

## 2.18.5 — 2026-08-11

New features:

- Public visibility setting on every post

Changes:

- Duplicated posts reset to follow the post's status
- Auto-archive help explains that archived posts stay public

Fixes:

- tall featured images cropped on post pages
- archived posts' featured images broken for visitors
- fresh installs failing on first boot

## 2.18.4 — 2026-08-11

Fixes:

- a security flaw in the encryption library
- scheduled event posts showing early in Upcoming Events
- scheduled posts showing in site search before their date
- submissions awaiting review appearing in site search

## 2.18.3 — 2026-08-10

New features:

- Use address button for the Google Maps link
- Click a shortened IPv6 address to see it in full

Changes:

- Post editor explains when posts auto-archive
- Date-tag picker renamed Insert dynamic date & time tags

Fixes:

- long IPv6 addresses stretching Watchtower tables

## 2.18.2 — 2026-08-01

Changes:

- Edge-to-edge editing panels on phones, with pinned Save and Cancel
- Fellowships Index and Watchtower Access tables as cards on phones
- Fellowships Index remove button reads Delete
- Virtual toggle left-aligned in the Fellowships Index
- Fading edges on button rows with more to swipe

Fixes:

- Settings, Modules squeezed on narrow screens

## 2.18.1 — 2026-07-31

Fixes:

- visitor IPs behind Cloudflare recorded as Cloudflare's

## 2.18.0 — 2026-07-31

New features:

- Two-factor authentication required for admins
- TSP_SESSION_DAYS setting for sign-in length

Changes:

- Full security review with every finding fixed
- Links in forms, pages, footers and menus checked
- Uploaded logos and icons sanitized
- Rate limits on password-reset emails and the Recovery Contacts form
- Third-party components updated
- Off-site imports and PDF generation locked down

Fixes:

- a way around the sign-in lockout
- large uploads straining server memory

## 2.17.0 — 2026-07-21

New features:

- Event date tags in a post's GSR Summary and Body
- Tags for the whole date or each part
- Tag picker in the post editor with live previews
- Event date tags in announcement-only posts
- Warning when tags are used without a start date

## 2.16.9 — 2026-07-16

Changes:

- Manage on an off-site backup opens that backup's settings

## 2.16.8 — 2026-07-16

Fixes:

- off-site backups leaving stray files on the server

## 2.16.7 — 2026-07-16

Changes:

- Powered by Trusted Servants Pro line in emails links to gettspro.com

## 2.16.6 — 2026-07-04

Changes:

- Published by Hyprlab, formerly Viibeware
- Hyprlab credit in About and on the login screen
- Docker image now hyprlab/tspro, code at github.com/hyprlab/trusted-servants-pro

## 2.16.5 — 2026-06-28

Changes:

- PNG made automatically from SVG logos for emails

Fixes:

- header logo missing from notification emails

## 2.16.4 — 2026-06-27

Changes:

- Password reset confirmation as two toasts

Fixes:

- password resets sending a welcome email

## 2.16.3 — 2026-06-27

Fixes:

- email logos blank in Thunderbird
- email logos not using the configured site address

## 2.16.2 — 2026-06-27

New features:

- Creating a user from an access request archives the request

Changes:

- Requests list updates on the spot
- Wider Settings window on desktop

Fixes:

- Edit and Delete pushed off the Users tab on small screens

## 2.16.1 — 2026-06-21

Fixes:

- the save bar button spilling out while showing "Saving…"

## 2.16.0 — 2026-06-21

New features:

- Google Meet and Microsoft Teams links on meetings
- On/off switch per meeting platform
- Join buttons and copyable IDs for Meet and Teams on public pages
- IP address recorded on access requests
- Block IP and Unblock on Watchtower requests

Changes:

- External Links card under Libraries on the admin meeting page

## 2.15.13 — 2026-06-15

New features:

- Archive and delete buttons on every submission row

## 2.15.12 — 2026-06-15

Changes:

- View button on every submission row, even collapsed

## 2.15.11 — 2026-06-15

Changes:

- View Submission opens a popup

## 2.15.10 — 2026-06-15

New features:

- Link previews for custom forms, with an uploadable image

Changes:

- Submission rows open and close smoothly

## 2.15.9 — 2026-06-15

New features:

- Expand a submission in the inbox
- View Submission button on expanded rows

## 2.15.8 — 2026-06-15

New features:

- View on frontend button on a form's submissions page

Fixes:

- collapsed sidebar sections popping open on page change

## 2.15.7 — 2026-06-15

Changes:

- Submission counts behave like an unread inbox
- Clicking a notification clears it
- Your Access explains per-form submission access

Fixes:

- opening a form's entries collapsing the main sidebar

## 2.15.6 — 2026-06-15

Changes:

- Branded, mobile-friendly design for every email the site sends
- Confirm and I didn't request this buttons in the listing confirmation email
- Blue submission-count chips in the sidebar Forms section

## 2.15.5 — 2026-06-15

New features:

- Per-form submission access for Editors, Intergroup Members and Viewers
- Forms area in the sidebar with each form's inbox, archive and CSV download
- Unread submission counts on the Forms list
- Form submissions in the Notifications Center
- Per-form dynamic background
- Submit another response button after submitting
- Link to the submission in notification emails

Changes:

- Contact, Announcements/Events, Story and Recovery Contacts forms in the sidebar Forms area
- Email-style submission view
- Submitting spinner on public forms
- Form description hidden after a successful submission
- Orange submission chip in the sidebar

Fixes:

- a double tap sending a form twice
- submissions recording an IPv6 form of the visitor's IPv4 address

## 2.15.4 — 2026-06-15

New features:

- Branded submission notification emails
- Archive and Restore buttons on the submission detail page

Changes:

- Only selected options listed in submission emails
- Import to Stories button removed from the submission detail page

Fixes:

- SVG logos not showing in emails

## 2.15.3 — 2026-06-15

Changes:

- Single full-name box for the Name field, with a placeholder
- Field help text under the field title
- More space between a form's description and its first field

Fixes:

- checkboxes and radio buttons stacked above their labels

## 2.15.2 — 2026-06-15

New features:

- View on frontend button in the form editor and Forms list

Changes:

- Empty dropdown, radio and checkbox fields hidden on public forms
- Submit button at the bottom right of public forms

Fixes:

- the public form description pushed aside and fields squeezed

## 2.15.1 — 2026-06-15

New features:

- Active and Archived tabs on Custom Form Submissions
- Bulk archive, restore and delete of submissions
- CSV download of a form's submissions
- On/off switch for each custom form on the Forms list

Changes:

- Field editor opens when you click the field block
- Form editor settings cards stay open

Fixes:

- bulk action buttons shown before anything was selected
- form editor card titles looking clickable

## 2.15.0 — 2026-06-14

New features:

- Name field with First name and Last name boxes
- Form URL slug filled in from the form name
- Multi-delete on the Forms page
- Auto convert to WebP option for featured images on Announcements/Events

Changes:

- Field editor as a centered pop-up
- Add field drops a labeled block without opening the editor
- Save bar shown at once on a new form
- Save settings button removed from the form editor
- Blue number badges on the Web Frontend dashboard and Notifications

Fixes:

- announcement and event submission times shown in UTC
- the Web Frontend side menu sliding under the top bar
- the main sidebar bouncing on over-scroll
- the form URL field failing validation in recent browsers

## 2.14.4 — 2026-06-14

Changes:

- Currently online lists only people working in the admin area

## 2.14.3 — 2026-06-14

Fixes:

- Turn off two-factor doing nothing for non-admin roles
- spacing on the two-factor setup screen

## 2.14.2 — 2026-06-13

Changes:

- Users list two-factor toggle follows changes to your own two-factor
- Two-factor described as available rather than required

Fixes:

- two-factor notice and Turn off button staying after turning it off

## 2.14.1 — 2026-06-13

New features:

- Two-factor toggle per user in Settings, Users
- Two-factor for every role
- Two-factor setup wizard at sign-in, with Skip for now
- Own two-factor managed in Settings, Your Access

Changes:

- Two-factor on by default for new admin accounts

## 2.14.0 — 2026-06-13

New features:

- Optional two-factor authentication for admin accounts
- Ten one-time recovery codes, regenerable
- Password required to turn off two-factor or regenerate codes

## 2.13.2 — 2026-06-13

Fixes:

- toasts covering the top bar buttons

## 2.13.1 — 2026-06-12

New features:

- Full search results page with type filter and sort
- Search palette remembers the last search, with a Clear button
- See all results button in the search palette

Changes:

- Search results filter and sort in place, with Back and Forward

Fixes:

- stray formatting tags in search snippets

## 2.13.0 — 2026-06-12

Changes:

- Post editor fields reordered, Publishing card merged into the top card
- Regular font in post editor fields
- Featured image thumbnail shown at once on pick or remove
- Auto-archive switch and date as one panel
- Remove current image as a red pill
- Page header pinned while scrolling and full width
- Page header matches the sidebar background and dark mode
- Swipeable header buttons on phones

## 2.12.6 — 2026-06-11

Changes:

- Trusted Servants sign-up widget always starts blank, for shared accounts
- Intergroup libraries left out of the Libraries dashboard widget

## 2.12.5 — 2026-06-10

New features:

- Scheduled announcements and events
- Search across every post type, Stories, Blog posts, Pages and Settings
- Filter, sort and multi-delete on Users
- Rollback snapshots button in Settings, Data
- Scheduled badge and Today button for posts
- Search jumps to Settings tabs and Web Frontend pages

Changes:

- Custom post URL on a draft kept through publishing
- Dashboard as a pinned sidebar button

Fixes:

- the post editor scrolling sideways on phones

## 2.12.4 — 2026-06-09

New features:

- Rollback snapshots button on the Staging Sync card, with downloads
- Restore instructions in the rollback snapshots popup

Changes:

- Ten most recent rollback snapshots kept

## 2.12.3 — 2026-06-09

New features:

- Pull and Push buttons on a Staging copy's Web Frontend overview, with connection status

## 2.12.2 — 2026-06-09

Changes:

- Staging sync wizard asks whether the install is Live or Staging
- Prompt to set up the Live site first

Fixes:

- the Settings window closing during staging sync setup

## 2.12.1 — 2026-06-09

New features:

- Step-by-step staging sync setup wizard
- Pair token shown with a Copy button

Fixes:

- the Settings window closing while generating a token, saving, testing or syncing

## 2.12.0 — 2026-06-08

New features:

- Frontend staging sync: pull or push the frontend between two installs
- Rollback snapshot saved before each sync
- Allow inbound opt-in and shared token for sync

## 2.11.1 — 2026-06-08

Changes:

- Hour-of-day charts follow the Settings timezone
- Active timezone shown on hour-of-day charts

## 2.11.0 — 2026-06-07

New features:

- Remote restore from the TS Pro Backup console without signing in
- Allow remote restore option per backup target

## 2.10.9 — 2026-06-05

Changes:

- Sidebar and dashboard badges update without reloading

Fixes:

- Currently Online counting people who had left

## 2.10.8 — 2026-06-02

Fixes:

- encrypted FTP, SFTP and Dropbox backups failing on large installs
- the Dropbox wizard showing "connection failed" on the first Continue

## 2.10.7 — 2026-06-02

New features:

- Disk tile on the dashboard Server panel

## 2.10.6 — 2026-06-02

New features:

- Low disk space banner and notification above 85% full

Changes:

- Daily cleanup of unused Docker images and build leftovers

## 2.10.5 — 2026-06-02

Fixes:

- old app images and logs filling the server disk

## 2.10.4 — 2026-06-02

Changes:

- Configurable scratch directory for backups

Fixes:

- off-site backups failing with "database or disk is full"

## 2.10.3 — 2026-06-02

New features:

- Dynamic Background picker for the Contact and Recovery Contacts pages
- Color-coded type labels on Off-site Backups, Manage

Changes:

- Backup connection editor with a type banner and wider fields
- WordPress importer moved to the bottom of Settings, Data

Fixes:

- backups stuck on "Running" after a restart

## 2.10.2 — 2026-06-01

New features:

- End-to-end encrypted off-site backups to TS Pro Backup
- Encryption key fingerprint in the TS Pro Backup setup wizard
- Private-key restore on the TS Pro Backup Restore page
- Import of encrypted TS Pro Backup files in Settings, Import
- Attention chips on each Watchtower tab
- Needs attention panel on the Watchtower Overview

Fixes:

- Run now reporting an error after a successful backup

## 2.10.1 — 2026-05-31

New features:

- Test connection button and status pill for the API relay

## 2.10.0 — 2026-05-30

New features:

- API relay sending method for hosts that block SMTP
- Companion relay app with its own dashboard and send log

Changes:

- SMTP fields hidden in relay mode

## 2.9.5 — 2026-05-30

New features:

- Guided Zoom launcher on meeting pages
- Zoom one-time passcodes retrieved automatically, with an expiry countdown
- Zoom OTP inbox settings in Settings, Security
- Retrieve latest code on meeting pages and Zoom Accounts

Changes:

- Meeting page Zoom, Schedule and Location cards, with Open in Maps
- Meeting locations matched to saved locations despite typos

Fixes:

- one-time passcodes missed around midnight UTC
- background API polls counted in visitor metrics

## 2.9.4 — 2026-05-29

New features:

- Background and Options tabs with live preview in the Dynamic Background picker
- Per-preset sliders and overlay Scale and Intensity sliders
- Foreground and background colors for dotted-grid and diagonal-lines patterns

Changes:

- Only the options that apply shown for each background preset
- Starfield, Noise paper and Spotlight glow backgrounds removed
- Recovery Blue header sticky on phones
- Animated hamburger menu in Recovery Blue

Fixes:

- the swipe utility bar peeking the next item at rest
- signed-in footer auth buttons misaligned on phones

## 2.9.3 — 2026-05-28

New features:

- Card body preview setting on announcement and event list templates
- Read more link on announcement and event cards

Changes:

- Event cards show a truncated body

## 2.9.2 — 2026-05-28

New features:

- Pastel strength slider in the Dynamic Background picker

Changes:

- Paler maximum pastel strength
- Themed shadow on detail page featured images, border removed
- Detail page featured image at one third of the width
- Larger meeting detail logo on desktop

## 2.9.1 — 2026-05-28

Fixes:

- the Dynamic Background picker opening behind the template modal
- users stuck online on /api/live-meeting

## 2.9.0 — 2026-05-28

New features:

- Page drafts with Save Draft and Publish buttons
- Publish draft button and draft banner in the page editor
- Unpublished changes chip on the Pages list
- Page edit history with restore, last 50 saves
- Live-updating page preview

Changes:

- Save Draft button colors match Publish

Fixes:

- two-column containers moving blocks between columns on save
- the Unplaced blocks bin hard to read
- status chips colliding on the Pages list

## 2.8.3 — 2026-05-28

New features:

- Live-updating content page preview

Changes:

- Unplaced blocks stacked vertically like placed blocks

Fixes:

- lists directly under a paragraph not rendering in announcement and meeting bodies
- SVG image blocks not scaling to the chosen width

## 2.8.2 — 2026-05-26

New features:

- CSV export of visitor metrics on Watchtower, Visitors
- Tooltips on the daily traffic chart

Changes:

- Visitors chart legend on the right and aligned donut grid
- Full breakdown on donut slice hover

Fixes:

- events auto-archiving on the wrong day

## 2.8.1 — 2026-05-26

New features:

- Source IPs and one-click blocking on Watchtower 404s
- Blocked chip for IPs already on the blocklist

Changes:

- Ban reason filled in with the 404 path

## 2.8.0 — 2026-05-26

New features:

- Cookie Compliance module with GDPR, CCPA and generic presets
- Notice, Consent and Strict opt-in cookie prompt modes
- Cookie prompt adapted to visitor region
- Starter privacy policy generator
- Editable cookie banner text, buttons and position
- Privacy and cookies footer block

Changes:

- Visitor Metrics moved to Watchtower, Visitors
- Unique visitors as the default traffic number

Fixes:

- sidebar Web, View and Watchtower pills underlined on hover

## 2.7.5 — 2026-05-26

New features:

- Redirect any 404 from Watchtower in one click
- Wildcard redirects
- Show more on the top URL, path and referrer lists in Watchtower
- Redirected chip on handled 404 rows
- Use /* helper in the redirect dialog

Changes:

- Hour labels under every column of the hour-of-day chart

Fixes:

- the Watchtower hour-of-day chart drawn as flat lines

## 2.7.4 — 2026-05-26

New features:

- Recovery Contacts page in Web Frontend, Templates with its own appearance controls

Changes:

- Recovery Contacts appearance settings moved out of Forms
- Template pop-up stays open after saving
- More space between paragraphs in announcement cards

Fixes:

- a duplicate unsaved changes bar in template pop-ups
- the Contact us button underlined on hover

## 2.7.3 — 2026-05-25

New features:

- Contact us prompt on the Recovery Contacts page

Changes:

- Phone numbers formatted in the Recovery Contacts directory and PDF

Fixes:

- utility bar buttons wrapping on phones

## 2.7.2 — 2026-05-25

Changes:

- Return to dashboard label on the signed-in admin button
- Spacing and wording of Recovery Contacts email alert settings

## 2.7.1 — 2026-05-25

New features:

- I didn't submit this link in confirmation emails, locking the listing for 7 days
- Flagged requests on the Watchtower Overview with Block IP and Resolve
- Watchtower alert badge for flagged requests
- Flagged and Locked markers on Recovery Contacts listings
- Need help link on the Recovery Contacts form

Changes:

- One update request per listing every 24 hours
- Contact by email through the site on by default
- Contact page link printed in the PDF for site-only listings
- Recovery Contacts form layout and wording

Fixes:

- live search not hiding entries that don't match

## 2.7.0 — 2026-05-25

New features:

- Recovery Contacts directory at /contactlist
- Member self sign-up with chosen public details and admin approval
- Available to sponsor badge
- Contact me button relaying messages privately
- Self-service updates and removals by email confirmation
- Live directory search, including "sponsor"
- PDF download of the directory
- Recovery Contacts activity log
- Pending count badge in the sidebar and entry in the Forms widget
- Email alerts for new entries and removal requests
- Turnstile bot protection on the Recovery Contacts form

## 2.6.1 — 2026-05-24

New features:

- Neobrutal theme
- Neobrutal hero shapes that re-scatter on each page load

Fixes:

- Neobrutal footer location cards turning black on hover

## 2.6.0 — 2026-05-24

New features:

- Modern Dark, Cyberpunk, Sanctuary and Terminal themes
- Themes remember their settings, with Return to last saved state or Reset to default
- Dynamic background for the mega menu
- Separate light and dark mega menu colors
- Mega menu blend slider
- Render dark in light mode switch for the mega menu
- Text Darkmode color on the Design page

Changes:

- Mega menu headings, links and buttons follow its text color
- Frosted-glass header and footer cards in Recovery Blue
- Dark mode colors consistent across themes

## 2.5.0 — 2026-05-22

New features:

- Popups built with the page builder, under Web Frontend, Popups
- Popup size, background, radius, shadow, backdrop and position settings
- Desktop and mobile visibility per popup
- Popups opened from any #name link or after a delay
- Popup preview while disabled

Fixes:

- the home page erroring when no homepage is chosen

## 2.4.0 — 2026-05-21

Changes:

- LIVE meeting badge appears and clears without a page refresh

Fixes:

- Helpline grouped item not collapsing when a meeting goes live after page load

## 2.3.0 — 2026-05-21

New features:

- Caching panel under Web Frontend, Caching
- Browser caching of images, CSS and JavaScript, on by default
- Replaced images shown at once despite caching
- Clear image cache now and Rebuild thumbnails buttons

## 2.2.2 — 2026-05-21

New features:

- Live dot on the sidebar Web button when the public site is live

Changes:

- Consistent drag handles on dashboard widgets
- Larger Watchtower icon and tidier Notifications and Search spacing

Fixes:

- frontend bundles missing page social-share settings and story dates

## 2.2.1 — 2026-05-20

Changes:

- Footer builder works like the page builder, with drag-and-drop rows and columns
- Sticky save bar replaces the Save Footer button

## 2.2.0 — 2026-05-20

New features:

- Preview button in the page editor for unsaved changes
- Preview link for every page, drafts included
- Preview banner, visible to signed-in admins and editors only

## 2.1.35 — 2026-05-20

New features:

- Custom field mapping for every post type in the WordPress importer, saved per site
- Chunked import of WordPress sites over 500 posts, with a progress bar

Changes:

- Sticky Ready to import bar in the importer dry run

## 2.1.34 — 2026-05-20

New features:

- Notifications Center in the sidebar with a live count
- Clear and Clear all for notifications
- Notifications limited to sections the user can act on

## 2.1.33 — 2026-05-20

New features:

- Watchtower 404s tab: missing URLs visitors hit, with trend chart and top list
- Clear log button on Watchtower 404s
- GSR button opens the GSR Summary in a popup
- Go to Announcements button in the GSR Summary popup

Changes:

- Utility-bar groups stay expanded on mobile during a live meeting

## 2.1.32 — 2026-05-20

New features:

- What's New dashboard widget with the latest release note
- Earlier releases list in the What's New widget
- View all release notes button opening Settings, About

## 2.1.31 — 2026-05-20

Changes:

- Templates intro card moved into the page title tooltip
- Template URLs shown as chips beside each name, active template highlighted
- A to Z sort toggle at the far right of the Templates toolbar
- Flat card rows on the Templates page

Fixes:

- the old card layout flashing on Templates page load
- a stray collapse arrow on the Templates page

## 2.1.30 — 2026-05-20

Fixes:

- Customize cards in template modals overflowing into each other

## 2.1.29 — 2026-05-20

New features:

- Image gallery of up to six images on announcement and event posts
- Lightbox for post gallery images
- Multi-select in the File Browser when picking gallery images

Changes:

- Templates page as a sortable list with an Edit modal per template

Fixes:

- the File Browser list-view Select button doing nothing

## 2.1.28 — 2026-05-19

Changes:

- Form-builder field cards expand on a click anywhere on the card
- Announcements and Events list sorted by Posted, newest first, by default
- Posts list remembers your column sort
- Custom Forms sidebar entry renamed Custom Form Submissions
- Manage forms button on Custom Form Submissions
- Dashboard Forms widget shows pending counts only
- Manage form button on Stories, Announcements and Events, and Contact Form lists

Fixes:

- URLs with a trailing slash returning 404

## 2.1.27 — 2026-05-19

New features:

- Accepted file types setting on form file fields

## 2.1.26 — 2026-05-19

Changes:

- Form Preview button follows the form's custom URL
- Default form URL redirects to the custom URL when one is set

## 2.1.25 — 2026-05-19

New features:

- Pending review tab for story submissions on the Stories page
- Public /storyform page
- Field builder on the Announcements/Events, Story and Contact forms
- Custom public URL for each built-in form
- Visibility toggle on custom forms

Changes:

- Submission Form renamed Announcements/Events Form
- Submission Form template renamed Forms Template

## 2.1.24 — 2026-05-19

Changes:

- Save bar on the post edit page replaces the top save buttons
- Summary field renamed GSR Summary
- Event details card hidden while Event is unchecked
- Links card above Event details
- More spacing in the Headline card

## 2.1.23 — 2026-05-19

New features:

- Multiple link buttons on posts, each with label, style and new-tab option

## 2.1.22 — 2026-05-19

New features:

- Auto-archive date and time for announcements

Changes:

- Event website and contact folded into the Event details card
- Queue schedule change saves without closing the meeting modal

Fixes:

- Posted on field blank on older posts

## 2.1.21 — 2026-05-19

New features:

- Scheduled expiry for a meeting's public alert
- Scheduled changes: queue a future meeting schedule with a start date
- Meeting alerts on meetings list cards

Changes:

- Solid amber public meeting alerts

## 2.1.20 — 2026-05-19

New features:

- Choose from File Browser button for a post's featured image

## 2.1.19 — 2026-05-18

New features:

- Pending submission count on the Announcements and Events sidebar entry
- Forms dashboard widget listing every form with counts

Changes:

- Forms widget replaces the Contact Form dashboard widget

## 2.1.18 — 2026-05-18

Changes:

- Form Submissions as cards with submitter name, form and preview
- 12-hour times on the Zoom Accounts calendar
- Add Library in the Intergroup sidebar renamed Add IG Library
- Currently Online no longer counts or lists yourself

## 2.1.17 — 2026-05-18

New features:

- Cloudflare Turnstile on custom forms

## 2.1.16 — 2026-05-18

Changes:

- Off-site backup times shown in the Settings timezone
- Backup schedules run in the Settings timezone
- Idle users kept grayed out in Currently Online for up to an hour
- No users active message in Currently Online

Fixes:

- newly signed-in users sometimes missing from Currently Online

## 2.1.15 — 2026-05-18

Changes:

- Form Submissions moved to the Admin section of the main sidebar

## 2.1.14 — 2026-05-18

Fixes:

- custom form submissions failing with an Internal Server Error

## 2.1.13 — 2026-05-18

Fixes:

- custom form submissions blocked with "CSRF token is missing"

## 2.1.12 — 2026-05-18

New features:

- Custom forms with a drag-and-drop field builder
- Email to recipients on each custom form submission
- Form Submissions inbox, filterable by form
- Submit a story button on /stories linking to any form

Fixes:

- an error opening a custom form's edit page
- text selection in field card textareas
- the Add form button stretching across the card

## 2.1.11 — 2026-05-18

Changes:

- Dropbox backups connect with app key, secret and authorization code
- Legacy token banner on older Dropbox backup targets

Fixes:

- Dropbox backups failing once the access token expired after 4 hours

## 2.1.10 — 2026-05-18

New features:

- Passphrase encryption for full exports
- Generate strong passphrase button on export
- Web Frontend Overview as a customizable widget grid
- Edit button on off-site backup targets
- Light and dark shadow colors for primary and secondary cards

## 2.1.9 — 2026-05-18

Changes:

- Restore bundles upload in chunks, with a progress bar

Fixes:

- restore bundles over 100 MB failing behind Cloudflare

## 2.1.8 — 2026-05-18

Fixes:

- images failing to load right after a restore

## 2.1.7 — 2026-05-18

Changes:

- Turnstile turned off on restore to a different host, with a warning
- Login lockouts cleared on restore to a different host

## 2.1.6 — 2026-05-17

Changes:

- Upload limit raised to 4 GiB
- Spinner during a bundle restore upload

Fixes:

- a blank page when an import exceeded the upload limit
- the page behind the meeting modal showing old values after a save

## 2.1.5 — 2026-05-17

New features:

- Audience choice when sending an email-list update: full list or granular
- Name field on user accounts
- App sidebar auto-hides in the Web Frontend admin, with a toggle

Changes:

- Sidebar stays visible when leaving the Web Frontend admin
- Email-list cards without the side borders
- Email-list page titled Trusted Servants Email List

## 2.1.4 — 2026-05-17

Changes:

- Trusted Servants widget stays on the dashboard after you join
- Edit your own Trusted Servants info from the dashboard widget
- Remove me from the list action in the widget

## 2.1.3 — 2026-05-17

New features:

- Trusted Servants Email List module at /email-list
- Join the Trusted Servants list dashboard widget
- Send an update to the email list, with name personalization
- CSV import for the email list

Changes:

- Watchtower as a pinned sidebar button with attention chips
- Web Frontend sidebar buttons labeled Web and View
- Icons on dashboard widget titles

## 2.1.2 — 2026-05-17

New features:

- Classic, Minimal and Split layouts for /submissionform
- Background, font and size settings for the submission form template

Changes:

- Submission form card follows the Primary card design

## 2.1.1 — 2026-05-17

Changes:

- Settings tabs as single-column cards with icons
- Email tab renamed Domain / Email, with Public Domain moved there
- Access request notification recipient saved with SMTP settings
- New Location button in the Locations card header
- Save sidebar order button in the Sidebar card header
- Release note sections bulleted in Settings, About

Fixes:

- the Locations add button's plus sign invisible

## 2.1.0 — 2026-05-17

New features:

- Off-site backups to FTP, FTPS, SFTP or Dropbox
- Backup setup wizard with connection test, schedule, retention and optional encryption
- Several backup targets, each with its own schedule
- Email to admins when a backup starts failing
- Manage backups modal with status, run history and Run now
- Off-site Backups dashboard widget

Changes:

- Appearance settings laid out as stacked cards
- Busy spinner while a backup runs
- Modals stack instead of replacing each other

Fixes:

- icons flashing oversized when opening the backups modal or settings panels

## 2.0.4 — 2026-05-17

Changes:

- Visible grab handle at the top left of every dashboard widget
- Dashboard widgets fill gaps in a masonry layout

Fixes:

- Recent Deletions, Frontend Visitor Metrics and Contact Form widgets not draggable

## 2.0.3 — 2026-05-16

New features:

- TSP_TRUSTED_PROXIES setting for installs without a reverse proxy

Fixes:

- Watchtower showing the proxy's IP instead of the visitor's
- library item thumbnails broken for public visitors

## 2.0.2 — 2026-05-16

New features:

- Edit post button on public blog posts for signed-in editors
- Admin login block for the mega menu
- Library items from a file, pasted content or an external link, with a summary
- Mobile-only mega menu animation and fade settings

Changes:

- Footer login switches to Dashboard and Logout when signed in
- Logout on the public site returns to the homepage
- Lighter meeting card titles on the homepage
- Add File in libraries renamed Add Item

Fixes:

- hidden fieldsets still showing

## 2.0.1 — 2026-05-16

Changes:

- Pro Tips cards use the Primary card style

Fixes:

- meetings list cards nearly invisible in dark mode

## 2.0.0 — 2026-05-16

New features:

- Watchtower module, replacing User Log, Delete Log and Access Requests
- Watchtower overview with KPI tiles, system health and traffic and failed-login charts
- Alerts for brute-force and concentrated attacks
- IP blocklist with temporary or permanent bans and hit counts
- Failed-login leaderboard with one-click block
- End session on active logins
- Dark-mode page background option in template customization

Changes:

- Visitor Metrics, recycle bin and access requests moved into Watchtower tabs
- Activity feed shows the latest 20 entries with Show more
- Bans, unbans and ended sessions recorded in the activity log
- /user-log, /delete-log and /access-requests replaced by /watchtower

Fixes:

- border color flash on hover in the classic blog detail

## 1.10.5 — 2026-05-15

New features:

- Visual block editor for blog posts
- Section block for grouping blocks with spacing
- Container width on the blog detail page
- Preview of draft and archived posts on their public URL
- Image library picker for blog images and featured images
- View on Frontend button in the blog editor
- Related and Categories widgets can be hidden on the classic blog detail

Changes:

- Blog editor with a metadata sidebar
- Categories and tags as checklists with inline add
- Author picked from the Intergroup roster
- Title fills in the URL as you type
- Hyperlist always dark, with weeks starting on Sunday
- Classic blog detail and blog list cards use the primary card style
- Featured image leads the classic blog post card
- Blog comments removed
- Author bio field removed from the blog editor
- Hyperlist search hint shortened

Fixes:

- Enter in a blog field publishing the post
- the template background ignored on the classic blog detail
- mesh background randomizing ignored on the classic blog detail

## 1.10.4 — 2026-05-15

Fixes:

- visitor metrics counting hits while the public site is off

## 1.10.3 — 2026-05-15

Changes:

- Scanner probes like /.env and /wp-admin get a bare 404
- SVG uploads sanitized everywhere
- Installer generates a random admin password
- Production refuses to start without an admin password
- Cross-origin isolation headers on every response
- Failed credential decryption logged

Fixes:

- open redirects through the Referer header

## 1.10.2 — 2026-05-14

New features:

- Per-page link previews for meetings, events, announcements, stories and blog posts
- Link preview title, description and image per content page
- iOS Home Screen icon and name for the admin and the public site
- View on Frontend button in the announcement and event editor
- Linked titles in the GSR Summary

Changes:

- Event and announcement detail cards use the Primary card style
- Announcement card titles are the link, View details removed
- Featured images in the Events Magazine More events grid, at most 3 per row

Fixes:

- missing mobile gutter on homepage Meetings and Events blocks

## 1.10.1 — 2026-05-14

New features:

- Release notes pane in Settings, About
- Location name and address in the Sidebar meetings list
- Custom links in the Sidebar meetings list rail
- Duplicate button for announcements and events
- Post URL updates live as you type the title

Changes:

- Desktop container gutter on by default
- View on Frontend on meeting detail whenever the frontend is on
- File descriptions removed from the meeting Files & Readings panel
- Post URL follows the title when the title changes
- First publish stamps the current time
- Renamed drafts no longer create URL redirects
- Frontend export no longer includes posts
- Meeting descriptions capped at 75% width on wide screens
- Relative paths accepted in event website URLs
- Announcements and events lists sorted newest first
- Shorter GSR Summary subheading

Fixes:

- homepage Meetings and Events cards crushed by double padding
- Publish and Move to Drafts losing unsaved edits
- auto-stamped publish times ignoring the site timezone
- homepage side padding reset by a frontend export round-trip

## 1.10.0 — 2026-05-14

New features:

- Surface Darkmode token for the dark-mode page background
- Border and hover tokens for Primary and Secondary buttons, with live previews
- Hover border tokens for cards
- Container padding tokens for desktop and mobile
- Inline buttons on Features cards, with an optional section button
- Icon picker and design-token colors in hero button rows
- Custom links in the meetings sidebar

Changes:

- Button and card tokens in two-column views with previews

Fixes:

- the mobile gutter missing site-wide

## 1.9.1 — May 2026

Fixes:

- page spacing and the homepage choice lost when restoring a frontend bundle

## 1.9.0 — May 2026

New features:

- Any Page can be the homepage
- Dark-mode heading gradient and subheading color in the hero block
- Per-side border widths, hover border width and hover effects on containers
- Features, FAQ, Meetings list and Upcoming Events blocks for any page

Changes:

- Legacy homepage admin retired

## 1.8.6 – 1.8.8 — May 2026

New features:

- Library import wizard
- Public submission form for events and announcements at /submissionform

Changes:

- Frontend export covers layouts, fonts, icons, hero buttons, media and settings

## 1.8.5 — May 2026

Fixes:

- logout loop with two instances on one hostname

## 1.8.4 — April 2026

New features:

- Public Literature Library at /library
- Printable meeting schedule at /printlist and /printlist.pdf
- Plain-HTML accessible meeting index at /hyperlist
- Site-wide search with Cmd/Ctrl+K
- Past events archive at /events/archive

## 1.8.3 — April 2026

New features:

- Pro Tips accordion on /meetings
- Statement of Inclusion block
- Notes and website on meeting locations
- Footer meeting-locations block
- Default appearance setting: light, dark or system

Changes:

- Split address fields on meeting locations
- Meeting locations open to frontend editors
- Recovery Blue primary buttons styled like the Zoom button

Fixes:

- several dark-mode display issues

## 1.8.0 – 1.8.2 — March 2026

New features:

- Sidebar, Directory and Week board templates for /meetings
- Live Meetings Bar, replacing the Top Alert Bar
- Extended Content section on meetings
- Edit shortcut on public meeting and event pages
- Click-to-copy chips
- Timezone tab in Settings
- Powered by Trusted Servants Pro footer block

## 1.7.0 – 1.7.17 — February 2026

New features:

- Announcements & Events module, with an Upcoming Events block and an /events page
- Design tokens for the public site
- Custom font and icon libraries
- Reusable detail-page templates
- Customizable public 404 page and a new admin 404 page
- Two-panel split block for the homepage
- Per-module role permissions and a Frontend editor role
- Frontend favicon, Open Graph and meta tags
- Daily database snapshots in /data/snapshots, with retention

Changes:

- Recovery Blue theme name, with per-template appearance overrides

## 1.6.0 – 1.6.2 — January 2026

New features:

- Web Frontend module: a public site built from swappable templates
- Navigation editor with mega menus, search and an admin preview banner
- Alert bars
- Frontend bundle export and import
- Web Frontend pane in Settings
- Update banner for same-version redeploys
- Separate switches for enabling the frontend and making it public
- Pasted fonts for the public site

## 1.4.0 — December 2025

New features:

- Preview before selecting in the File Browser picker
- Sort controls in the File Browser picker
- File Browser picker view kept across a refresh

Changes:

- File Browser picker uses the File Browser's table layout
- Larger Upload new and File Browser buttons

Fixes:

- picker search and sorting leaving picker mode

## 1.3.7 – 1.3.13 — November 2025

New features:

- Readings from pasted content, with a Markdown editor and preview
- Paper-styled lightbox for pasted readings
- PDF download of pasted readings
- TEXT badge for pasted readings
- Per-username login lockouts, shown to admins
- Create a user from an access request in one click
- Access Requests widget toggle in Customize Dashboard

Changes:

- CSRF protection, secure cookies, security headers and XSS hardening
- Login brute-force protection
- Redesigned Access Requests widget
- Sidebar footer always visible on mobile
- Sidebar logo and Open Graph image hidden from the File Browser
- Replaced logo and Open Graph files deleted once nothing uses them

## 1.3.0 – 1.3.6 — October 2025

New features:

- Drag-and-drop dashboard with per-user widgets
- Open Graph link previews
- Server Stats and Server Metrics widgets
- First-run setup wizard
- Guided tour for viewers and editors
- File Browser lightbox for images and PDFs
- Legacy WordPress URLs redirected

Changes:

- Open source under AGPLv3, credited on the About page
- SVG icons throughout
- Light mode by default on fresh installs

## 1.2 — September 2025

New features:

- Sidebar logo on the login screen

Changes:

- Renamed to Trusted Servants Pro
- Third-party branding removed

## 1.1 — September 2025

New features:

- Cloudflare Turnstile on login and access requests
- Unattended installer mode

Changes:

- Stricter cache headers on sign-in pages

## 1.0 — August 2025

New features:

- Meetings, Libraries and Readings, File Browser
- Copy Link buttons
- Admin, editor and viewer roles with Request Access
- Encrypted Zoom account storage and Zoom Tech Training
- Intergroup info
- Themes: light, dark, neobrutal, cyberpunk, solarpunk
- 3D login transition
- Email over SMTP
- Data export and import
- Configurable session length
- Mobile layouts for every view
