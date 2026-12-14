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

A 3.x version cannot read the re-encrypted credentials. To go back to 3.x, stop the container, replace `data/tsp.db` with `data/backups/tsp-before-4.0.db`, and start the older image; anything changed since the upgrade is lost. Delete that copy once you are settled on 4.0.

To move off-site backups to post-quantum keys, see **Post-quantum encryption** above: update TS Pro Backup to 2.0, rotate each site's keypair there, then press **Test connection** on the target here.

## Agent access (MCP)

TS Pro has a built-in [MCP](https://modelcontextprotocol.io) server, so an AI agent such as Claude Code can change the public website. It is off until an admin turns it on under **Web Frontend → Agent access**, which also makes and revokes tokens and lists every change agents made.

- **Address:** `https://<your site>/tspro/mcp`, Streamable HTTP. The agent sends its token as `Authorization: Bearer <token>`. The Agent access screen shows the `claude mcp add` command and a JSON block for other agents when a token is made.
- **Tokens** belong to the admin who makes them and act as that admin. Access is read only, read and change, or read, change and delete. Only a hash is stored; the token is shown once. A token stops working when it is revoked, when the server is turned off, or when its admin is no longer an admin.
- **How changes are made.** An agent reads a Web Frontend screen's forms and saves one with some fields changed. The save is posted to the admin's own route inside the app, so it is validated, stored and redirected exactly as a click would be, and shows on that screen at once. Drag-and-drop and toggle requests (menu order, mega menu blocks, themes, layouts, page status and revisions, popups, form switches, icons) go through the same routes. New page and popup blocks are checked against the block editor's types and given the editor's default fields.
- **Review.** Each change is in the activity log under the admin's name with the token's label, on the Agent access screen and in Watchtower's user log. Page saves are kept in the page's History; an agent can save a published page as a draft for someone to publish.
- **Limits.** Agents reach only `/tspro/frontend`. They cannot read form submissions, make tokens, turn the module off, or change one admin's own preferences.

Tools: `list_screens`, `read_screen`, `submit_form`, `list_actions`, `call_action`, `block_reference`, `view_public_page`, `recent_changes`.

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
# copy the export zip contents (tsp.db, uploads/, zoom.key) into ./data/
docker compose up -d
```

## Project layout

```
app/
  __init__.py      # app factory, startup migrations, Fernet init
  auth.py          # login / logout / user CRUD
  crypto.py        # Fernet helpers
  mail.py          # SMTP send helper
  models.py        # SQLAlchemy models (Meeting, Library, Reading, User, ZoomAccount, ...)
  routes.py        # main blueprint: nearly all feature routes
  static/          # CSS, JS, images, login_fx engine
  templates/       # Jinja templates (base + per-feature)
scripts/           # one-off WP / Zoom import utilities
docker-compose.yml
Dockerfile
requirements.txt
run.py
README.md
```
