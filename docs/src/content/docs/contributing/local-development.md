---
title: Zelf ontwikkelen
sidebar:
  order: 1
---

Woonalert neemt nog geen pull requests met code aan. Deze pagina is voor mensen die hun eigen kopie willen aanpassen. Zie
[CONTRIBUTING.md](https://github.com/DiegoHeer/woonalert/blob/main/CONTRIBUTING.md) voor fouten en ideeën.

Je hebt [uv](https://docs.astral.sh/uv/) en GNU gettext nodig, en Docker voor `make verify`.

1. Maak een tweede [Telegram-bot](../getting-started/telegram-bot.md) om mee te testen. Zet de naam en het token in `.env`:

   ```bash
   TELEGRAM_BOT_NAME=mijn_test_bot
   TELEGRAM_BOT_TOKEN='het token van de testbot'
   ```

2. Start het paneel en de bot:

   ```bash
   uv sync
   make dev
   ```

3. Heb je geen loginserver? Maak dan een login met een wachtwoord. Dat werkt alleen tijdens het ontwikkelen:

   ```bash
   DEBUG=true uv run python manage.py createsuperuser
   ```

4. Open `http://localhost:8000`.

## Commando's

| Commando | Wat het doet |
|---|---|
| `make test` | De unittests |
| `make lint` | De stijlcontroles |
| `make fmt` | Verbeter de stijl |
| `make texts` | Verzamel nieuwe teksten voor de Nederlandse vertaling in `locale/nl` |
| `make verify` | Bouw de image en test de draaiende container, met nagemaakte versies van Telegram en de woningsites |

## Deze website

Die staat in `docs/`, en heeft Node 24 en pnpm nodig:

```bash
cd docs
pnpm install
pnpm dev
```

De Nederlandse pagina's staan in `src/content/docs/`, de Engelse in `src/content/docs/en/`. Elke pagina bestaat in beide talen.

De filmpjes van het beheerpaneel tonen het echte paneel, met verzonnen mensen en woningen. Heb je het paneel of de animatie op de
voorpagina veranderd? Maak de filmpjes dan opnieuw. Je hebt `img2webp` en `cwebp` nodig, uit het pakket `webp`:

```bash
make clips
```
