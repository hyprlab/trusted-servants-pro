<p align="center">
  <img src="app/static/img/logo_tspro.svg" width="120" alt="Trusted Servants Pro logo">
</p>

<h1 align="center">Trusted Servants Pro</h1>

<p align="center">
  A self-hosted web app for recovery-fellowship trusted servants and members.
</p>

<p align="center">
  <a href="https://gettspro.com">Website</a> ·
  <a href="docs/FEATURES.md">Features</a> ·
  <a href="docs/DOCUMENTATION.md">Documentation</a> ·
  <a href="https://github.com/hyprlab/trusted-servants-pro/releases">Releases</a> ·
  <a href="https://hub.docker.com/r/hyprlab/tspro">Docker Hub</a>
  <br>
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue">
</p>

<p align="center">
  <img src="app/static/img/screenshot_dashboard.png" width="900" alt="The Trusted Servants Pro admin dashboard">
</p>

---

Trusted Servants Pro runs a fellowship's public website, organizes its
meetings, shares readings and files, manages Zoom host accounts and collects
access requests, all from one admin, with no command line required. It is a
Flask app with SQLite, packaged to run in a single Docker container with a
persistent volume.

## Features

- A themeable public website with a page builder (alpha), header and footer studios,
  menus, forms and popups, built on a Staging copy and pushed to Live.
- Or a marathon website instead: marathon meetings from many fellowships with
  search, a calendar and a page for each, posted by the fellowships themselves
  from accounts an admin approves.
- In-person, online and hybrid meetings with schedules, Zoom details,
  libraries and files, and a public schedule that marks meetings happening now.
- Libraries of readings, scripts and service documents as files, links or
  text, public or members only.
- A File Browser with every upload in one place and everywhere each file is
  used. Public links read `/pub/<filename>`.
- Announcements, events, stories and a blog written in Markdown. Visitors can
  submit events and stories for review.
- Watchtower brings visitor metrics, missing pages, failed sign-ins, IP
  blocking and access requests together.
- Admin, editor and viewer roles with per-module access and two-factor
  sign-in. Stored credentials are encrypted.
- Zoom host accounts assigned to meetings, with a weekly calendar of each
  account's free time and overlaps.
- Daily snapshots, scheduled off-site backups and a one-screen restore. A full
  export and import moves an install between servers.
- An Email List for Markdown updates to trusted servants by group, with a
  delivery record for every copy.
- Light, dark or follow-system appearance for each user, and a branded
  sign-in screen.

**[All features →](docs/FEATURES.md)**

## Installing

On a fresh Ubuntu 26.04 server, the installer sets up Docker, TLS through
Caddy and automatic updates through Watchtower, then starts TS Pro and prints
its address and the admin password:

```bash
curl -fsSL https://raw.githubusercontent.com/hyprlab/trusted-servants-pro/main/install.sh | sudo bash
```

To run it from a clone of this repository instead, set `TSP_SECRET_KEY` and
`TSP_ADMIN_PASSWORD` in `.env` (copy `.env.example`), then:

```bash
docker compose up -d --build
```

Open http://localhost:8090 and sign in with the admin account seeded on first
boot. Without `TSP_ADMIN_PASSWORD` the app refuses to boot on an empty
database.

DNS, non-interactive installs, upgrading, uninstalling and a hand-written
compose file are in [docs/INSTALL.md](docs/INSTALL.md). Local development and
`TSP_DEBUG` are in [docs/DOCUMENTATION.md](docs/DOCUMENTATION.md#local-development).

## Documentation

| | |
| --- | --- |
| [Features](docs/FEATURES.md) | The full feature list |
| [Documentation](docs/DOCUMENTATION.md) | Configuration, security, agent access, local development, backups, project layout |
| [Installing](docs/INSTALL.md) | The Ubuntu installer, upgrades, disk usage, uninstalling and plain Docker Compose |
| [Contributing](docs/CONTRIBUTING.md) · [Releasing](docs/RELEASING.md) | Conventions, and how a release is made |
| [Security](docs/SECURITY.md) · [Credits](docs/CREDITS.md) | Reporting a vulnerability, contributors and third-party work |
| [Release notes](RELEASE_NOTES.md) · [Changelog](CHANGELOG.md) | What changed in each release, for users and technically |

## Privacy

Everything TS Pro stores stays in its `data` directory on your server, and it
sends no telemetry. Visitor metrics are kept in its own database for admins
to see. GitHub is asked for a newer release only when an admin presses Check
for updates, and other outside services (an email relay or SMTP server,
off-site backups, Cloudflare Turnstile) are reached only once an admin sets
them up. An admin can let an outside AI agent edit the public website over
MCP; that is off unless turned on, and reaches only the website admin.

## AI notice

Trusted Servants Pro is built by a human maintainer who uses generative AI as
a development tool. The maintainer decides what gets built, reviews the
results, tests every release and signs off on everything that ships. The app
itself contains no AI and makes no requests to AI services.

Bug reports and pull requests are welcome whether or not AI tools were
involved, and everything merged is reviewed by a person.

## Contributing

Trusted Servants Pro is maintained by Hyprlab with the help of the open
source community. Bug reports, feature requests, design feedback and code are
all welcome, and a clear bug report is often as useful as a patch.
**[How to contribute →](docs/CONTRIBUTING.md)**

## Contact & support

- Website: [gettspro.com](https://gettspro.com)
- Issues: [github.com/hyprlab/trusted-servants-pro/issues](https://github.com/hyprlab/trusted-servants-pro/issues)
- Email: [hyprlab@proton.me](mailto:hyprlab@proton.me)
- Security issues: see [SECURITY.md](docs/SECURITY.md)
- [Buy me a coffee](https://buymeacoffee.com/hyprlab)

## License

Trusted Servants Pro is free software, licensed under the **GNU Affero General
Public License v3.0 or later** ([AGPL-3.0-or-later](LICENSE)). The fonts,
patterns, icons and libraries it bundles are listed in
[docs/CREDITS.md](docs/CREDITS.md#third-party-work).

© 2026 Hyprlab
