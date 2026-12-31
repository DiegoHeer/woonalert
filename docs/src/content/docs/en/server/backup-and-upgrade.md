---
title: Back up and upgrade
sidebar:
  order: 1
---

Everything is in one place: the Docker volume `woonalert-data`. It holds the database with the people, their settings and
the homes. Run the commands on this page in the folder with your `compose.yml`.

Did you start with one line, without `compose.yml`? For a backup or a restore, use `docker stop woonalert` and `docker start woonalert` in
place of the commands with `docker compose`. For an upgrade, see [below](#upgrade-without-composeyml).

## Back up

The bot is away for a few seconds. Do not do this around 20:00. On Windows, use PowerShell.

```bash
docker compose stop woonalert
docker run --rm -v woonalert-data:/data:ro -v "${PWD}:/backup:z" alpine:3.22 sh -c 'tar -czf /backup/woonalert-$(date +%F).tar.gz -C /data .'
docker compose start woonalert
```

Do not copy the database while woonalert runs: the copy can miss the last changes.

Keep `compose.yml`, and `.env` if you have one, with the backup. The backup holds personal data, such as incomes, the token of
your bot and the secret key of the logins. So keep it in a safe place.

## Restore

This replaces everything in the volume. Change the date in the command to that of your backup.

```bash
docker compose stop woonalert
docker run --rm -v woonalert-data:/data -v "${PWD}:/backup:ro,z" alpine:3.22 sh -c 'tar -tzf /backup/woonalert-2026-12-31.tar.gz >/dev/null && rm -rf /data/* && tar -xzf /backup/woonalert-2026-12-31.tar.gz -C /data'
docker compose up -d
```

## Upgrade

1. Read the [release notes](https://github.com/DiegoHeer/woonalert/releases).
2. Make a backup.
3. Get the new version and start it:

   ```bash
   docker compose pull
   docker compose up -d
   ```

4. After about half a minute, `docker compose ps` must show `healthy`.

Keep your own `compose.yml`. You do not need the newest start file. Do you want it? Then first copy your own values, such as
`TELEGRAM_BOT_NAME`, `TELEGRAM_BOT_TOKEN` and the login server, because the new file does not have them.

`latest` in `compose.yml` always gets the newest version. To choose the moment yourself, use a version number from the
release notes instead, without the `v`:

```yaml
image: ghcr.io/diegoheer/woonalert:0.2.0
```

## Upgrade without `compose.yml`

Make a backup. Then get the new version, remove the old container and start again. Your data stays in the volume.

```bash
docker pull ghcr.io/diegoheer/woonalert:latest
docker rm -f woonalert
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8000:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

## Go back to an older version

Woonalert changes its database to the new version by itself. An older version may not understand the changed database, so
you need the backup from before the upgrade.

1. Put the older version number in the `image` line of `compose.yml`.
2. Follow [Restore](#restore) with that backup.

Without `compose.yml`, do this:

1. Remove the container: `docker rm -f woonalert`.
2. Run only the second command of [Restore](#restore), with that backup.
3. Run the line from [Upgrade without `compose.yml`](#upgrade-without-composeyml) that starts with `docker run`. Put the older
   version number in place of `latest`.

## An older install with a `data` folder

Does your file say `./data:/data`? Keep it that way, else woonalert starts with an empty database. Your backup is then a copy of that folder, made while woonalert is
stopped. The folder must belong to user 1000.
