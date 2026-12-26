"""Read the TOML files written by the user."""

import tomllib
from pathlib import Path


def read_toml(path: Path) -> dict:
    """Return the content of a TOML file, or raise a ValueError with the name of the file."""
    try:
        # utf-8-sig accepts also the files saved by Windows editors with a BOM.
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{path.name}: not a valid TOML file: {error}") from error
