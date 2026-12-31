---
title: Logs en problemen
sidebar:
  order: 2
---

## Ben je met één regel begonnen?

De commando's op deze pagina zijn voor `compose.yml`. Heb je dat bestand niet? Gebruik dan deze:

| Met `compose.yml` | Met één regel |
|---|---|
| `docker compose logs woonalert` | `docker logs woonalert` |
| `docker compose exec woonalert …` | `docker exec -it woonalert …` |
| Een instelling wijzigen in `compose.yml` | [Stap eerst over op `compose.yml`](../getting-started/quickstart.md#begin-met-composeyml) |

## Lees de logs

```bash
docker compose logs --tail 100 woonalert
```

Wil je meer details? Zet `LOG_LEVEL: DEBUG` in `compose.yml` en voer `docker compose up -d` uit. Woonalert verbergt het
bot-token in de logs, maar namen van woningen zijn zichtbaar. Lees de tekst voordat je hem deelt.

## Bij het starten is poort 8000 of de naam bezet

Een ander programma gebruikt poort 8000, of er staat nog een container van een eerdere poging. Verwijder die container en start
met een andere poort, zoals `8001`:

```bash
docker rm -f woonalert
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8001:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

Open daarna `http://localhost:8001`.

## De container is niet healthy

Woonalert is `healthy` als het paneel en de bot allebei draaien. Een bot die op een token wacht, telt ook mee: het paneel
vraagt er dan om. Het adres `/healthz` vertelt welk deel een probleem heeft:

```bash
docker compose exec woonalert python -c "import httpx; print(httpx.get('http://localhost:8000/healthz').text)"
```

`"bot": false` betekent dat de bot vijf minuten geen teken van leven gaf. Meestal is er dan geen internet.

## De container start steeds opnieuw

Lees de logs. `Telegram refused TELEGRAM_BOT_TOKEN` betekent dat het token in `.env` niet klopt. Verbeter het en voer
`docker compose up -d` uit.

## De bot antwoordt niet

Staat er in het paneel dat Telegram het token weigerde ("Telegram refused the token")? Dan is het token niet meer geldig. Kopieer het token van
@BotFather en plak het op de pagina **Bot** in het paneel. De bot start dan vanzelf opnieuw.

## Het paneel toont "Bad Request (400)"

Het adres in de browser is niet het adres in `APP_URL`, of de proxy geeft de `Host`-header niet door. Zie
[Reverse proxy](../getting-started/reverse-proxy.md).

## Het paneel vraagt om een setup code

De code staat in de logs, totdat je een wachtwoord kiest:

```bash
docker compose logs woonalert | grep "Setup code"
```

## Je bent het wachtwoord vergeten

Kies een nieuw wachtwoord met dit commando. Heet je niet `admin`? Gebruik dan je eigen naam:

```bash
docker compose exec woonalert python manage.py changepassword admin
```

**"Too many wrong tries"** betekent dat er kort na elkaar 10 foute pogingen waren, van jou of van iemand anders. Wacht vijf
minuten.

## De login via een loginserver mislukt

- **"This account has no access":** het adres staat niet in `ADMIN_EMAILS`, of de loginserver zegt niet dat het bevestigd is.
  Zie [Koppel een loginserver](../getting-started/login-server.md#het-e-mailadres-moet-bevestigd-zijn).
- **De loginserver weigert het callback-adres:** vergelijk het letter voor letter met
  `<APP_URL>/accounts/oidc/pocket-id/login/callback/`. Begint het met `http://`? Dan zet de proxy `X-Forwarded-Proto` niet.
- **Een fout voordat je de loginserver ziet:** de container kan `OIDC_SERVER_URL` niet bereiken. Je browser kan dat misschien
  wel, maar de container moet het ook kunnen.

## Iemand krijgt geen woningen

1. Open **People**. De status moet **Gets homes** zijn.
2. Open **Today**. De controles moeten goed zijn. Klik op **Check now** om er een te proberen.
3. Open **Homes** en kies de persoon. Bij **Why not?** staat waarom een woning verborgen bleef.

Is de status **Paused** en heeft niemand de berichten gepauzeerd? Dan heeft de persoon de bot geblokkeerd in Telegram. Die moet de
blokkade opheffen en `/start` sturen.

## Een woningsite werkt niet

Een site kan even weg zijn. De volgende controle probeert het opnieuw. Mislukt het de hele dag? Dan is de site misschien
veranderd. Kijk of er een nieuwere versie is, of
[open een issue](https://github.com/DiegoHeer/woonalert/issues/new/choose).
