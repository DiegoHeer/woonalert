---
title: Instellingen
sidebar:
  order: 1
---

Deze waarden zet je onder `environment` in `compose.yml`. De startbestanden lezen de geheimen uit `.env`.

| Instelling | | Betekenis |
|---|---|---|
| `APP_URL` | Verplicht | Het adres van het paneel: `http://localhost:8000`, of een openbaar adres zoals `https://woonalert.example.com` |
| `TELEGRAM_BOT_NAME` | Verplicht | De gebruikersnaam van de bot zonder `@`, voor de uitnodigingen |
| `TELEGRAM_BOT_TOKEN` | Verplicht, geheim | Het token van @BotFather |
| `DJANGO_SECRET_KEY` | Verplicht, geheim | Een lange willekeurige tekst. Die beschermt de logins. Met een nieuwe tekst moeten beheerders opnieuw inloggen |
| `OIDC_SERVER_URL` | Mag leeg | Het adres van de loginserver |
| `OIDC_CLIENT_ID` | Mag leeg | De client ID van de loginserver |
| `OIDC_CLIENT_SECRET` | Mag leeg, geheim | Het client secret van de loginserver |
| `ADMIN_EMAILS` | Mag leeg | Wie het paneel via de loginserver mag openen. Zet komma's tussen de adressen |
| `ADMIN_CHAT_ID` | Mag leeg | De Telegram-chat die een bericht krijgt als een woningsite twee keer achter elkaar niet werkt |
| `LOG_LEVEL` | Mag leeg | Standaard `INFO`. Met `DEBUG` zie je meer |

Een [loginserver](../getting-started/login-server.md) heeft ze alle vier nodig: de drie `OIDC`-instellingen en `ADMIN_EMAILS`.
Zonder deze waarden log je in met een wachtwoord.

Voer na een wijziging `docker compose up -d` uit.

De tijdzone is altijd Amsterdam, en de tijden van de controles staan vast.
