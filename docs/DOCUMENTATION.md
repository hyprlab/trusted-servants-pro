# Documentation

Configuring, securing, backing up and developing Trusted Servants Pro. Installing is in [INSTALL.md](INSTALL.md) and the [README](../README.md#installing).

## Configuration

A `.env` file sits alongside `docker-compose.yml`. At minimum it must define `TSP_SECRET_KEY`, a long, random value used to sign Flask session cookies.

Generate one with `openssl`:

```bash
openssl rand -base64 48 | tr -d '\n/+=' | cut -c1-64
```

Example `.env`:

```
TSP_SECRET_KEY=REPLACE_WITH_OUTPUT_OF_THE_COMMAND_ABOVE
TSP_ADMIN_PASSWORD=change-me-before-first-boot
TSP_ADMIN_EMAIL=you@example.org
```

Keep `.env` out of version control and set it to mode `600` on the host (the installer does this automatically). Rotating `TSP_SECRET_KEY` will sign out all active users but does not affect stored Zoom / SMTP passwords, which are encrypted with a separate Fernet key stored at `data/zoom.key` (see [Security](#security)).

Other environment variables (all with sensible defaults):

| Variable | Default | Purpose |
| --- | --- | --- |
| `TSP_SECRET_KEY` | _none_ | Flask session signing key. Required: the app refuses to start without it unless `TSP_DEBUG=1`. |
| `TSP_ADMIN_PASSWORD` | _none_ | Seeded on first boot only, and required then: on an empty database the app refuses to start without it unless `TSP_DEBUG=1`. The seeded admin sets up two-factor authentication at first sign-in. |
| `TSP_ADMIN_EMAIL` | `admin@example.com` | What the first admin signs in with. Seeded on first boot only. |
| `TSP_DATA_DIR` | `/data` | Inside-container data directory. Mounted to `./data` on the host by default. |
| `TSP_UPLOAD_DIR` | `$TSP_DATA_DIR/uploads` | Location of uploaded files. |
| `TSP_FERNET_KEY` | _auto-generated_ | If set, used directly; otherwise a key is generated and stored in `data/zoom.key`. |
| `TSP_SESSION_DAYS` | `180` | Login session + remember-me cookie lifetime in days. Lower it (e.g. `7`) for a tighter idle-timeout posture. |
| `TSP_TRUSTED_PROXIES` | `1` | Number of trusted reverse-proxy hops for `X-Forwarded-For`. Set to `0` for a direct-bind deploy with no proxy in front (so spoofable headers are never trusted). |
| `TSP_TRUST_CF_HEADER` | `1` (on) | Honor Cloudflare's `CF-Connecting-IP` to recover the real visitor IP. Only accepted when the request peer is a verified Cloudflare edge IP, so it's safe to leave on even without Cloudflare. Set to `0` to disable. |
| `TSP_WORKERS` | _fits the server_ | How many requests the app works on at once. By default two for each processor, as many as the memory has room for (one for each 400 MB), from 2 to 8. |
| `TSP_MAX_UPLOAD_MB` | `4096` | Largest upload in MB, high so backup bundles restore whole. |
| `TSP_DEBUG` | `0` | Local development only: plain HTTP cookies, a fallback secret key, and a seeded admin (`TSP_ADMIN_EMAIL`, password `admin`) without two-factor. Never in production. |
| `TSP_IMPORTER_ALLOW_PRIVATE` | _unset_ | Set to `1` to let the WordPress importer fetch from private/LAN addresses (SSRF guard bypass for local dev imports). |

Uploads are limited to **4096 MB** per file by default (`TSP_MAX_UPLOAD_MB`).

## Security

- **Session cookies** and CSRF tokens are signed with `TSP_SECRET_KEY`, using HMAC-SHA512. Rotating the key will sign users out but does not affect encrypted credentials.
- **Zoom account passwords, OTP email password, and SMTP password** are encrypted with AES-256-GCM, as is every other credential and token TS Pro stores. The key lives at `data/zoom.key` (auto-generated on first boot) or is loaded from the `TSP_FERNET_KEY` env var. **Keep this file alongside your database if you restore to another host**, or set `TSP_FERNET_KEY` explicitly. The Data export bundles it for you.
- Public file URLs (`/pub/<filename>`) are intentionally human-readable and unauthenticated. Anyone with the link can read the file. Do not upload content you do not want shared.
- Access-request submissions are public (no login required) but rate-limited by the browser.

### Post-quantum encryption

A quantum computer able to break today's public-key cryptography would let someone who recorded encrypted traffic, or kept a copy of an encrypted backup, read it later. The parts of TS Pro that send data elsewhere are protected against that as follows.

- **Off-site backups to TS Pro Backup** are encrypted to a key that combines X25519 with ML-KEM-1024 (FIPS 203), in a `TSPEPK02` envelope (`app/pubkey.py`, identical in the TS Pro Backup repository). An archive stays unreadable unless both are broken. This needs TS Pro Backup 2.0 or newer and a keypair created or rotated on it; a target still on an older key says so on its edit page and after **Test connection**, and keeps working with the older `TSPEPK01` envelope until the keypair is rotated in the backup server's console. Once a target has a post-quantum key it refuses to go back to an older one. Archives made before the rotation still restore with the private key from that time.
- **SFTP backups** use post-quantum key exchange (`mlkem768x25519-sha256`) whenever the server offers it; OpenSSH does from 9.9. **Require post-quantum key exchange** on an SFTP target stops backups to a server that does not, and **Test connection** says which the server uses.
- **HTTPS**, in both directions. The container's outgoing connections (the email relay, TS Pro Backup, SMTP, IMAP, Dropbox, GitHub) negotiate the hybrid `X25519MLKEM768` key exchange when the other end offers it. For visitors, the Caddy that `install.sh` sets up does the same with every current browser (checked on Caddy 2.11); behind another proxy, it depends on that proxy.
- **Symmetric encryption is 256-bit throughout**, which a quantum computer does not bring below a safe level. Credentials and tokens in the database are AES-256-GCM (`app/crypto.py`), under a key derived with HKDF-SHA512 from `zoom.key`. The passphrase option under **Encryption at rest**, which is what protects the archive itself on an FTP or Dropbox target, is AES-256-GCM in 4 MiB chunks with the key derived from the passphrase by scrypt (`app/backup.py`). Encrypted exports are AES-256-GCM (`app/bundle_crypto.py`). Session cookies and CSRF tokens are signed with HMAC-SHA512. Passwords are hashed with scrypt.
- **Kept that way.** `tools/check-crypto.py` runs before every release and fails if code below this baseline appears: Fernet, SHA-1 or MD5, a classical key exchange on its own, a non-GCM cipher mode. The few deliberate uses, such as reading what 3.x wrote, are listed in it with the reason.
- **Exceptions.** One-time codes from an authenticator app use HMAC-SHA1, as that standard requires. TLS certificates and SSH host keys are classical signatures: no public certificate authority issues post-quantum ones yet, and a signature cannot be attacked after the fact the way recorded encryption can. Plain FTP is unencrypted, as it always was.

### Upgrading from 3.x to 4.0

Three things happen once, at the first start of 4.0, with nothing to do by hand:

- Stored credentials, which 3.x kept as Fernet tokens (128-bit AES), are re-encrypted as AES-256-GCM under the same `zoom.key`. The database is copied first to `data/backups/tsp-before-4.0.db`.
- Session cookies are signed a new way, so each browser signs in once more. A browser with "remember me" does it without asking.
- New passphrase-encrypted archives are written in the new format. Archives, exports and database snapshots made by 3.x all still restore.

A 3.x version cannot read the re-encrypted credentials. To go back to 3.x, stop the container, delete `data/tsp.db-wal` and `data/tsp.db-shm` if they are there, replace `data/tsp.db` with `data/backups/tsp-before-4.0.db`, and start the older image; anything changed since the upgrade is lost. Delete that copy once you are settled on 4.0.

To move off-site backups to post-quantum keys, see **Post-quantum encryption** above: update TS Pro Backup to 2.0, rotate each site's keypair there, then press **Test connection** on the target here.

## Signing in

People sign in with their email address. There are no usernames: TS Pro shows
people by their name, or by their email when they have none. Someone who had a
username but no name got the username as their name.

Accounts from before 6.13.0 may still have a username. It keeps working on the
sign-in page and under **Forgot password?**, next to the email. An admin can end
that in **Settings → Users → Edit** with **Old username still works**; it can't
be turned on again.

## Passwords

Nobody makes up a password for TS Pro, and none is ever emailed. People get a
link, and the page it opens makes a strong password for them: 16 random letters
and digits in four groups, such as `k7mQ-Tf3w-9hXe-Rv2n`. They save it, type it
back once, and are signed in. Nobody else sees it.

| Link | Works for |
| --- | --- |
| **Forgot password?** on the sign-in page | 1 hour |
| **Reset password** on a user, sent by an admin | 24 hours |
| A new account's first password | 7 days |

- Each link works once. Until the new password has been typed back, the link
  and the old password keep working, so closing the page too early loses
  nothing.
- A new password signs the account out on every other device. Accounts with
  two-factor sign-in still need their code.
- To send one, open **Settings → Users** and choose **Reset password** in the
  user's menu, then **Email the link**. **Get a link** shows it instead, to pass
  on yourself: for someone without email, or when TS Pro can't send any. Whoever
  opens it gets the password, so send it only to them.
- For someone who can't open a link, choose **Generate and assign** in the same
  place. It gives the account a strong password at once, shows it to you to
  pass on, ends the old one and signs the account out. Two-factor sign-in stays
  on. They can replace it with one that only they know with **Forgot
  password?**.
- **Stop the old password now** is for an account someone else may be using: it
  signs the account out at once, and only the link gets it back.
- Watchtower lists the links of the last 30 days under **Access requests**.

The exception is the first admin, whose password comes from the installation and
is replaced in the setup wizard.

## Two-factor sign-in

Admins must have it; for anyone else an admin can require it, and everyone can
turn it on for themselves in **Settings → Your Access**.

- **New phone or app:** choose **Reset two-factor** in **Settings → Your
  Access**, confirm your password, scan the new code and type what the app
  shows. The old authenticator works until then. You get new recovery codes,
  and the old ones stop working.
- **Lost authenticator:** sign in with a recovery code, then do the same.
- **No recovery codes either:** another admin opens **Settings → Users** and
  chooses **Reset two-factor** in your menu. You sign in with your password and
  set it up again. Before resetting someone, make sure it is them asking: until
  they have set it up, the password alone gets into the account. Where they are
  still signed in, they stay signed in.
- **The only admin, locked out:** on the server, with your own email address:

  ```sh
  docker exec tspro python -c "import sqlite3, sys; c = sqlite3.connect('/data/tsp.db'); n = c.execute('UPDATE user SET mfa_enabled = 0, mfa_secret_enc = NULL, mfa_recovery_codes_json = NULL WHERE lower(email) = lower(?)', sys.argv[1:]).rowcount; c.commit(); print(n, 'account reset')" you@example.org
  ```

  Then sign in with your password.

## Agent access (MCP)

TS Pro has a built-in [MCP](https://modelcontextprotocol.io) server, so an AI agent such as Claude Code can change the public website. It is off until an admin turns it on under **Fellowship website → Agent access**, which also makes and revokes tokens and lists every change agents made.

- **Address:** `https://<your site>/tspro/mcp`, Streamable HTTP. The agent sends its token as `Authorization: Bearer <token>`. The Agent access screen shows the `claude mcp add` command and a JSON block for other agents when a token is made.
- **Tokens** belong to the admin who makes them and act as that admin. Access is read only, read and change, or read, change and delete. Only a hash is stored; the token is shown once. A token stops working when it is revoked, when the server is turned off, or when its admin is no longer an admin.
- **How changes are made.** An agent reads a website screen's forms and saves one with some fields changed. The save is posted to the admin's own route inside the app, so it is validated, stored and redirected exactly as a click would be, and shows on that screen at once. Drag-and-drop and toggle requests (menu order, mega menus, themes, layouts, page status and revisions, popups, form switches, icons) go through the same routes. New page and popup blocks are checked against the block editor's types and given the editor's default fields.
- **Review.** Each change is in the activity log under the admin's name with the token's label, on the Agent access screen and in Watchtower's user log. Page saves are kept in the page's History; an agent can save a published page as a draft for someone to publish.
- **Limits.** Agents reach only `/tspro/frontend`. They cannot read form submissions, make tokens, turn the module off, or change one admin's own preferences.

Tools: `list_screens`, `read_screen`, `submit_form`, `list_actions`, `call_action`, `block_reference`, `view_public_page`, `recent_changes`.

## Help contact

**Need help?** in the sidebar shows everyone who signs in whom to ask about
TS Pro. Choose them in **Settings → Global**, on the **Help contact** card: the
Public Information Chair, another officer, a TS Pro admin, or **Someone else**,
such as a website committee, with a position, name, email and phone. An
officer's or admin's details follow what TS Pro has for them. If they are
removed, the Public Information Chair is shown again.

The **Public Information Chair** card is for the fellowship's contact with the
public, who is also on the Intergroup Officers list. Leave the card empty if you
have none; the list then has no locked row for them.

The website's Contact page can show either one: **Website → Forms → Contact
Form → Page**, under **Beside the form**. Messages go to that person when no
recipients are chosen.

## Email alerts

**Settings → Email Alerts** says who gets each email TS Pro sends to the people who run it: access requests, contact messages, submitted announcements, events and stories, recovery contacts, your own forms, a backup that failed and storage that is nearly full.

- **Recipient groups** are people who get the same emails, such as Public information or Technical. A group can have TS Pro users and other email addresses in it, and someone can be in several groups. **Admins** is always there and is every admin whose account isn't disabled.
- Each email goes to the groups you choose, to addresses you type, or both. Someone who is in two of them gets one email.
- With nobody chosen, the line under an email says who gets it instead. Access requests and your own forms go to nobody then.
- The switch in front of an email stops it for everyone. What was sent in is still in TS Pro.
- The Delivery tab of each form has the same choice for that form.

Nothing is sent until outgoing email is set up under **Settings → Domain / Email**. Emails to visitors, and to people about their own account, aren't in the list.

## Writing in Markdown

Announcements, events, stories, blog posts, meeting descriptions, readings, Zoom Tech Training, Email List updates, the Alert Bar and the Run Book's procedures have the same editor. The text looks finished while you write it.

- **Formatting:** use the toolbar, or type Markdown: `## ` starts a heading, `1. ` a numbered list and `- ` a bulleted one, and `**bold**` is bold. The signs show only where the caret is.
- **Lists:** Tab moves an item in and Shift+Tab out. A numbered list renumbers itself when you add, remove or move an item.
- **Tables:** click a cell to change it. The buttons to add and delete rows and columns are under the table.
- **Links:** a click opens a link in a new tab, so go into its text with the arrow keys to change it.
- **Find and replace:** Ctrl+F, or Cmd+F on a Mac.
- **Markdown** shows the text as it is saved.
- **HTML:** a text saved as HTML, such as a post from WordPress, opens as formatted text and is saved as Markdown once you change it. What Markdown can't say stays HTML: it shows as it looks, and a click shows its code.
- **Tags:** `{event_date}` and the others show the event's date, once it has one.

## Run book

The run book is where the admins write down what keeps things running. Only admins see it, and it is off until you turn on **Run Book** under **Settings → Modules**.

- **Procedures** are steps to follow, written like any other text in TS Pro, with pictures. Every run book starts with seven about TS Pro itself: updating it from the terminal, how automatic updates work, managing the Docker containers, backing it up, restoring a backup, and using TS Pro Relay and TS Pro Backup. Fill in the text in italics, which only your group knows, and delete the ones you don't need. They are your own copies: later versions of TS Pro don't change them or bring a deleted one back. Under the list are outlines for more: the website is down, a Zoom meeting that won't start and a new admin. A procedure can remind admins to check that it is still right.
- **Writing a procedure:** see [Writing in Markdown](#writing-in-markdown).
- **Accounts** are the accounts the group depends on: what each is for, where its password is kept, when it was last changed, whether it has two-factor authentication and each way to get a code, where to get help and who can sign in. **Website** opens its sign-in page in a new tab. Click one to open its page, where you also add its people and services. **Link existing user** lists the people already in the run book first, then the Intergroup members, the Public Information Chair and the TS Pro users, and **Someone new** is for anyone else. **Remove** beside a name takes that person off the account; they stay in the run book. When its password is changed, choose **Mark password changed** there: anyone who has left is taken off, and everyone else shows as needing the new password until you choose **Mark as given**. If you have the same email address in the run book as in TS Pro, you are left out.
- **Two-factor methods:** with **Two-factor authentication** on, add a row for each way to get into the account: an authenticator app, email, text message, phone call, passkey, security key, backup codes or something else. Say where the code comes from, such as the email address or whose phone it is. Never write the codes themselves.
- **Icons:** an account gets the logo that goes with its name or its sign-in page, such as DigitalOcean's for digitalocean.com. A service gets one by its name, or else that of its account. Click the icon beside the name to choose another: app logos, Material, Font Awesome, everything on Iconify, or your own PNG or SVG. **Pick automatically** goes back to the logo, and **No icon** leaves it plain. Your server downloads the icons and keeps them in its data folder. The names of your accounts aren't sent anywhere; what you type in the icon search goes to Iconify.
- **Services** are what the group has with those accounts, such as the domain name, hosting, insurance or the phone line, each with the day it renews, its cost and what it is paid with. Each one belongs to an account, and is added and edited on that account's page. This list has those of every account, the next one to renew first, and **Website** opens the sign-in page of its account. Deleting an account deletes its services. With **Remind** set to **Off**, nobody is reminded of a service, and one that repeats goes on to its next date by itself. **Settings → Email Alerts** says who is emailed, ahead of the date and again on the day. Until email is set up, reminders only show in Needs attention and in notifications.
- **Payment methods** are the cards and the PayPal, Venmo, Cash App and Zelle accounts that services are billed to. A card has its type, last four digits, expiration date, the name on it and its billing address. **Remind before it expires** says how far ahead it is in Needs attention and in the same email as the services. Enter the new date once it is replaced. Choose one under **Paid with** at a service, or tick the services on the page of the payment method. Deleting one leaves its services without a payment method.
- **People** are the ones who can sign in to those accounts. Add someone with **Add a person**, before they go with any account, or on an account's page. **Link existing user** there lists the Intergroup members, the Public Information Chair and the TS Pro users who aren't in the run book yet, and fills in what TS Pro knows about them. Someone with the same email address in the run book as in TS Pro is linked to that user, and has **TS Pro user** beside their name. The menu has a search field and says who is an **Intergroup Member**. They are in the run book once, for every account they can sign in to, and needn't have a TS Pro account.
- **Needs attention** has the services that renew soon, the cards about to expire, the procedures to check again, the passwords known to someone who has left, and their TS Pro account while they can still sign in. **Keep it** is for someone who goes on using TS Pro.
- When someone leaves a service position, open them under **People** and choose **Mark as left**. Their page lists every account they can sign in to: mark each password as you change it. That is for the whole account, so with a shared one it is done for everyone. A changed one stays on the list in gray, with **Undo** until that password is changed again. The ones still to change are in Needs attention.
- The **search** at the top of the sidebar looks in all of these at once, notes and the text of procedures included. On the page of one entry, press Enter to search.
- **Print offline copy** opens the whole run book on one page in a new tab, to print or to keep with **Download PDF**. Make one: you need the run book most when the server is down.

### It isn't a password manager

Keep passwords in a password manager such as Bitwarden or KeePassXC, and write in the run book where they are. The run book isn't encrypted by itself: every admin can read it, and so can anyone with the server or an unencrypted backup.

The same goes for cards: the last four digits are enough to know which one it is.

TS Pro asks before it saves something that looks like a password or the whole number of a card. It can miss one. If a password was saved in a procedure, take it out, delete the earlier versions that have it (**Versions**, beside the procedure), and change the password. Backups made in the meantime still have it.

## Email style

The emails TS Pro sends take their colors, fonts and corners from the website that is on. Their layout is always the same.

- **Email style**, under Look in the website's menu, has a style for each of its themes, with a preview at the width of a phone or a computer.
- **Match the website** is the default: emails follow the theme and what you change under Design. A site that starts dark sends dark emails.
- The website's logo is at the top, or its name without one.
- The logos are inside the email, so they show in mail apps that block remote pictures. When TS Pro sends through TS Pro Relay, this needs relay 2.2.0 or later; with an earlier one, mail apps load the logos from the site's address.
- **Standard** is the plain white and blue style. It is also what every email uses while the website is off.
- Mail apps that load web fonts, such as Apple Mail, show the theme's own. Others, such as Gmail and Outlook, show a similar one.

**Send test email** under **Settings → Domain / Email** sends a message in the style you saved.

## The maintenance page

Maintenance, under Site in the website section of TS Pro admin, has a switch
that covers the public website with one page while you work on it, in the look
of its theme.

- Every public address shows the page, forms and account pages included. It is
  sent with status 503, which tells search engines to keep the pages they know
  and come back later.
- Signed-in admins and website editors still see the site, with a bar that says
  maintenance is on. TS Pro admin, uploaded files and the API work as always.
- You can set the heading, a message and the time you expect to be back.
  Visitors see the time on their own clock, and it is left out once it is over.
  The page stays on until you turn it off.
- An open maintenance page looks every minute whether the site is back, and
  then opens it.

TS Pro sends the page itself, so it can't show while the container is stopped.
Visitors who already have the page open keep it until the site answers again.

## Staging sync

Build the public website on a separate staging install of TS Pro and move it
to the live one over the network. Settings > Data > Staging sync pairs the two:
start on the live install, which creates a shared token, then enter the token
and the live address on the staging install. After that, Pull from Live and
Push to Live are on the website overview of the staging install.

A sync replaces the website on the other side:

| What moves | What stays with each install |
| --- | --- |
| settings, design, menu, layouts, pages, officers, fonts, icons and files | stories, posts, who gets the forms' mail |

- Pages are matched by address. A page the staging install doesn't have stays
  on the live one.
- The maintenance page and its switch don't move.
- The receiving side saves a rollback snapshot of its website first and keeps
  the 10 newest. Rollback snapshots, next to the sync buttons, lists them; import
  one again under Settings > Data > Website bundle.
- Installs of different versions sync with each other, 5.3.1 and earlier
  included.

A website bundle, on the same screen, is the same content as a file, with the
stories.

## The page builder (alpha)

The builder is in heavy development, so screens call it "page builder
(alpha)". Settings and elements may move, change their name or work
differently after an update. **Why alpha?** beside the button that
opens it explains this and how to work with it safely. The name is set once, in
`app/builder/__init__.py`.

Pages and popups are made in the builder (**Open page builder (alpha)** on their edit
screens), and so, optionally, are the site's header and footer. It opens full screen over the edit screen and saves through it,
so drafts, publishing and History work as before.

- **Where it came from.** The builder is Hyprweb's (a Vue app,
  `app/static/builder/`, with its element framework in `app/builder/`). Its
  own elements render with the same templates in the browser (Nunjucks) and
  on the server (Jinja2), so an edit shows at once.
- **TS Pro's blocks are elements too** (`ts_paragraph`, `ts_container`,
  `ts_hero`...; `app/builder/ts_schema/`). Each keeps its block's fields
  under their own names and renders through the page's macros
  (`templates/frontend/_pp_blocks.html`, `_blocks.html` for popups), so a
  page made before the builder looks exactly as it did.
- **Heading, Text, Image, Button, Icon, Video and Lottie** are the
  builder's own elements of those names. A block of one of these types
  converts to it when the page loads (`app/builder/theme_convert.py`), and
  the element draws the block's markup and classes, so the site theme
  styles it as before.
- **Container, Divider, List, FAQ, Alert and Code Block** are what
  Container, Divider, List, FAQ, Callout and Code blocks load as
  (`app/builder/merged.py`; Hyprweb's Div, Fancy Divider, Basic List and
  Frequently Asked Questions, renamed). Each has a **Style** choice:
  **Site** keeps the block's fields and draws the block's markup,
  **Custom** shows the element's own controls. New ones start on Site. Code Block's choices are **Show code** (the snippet as
  text) and **Run code** (HTML, CSS and JavaScript added to the page).
- **Dark-mode colors.** A color may carry a dark-mode twin (`{"value",
  "dark", "dark_mode"}`), set in the color input as Same, Auto or Custom;
  the compiled CSS gives it a rule of its own under
  `html[data-theme="dark"]`. The color input also offers the site's design
  colors, written as their `var(--fe-...)` variables.
- **Stored shape.** `blocks_json` holds either the old list of sections or
  the builder's tree; both render the same (`app/builder/legacy.py`). The
  edit form and the MCP tools see the list, where the builder's own
  elements appear as `hw:<type>` blocks; the builder saves the tree. A tree
  can't be read by a TS Pro older than the one that wrote it.
- **Devices.** Desktop, Tablet (1024px and narrower) and Phone (720px and
  narrower), as before. A TS Pro block's per-device values are stored as
  they always were (`data.responsive`, the phone-only fields).
- **The site's header and footer** open in the builder from **Open
  page builder (alpha)** on the Header and Footer screens, as a page does. The builder starts from an exact copy of the theme's header or the
  chosen footer layout, built from elements for their parts
  (`app/builder/elements/site_parts.py`: site header, header row, logo,
  menu, menu button, utility bar; the footer's groups and its twelve parts).
  Each part draws with the same macro the theme's template draws it with
  (`templates/frontend/headers/_parts.html`, `footers/_parts.html`), so a
  saved copy looks exactly like the original. What the parts hold (the
  menu, links, social icons, copyright) is still set on the Header and
  Footer screens. The tree is stored in `SiteSetting.frontend_header_tree_json`
  and `frontend_footer_tree_json`, used while `frontend_header_builder` or
  `frontend_footer_builder` is on (`app/builder/site_convert.py`). **Use the
  theme's header** (**Use a layout**) switches back and keeps the tree;
  **Start over** deletes it. Nothing changes on an install until an admin
  saves in the builder. The header's and footer's builders also offer
  Hyprweb's Menu Builder (a menu of its own, with dropdowns and a phone
  menu) and Header Builder (a sticky, overlay or hide-on-scroll band);
  pages and popups don't. A header made in the builder keeps its arrangement
  when the theme changes: Classic draws the utility bar above the header,
  the other themes inside it.
- **A menu item's mega menu** is made in the builder too: on the Header
  screen, **Edit the mega menu** on an item, then **Open page builder (alpha)**, or
  from the header's builder: select the Site menu and click **Edit** beside
  a mega menu; **Exit** returns to the header. The preview and the builder
  keep the panel open, after it opens with the site's animation. The builder
  draws the panel in place
  and offers its columns and blocks (`app/builder/elements/megamenu_parts.py`:
  column, link, title, button, section, search, sign-in), each drawn with
  the theme's mega menu template's own macros (`mm_col`, `mm_block` in
  `templates/frontend/megamenus/`), beside any other element. A mega menu
  made before starts as an exact copy of its columns (the first three, as
  the panel showed). The tree is stored in `FrontendNavItem.megamenu_tree_json`
  and drawn from then on (`app/builder/megamenu.py`); **Start over**
  deletes it and the panel shows its old columns again. Colors, corners and
  text sizes stay in Design > Mega menu.
- **The canvas moves as the site does.** Entrance animations, counters,
  sliders, marquees, background videos and slideshows, the hero's and
  footer's particle and gradient backgrounds and the mega menu's opening all
  run in the builder (`HW.builder` stops only clicks, key presses, popups,
  forms and the lightbox; `window.tspBuilderCanvasRefresh` in
  `frontend/base.html` starts the backgrounds of a redrawn element). An
  entrance animation plays again only when its settings change, and a
  slider pauses under the pointer and doesn't loop so its slides can be
  selected. **Preview** shows the rest.
- **Pages without the builder's own elements** get no extra CSS or script;
  pages with them get their compiled CSS in the head and, when an element
  needs it, the builder's stylesheet and runtime (`/_builder/runtime.*`),
  scoped to those elements so the theme is untouched.

## Local development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Serves on http://localhost:8000 with `debug=True`.

To run the container from a clone instead, `docker compose up -d --build`
serves on http://localhost:8090. Set `TSP_DEBUG=1` in `.env` for local
development: that serves over plain HTTP (no Secure cookie flag) and falls
back to seeding an admin with the email `admin@example.com` (or your
`TSP_ADMIN_EMAIL`) and the password `admin`. Never run production with
`TSP_DEBUG=1`.

## Backing up & migrating

Use **Settings → Data → Export** for a portable archive. To restore on a fresh server, start the container once (which creates the data directory), then upload the export through **Settings → Data → Import**. The existing state is moved to `data/backup-<timestamp>/` before the restore runs.

If you prefer the command line:

```bash
docker compose down
cp -r ./data ./data.bak
rm -f ./data/tsp.db-wal ./data/tsp.db-shm
# copy the export zip contents (tsp.db, uploads/, zoom.key) into ./data/
docker compose up -d
```

Stop the container before you copy `data/` by hand. While TS Pro runs, the last changes are in `tsp.db-wal` and not yet in `tsp.db`, so a copy of `tsp.db` alone can be damaged. Exports, daily snapshots and off-site backups take care of this themselves.

## Busy sites

TS Pro keeps everything in one SQLite database, which suits a site that is read far more than it is changed.

- **Reading and saving at once.** The database uses a write-ahead log, so visitors never wait for a save. Saves go one after the other and take a few thousandths of a second each. The data folder has to be on a disk of the server itself: on a network share SQLite can't do this, and TS Pro uses its slower, older way there.
- **Going back.** Browsers can show a public page again at once when a visitor goes back to it. The page then checks whether anything on it changed since, such as a meeting that started or ended, and loads again if so. Pages with forms and pages for people who are signed in always load again.
- **Workers.** TS Pro starts as many as the server has processors and memory for. `TSP_WORKERS` sets another number.
- **Visits.** Watchtower keeps each visit for a year, and at most 500,000 of them. Older days keep their totals, so the charts and the count of all visits stay whole.

## Project layout

```
app/
  __init__.py      # app factory: runs the steps in setup/ in order
  setup/           # configuration, filters, request hooks, startup work, template globals
  migrate_sqlite.py  # startup migrations: columns added to existing databases
  auth/            # the auth blueprint: sign-in, two-factor, password reset, user management
  crypto.py        # Fernet helpers
  mail.py          # SMTP send helper
  models/          # SQLAlchemy models, one module per domain (users, meetings, libraries, ...)
  routes/          # main and public blueprints, one module per concern (core.py holds the blueprints)
  builder/         # the page builder's elements, renderer and CSS compiler
  websites/        # which public websites there are, and what the shared code asks of them
  builder_routes.py  # the builder screen, its canvas and what it asks the server for
  static/          # CSS, JS, images, login_fx engine, login_transitions/ (WebGL)
  templates/       # Jinja templates (base + per-feature)
scripts/           # one-off WP / Zoom import utilities
docker-compose.yml
Dockerfile
requirements.txt
run.py
README.md
```
