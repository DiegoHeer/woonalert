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

Meer is het niet. Dit kun je later toevoegen:

- een [loginserver](login-server.md), zoals Pocket ID. Het hoeft niet, maar we raden het aan. Zonder loginserver log je in
  met een wachtwoord.
- een [adres met HTTPS](reverse-proxy.md), om het beheerpaneel op andere apparaten te openen. Zonder dat adres opent het
  paneel alleen op de computer waar woonalert op draait. De bot werkt overal.

## 1. Haal het startbestand op

```bash
mkdir woonalert && cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
```

Heb je een domein, maar nog geen reverse proxy? Gebruik dan de [opzet met Caddy](reverse-proxy.md#nog-geen-proxy).

## 2. Vul de waarden in

Open `compose.yml` en pas deze waarden aan:

| Instelling | Wat je invult |
|---|---|
| `TELEGRAM_BOT_NAME` | De gebruikersnaam van je bot, zonder `@` |
| `APP_URL` | Laat dit staan, of vul het adres van het paneel in als je [een eigen proxy](reverse-proxy.md#je-eigen-proxy) hebt |

## 3. Vul de geheimen in

Maak naast `compose.yml` een bestand met de naam `.env`:

```bash
DJANGO_SECRET_KEY='een lange willekeurige tekst'
TELEGRAM_BOT_TOKEN='het token van @BotFather'
```

Dit commando maakt een goede willekeurige tekst: `openssl rand -hex 32`. Deel dit bestand nooit.

## 4. Start woonalert

```bash
docker compose up -d
docker compose ps
```

Na ongeveer een halve minuut toont het tweede commando `healthy`. Zo niet, kijk dan bij
[Logs en problemen](../server/logs-and-problems.md).

## 5. Kies een wachtwoord

1. Open het adres uit `APP_URL`, zoals `http://localhost:8000`.
2. Kies een wachtwoord van minstens 10 tekens.
3. Vraagt de pagina om een setup code? Die staat in de logs: `docker compose logs woonalert`. De pagina vraagt er alleen om
   als `APP_URL` niet `localhost` is. Zo kan een vreemde je niet voor zijn.

Gebruik je een loginserver? Dan zie je deze pagina niet en log je daar in.

## 6. Nodig de eerste persoon uit

1. Open het paneel.
2. Open **People** en klik op **Add a person**.
3. Vul een naam in en klik op **Save and make invite link**.
4. Stuur de link naar die persoon, of open hem zelf op je telefoon.

De bot stelt dan [een paar vragen](../use/setup.mdx) en stuurt de woningen die passen.
