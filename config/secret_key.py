"""The secret key of an install that has none in its settings."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.utils import get_random_secret_key


def own_secret_key(folder: Path) -> str:
    file = folder / "secret_key"
    if not file.exists():
        _make(file)
    return file.read_text()


def _make(file: Path) -> None:
    """In one move, so that a stop halfway never leaves half a key."""
    with NamedTemporaryFile("w", dir=file.parent, delete=False) as draft:  # only its owner can read it
        draft.write(get_random_secret_key())
    os.replace(draft.name, file)
