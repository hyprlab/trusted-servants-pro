Title: Installation
Category: Getting Started
Order: 2
Slug: installation
Icon: download
Summary: A complete, end-to-end guide to deploying Trusted Servants Pro — from a one-command production install with automatic HTTPS to running it on any machine with Docker Compose.

Trusted Servants Pro ships as a single self-contained Docker image: one Flask
app, one SQLite database, one persistent data directory. There is no external
database to provision, no message queue, and no per-seat licensing. This guide
walks you through every supported way to install it, what each step does, and
how to verify the result.

There are two supported paths. Pick the one that matches where you're running it:

| | **One-command installer** | **Docker Compose** |
| --- | --- | --- |
| Best for | A public production server | A laptop, homelab, or any VPS |
| You get | Docker, hardened Compose file, generated secret, **automatic HTTPS** (Caddy + Let's Encrypt), auto-updates (Watchtower) | A single container you manage yourself |
| Requires | A fresh **Ubuntu 26.04** host with root/sudo | Any machine with Docker Engine + the Compose plugin |
| TLS | Issued and renewed for you | You add your own reverse proxy if needed |
| Time | 2–5 minutes | Under a minute |

If you want a real domain with HTTPS that just works, use **Path A**. If you
just want to kick the tires or run it behind your own proxy, use **Path B**.

!!! note "Prefer not to install anything yet?"
    Every feature in this documentation is available to try in the [live
    demo](site:/demo) — no install required. Your changes there are private to your
    browser session and reset automatically when you leave.

## Before you begin

Whichever path you choose, it helps to have these ready:

- **A host to run it on.** For Path A this should be a fresh Ubuntu 26.04 LTS
  server. 1 vCPU / 1 GB RAM comfortably handles a small-to-medium fellowship.
- **(Optional) A domain name.** Only needed if you want a browser-trusted TLS
  certificate. Without one, the installer issues a self-signed certificate and
  your browser will show a one-time warning.
- **A way to generate a random secret.** The installer does this for you; for
  the manual path you'll run a single `openssl` command shown below.

## Path A: One-command installer (production and HTTPS)

`install.sh` is a turnkey installer for a public server. In one run it:

1. Updates apt, installs **Docker Engine** and the **Compose plugin**, and opens
   the firewall (UFW) for ports `22`, `80`, and `443`.
2. Writes a hardened `docker-compose.yml` to the install directory — complete
   with capped container logs and a daily image-prune janitor so the box can't
   fill its own disk over time (see
   [Disk Space &amp; Housekeeping](disk-space.md)).
3. Generates a random `TSP_SECRET_KEY` and stores it in a `.env` file with
   mode `600` (readable only by root).
4. Configures **Caddy** for automatic TLS — a real Let's Encrypt certificate if
   you provide a domain, or a self-signed one if you don't.
5. Installs **Watchtower** (with image cleanup) so TS Pro pulls and restarts
   on new releases on its own.
6. Pulls the image, starts everything, and waits for TS Pro to respond.

### 1. Provision a server

Spin up a fresh **Ubuntu 26.04 LTS** instance on any provider — DigitalOcean,
Hetzner, AWS Lightsail, or bare metal all work. SSH in as `root` or a user with
`sudo`:

```bash
ssh root@your-server-ip
```

### 2. Point your domain at the server

This step is **required for a real (Let's Encrypt) certificate** and can be
skipped entirely if you're fine with a self-signed cert.

Add a DNS **A record** for your hostname pointing at the server's public IP, and
let it propagate before running the installer:

```text
tspro.yourfellowship.org   →   203.0.113.10
```

During issuance, Let's Encrypt performs an HTTP-01 challenge on port 80. The
hostname **must already resolve to this server** or the challenge fails.

!!! warning "Cloudflare users: use “DNS only” (grey cloud) during install"
    Cloudflare's proxy (orange cloud) terminates TLS at its edge and intercepts
    port 80, which breaks the HTTP-01 challenge and hands Let's Encrypt one of
    Cloudflare's IPs instead of your server's. Set the record to **DNS only**
    while installing; you can switch it back to proxied *after* the certificate
    is issued.

The installer runs a DNS pre-check. If the hostname doesn't resolve to this
machine, it automatically falls back to a self-signed certificate and prints how
to re-enable Let's Encrypt later. Fix the DNS and re-run `install.sh` to switch
to a real cert.

### 3. Run the installer

Pipe it straight from GitHub — the recommended path:

```bash
curl -fsSL https://raw.githubusercontent.com/hyprlab/trusted-servants-pro/main/install.sh | sudo bash
```

Or clone the repository first if you'd like to read the script before running it:

```bash
git clone https://github.com/hyprlab/trusted-servants-pro.git
cd trusted-servants-pro
sudo bash install.sh
```

### 4. Answer the prompts

The installer asks at most two questions:

```text
Domain (blank = self-signed): tspro.yourfellowship.org
Contact email: you@yourfellowship.org
```

- **Domain** — the hostname from step 2. Press Enter to skip and get a
  self-signed certificate.
- **Contact email** — only asked if you entered a domain; Let's Encrypt uses it
  for renewal notices.

It then pulls `hyprlab/tspro:latest`, starts the stack, and
waits for a healthy response. Typical runtime is **2–5 minutes** on a fresh VM.

### 5. Sign in and secure it

When it finishes, the installer prints your TS Pro URL — either
`https://<your-domain>` or `https://<server-ip>`, and the seeded admin:

```text
username : admin@example.com   (or the TSP_ADMIN_EMAIL you passed)
password : (a random password the installer generated)
```

Usernames are email addresses. The admin's is `admin@example.com` unless you
pass `TSP_ADMIN_EMAIL` with the non-interactive install below. The password is
also saved in `/opt/tspro/.env`; to choose your own, pass `TSP_ADMIN_PASSWORD`.
The first sign-in walks the admin through setting up two-factor
authentication.

### Non-interactive installs

Skip every prompt by passing answers inline on the same command:

```bash
sudo TSP_DOMAIN=tspro.yourfellowship.org \
     TSP_ACME_EMAIL=you@yourfellowship.org \
     TSP_ADMIN_EMAIL=you@yourfellowship.org \
     TSP_ADMIN_PASSWORD='a-strong-password' \
     bash install.sh
```

Recognized installer variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `TSP_INSTALL_DIR` | `/opt/tspro` | Where the compose file, data, and backups live. |
| `TSP_IMAGE` | `hyprlab/tspro:latest` | Image tag to deploy. |
| `TSP_DOMAIN` | _unset_ | Public hostname. If set, Caddy requests a Let's Encrypt cert. |
| `TSP_ACME_EMAIL` | `admin@$TSP_DOMAIN` | Contact address for renewal notices. |
| `TSP_ADMIN_EMAIL` | `admin@example.com` | The first admin's email address and username. Seeded on first boot only. |
| `TSP_ADMIN_PASSWORD` | _random, printed at the end_ | Seeded on first boot only. |
| `TSP_ADMIN_USERNAME` | `TSP_ADMIN_EMAIL` | Seeded on first boot only. Usernames are email addresses; one that isn't is replaced by `TSP_ADMIN_EMAIL`. |

## Path B: Docker Compose (any machine)

The quickest way to run TS Pro anywhere — a laptop, a homelab box, or any
VPS. One container, one SQLite file, no TLS automation.

### 1. Confirm Docker is installed

You need Docker Engine and the Compose plugin. Confirm both before you start:

```bash
docker --version && docker compose version
```

If either is missing, install Docker from [docker.com](https://docs.docker.com/engine/install/)
first.

### 2. Create a compose file

You can clone the repo, or just drop this `docker-compose.yml` in an empty
directory:

```yaml
services:
  tsp:
    image: hyprlab/tspro:latest
    container_name: tspro
    ports:
      - "8090:8000"
    volumes:
      - ./data:/data
    environment:
      - TSP_SECRET_KEY=${TSP_SECRET_KEY:?TSP_SECRET_KEY must be set in .env}
      - TSP_ADMIN_EMAIL=${TSP_ADMIN_EMAIL:-admin@example.com}
      - TSP_ADMIN_PASSWORD=${TSP_ADMIN_PASSWORD:?TSP_ADMIN_PASSWORD must be set in .env}
    restart: unless-stopped
    # Cap container logs so they can't grow without bound over time.
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

The host serves on port **8090**; the container listens on `8000`. Your
database and uploads persist in `./data` next to the compose file.

!!! tip "Running this unattended for the long haul?"
    The production installer (Path A) also adds a daily image-prune janitor that
    keeps a long-lived Docker host from filling its disk with stale images. It's
    host-wide, so it's left out of this minimal single-machine file — see
    [Disk Space &amp; Housekeeping](disk-space.md) if you want to add it, plus
    how the built-in low-disk warning works.

### 3. Set a secret key and the first admin

Trusted Servants Pro signs session cookies with `TSP_SECRET_KEY` and seeds the
first admin with `TSP_ADMIN_PASSWORD`; it won't start on an empty database
without both. `TSP_ADMIN_EMAIL` is the admin's email address, which is also
their username. Write all three into a `.env` file beside your compose file:

```bash
echo "TSP_SECRET_KEY=$(openssl rand -hex 32)" > .env
echo "TSP_ADMIN_EMAIL=you@yourfellowship.org" >> .env
echo "TSP_ADMIN_PASSWORD=$(openssl rand -base64 18)" >> .env
cat .env   # note the password
```

### 4. Build and start

```bash
docker compose up -d
```

(If you cloned the repository and want to build the image locally instead of
pulling it, use `docker compose up -d --build`.)

### 5. Open it

```text
→ http://localhost:8090         # public site
→ http://localhost:8090/tspro   # admin
```

Sign in with your `TSP_ADMIN_EMAIL` address as the username and the password
from your `.env`, and set up two-factor authentication when it asks.

## After installation

A few things worth doing right away:

- **Change the admin password** (Settings → Users) if you haven't already.
- **Set up email** (Settings → Domain / Email) so access-request notifications can be
  delivered, and send yourself a test message. Then choose who gets which email under
  [Email Alerts](email-alerts.md).
- **Brand it** under **Fellowship website**: your logo and site name in Branding,
  and the theme, fonts and colors in Design.
- **Start a [Run Book](run-book.md)** with your accounts and renewals, for whoever comes after you.
- **Take your first backup** once you've added content — see
  [Backup &amp; Restore](backup-restore.md).

## Troubleshooting

!!! tip "Check the logs first"
    Almost every install issue is explained in the container logs. From the
    install directory: `docker compose logs -f tsp`.

**The HTTPS certificate didn't issue.** The hostname likely didn't resolve to
this server when the installer ran (or Cloudflare was proxying). Fix the DNS A
record, ensure it's "DNS only", and re-run `install.sh`. Until then TS Pro
is reachable on its self-signed certificate.

**Port 8090 (or 80/443) is already in use.** Another service is bound to that
port. For Compose, change the host side of the `ports` mapping (e.g.
`"9000:8000"`). For the installer, stop whatever is using 80/443.

**The container starts then exits.** This almost always means `TSP_SECRET_KEY`
is unset. Confirm your `.env` defines it and that it sits next to the compose
file, then `docker compose up -d` again.

**I forgot the admin password.** The `TSP_ADMIN_*` variables only seed the
*first* boot — changing them later has no effect. Reset the password from
another admin account under Settings → Users.

## Next steps

- [Configuration &amp; Security](configuration.md) — every environment
  variable, the `.env` file, and how credentials are encrypted.
- [Backup &amp; Restore](backup-restore.md) — export a portable archive and
  migrate to a new host.
- [Disk Space &amp; Housekeeping](disk-space.md) — the safeguards that keep an
  unattended server from filling its own disk.
- [Upgrading &amp; Uninstalling](upgrading.md) — Watchtower auto-updates,
  manual upgrades, and a clean teardown.
