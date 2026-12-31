"""The secret key of an install that has none in its settings."""

import os
from contextlib import suppress
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.utils import get_random_secret_key


def own_secret_key(folder: Path) -> str:
    file = folder / "secret_key"
    if not file.exists():
        _make(file)
    return file.read_text()


def _make(file: Path) -> None:
    """Two processes can do this at the same moment. The first one wins, and none reads half a key."""
    with NamedTemporaryFile("w", dir=file.parent) as draft:  # only its owner can read it
        draft.write(get_random_secret_key())
        draft.flush()
        with suppress(FileExistsError):
            os.link(draft.name, file)
