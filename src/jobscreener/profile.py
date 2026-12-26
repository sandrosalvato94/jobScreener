"""Read and write the personal profile: the skills to look for and the filters."""

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from jobscreener.problems import Problem
from jobscreener.searches import COUNTRIES
from jobscreener.toml_file import read_toml

# First line of the files written by the program.
HEADER = "# Written by the profile form: comments added here are lost when it saves again."
SKILL_FIELDS = ("name", "weight", "words")
# Lists of [accept] and the field of the posting that each one filters.
ACCEPT_FIELDS = {
    "locations": "locations",
    "countries": "country",
    "contracts": "contract",
    "workplaces": "workplace",
    "languages": "language",
}


@dataclass(frozen=True)
class Skill:
    """A skill, found in a posting when at least one of its words is there."""

    name: str
    weight: float
    words: tuple[str, ...]


@dataclass(frozen=True)
class Profile:
    """What to look for. The keys of accept are the fields of the posting."""

    skills: tuple[Skill, ...]
    accept: dict[str, tuple[str, ...]] = field(default_factory=dict)
    exclude_title_words: tuple[str, ...] = ()
    analytics_words: tuple[str, ...] = ()
    positions: tuple[str, ...] = ()
    countries: tuple[str, ...] = ()


def read_profile(path: Path) -> Profile:
    """Read the profile from a TOML file.

    The whole file is checked first: a ValueError lists every problem found.
    """
    content = read_toml(path)
    problems = profile_problems(content)
    if problems:
        raise ValueError("\n".join(f"{path.name}: {problem}" for problem in problems))

    skills = content["skill"]
    accept = content.get("accept", {})
    exclude = content.get("exclude", {})
    analytics = content.get("analytics", {})
    search = content.get("search", {})
    return Profile(
        skills=tuple(
            Skill(skill["name"], skill["weight"], tuple(skill["words"])) for skill in skills
        ),
        # An empty list is the same as no list.
        accept={ACCEPT_FIELDS[key]: tuple(words) for key, words in accept.items() if words},
        exclude_title_words=tuple(exclude.get("title_words", ())),
        analytics_words=tuple(dict.fromkeys(analytics.get("words", ()))),
        positions=tuple(dict.fromkeys(search.get("positions", ()))),
        countries=tuple(dict.fromkeys(search.get("countries", ()))),
    )


def write_profile(path: Path, content: dict) -> Path | None:
    """Write a profile, given as the content of its TOML file.

    A ValueError lists every problem found, and then nothing is written. A file written by
    hand can have comments: it is copied first, and the path of the copy is returned.
    """
    problems = profile_problems(content)
    if problems:
        raise ValueError("\n".join(problems))

    backup = None
    if path.exists() and not path.read_bytes().startswith(HEADER.encode()):
        backup = path.with_name(f"{path.stem}.backup{path.suffix}")
        backup.write_bytes(path.read_bytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(_to_toml(content), encoding="utf-8", newline="\n")
    temporary.replace(path)
    return backup


def profile_problems(content: dict) -> list[str]:
    """Return every problem in the content of a profile file."""
    known = {"search", "skill", "accept", "exclude", "analytics"}
    problems = [
        Problem("unknown_key", "unknown key '{key}'", key=key)
        for key in content
        if key not in known
    ]
    skills = content.get("skill", [])
    problems += _skill_problems(skills)
    accept = content.get("accept", {})
    problems += _list_problems("accept", accept, ACCEPT_FIELDS)
    exclude = content.get("exclude", {})
    problems += _list_problems("exclude", exclude, ("title_words",))
    analytics = content.get("analytics", {})
    problems += _list_problems("analytics", analytics, ("words",))
    problems += _search_problems(content.get("search", {}))
    return problems


def _to_toml(content: dict) -> str:
    lines = [HEADER, *_toml_lists("search", content)]
    for skill in content["skill"]:
        lines += ["", "[[skill]]"]
        lines += [f"{key} = {_toml_value(skill[key])}" for key in SKILL_FIELDS]
    for name in ("accept", "exclude", "analytics"):
        lines += _toml_lists(name, content)
    return "\n".join(lines) + "\n"


def _toml_lists(name: str, content: dict) -> list[str]:
    lists = {key: words for key, words in content.get(name, {}).items() if words}
    lines = [f"{key} = {_toml_value(words)}" for key, words in lists.items()]
    return ["", f"[{name}]", *lines] if lines else []


def _toml_value(value: str | float | list[str]) -> str:
    # Strings, numbers and lists of strings have the same form in JSON and in TOML, except
    # for one control character.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")


def _search_problems(search: object) -> list[str]:
    problems = _list_problems("search", search, ("positions", "countries"))
    if problems:
        return problems
    positions, countries = search.get("positions"), search.get("countries")
    unknown = [code for code in countries or () if code not in COUNTRIES]
    if unknown:
        problems.append(
            Problem(
                "unknown_country",
                "search: unknown country '{country}', use some of: {codes}",
                country=unknown[0],
                codes=", ".join(COUNTRIES),
            )
        )
    if positions and not countries:
        text = "search: a position needs at least one country"
        problems.append(Problem("position_needs_country", text))
    if countries and not positions:
        text = "search: a country needs at least one position"
        problems.append(Problem("country_needs_position", text))
    return problems


def _skill_problems(skills: object) -> list[str]:
    if not isinstance(skills, list) or not all(isinstance(skill, dict) for skill in skills):
        return [Problem("skills_format", "the skills must be written as [[skill]]")]
    if not skills:
        return [Problem("no_skill", "no skill")]

    problems = []
    positions = {}
    for position, skill in enumerate(skills, start=1):
        found = [
            Problem("unknown_field", "unknown field '{key}'", key=key)
            for key in skill
            if key not in SKILL_FIELDS
        ]
        found += [
            Problem("missing_field", "missing field '{key}'", key=key)
            for key in SKILL_FIELDS
            if key not in skill
        ]
        if "name" in skill:
            name = skill["name"]
            if not isinstance(name, str) or not name.strip():
                found.append(Problem("name_empty", "'name' must be a non-empty text"))
            elif (first := positions.setdefault(name.casefold(), position)) != position:
                found.append(Problem("same_name", "same name as skill {first}", first=first))
        if "weight" in skill and not _is_weight(skill["weight"]):
            found.append(Problem("weight", "'weight' must be a number greater than 0"))
        if "words" in skill and not (skill["words"] and _is_word_list(skill["words"])):
            found.append(Problem("words", "'words' must be a non-empty list of words"))
        problems += [
            Problem("in_skill", "skill {position}: {problem}", position=position, problem=problem)
            for problem in found
        ]
    return problems


def _list_problems(name: str, filters: object, known: object) -> list[str]:
    if not isinstance(filters, dict):
        return [Problem("lists_format", "the lists must be written under [{name}]", name=name)]
    problems = [
        Problem("unknown_list", "{name}: unknown list '{key}'", name=name, key=key)
        for key in filters
        if key not in known
    ]
    problems += [
        Problem("list_words", "{name}: '{key}' must be a list of words", name=name, key=key)
        for key, words in filters.items()
        if key in known and not _is_word_list(words)
    ]
    return problems


def _is_weight(value: object) -> bool:
    is_number = isinstance(value, int | float) and not isinstance(value, bool)
    return is_number and math.isfinite(value) and value > 0


def _is_word_list(value: object) -> bool:
    # A word without letters or digits could never be found.
    return isinstance(value, list) and all(
        isinstance(word, str) and re.search(r"\w", word) for word in value
    )
