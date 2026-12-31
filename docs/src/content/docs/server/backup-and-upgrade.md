---
title: Back-up en nieuwe versie
sidebar:
  order: 1
---

Alles staat op één plek: het Docker-volume `woonalert-data`. Daarin zit de database met de mensen, hun instellingen en de
woningen. Voer de commando's op deze pagina uit in de map met je `compose.yml`.

Ben je met één regel begonnen, zonder `compose.yml`? Gebruik dan om een back-up te maken of terug te zetten `docker stop woonalert` en
`docker start woonalert` in plaats van de commando's met `docker compose`. Voor een nieuwe versie, zie
[hieronder](#nieuwe-versie-zonder-composeyml).

## Maak een back-up

De bot is dan een paar seconden weg. Doe dit niet rond 20:00. Gebruik op Windows PowerShell.

```bash
docker compose stop woonalert
docker run --rm -v woonalert-data:/data:ro -v "${PWD}:/backup:z" alpine:3.22 sh -c 'tar -czf /backup/woonalert-$(date +%F).tar.gz -C /data .'
docker compose start woonalert
```

Kopieer de database niet terwijl woonalert draait: de laatste wijzigingen kunnen dan ontbreken.

Bewaar `compose.yml`, en `.env` als je dat hebt, bij de back-up. In de back-up staan persoonlijke gegevens, zoals inkomens,
het token van je bot en de geheime sleutel van de logins. Bewaar hem dus op een veilige plek.

## Zet een back-up terug

Dit vervangt alles in het volume. Verander de datum in het commando in die van je back-up.

```bash
docker compose stop woonalert
docker run --rm -v woonalert-data:/data -v "${PWD}:/backup:ro,z" alpine:3.22 sh -c 'tar -tzf /backup/woonalert-2026-12-31.tar.gz >/dev/null && rm -rf /data/* && tar -xzf /backup/woonalert-2026-12-31.tar.gz -C /data'
docker compose up -d
```

## Ga naar een nieuwe versie

1. Lees wat er nieuw is bij de [releases](https://github.com/DiegoHeer/woonalert/releases).
2. Maak een back-up.
3. Haal de nieuwe versie op en start hem:

   ```bash
   docker compose pull
   docker compose up -d
   ```

4. Na ongeveer een halve minuut moet `docker compose ps` `healthy` tonen.

Houd je eigen `compose.yml`. Je hebt het nieuwste startbestand niet nodig. Wil je het toch? Neem dan eerst je eigen waarden
over, zoals `TELEGRAM_BOT_NAME`, `TELEGRAM_BOT_TOKEN` en de loginserver, want die staan niet in het nieuwe bestand.

Met `latest` in `compose.yml` krijg je altijd de nieuwste versie. Wil je zelf het moment kiezen? Gebruik dan een
versienummer van de releases, zonder de `v`:

```yaml
image: ghcr.io/diegoheer/woonalert:0.2.0
```

## Nieuwe versie zonder `compose.yml`

Maak een back-up. Haal dan de nieuwe versie op, verwijder de oude container en start opnieuw. Je gegevens blijven in het
volume.

```bash
docker pull ghcr.io/diegoheer/woonalert:latest
docker rm -f woonalert
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8000:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

## Ga terug naar een oudere versie

Woonalert past zijn database zelf aan de nieuwe versie aan. Een oudere versie begrijpt die database misschien niet meer. Je
hebt dus de back-up van vóór de nieuwe versie nodig.

1. Zet het oudere versienummer in de regel `image` van `compose.yml`.
2. Volg [Zet een back-up terug](#zet-een-back-up-terug) met die back-up.

Zonder `compose.yml` doe je dit:

1. Verwijder de container: `docker rm -f woonalert`.
2. Voer alleen het tweede commando van [Zet een back-up terug](#zet-een-back-up-terug) uit, met die back-up.
3. Voer de regel uit [Nieuwe versie zonder `compose.yml`](#nieuwe-versie-zonder-composeyml) uit die met `docker run` begint. Zet
   het oudere versienummer op de plek van `latest`.

## Een oudere installatie met een map `data`

Staat er `./data:/data` in je bestand? Laat dat zo, anders begint woonalert met een lege database. Je back-up is dan een kopie van die map, gemaakt terwijl woonalert
stilstaat. De map moet van gebruiker 1000 zijn.
