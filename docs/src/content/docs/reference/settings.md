---
title: Instellingen
sidebar:
  order: 1
---

Deze waarden zet je onder `environment` in `compose.yml`. De startbestanden lezen de drie geheimen uit `.env`.

| Instelling | | Betekenis |
|---|---|---|
| `APP_URL` | Verplicht | Het openbare adres van het paneel, zoals `https://woonalert.example.com` |
| `ADMIN_EMAILS` | Verplicht | Wie het paneel mag openen. Zet komma's tussen de adressen |
| `TELEGRAM_BOT_NAME` | Verplicht | De gebruikersnaam van de bot zonder `@`, voor de uitnodigingen |
| `TELEGRAM_BOT_TOKEN` | Verplicht, geheim | Het token van @BotFather |
| `OIDC_SERVER_URL` | Verplicht | Het adres van de loginserver |
| `OIDC_CLIENT_ID` | Verplicht | De client ID van de loginserver |
| `OIDC_CLIENT_SECRET` | Verplicht, geheim | Het client secret van de loginserver |
| `DJANGO_SECRET_KEY` | Verplicht, geheim | Een lange willekeurige tekst. Die beschermt de logins. Met een nieuwe tekst moeten beheerders opnieuw inloggen |
| `ADMIN_CHAT_ID` | Mag leeg | De Telegram-chat die een bericht krijgt als een woningsite twee keer achter elkaar niet werkt |
| `LOG_LEVEL` | Mag leeg | Standaard `INFO`. Met `DEBUG` zie je meer |

Voer na een wijziging `docker compose up -d` uit.

De tijdzone is altijd Amsterdam, en de tijden van de controles staan vast.
