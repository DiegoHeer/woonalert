---
title: Reverse proxy
sidebar:
  order: 4
---

Dit heb je alleen nodig om het beheerpaneel op andere apparaten te openen, zoals je telefoon. Het paneel moet dan een adres
met HTTPS hebben, anders kunnen anderen op het netwerk je wachtwoord lezen. Daar zorgt een reverse proxy voor: een programma
dat de HTTPS-verzoeken aanneemt en doorgeeft aan woonalert. De bot zelf heeft geen open poort nodig. Hij vraagt Telegram om
nieuwe berichten.

Log je in met een wachtwoord? Dan vraagt het paneel de eerste keer om een setup code. Die staat in de logs:
`docker compose logs woonalert`.

Heb je woonalert met één regel gestart? Verwijder dan eerst die container: `docker rm -f woonalert`. Je gegevens blijven.

## Nog geen proxy

Deze opzet start woonalert samen met [Caddy](https://caddyserver.com). Caddy regelt het HTTPS-certificaat voor je. Je hebt
een domein nodig dat naar je computer wijst, en de poorten 80 en 443 moeten openstaan. Typ op
Windows `curl.exe` in plaats van `curl`.

```bash
mkdir woonalert
cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/caddy/compose.yml
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/caddy/Caddyfile
```

Maak daarnaast een bestand met de naam `.env`, met je domein:

```bash
WOONALERT_DOMAIN=woonalert.example.com
```

Voer `docker compose up -d` uit. Volg daarna [Snel beginnen](quickstart.md#2-kies-een-wachtwoord) vanaf stap 2, en open je domein in plaats van `localhost`.

## Je eigen proxy

Gebruik `deploy/basic/compose.yml` en stuur de verzoeken naar poort `8000`. Verander `APP_URL` in dat bestand in het adres
van je proxy, zoals `https://woonalert.example.com`, en voer `docker compose up -d` uit. De proxy moet:

- een eigen domein of subdomein gebruiken. Een pad zoals `https://example.com/woonalert` werkt niet.
- de `Host`-header doorgeven. Het paneel antwoordt alleen op de naam in `APP_URL`.
- de header `X-Forwarded-Proto` op `https` zetten. Anders mislukt de login.

Met dit bestand kan alleen dezelfde computer bij poort `8000`. Staat je proxy op een andere computer? Zet dan het
privéadres van de woonalert-computer in de regel `ports`, zoals `"192.168.1.10:8000:8000"`.

:::caution
Laat het adres niet weg. Docker zet de poort dan open voor iedereen, en een firewall zoals ufw houdt dat niet tegen.
:::

### Caddy

```text
woonalert.example.com {
	reverse_proxy localhost:8000
}
```

### Traefik

Haal de `ports`-regels weg, zet woonalert in het netwerk van Traefik en voeg labels toe:

```yaml
services:
  woonalert:
    labels:
      - traefik.enable=true
      - traefik.http.routers.woonalert.rule=Host(`woonalert.example.com`)
      - traefik.http.routers.woonalert.entrypoints=websecure
      - traefik.http.routers.woonalert.tls.certresolver=letsencrypt
      - traefik.http.services.woonalert.loadbalancer.server.port=8000
```

### nginx

```nginx
server {
    listen 443 ssl;
    server_name woonalert.example.com;
    ssl_certificate     /etc/ssl/woonalert.example.com/fullchain.pem;
    ssl_certificate_key /etc/ssl/woonalert.example.com/privkey.pem;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
