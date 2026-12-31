---
title: Quickstart
sidebar:
  order: 1
---

Woonalert is a Telegram bot. It tells you when a rental home that fits you appears at Woonnet Rijnmond or Woonnet
Haaglanden. You run it on your own computer or server, with Docker.

## Before you start

You need:

- a computer that is always on, with [Docker](https://docs.docker.com/engine/install/) and Docker Compose. An ARM
  computer, such as a Raspberry Pi with a 64-bit system, works too.
- a [Telegram bot](telegram-bot.md). Making one is free.

That is all. You can add these later:

- a [login server](login-server.md), such as Pocket ID. It is optional, but recommended. Without it, you log in with a
  password.
- an [address with HTTPS](reverse-proxy.md), to open the admin panel from other devices. Without it, the panel only opens
  on the computer that runs woonalert. The bot works everywhere.

## 1. Get the start file

```bash
mkdir woonalert && cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
```

Do you have a domain, but no reverse proxy yet? Use the [setup with Caddy](reverse-proxy.md#no-proxy-yet) instead.

## 2. Fill in the values

Open `compose.yml` and change these:

| Setting | What to fill in |
|---|---|
| `TELEGRAM_BOT_NAME` | The user name of your bot, without `@` |
| `APP_URL` | Leave it as it is, or fill in the address of the panel if you have [your own proxy](reverse-proxy.md#your-own-proxy) |

## 3. Fill in the secrets

Make a file with the name `.env` next to `compose.yml`:

```bash
DJANGO_SECRET_KEY='a long random text'
TELEGRAM_BOT_TOKEN='the token from @BotFather'
```

This command makes a good random text: `openssl rand -hex 32`. Never share this file.

## 4. Start it

```bash
docker compose up -d
docker compose ps
```

After about half a minute, the second command shows `healthy`. If not, see
[Logs and problems](../server/logs-and-problems.md).

## 5. Choose a password

1. Open the address from `APP_URL`, such as `http://localhost:8000`.
2. Choose a password of at least 10 characters.
3. Does the page ask for a setup code? It is in the logs: `docker compose logs woonalert`. The page only asks for it when
   `APP_URL` is not `localhost`, so that a stranger cannot be faster than you.

Do you use a login server? Then you do not see this page, and you log in there.

## 6. Invite the first person

1. Open the panel.
2. Open **People** and press **Add a person**.
3. Fill in a name, and press **Save and make invite link**.
4. Send the link to that person, or open it yourself on your phone.

The bot then asks [a few questions](../use/setup.mdx), and sends the homes that fit.
