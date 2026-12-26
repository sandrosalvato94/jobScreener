"""Texts of the app, with a TOML file for each language."""

import tomllib
from functools import cache
from importlib.resources import files

LANGUAGES = {"it": "Italiano", "en": "English"}


def text(language: str, key: str, **values: object) -> str:
    """Return a text in a language, with the values in place of its {names}."""
    return texts(language)[key].format(**values)


@cache
def texts(language: str) -> dict[str, str]:
    """Return every text of a language."""
    file = files("jobscreener.app.texts") / f"{language}.toml"
    return tomllib.loads(file.read_text(encoding="utf-8"))
