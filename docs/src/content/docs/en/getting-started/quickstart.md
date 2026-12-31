---
title: Quickstart
sidebar:
  order: 1
---

Woonalert is a Telegram bot. It tells you when a rental home that fits you appears at Woonnet Rijnmond or Woonnet
Haaglanden. You run it on your own computer or server, with Docker.

## Before you start

You need:

- a computer that is always on, with [Docker](https://docs.docker.com/get-started/get-docker/). An ARM computer, such as a
  Raspberry Pi with a 64-bit system, works too.
- a [Telegram bot](telegram-bot.md). Making one is free.

That is all. You can add these later:

- a [login server](login-server.md), such as Pocket ID. It is optional, but recommended. Without it, you log in with a
  password.
- an [address with HTTPS](reverse-proxy.md), to open the admin panel from other devices. Without it, the panel only opens
  on the computer that runs woonalert. The bot works everywhere.

## 1. Start it

This is one line, for Windows, Mac and Linux:

```bash
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8000:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

After about half a minute, `docker ps` shows `healthy`. If not, see [Logs and problems](../server/logs-and-problems.md).

Do you want a login server, or an address with HTTPS? Then start with [`compose.yml`](#start-with-composeyml). You can also
change to it later.

## 2. Choose a password

1. Open `http://localhost:8000`, or the address of your proxy.
2. Choose a password of at least 10 characters.
3. Does the page ask for a setup code? It is in the logs: `docker compose logs woonalert`. The page only asks for it when
   `APP_URL` is not `localhost`, so that a stranger cannot be faster than you.

Do you use a login server? Then you do not see this page, and you log in there.

## 3. Connect your bot

1. [Make a Telegram bot](telegram-bot.md). BotFather gives you a token.
2. Paste the token in the panel and press **Connect**.

Woonalert checks the token with Telegram. The bot starts a few seconds later.

## 4. Invite the first person

1. Open **People** and press **Add a person**.
2. Fill in a name, and press **Save and make invite link**.
3. Send the link to that person, or open it yourself on your phone.

The bot then asks [a few questions](../use/setup.mdx), and sends the homes that fit.

## Start with `compose.yml`

A file with settings is better when you want a [login server](login-server.md), an [address with HTTPS](reverse-proxy.md), or
other [settings](../reference/settings.md). Most guides on this website use it.

1. Get the file. On Windows, type `curl.exe` in place of `curl`.

   ```bash
   mkdir woonalert
   cd woonalert
   curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
   ```

2. Do you have [your own proxy](reverse-proxy.md#your-own-proxy)? Put its address in `APP_URL` in the file.
3. Did you use the one line? Remove its container. Your data stays, because it is in the volume `woonalert-data`.

   ```bash
   docker rm -f woonalert
   ```

4. Start it:

   ```bash
   docker compose up -d
   ```

   Docker can warn that the volume already exists. That is good: it is your data.

Then go on with step 2 above, if you did not do that yet.
