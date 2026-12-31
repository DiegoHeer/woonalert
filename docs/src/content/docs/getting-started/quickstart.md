---
title: Snel beginnen
sidebar:
  order: 1
---

Woonalert is een Telegram-bot. Hij stuurt je een bericht als er bij Woonnet Rijnmond of Woonnet Haaglanden een huurwoning
komt die bij je past. Je draait hem zelf op je eigen computer of server, met Docker.

## Voor je begint

Je hebt nodig:

- een computer die altijd aanstaat, met [Docker](https://docs.docker.com/get-started/get-docker/). Een ARM-computer werkt
  ook, zoals een Raspberry Pi met een 64-bits systeem.
- een [Telegram-bot](telegram-bot.md). Die maak je gratis.

Meer is het niet. Dit kun je later toevoegen:

- een [loginserver](login-server.md), zoals Pocket ID. Het hoeft niet, maar we raden het aan. Zonder loginserver log je in
  met een wachtwoord.
- een [adres met HTTPS](reverse-proxy.md), om het beheerpaneel op andere apparaten te openen. Zonder dat adres opent het
  paneel alleen op de computer waar woonalert op draait. De bot werkt overal.

## 1. Start woonalert

Dit is één regel, voor Windows, Mac en Linux:

```bash
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8000:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

Na ongeveer een halve minuut toont `docker ps` de tekst `healthy`. Zo niet, kijk dan bij
[Logs en problemen](../server/logs-and-problems.md).

Wil je een loginserver, of een adres met HTTPS? Begin dan met [`compose.yml`](#begin-met-composeyml). Je kunt er ook later op
overstappen.

## 2. Kies een wachtwoord

1. Open `http://localhost:8000`, of het adres van je proxy.
2. Kies een wachtwoord van minstens 10 tekens.
3. Vraagt de pagina om een setup code? Die staat in de logs: `docker compose logs woonalert`. De pagina vraagt er alleen om
   als `APP_URL` niet `localhost` is. Zo kan een vreemde je niet voor zijn.

Gebruik je een loginserver? Dan zie je deze pagina niet en log je daar in.

## 3. Verbind je bot

1. [Maak een Telegram-bot](telegram-bot.md). BotFather geeft je een token.
2. Plak het token in het paneel en klik op **Connect**.

Woonalert controleert het token bij Telegram. Een paar seconden later start de bot.

## 4. Nodig de eerste persoon uit

1. Open **People** en klik op **Add a person**.
2. Vul een naam in en klik op **Save and make invite link**.
3. Stuur de link naar die persoon, of open hem zelf op je telefoon.

De bot stelt dan [een paar vragen](../use/setup.mdx) en stuurt de woningen die passen.

## Begin met `compose.yml`

Een bestand met instellingen is beter als je een [loginserver](login-server.md), een [adres met HTTPS](reverse-proxy.md) of
andere [instellingen](../reference/settings.md) wilt. De meeste uitleg op deze website gebruikt het.

1. Haal het bestand op. Typ op Windows `curl.exe` in plaats van `curl`.

   ```bash
   mkdir woonalert
   cd woonalert
   curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/basic/compose.yml
   ```

2. Heb je [een eigen proxy](reverse-proxy.md#je-eigen-proxy)? Zet het adres daarvan in `APP_URL` in het bestand.
3. Heb je die ene regel gebruikt? Verwijder dan de container daarvan. Je gegevens blijven, want die staan in het volume
   `woonalert-data`.

   ```bash
   docker rm -f woonalert
   ```

4. Start woonalert:

   ```bash
   docker compose up -d
   ```

   Docker kan waarschuwen dat het volume al bestaat. Dat is goed: het zijn je gegevens.

Ga daarna verder met stap 2 hierboven, als je die nog niet deed.
