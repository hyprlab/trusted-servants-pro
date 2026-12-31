*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

TS Pro runs in Docker, as four containers that are described in one file, `/opt/tspro/docker-compose.yml`.

| Service | Container | What it does |
| --- | --- | --- |
| `tsp` | `tspro` | TS Pro itself |
| `caddy` | `tspro-caddy` | HTTPS and certificates |
| `watchtower` | `tspro-watchtower` | Updates |
| `docker-prune` | `tspro-prune` | Deletes old images once a day |

## Sign in first

1. Sign in to the server: `ssh` *user@address*. *Say who can, and where the key or password is kept.*
2. Become root: `sudo -i`
3. Every command below works only in this folder: `cd /opt/tspro`

## Everyday commands

| To | Type |
| --- | --- |
| See what is running | `docker compose ps` |
| Read the last messages | `docker compose logs --tail 100 tsp` |
| Follow them as they come (Ctrl+C to stop) | `docker compose logs -f tsp` |
| Restart TS Pro | `docker compose restart tsp` |
| Stop TS Pro | `docker compose stop tsp` |
| Start it again | `docker compose start tsp` |
| Start everything, and apply changed settings | `docker compose up -d` |
| Stop everything | `docker compose down` |
| See memory and processor use | `docker stats --no-stream` |
| See how full the disk is | `df -h /` |

`docker compose down` removes the containers, not the data. `docker compose up -d` makes them again.

## Where things are

- `/opt/tspro/data/`: everything that is yours. The database is `tsp.db`, uploaded files are in `uploads/`, snapshots in `backups/`, and `zoom.key` opens the saved Zoom and email passwords.
- `/opt/tspro/.env`: the secret key of this install. It isn't in the backups. Never send it to anyone.
- `/opt/tspro/caddy/Caddyfile`: the domain name.

## Change a setting

1. Edit the file: `nano .env` or `nano docker-compose.yml`
2. Apply it: `docker compose up -d`. A restart alone doesn't read the files again.

For a change to the Caddyfile: `docker compose restart caddy`

## Copy the data by hand

1. `docker compose stop tsp`. The database isn't complete in one file while TS Pro runs.
2. `cp -a data` *folder to copy to*
3. `docker compose start tsp`

To have a backup without stopping anything, use **Settings, Data, Export full archive**.

## The disk is nearly full

Admins get a warning and an email at 85%.

1. See what takes the room: `docker system df` and `du -sh data/*`
2. Delete images nothing uses: `docker image prune -af`
3. Delete what is left from building: `docker builder prune -af`
4. Look for `data/backup-` folders with a date. An import leaves one behind.

On a server with other apps, steps 2 and 3 are for all of them.

## Don't

- `docker compose down -v` also deletes the certificates. Caddy has to request them again, and only a few are given out each week.
- `docker system prune --volumes` can delete the data of other apps.
- `uninstall.sh` deletes the data too, unless you add `--keep-data`.
- Running `install.sh` again writes a new `docker-compose.yml` and Caddyfile. Copy yours first if anyone changed them.
