# Installing on a server

The one-command installer for Ubuntu 26.04, upgrades, disk usage and uninstalling. For a hand-written Docker setup, see [Docker Compose without the installer](#docker-compose-without-the-installer).

`install.sh` in this repo is a turnkey installer that provisions Docker, writes a hardened `docker-compose.yml`, generates a `TSP_SECRET_KEY`, configures Caddy for TLS (Let's Encrypt or self-signed), and installs Watchtower so TS Pro picks up new releases automatically. Follow these steps on a fresh Ubuntu 26.04 server:

## 1. Provision a server

Spin up an Ubuntu 26.04 LTS instance on whatever provider you like (DigitalOcean, Hetzner, AWS Lightsail, bare metal, etc.). You'll need root or sudo access. TS Pro is happy on 1 vCPU / 1 GB RAM for small groups.

A large off-site backup can use up the memory of a 1 GB server, which slows the site down or stops it. Choose 2 GB if you plan to use off-site backups with many uploads, or add a swap file:

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

The backups page shows a warning while the server has less than 1.5 GB of memory and swap together.

## 2. Point DNS at the server (required for Let's Encrypt)

If you want a real TLS certificate, the domain's DNS **must resolve to this server's public IP before you run the installer**. Let's Encrypt performs an HTTP-01 challenge on port 80 during issuance. If the hostname resolves anywhere else, the challenge fails and TS Pro is left unreachable over HTTPS.

Two gotchas:

- **Cloudflare users: set the record to "DNS only" (grey cloud), not proxied (orange cloud), during installation.** Cloudflare's proxy terminates TLS at its edge and intercepts port 80, which breaks the HTTP-01 challenge and returns one of Cloudflare's own IPs for the A record, so Let's Encrypt never sees the real server. You can flip the record back to proxied *after* the certificate is issued.
- If you don't have a domain, or don't want TLS, leave the installer's domain prompt blank. The installer then issues a self-signed cert (browser will warn on the first visit).

The installer runs a DNS pre-check: if the hostname you enter doesn't resolve to this machine's public IP, it falls back to a self-signed certificate automatically and prints instructions for re-enabling Let's Encrypt. Fix the DNS and rerun `install.sh` to switch to a real cert.

## 3. Run the installer

SSH in and run one of these from the server:

```bash
# Pipe directly from GitHub (recommended):
curl -fsSL https://raw.githubusercontent.com/hyprlab/trusted-servants-pro/main/install.sh | sudo bash

# Or clone and run locally if you'd rather read it first:
git clone https://github.com/hyprlab/trusted-servants-pro.git
cd trusted-servants-pro
sudo bash install.sh
```

The installer will:

1. Apt-update, install Docker Engine + the Compose plugin, and open UFW for 22/80/443.
2. Prompt for a **domain**: enter the hostname you set up in step 2, or leave blank for a self-signed cert.
3. Prompt for a **contact email** if you entered a domain (used for Let's Encrypt renewal notices).
4. Generate a random `TSP_SECRET_KEY` and write it to `/opt/tspro/.env` (mode `600`).
5. Pull `hyprlab/tspro:latest`, start the container, and wait for it to respond.

Typical runtime is 2–5 minutes on a fresh VM.

## 4. Sign in

The installer prints the TS Pro URL when it's done (either `https://<your-domain>` or `https://<server-ip>`). Sign in with:

- Username: the admin email address, `admin@example.com` unless you passed `TSP_ADMIN_EMAIL` (or an email address in `TSP_ADMIN_USERNAME`)
- Password: the one the installer printed. It generated a random one unless you passed `TSP_ADMIN_PASSWORD`, and it is also in `/opt/tspro/.env`.

The first sign-in walks the admin through setting up two-factor authentication. Then get a new password: in Settings → Users, choose Reset password in your own row.

## 5. Optional: non-interactive installs

You can skip all prompts by passing env vars on the same line:

```bash
sudo TSP_DOMAIN=tspro.example.org \
     TSP_ACME_EMAIL=you@example.org \
     TSP_ADMIN_PASSWORD='a-strong-password' \
     bash install.sh
```

| Variable | Default | Purpose |
| --- | --- | --- |
| `TSP_INSTALL_DIR` | `/opt/tspro` | Where compose/data/backups live. |
| `TSP_IMAGE` | `hyprlab/tspro:latest` | Image tag to deploy. |
| `TSP_DOMAIN` | _unset_ | Public hostname. If set, Caddy requests a Let's Encrypt cert. |
| `TSP_ACME_EMAIL` | `admin@$TSP_DOMAIN` | Contact address for cert renewal notices. |
| `TSP_ADMIN_USERNAME` / `TSP_ADMIN_PASSWORD` / `TSP_ADMIN_EMAIL` | the email / _random, printed at the end_ / `admin@example.com` | Seeded on first boot only. Usernames are email addresses; a username that isn't one is replaced by the email. |

## 6. Upgrading and day-to-day commands

Watchtower polls Docker Hub every 24 hours and restarts the `tspro` container when a new image is published, with no action needed. If you'd like to force an upgrade or inspect state:

```bash
cd /opt/tspro
docker compose ps                             # running containers
docker compose logs -f tsp                    # tail TS Pro logs
docker compose pull && docker compose up -d   # upgrade now
docker compose down                           # stop everything
```

Back up `/opt/tspro/data/` (or use **Settings → Data → Export** from the UI) to preserve the SQLite database, uploads, and encryption key (`zoom.key`).

Version 4.0 re-encrypts stored credentials at its first start and cannot be rolled back by pulling an older image alone. What it does, and how to go back, is under [Upgrading from 3.x to 4.0](DOCUMENTATION.md#upgrading-from-3x-to-40).

### Keeping disk usage in check

The installer's `docker-compose.yml` is configured with three independent safeguards so an unattended box won't fill its own disk:

- **A daily image-prune janitor** (the `docker-prune` service) sweeps untagged images, and build-cache entries unused for more than 72 hours, once a day. This is the real guarantee: it reclaims images **no matter how they were orphaned** (manual `docker compose pull` or re-tagged `:latest` churn, both of which leave the old image untagged), which the next two safeguards don't cover on their own. It leaves tagged images alone, so an old tag you no longer use needs a manual `docker image prune -af`. *(The prune is host-wide, which is correct for a dedicated TSP host; don't add it on a shared host running other Docker stacks.)*
- **Watchtower removes the old image after each auto-update** (`WATCHTOWER_CLEANUP=true`). This only covers updates Watchtower itself performs. Anything pulled or re-tagged another way is left behind, which is why the janitor above exists. Without *either*, a long-running box can pile up *hundreds* of stale images.
- **Container logs are capped** (`max-size: 10m`, `max-file: 3` per service), so the default unbounded `json-file` driver can't grow without limit.

On top of these, TS Pro shows admins a **low-disk-space warning** (a banner on every admin page and an entry in the Notification Center) when the data volume or host disk crosses 85%, so you get runway to act before anything fails. Every admin also gets an email at the same point, once outgoing email is set up. **Settings → Email Alerts** sends it to other people or turns it off.

If you installed an **older release** (before these settings shipped) and your disk is filling up, you can reclaim space and adopt the new settings without a reinstall:

```bash
cd /opt/tspro
docker image prune -af        # delete every image not backing a running container
docker builder prune -af      # delete build cache
df -h /                        # confirm space is back
# Then refresh your compose with the current hardened version and restart:
docker compose pull && docker compose up -d
```

To pick up the prune janitor, `WATCHTOWER_CLEANUP`, and log-rotation settings on an existing install, re-run `install.sh` (it rewrites `docker-compose.yml` in place and preserves your `.env` and `data/`).

Re-run it as well if your `docker-compose.yml` still has `docker image prune -af --filter "until=72h"` in the `docker-prune` service. That command can delete a freshly pulled image while Watchtower is replacing a container, which leaves the service missing. If the site is down and `tspro-caddy` is gone from `docker ps -a`, `docker compose up -d` brings it back.

## 7. Uninstalling

`uninstall.sh` ships next to the installer and reverses what it did. Safe defaults: it stops and removes only the TSP containers, named volumes, and the install directory. Docker itself, the firewall, and base packages are left alone unless you ask.

```bash
# From a clone of the repo:
sudo bash uninstall.sh

# Or pipe directly from GitHub:
curl -fsSL https://raw.githubusercontent.com/hyprlab/trusted-servants-pro/main/uninstall.sh | sudo bash
```

You'll be asked to type `yes` before anything is removed. Add flags to go further:

| Flag | Effect |
| --- | --- |
| `-y`, `--yes` | Skip the confirmation prompt (required when piping from curl non-interactively). |
| `--keep-data` | Preserve `/opt/tspro/data/` (database, uploads, `zoom.key`). |
| `--purge-images` | Also `docker image rm` the pulled TSP, Caddy, and Watchtower images. |
| `--remove-ufw-rules` | Revert the 80/tcp and 443/tcp UFW rules. OpenSSH is left intact so you don't lock yourself out. |
| `--remove-docker` | Purge `docker-ce` + the Compose plugin, remove the apt source and keyring the installer added, and delete `/var/lib/docker`. |
| `--nuke` | Shorthand for `--purge-images --remove-ufw-rules --remove-docker`. |

Full teardown of everything the installer put on the server:

```bash
sudo bash uninstall.sh --nuke --yes
```

## Docker Compose without the installer

To run the published image under your own reverse proxy, write a
`docker-compose.yml` like this one next to a `.env` that defines
`TSP_SECRET_KEY` and `TSP_ADMIN_PASSWORD`
([Configuration](DOCUMENTATION.md#configuration)), then run
`docker compose up -d`:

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
      - TSP_ADMIN_USERNAME=${TSP_ADMIN_USERNAME:-}
      - TSP_ADMIN_PASSWORD=${TSP_ADMIN_PASSWORD:-}
      - TSP_ADMIN_EMAIL=${TSP_ADMIN_EMAIL:-admin@example.com}
      - TSP_DEBUG=${TSP_DEBUG:-0}
    restart: unless-stopped
    # Cap container logs so an unattended box can't fill its disk over
    # time (the default json-file driver is unbounded).
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
```

TS Pro is then on port 8090. Without `TSP_ADMIN_PASSWORD` the app refuses to
boot on an empty database.
