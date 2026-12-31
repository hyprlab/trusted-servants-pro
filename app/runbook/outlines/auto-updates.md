*Fill in the text in italics. It is a placeholder for what only your group knows. Delete this line when you are done.*

A small program named Watchtower runs beside TS Pro on the server and updates it. `install.sh` sets it up.

It has nothing to do with the **Watchtower** page in TS Pro admin, which shows visitors and failed sign-ins.

## How it works

1. Every 24 hours it asks Docker Hub whether there is a newer image than the one that is running.
2. If there is, it downloads it.
3. It stops the container and starts a new one from the new image, with the same settings and the same data. The website is away for about a minute.
4. It deletes the old image, so the disk doesn't fill up.

The 24 hours count from when Watchtower itself was started. To move the updates to a quiet time, restart it at that time: `docker compose restart watchtower`. The first check is a day later.

It updates every container on the server, not only TS Pro: Caddy, which handles HTTPS, and anything else that was put on that server.

## See what it did

Sign in to the server, then:

1. `sudo -i`
2. `cd /opt/tspro`
3. `docker compose logs --tail 50 watchtower`

The log says when it looked, what it updated and when it looks next. The version of TS Pro is under **Settings, About**.

## Pause it

Before an event, or while you look into a problem:

- Stop it: `docker compose stop watchtower`
- Start it again: `docker compose start watchtower`

`docker compose up -d` starts it again too, so don't rely on this for long.

## Stay on one version

1. `nano /opt/tspro/docker-compose.yml`
2. Change `image: hyprlab/tspro:latest`. With `:6.17` you only get fixes to 6.17, and with `:6.17.0` nothing changes.
3. `docker compose up -d`

*Write here if it is set to one version, since when and why.* A version that stays behind gets no security fixes.

## If TS Pro didn't update

1. Is it running? `docker compose ps` should list `watchtower` as **Up**. If not: `docker compose up -d`
2. Is TS Pro on `:latest`? `grep image: docker-compose.yml`
3. Is the disk full? `df -h /`
4. Read its log, as above.
5. Update by hand with the procedure **Update TS Pro from the terminal**.

## If the website is down after an update

1. `docker compose ps -a` shows whether a container is missing or stopped.
2. `docker compose up -d` brings it back.
3. If `docker-compose.yml` has the line `docker image prune -af --filter "until=72h"`, take out the `a` in `-af`: it can delete an image that was just downloaded. Then run `docker compose up -d` again.
