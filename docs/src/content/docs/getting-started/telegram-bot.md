---
title: Maak een Telegram-bot
sidebar:
  order: 2
---

Elke installatie van woonalert heeft een eigen bot. Die maak je in Telegram, met een bot die BotFather heet.

1. Open [@BotFather](https://t.me/BotFather) in Telegram en stuur `/newbot`.
2. Kies een naam. Die naam staat boven de chat.
3. Kies een gebruikersnaam. Die moet eindigen op `bot`, zoals `mijn_woningen_bot`.
4. BotFather stuurt een token. Dat is het wachtwoord van je bot.

Plak het token in het beheerpaneel, op de pagina **Bot**. Na een nieuwe installatie opent het paneel deze pagina vanzelf.

:::caution
Iedereen met het token kan zich voordoen als je bot. Is het uitgelekt? Stuur `/revoke` naar BotFather en plak het nieuwe
token op de pagina **Bot**.
:::

Met een andere bot heeft iedereen een nieuwe [uitnodiging](../use/invite.mdx) nodig. Hun instellingen blijven staan.

## Het token in een bestand

Heb je instellingen liever in een bestand? Zet deze regels onder `environment` in [`compose.yml`](quickstart.md#begin-met-composeyml), met de gebruikersnaam van je
bot zonder `@`:

```yaml
TELEGRAM_BOT_NAME: mijn_woningen_bot
TELEGRAM_BOT_TOKEN: ${TELEGRAM_BOT_TOKEN:?set TELEGRAM_BOT_TOKEN in .env}
```

En zet het token in `.env`:

```bash
TELEGRAM_BOT_TOKEN='het token van @BotFather'
```

Deze waarden gaan voor op het paneel, en de pagina **Bot** staat dan niet in het menu. Heb je een nieuw token? Verander het in
`.env` en voer `docker compose up -d` uit.

## Wie de bot kan gebruiken

Iedereen kan een bot vinden in Telegram, maar woonalert is privé. Hij praat alleen met mensen die een
[uitnodiging](../use/invite.mdx) hebben. Anderen krijgen één bericht waarin dat staat.

## Eén bot, één installatie

Gebruik een token in maar één draaiende installatie. Telegram geeft elk bericht aan één programma. Met een tweede
installatie op hetzelfde token werken ze allebei niet goed.

## Hoor het als een woningsite niet werkt

Woonalert kan je laten weten dat een woningsite twee keer achter elkaar niet werkte, en wanneer hij het weer doet.

1. Stuur een bericht naar [@userinfobot](https://t.me/userinfobot) of een bot die daarop lijkt. Je krijgt je chatnummer.
2. Zet dat nummer in `ADMIN_CHAT_ID` in [`compose.yml`](quickstart.md#begin-met-composeyml).
3. Stuur één bericht naar je eigen bot. Anders mag hij jou niet schrijven.
4. Voer `docker compose up -d` uit.
