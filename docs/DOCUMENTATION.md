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
| `TSP_ADMIN_USERNAME` | `TSP_ADMIN_EMAIL` | Seeded on first boot only. Usernames are email addresses; one that isn't is replaced by `TSP_ADMIN_EMAIL`. |
| `TSP_ADMIN_PASSWORD` | _none_ | Seeded on first boot only, and required then: on an empty database the app refuses to start without it unless `TSP_DEBUG=1`. The seeded admin sets up two-factor authentication at first sign-in. |
| `TSP_ADMIN_EMAIL` | `admin@example.com` | Seeded on first boot only. |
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

## Agent access (MCP)

TS Pro has a built-in [MCP](https://modelcontextprotocol.io) server, so an AI agent such as Claude Code can change the public website. It is off until an admin turns it on under **Fellowship website → Agent access**, which also makes and revokes tokens and lists every change agents made.

- **Address:** `https://<your site>/tspro/mcp`, Streamable HTTP. The agent sends its token as `Authorization: Bearer <token>`. The Agent access screen shows the `claude mcp add` command and a JSON block for other agents when a token is made.
- **Tokens** belong to the admin who makes them and act as that admin. Access is read only, read and change, or read, change and delete. Only a hash is stored; the token is shown once. A token stops working when it is revoked, when the server is turned off, or when its admin is no longer an admin.
- **How changes are made.** An agent reads a website screen's forms and saves one with some fields changed. The save is posted to the admin's own route inside the app, so it is validated, stored and redirected exactly as a click would be, and shows on that screen at once. Drag-and-drop and toggle requests (menu order, mega menus, themes, layouts, page status and revisions, popups, form switches, icons) go through the same routes. New page and popup blocks are checked against the block editor's types and given the editor's default fields.
- **Review.** Each change is in the activity log under the admin's name with the token's label, on the Agent access screen and in Watchtower's user log. Page saves are kept in the page's History; an agent can save a published page as a draft for someone to publish.
- **Limits.** Agents reach only `/tspro/frontend`. They cannot read form submissions, make tokens, turn the module off, or change one admin's own preferences.

Tools: `list_screens`, `read_screen`, `submit_form`, `list_actions`, `call_action`, `block_reference`, `view_public_page`, `recent_changes`.

## Email style

The emails TS Pro sends take their colors, fonts and corners from the website that is on. Their layout is always the same.

- **Email style**, under Look in the menu of the Fellowship website and of the Marathon website, has a style for each theme of that website, with a preview.
- **Match the website** is the default: emails follow the theme and what you change under Design. A site that starts dark sends dark emails.
- The website's logo is at the top, or its name without one. With a logo for light and one for dark backgrounds, the Marathon website's emails show the one that stands out.
- The logos are inside the email, so they show in mail apps that block remote pictures. When TS Pro sends through TS Pro Relay, this needs relay 2.2.0 or later; with an earlier one, mail apps load the logos from the site's address.
- **Standard** is the plain white and blue style. It is also what every email uses while both websites are off.
- Mail apps that load web fonts, such as Apple Mail, show the theme's own. Others, such as Gmail and Outlook, show a similar one.

**Send test email** under **Settings → Domain / Email** sends a message in the style you saved.

## The maintenance page

Maintenance, under Site in the website section of TS Pro admin, has a switch
that covers the public website with one page while you work on it. It works for
the Fellowship website and the Marathon website, in the look of their theme.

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

A sync moves the website that is on at the staging install, the Fellowship
website or the Marathon website, and replaces it on the other side. The other
website there stays as it is, and so does which of the two is on.

| Website | What moves | What stays with each install |
| --- | --- | --- |
| Fellowship | settings, design, menu, layouts, pages, officers, fonts, icons and files | stories, posts, who gets the forms' mail |
| Marathon | design, settings, header, footer, menu, donation settings, fellowship types, pages, fonts, icons and files | marathons, accounts, sign-up settings, received donations |

- Pages are matched by address. A page the staging install doesn't have stays
  on the live one, and so does a fellowship type.
- If a page of the other website already has the address, the incoming one gets
  its website's name at the end, such as `/about-marathon`, and the links to it
  follow.
- The maintenance page and its switch don't move.
- The receiving side saves a rollback snapshot of both websites first and keeps
  the 10 newest. Rollback snapshots, next to the sync buttons, lists them; import
  one again under Settings > Data > Website bundle.
- Both installs need a version with the Marathon website to sync it. The
  Fellowship website also syncs with version 5.3.1 and earlier.

A website bundle, on the same screen, is the same content as a file, for both
websites and with the stories.

## The Marathon website

TS Pro's public side is either the Fellowship website or the Marathon website. Turn one on under **Settings → Modules**; the other goes off and keeps its pages, its settings and whether it was live.

**Setting it up**

1. Turn on **Marathon website**. TS Pro adds a homepage, the Post a marathon and About pages, a list of fellowship types, and a design to start from: the Night Shift theme with a logo, an icon and a link preview image. Change any of it under **Design & branding**. The site stays off the air, and only admins see it, until you turn it on from its Overview.
2. Under **Design & branding**, pick a theme and set the name, logo, colors and fonts. A theme changes the layout as well as the colors, and keeps your changes when you switch away and back. Upload one logo for light backgrounds and one for dark: the header and the footer each show the one that stands out on the color behind it. Under **Style** you choose whether the site is light, dark or the same as the visitor's device, and whether visitors can switch. The **Icons** tab has the browser tab icon and the iPhone and iPad home screen icon, and **Sharing** has the description, title and image for search results and link previews. What the header and the footer hold is under **Header** and **Footer**, the site's usual time zone with it (**Footer → Options → Time zone**).
3. Under **Fellowship types**, keep the types you want to offer, add your own and drag them into order. The public site shows a type once a published marathon has it.
4. Set up email under **Settings → Domain / Email**. Fellowships confirm their address with a code when they sign up, so nobody can sign up without it. They also need it to reset a password.
5. Turn the site on from **Overview**.

**Fellowship accounts**

- A fellowship signs up on the **Post a marathon** page (`/post-a-marathon`). The form is the **Sign-up form** element of the page builder, so you can move it to another page: every sign-up link follows it.
- Sending the form emails a six-digit code to the address on it. There is no account until the fellowship types that code. It works for 15 minutes and for five tries, in the browser that sent the form, and a new one can be sent. A form that nobody confirms is deleted after a day.
- Choose who can sign up under **Accounts → Sign-up settings**:
  - **Everyone**: after the code the fellowship chooses a password and can post right away. If it leaves before that, **Forgot your password** on the sign-in page sends a link.
  - **With approval**: after the code the account waits for you. It shows as a badge in the sidebar, in notifications and by email. Approve or decline them under **Accounts**. Approving one emails a link to choose a password, which works once, for seven days. If the message can't be sent, the link shows on the account's page for you to pass on.
  - **Nobody**: the website has no sign-up form. You can still add accounts yourself.
- **Turnstile on the sign-up form** in the same place adds Cloudflare Turnstile, which keeps bots out. It uses the keys under **Settings → Security**, whether or not the TS Pro admin sign-in does. Add the website's hostname to the widget in Cloudflare, or nobody can sign up.
- The same panel has the text over the form, and the address that hears about new accounts.
- On the form a fellowship checks how it meets: online, in person or both. In person asks for a country, a city and, where the country uses them, a postal code, which goes by its local name and format (ZIP code, Postcode, Eircode, PIN code). A fellowship that is online only may say where it's based, so people nearby find it: its page then says "Based in", and its marathons still say online. It can change these on its **Group profile**, and a new marathon starts with them.
- A fellowship signs in at `/account/sign-in` and posts without further review. An admin can still hide or delete any marathon, put an account on hold, or work in an account on the fellowship's behalf.
- Under **Accounts**, an admin can edit an account's name, contact and email address, reset its password, email it a one-use link to choose one, unlock it after too many wrong passwords, and turn off **Self-reset password** so that only an admin can reset it. **Add an account** can set the password too. A password set by an admin follows the same rules as a TS Pro user's, and is emailed unless you choose **Save without emailing**.
- A fellowship can turn on two-factor sign-in on its **Group profile**: after the password, it types a code from an authenticator app or one of ten recovery codes. To ask for it, turn on **Require two-factor (2FA)** under **Edit account**: the fellowship sets it up at its next sign-in, and may skip that. To require it of everyone, turn on **Require two-factor (2FA) for every account** under **Accounts → Sign-up settings**: no fellowship can skip it or turn it off. Turning it off for one account clears what was set up, for a fellowship that lost its phone and its recovery codes.
- To delete several accounts at once, check them in the list and choose **Delete**. Their marathons, schedules and artwork are deleted too.
- These accounts are separate from TS Pro users. They have no role and can't open TS Pro admin. Passwords need at least 10 characters, and sign-in is limited to 8 wrong passwords and 8 wrong codes for an account, and 20 of either for an IP address, in 15 minutes.
- An online marathon can be held on Zoom, Google Meet, Microsoft Teams, Discord, [Room](https://roomapp.dev) or anything else with a link. Paste the link on the **Where** tab and the platform is picked from it; a Room server is known by how its links look, whatever its address. The tab asks only for what goes with that platform: a Discord invite has no Meeting ID, passcode or phone numbers. The Join buttons, the calendar files and the search name the platform.
- A single meeting can have its own link, on the same platform or another, on the **Schedule** tab under **More**.
- A web address can be typed without `https://`, which is added. One that can't be right is refused.
- Artwork can be JPG, PNG, WebP or GIF, up to 10 MB. It is saved again as WebP, at most 2048 pixels on its long side, and the original file is not kept. This also removes hidden data such as where a photo was taken. Link previews, and browsers and apps that can't show WebP, get a JPEG version. A group logo with a transparent background is saved as PNG and keeps it.

**Time zones**

- A marathon is live while one of its meetings is on, and through breaks of up to 15 minutes. Otherwise its card says when it is on next. The ring and the hours left count only the hours with meetings. A marathon without a schedule is live from its start to its end.
- Visitors see online marathons in their own time zone, taken from their device. The **Times in** button in the homepage hero, above the results and the calendar, and in a marathon's schedule opens a searchable list to pick another one, and so does **Change** in the footer. The choice is kept on their device. The hero element's **Hide the time zone button** switch removes the one in the hero.

**Searching by place**

- The search finds a marathon or a group by its city, county, state or province, postal code and country, in full or short ("MD"), in several languages ("Bayern", "東京"), and by areas such as "New England" or "Scandinavia".
- A misspelled word is taken for the closest one in use, and the results say so. A word that is a real place with nothing listed finds nothing.
- The place names come with TS Pro (`app/marathons/places.db`), so no search or address leaves your server. `scripts/build_places.py` rebuilds the file from newer GeoNames data.

**Adding and editing marathons yourself**

- **Marathons** lists every marathon. **Groups** lists the groups that post them, each with its fellowship type: choose a group to see only its marathons, or a type to see those of all its groups.
- The **Overview** has the visitor numbers, the marathons coming up, the sign-up link for groups, the pages and the redirects. **Customize** picks which of them you see, and you can drag them into another order. Both are yours alone.
- **New marathon** on the Overview and Marathons screens adds one for any group. Choose a group that has an account, or choose **A group not listed here** and type its name.
- A group added this way has no email address and can't sign in. To hand its marathons over, open it under **Accounts**, add its email address with **Edit account**, then send it a password or a link to choose one.
- The page of a marathon whose group can't sign in has a **Claim it** link. It opens a sign-up form for that marathon, which shows it and starts with what you know of the group, and asks how the person is part of it. After the code from the email, the claim waits for you: you hear about it by email, in notifications and on a badge, and find it under **Claims to answer** on the Overview and Marathons screens. Someone who has an account signs in from the same form and claims the marathon with a note. One whose account is still waiting for approval can claim too, with the same form and the same email address.
- **Hand it over** moves the marathon to the group that asked, at the same address, and can move everything listed for the same group with it. A new account is approved along with it, whatever the sign-up settings, and gets a link to choose a password. A group you added that has nothing left is removed; its logo, website and description fill in what the new group's profile doesn't have. **Decline** also turns down an account that is still waiting for approval; approve the account first to decline only the claim. Either answer is emailed, with your message. Claims need sign-ups to be open, so email has to be set up.
- Click a marathon's name in the list to edit it: details, where it is held, schedule, artwork and publishing. **Posted by** on the Details tab moves it to another group.
- The Schedule tab has the start, the end, the time zone and the length of a time slot, and lists every slot in between. When a slot is shorter than an hour, **Meetings start** sets whether each one starts as the last one ends, or by the clock with a break after it: 50-minute meetings can start every hour, with a 10-minute break. Type in a slot to make it a meeting. Slots left open aren't saved, and visitors don't see them. A new start day moves every meeting with it.
- **Paste or import** on the same tab brings in a schedule you already have. Paste it the way it is, from an email, a web page or a flyer: every meeting needs a time, and the order of the rest doesn't matter. Or choose a CSV file of up to 100 KB, saved from Excel, Numbers or Google Sheets, and check what each of its columns holds. Times in another US time zone are changed to the marathon's. When the text above or below the list has a meeting link, or a meeting ID with its passcode, you can use it to join the whole marathon. You see every meeting that was found, and the lines left out, before you add them, and nothing is saved until you save the schedule.

**The header and the footer**

- **Header** has the menu with its mega menus, a utility bar for short text, links and buttons, and an alert bar for a one-line message at the top of every page. The two bars take the theme's colors, or their own.
- **Footer** has four layouts, and under **Options** the content of each part: the logo's text, the links from the menu, the links for groups, your own link columns, social icons, small links, contact details, a copyright line and the "Powered by Trusted Servants Pro" link, which has a switch.
- Both open in the page builder, where you can rearrange the parts and add others. **Use the theme's header**, **Use a layout** and **Start over** take you back.
- They are the Marathon website's own. The Fellowship website keeps its header and footer.

**Donations**

- **Donations** adds a section to the footer that says what the website costs in a year, how much of it has been given, how much is still missing, and what happens with anything over that. It's off until you turn it on.
- **Text** has the link to your page on Buy Me a Coffee or any other donation service, and the words around it.
- **Costs** lists what you pay for, by the month or by the year. Together they are the goal for the year, which can start in any month.
- **Given** is where you add what came in. TS Pro takes no payments and doesn't ask the service for numbers. The website shows the sum and the date of the latest donation, never your notes.
- **Extra** says who gets the money that is left over, with links to those organizations.
- In the page builder it is the **Donations** element, which a page can hold too. A footer made in the builder shows the section only if it has that element.

**The About page**

- The website starts with an **About** page at `/about`, linked in the menu. It says what the site does and what a marathon is. Edit it under **Pages**.
- To say who runs the site, add the **Person** element in the page builder: a few small lines and links, with a photo if you like. Its **Donation link** takes the link and wording from the Donations screen, and shows while donations are on.
- **Large first paragraph** on the **Text section** element sets how the text opens.
- The **Points** element is the cards under Features. Add, change or reorder the points as you like, and pick an icon for each.

**Addresses**

| Address | What it shows |
| --- | --- |
| `/marathons` | Every upcoming marathon as cards, a list or a calendar by day, week or month, with search and filters |
| `/marathons/<name>` | One marathon and its schedule |
| `/marathons/<name>.ics` | The same as a calendar file |
| `/fellowships`, `/fellowships/<name>` | All fellowships, and one with its marathons |
| `/account` | A fellowship's own marathons |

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
back to seeding an admin with the username `admin@example.com` (or your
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
- **Kept pages.** The Marathon website sends visitors who aren't signed in a page it made up to 30 seconds ago, until the next full minute at most. Anything saved shows at once. Groups and admins who are signed in always get a new page.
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
  marathons/       # the Marathon website, a module: public pages, fellowship accounts, schedules, artwork
  builder_routes.py  # the builder screen, its canvas and what it asks the server for
  static/          # CSS, JS, images, login_fx engine
  templates/       # Jinja templates (base + per-feature)
scripts/           # one-off WP / Zoom import utilities
docker-compose.yml
Dockerfile
requirements.txt
run.py
README.md
```
