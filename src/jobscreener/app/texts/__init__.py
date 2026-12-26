"""Texts of the app, with a TOML file for each language."""

import tomllib
from functools import cache
from importlib.resources import files

from jobscreener.problems import Problem

LANGUAGES = {"it": "Italiano", "en": "English"}


def text(language: str, key: str, /, **values: object) -> str:
    """Return a text in a language, with the values in place of its {names}."""
    return texts(language)[key].format(**values)


def problem_text(language: str, problem: str) -> str:
    """Return a problem in a language, or as it is when it has no key to translate it."""
    key = f"problem_{getattr(problem, 'key', '')}"
    if not isinstance(problem, Problem) or key not in texts(language):
        return str(problem)
    values = dict(problem.values)
    for name, value in values.items():
        if isinstance(value, Problem):
            values[name] = problem_text(language, value)
    # The name of a list of the file becomes the title of its box.
    field = f"field_{values.get('key')}"
    if field in texts(language):
        values["key"] = text(language, field)
    return text(language, key, **values)


@cache
def texts(language: str) -> dict[str, str]:
    """Return every text of a language."""
    file = files("jobscreener.app.texts") / f"{language}.toml"
    return tomllib.loads(file.read_text(encoding="utf-8"))
