# Features

Everything Trusted Servants Pro does, by area. The [README](../README.md) has
the short version, and [DOCUMENTATION.md](DOCUMENTATION.md) covers setting
things up.

## Public website

- One of two websites at a time: the Fellowship website, for one fellowship,
  or the Marathon website, for the marathons of many. Settings → Modules
  switches between them, and each keeps its pages and settings while the
  other is on.

## Fellowship website

- A themeable public site with a page builder (alpha), header and footer studios, mega
  menus, forms and popups, each edited beside a live preview.
- The page builder (alpha), for pages and popups, edits on the page itself: drag
  elements from Add, arrange them in Structure, and set each one's content,
  design and settings, per device where it can differ. Beside TS Pro's own
  blocks (meetings, events, hero, library, officers and the rest) it offers
  sections, columns, sliders, tabs, galleries, pricing tables and about a
  hundred more, a design library of ready sections, entrance animations,
  custom classes and CSS, and display conditions (signed in or out, role,
  day, time, date, browser, URL parameter, cookie).
- The header and footer can be made in the same builder, starting from an
  exact copy of the theme's: move the logo, menu and utility bar, arrange
  the footer's parts in rows and columns, and add text, buttons, images or
  any other element, a menu of their own with dropdowns and a phone menu,
  or a sticky header.
- Mega menus are made in the builder as well: columns of links, titles,
  buttons, section headings, a search bar and the sign-in buttons, with any
  other element beside them, drawn in the open panel.
- Build the site on a Staging copy and push it to Live over the network.
- An AI agent can edit the site over MCP when an admin turns it on, with every
  change logged and editable by hand ([Agent access](DOCUMENTATION.md#agent-access-mcp)).

## Marathon website

- A public listing of marathon meetings: dates, times, locations, Zoom links
  and artwork, in the visitor's own time zone or any other.
- Search, and filters for fellowship type (AA, NA, CMA and more), online, in
  person or hybrid, one fellowship, and time. A filtered list has its own
  address to share.
- A calendar with day, week and month views.
- A marathon shows as live only while a meeting is on. One with a meeting a day
  for two weeks says its daily hours, the hours left and when it is on next.
- A page for each marathon at a short address
  (`/marathons/new-years-marathon`), with the join details, the full schedule
  by day and part of day, a mark on the meeting happening now, a copy button
  for the link and a calendar file.
- A page for each fellowship with all of its marathons.
- Fellowship accounts: a fellowship signs up, confirms its email address, and
  posts and updates its own marathons on simple pages that have nothing to do
  with TS Pro admin. An admin can ask to approve new accounts first, or turn
  sign-up off. Cloudflare Turnstile keeps bots out.
- An admin can post marathons for groups that have no account. Such a group
  signs up from its marathon's page to claim it, and an admin hands it over.
- The schedule editor fills a whole day in one step (a meeting every hour,
  for example), reads a schedule pasted in any shape or a CSV file, and copies
  a past marathon to new dates.
- Artwork upload for each marathon. A marathon without any gets a drawn cover
  in the color of its fellowship type.
- Pages of its own made in the page builder (alpha), the homepage included, with
  elements for the search, the calendar, fellowship types and marathons. Each
  element has a Design panel for its background, colors, text, buttons and
  spacing.
- Ten themes (Daybreak, Transit, Playbill, Evergreen, Night Shift, Patchwork,
  Noticeboard, Lava Lamp, Accordion and Lights On), each with its own hero,
  marathon cards and section layouts. Every theme keeps the changes made to it.
- Each hero moves and follows the mouse: a sun that rises where you point, train
  lines you can pluck, a stage light, fir boughs in the wind, a dial that tells
  how many meetings each hour has, a quilt whose pieces turn, flyers that swing
  on their pins, wax that gathers under the mouse, letters that stretch, or a
  street where each building is a marathon and its lit windows are the hours
  with a meeting. A switch keeps it still, and it stays still for visitors whose
  device asks for less motion.
- A header that shrinks on scroll and takes the color of what is under it, on
  every page.
- Admins choose the name, logo, theme, colors, fonts, light or dark
  appearance, menu and footer. They can add a marathon for any group, whether
  or not it has an account, and edit, hide or remove any marathon.

## Meetings

- In-person, online and hybrid meetings with schedules, Zoom details,
  libraries and files.
- The public schedule marks meetings happening now.

## Libraries

- Readings, scripts and service documents as files, links or text, public or
  members only, with categories and drag-to-order.

## File Browser

- Every upload in one place, with a view of each file beside its details and
  everywhere it's used.
- Public links read `/pub/<filename>`, with no hashes or tokens.

## Announcements, events, stories and blog

- Written in Markdown with a formatting toolbar and live preview.
- Visitors can submit events and stories for review.

## Watchtower

- Visitor metrics, missing pages, failed sign-ins, IP blocking, access
  requests and the Delete Log in one place.

## Access requests

- Visitors ask for an account from the sign-in page or a popup on the public
  site.
- New accounts start as Viewer and join the trusted servants email list.
- An email that already has an account is sent its username and sign-in and
  reset links instead.

## Roles and security

- Admin, editor and viewer roles with per-module access and two-factor
  sign-in.
- Zoom, email and backup credentials are encrypted
  ([Security](DOCUMENTATION.md#security)).

## Zoom accounts

- Host credentials assigned to meetings, with a weekly calendar showing each
  account's free time and overlaps.
- Online meeting pages give members what they need to fetch one-time
  passcodes.

## Backups

- Daily snapshots and a one-screen restore.
- Scheduled off-site backups: end-to-end and post-quantum encrypted to TS Pro
  Backup, or to SFTP, FTP or Dropbox.
- A full export and import moves a TS Pro install between servers
  ([Backing up and migrating](DOCUMENTATION.md#backing-up--migrating)).

## Email List

- Send Markdown updates to trusted servants by group, with a delivery record
  for every copy.

## Alert bar

- Admins post a message to everyone signed in, on the dashboard, above the top
  bar or in the sidebar.

## Lists

- Every list has live search, filters with counts, sort, list or grid views
  and bulk actions.
- On a phone the filters fold away.

## Dashboard

- Widgets you can switch on and drag into order, with a server overview for
  admins.

## Appearance

- Light, dark or follow-system for each user.
- A branded sign-in screen: wave, gradient, solid or dynamic background, with
  particle effects.

## Settings

- Users, locations and officers, modules, email, timezone, security and data
  in one window with one save bar.
