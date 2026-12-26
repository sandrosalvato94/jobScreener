"""Read the list of the companies to follow."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from jobscreener.sources import SOURCES

FIELDS = ("name", "source", "board")
# The board becomes part of a URL and of a path.
BOARD = re.compile(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*")


@dataclass(frozen=True)
class Company:
    """A company to follow and its job board."""

    name: str
    source: str
    board: str


def read_companies(path: Path) -> list[Company]:
    """Read the companies from a TOML file.

    The whole file is checked first: a ValueError lists every problem found.
    """
    try:
        # utf-8-sig accepts also the files saved by Windows editors with a BOM.
        content = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise ValueError(f"{path.name}: not a valid TOML file: {error}") from error

    problems = [f"unknown key '{key}'" for key in content if key != "company"]
    entries = content.get("company", [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        problems.append("the companies must be written as [[company]]")
        entries = []
    elif not entries:
        problems.append("no company")

    companies = []
    positions = {}
    for position, entry in enumerate(entries, start=1):
        found = _entry_problems(entry)
        if not found:
            company = Company(**entry)
            # Windows does not distinguish upper and lower case in paths.
            key = (company.source, company.board.lower())
            first = positions.setdefault(key, position)
            if first != position:
                found.append(f"same board as company {first}")
            companies.append(company)
        problems += [f"company {position}: {problem}" for problem in found]

    if problems:
        raise ValueError("\n".join(f"{path.name}: {problem}" for problem in problems))
    return companies


def _entry_problems(entry: dict) -> list[str]:
    problems = [f"unknown field '{field}'" for field in entry if field not in FIELDS]
    for field in FIELDS:
        if field not in entry:
            problems.append(f"missing field '{field}'")
        elif not isinstance(entry[field], str) or not entry[field].strip():
            problems.append(f"'{field}' must be a non-empty text")
    if problems:
        return problems

    if entry["source"] not in SOURCES:
        problems.append(f"unknown source '{entry['source']}', use one of: {', '.join(SOURCES)}")
    if not BOARD.fullmatch(entry["board"]):
        problems.append(f"invalid board '{entry['board']}'")
    return problems
