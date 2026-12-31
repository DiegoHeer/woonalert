---
title: Snel beginnen
sidebar:
  order: 1
---

Woonalert is een Telegram-bot. Hij stuurt je een bericht als er bij Woonnet Rijnmond of Woonnet Haaglanden een huurwoning
komt die bij je past. Je draait hem zelf op je eigen computer of server, met Docker.

## Voor je begint

Je hebt nodig:

- een computer die altijd aanstaat, met [Docker](https://docs.docker.com/engine/install/) en Docker Compose. Een
  ARM-computer werkt ook, zoals een Raspberry Pi met een 64-bits systeem.
- een [Telegram-bot](telegram-bot.md). Die maak je gratis.
- een [loginserver](login-server.md), zoals Pocket ID. Het beheerpaneel heeft zelf geen wachtwoorden.
- een domeinnaam met HTTPS voor het beheerpaneel. Zie [Reverse proxy](reverse-proxy.md).

## 1. Haal het startbestand op

```bash
mkdir woonalert && cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
```

Heb je nog geen reverse proxy? Gebruik dan de [opzet met Caddy](reverse-proxy.md#nog-geen-proxy).

## 2. Vul de waarden in

Open `compose.yml` en pas deze waarden aan:

| Instelling | Wat je invult |
|---|---|
| `APP_URL` | Het openbare adres van het paneel, zoals `https://woonalert.example.com` |
| `ADMIN_EMAILS` | Je e-mailadres. Zet komma's tussen meerdere adressen |
| `TELEGRAM_BOT_NAME` | De gebruikersnaam van je bot, zonder `@` |
| `OIDC_SERVER_URL` | Het adres van je loginserver |
| `OIDC_CLIENT_ID` | De client ID van je loginserver |

## 3. Vul de geheimen in

Maak naast `compose.yml` een bestand met de naam `.env`:

```bash
DJANGO_SECRET_KEY='een lange willekeurige tekst'
TELEGRAM_BOT_TOKEN='het token van @BotFather'
OIDC_CLIENT_SECRET='het client secret van je loginserver'
```

Dit commando maakt een goede willekeurige tekst: `openssl rand -hex 32`. Deel dit bestand nooit.

## 4. Start woonalert

```bash
docker compose up -d
docker compose ps
```

Na ongeveer een halve minuut toont het tweede commando `healthy`. Zo niet, kijk dan bij
[Logs en problemen](../server/logs-and-problems.md).

## 5. Nodig de eerste persoon uit

1. Open het adres uit `APP_URL` en log in.
2. Open **People** en klik op **Add a person**.
3. Vul een naam in en klik op **Save and make invite link**.
4. Stuur de link naar die persoon, of open hem zelf op je telefoon.

De bot stelt dan [een paar vragen](../use/setup.mdx) en stuurt de woningen die passen.
