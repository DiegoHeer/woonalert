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
- a [login server](login-server.md), such as Pocket ID. The admin panel has no passwords of its own.
- a domain name with HTTPS for the admin panel. See [Reverse proxy](reverse-proxy.md).

## 1. Get the start file

```bash
mkdir woonalert && cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
```

Do you have no reverse proxy yet? Use the [setup with Caddy](reverse-proxy.md#no-proxy-yet) instead.

## 2. Fill in the values

Open `compose.yml` and change these:

| Setting | What to fill in |
|---|---|
| `APP_URL` | The public address of the panel, such as `https://woonalert.example.com` |
| `ADMIN_EMAILS` | Your e-mail address. Put commas between more addresses |
| `TELEGRAM_BOT_NAME` | The user name of your bot, without `@` |
| `OIDC_SERVER_URL` | The address of your login server |
| `OIDC_CLIENT_ID` | The client ID from your login server |

## 3. Fill in the secrets

Make a file with the name `.env` next to `compose.yml`:

```bash
DJANGO_SECRET_KEY='a long random text'
TELEGRAM_BOT_TOKEN='the token from @BotFather'
OIDC_CLIENT_SECRET='the client secret from your login server'
```

This command makes a good random text: `openssl rand -hex 32`. Never share this file.

## 4. Start it

```bash
docker compose up -d
docker compose ps
```

After about half a minute, the second command shows `healthy`. If not, see
[Logs and problems](../server/logs-and-problems.md).

## 5. Invite the first person

1. Open the address from `APP_URL` and log in.
2. Open **People** and press **Add a person**.
3. Fill in a name, and press **Save and make invite link**.
4. Send the link to that person, or open it yourself on your phone.

The bot then asks [a few questions](../use/setup.mdx), and sends the homes that fit.
