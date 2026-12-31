---
title: Reverse proxy
sidebar:
  order: 4
---

You only need this to open the admin panel from other devices, such as your phone. The panel then needs an address with HTTPS,
else others on the network can read your password. A reverse proxy gives you that: a program that takes the HTTPS requests
and passes them on to woonalert. The bot itself needs no open port. It asks Telegram for new messages.

Do you log in with a password? Then the panel asks for a setup code the first time. It is in the logs:
`docker compose logs woonalert`.

Did you start woonalert with one line? Remove that container first: `docker rm -f woonalert`. Your data stays.

## No proxy yet

This setup starts woonalert together with [Caddy](https://caddyserver.com), which gets the HTTPS certificate for you.
You need a domain that points to your computer, and ports 80 and 443 open to it.
On Windows, type `curl.exe` in place of `curl`.

```bash
mkdir woonalert
cd woonalert
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/caddy/compose.yml
curl -fsSLO https://raw.githubusercontent.com/DiegoHeer/woonalert/main/deploy/caddy/Caddyfile
```

Make a file with the name `.env` next to it, with your domain:

```bash
WOONALERT_DOMAIN=woonalert.example.com
```

Run `docker compose up -d`. Then follow the [Quickstart](quickstart.md#2-choose-a-password) from step 2, and open your domain in place of `localhost`.

## Your own proxy

Use `deploy/basic/compose.yml`, and send the requests to port `8000`. Change `APP_URL` in that file to the address of your
proxy, such as `https://woonalert.example.com`, and run `docker compose up -d`. The proxy must:

- use its own domain or subdomain. A path such as `https://example.com/woonalert` does not work.
- pass on the `Host` header. The panel only answers to the name in `APP_URL`.
- set the `X-Forwarded-Proto` header to `https`. Else the login fails.

The file lets only the same computer reach port `8000`. Is your proxy on another computer? Put the private
address of the woonalert computer in the `ports` line, such as `"192.168.1.10:8000:8000"`.

:::caution
Do not leave the address out. Docker then opens the port to everyone, and a firewall such as ufw does not stop that.
:::

### Caddy

```text
woonalert.example.com {
	reverse_proxy localhost:8000
}
```

### Traefik

Remove the `ports` lines, put woonalert in the network of Traefik, and add labels:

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
