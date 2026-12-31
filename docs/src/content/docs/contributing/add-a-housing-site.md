---
title: Voeg een woningsite toe
sidebar:
  order: 2
---

Elke woningsite heeft één lezer in `sites/`. De chat, de regels en het paneel gebruiken elke lezer die in de lijst staat.

1. Schrijf een klasse die een `SiteReader` is, met een `code`, een `name` en de `municipalities`.
2. De functie `fetch` geeft een `Found` terug, met elke woning die online staat als `HomeData`. De functie `parse_rows` maakt er
   een voor je, en slaat woningen over die hij niet kan lezen.
3. Zet de lezer in `READERS` in `sites/registry.py`.
4. Bewaar een echt antwoord van de site in `tests/fixtures/`, zonder persoonlijke gegevens. Test de lezer daarmee.

## Regels voor een lezer

- Een waarde die de site niet geeft, is `None`. Raad nooit.
- Gooi een `SiteError` (met `raise`) als de site niet te lezen is. Een leeg antwoord mag niet lijken op "geen woningen".
- Vraag zo weinig mogelijk op, en log nooit in.

## Probeer het

```bash
DEBUG=true uv run python manage.py check_sites --site <code> --dry-run
```

Dit toont de woningen die de lezer vindt, en bewaart niets.
