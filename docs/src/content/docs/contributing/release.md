---
title: Breng een versie uit
sidebar:
  order: 3
---

Deze pagina is voor de beheerder van het project.

[release-please](https://github.com/googleapis/release-please) houdt één pull request open voor de volgende versie. Het leest de
berichten van de commits: `feat:` verhoogt het middelste getal van de versie, en `fix:` het laatste.

Merge die pull request om een versie uit te brengen. GitHub maakt dan de tag, voert alle tests nog een keer uit en publiceert de
image voor amd64 en arm64.
