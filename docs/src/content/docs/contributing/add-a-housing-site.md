---
title: Add a housing site
sidebar:
  order: 2
---

Each housing site has one reader in `sites/`. The chat, the rules and the panel use every reader that is in the list.

1. Write a class that is a `SiteReader`, with a `code`, a `name` and its `municipalities`.
2. Its `fetch` returns a `Found` with every home that is online as `HomeData`. The function `parse_rows` makes one for
   you, and skips homes that it cannot read.
3. Add the reader to `READERS` in `sites/registry.py`.
4. Save a real answer of the site in `tests/fixtures/`, without personal data. Test the reader with it.

## Rules for a reader

- A value that the site does not give is `None`. Never guess.
- Raise `SiteError` when the site cannot be read. An empty answer must not look like "no homes".
- Ask as little as possible, and never log in.

## Try it

```bash
DEBUG=true uv run python manage.py check_sites --site <code> --dry-run
```

This prints the homes that the reader finds, and stores nothing.
