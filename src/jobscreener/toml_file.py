"""Read the TOML files written by the user."""

import json
import tomllib
from pathlib import Path


def read_toml(path: Path) -> dict:
    """Return the content of a TOML file, or raise a ValueError with the name of the file."""
    try:
        # utf-8-sig accepts also the files saved by Windows editors with a BOM.
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{path.name}: not a valid TOML file: {error}") from error


def toml_value(value: str | float | list[str]) -> str:
    """Return a text, a number or a list of texts as it is written in a TOML file."""
    # They have the same form in JSON and in TOML, except for one control character.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
