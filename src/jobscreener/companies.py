"""Read and write the list of the companies to follow."""

import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from jobscreener.problems import Problem, ProblemsError
from jobscreener.sources import SOURCES
from jobscreener.toml_file import read_toml, toml_value

# First line of the files written by the program.
HEADER = "# Written by the app: comments added here are lost when it saves again."
FIELDS = ("name", "source", "board")
# The board becomes part of a URL and of a path.
BOARD = re.compile(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*")
# For each source, the address of a job board and the board that is read in it.
URL_EXAMPLES = {
    "ashby": ("https://jobs.ashbyhq.com/example", "example"),
    "greenhouse": ("https://job-boards.greenhouse.io/example", "example"),
    "lever": ("https://jobs.lever.co/example", "example"),
    "lever-eu": ("https://jobs.eu.lever.co/example", "example"),
    "oracle": (
        "https://example.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX",
        "example.fa.em2.CX",
    ),
    "rippling": ("https://ats.rippling.com/example/jobs", "example"),
    "teamtailor": ("https://example.teamtailor.com", "example"),
    "workable": ("https://apply.workable.com/example", "example"),
}
_HOSTS = {
    "jobs.ashbyhq.com": "ashby",
    "boards.greenhouse.io": "greenhouse",
    "job-boards.greenhouse.io": "greenhouse",
    "jobs.lever.co": "lever",
    "jobs.eu.lever.co": "lever-eu",
    "ats.rippling.com": "rippling",
    "apply.workable.com": "workable",
}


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
    content = read_toml(path)
    problems = company_problems(content)
    if problems:
        raise ProblemsError(
            Problem("in_file", "{file}: {problem}", file=path.name, problem=problem)
            for problem in problems
        )
    return [Company(**entry) for entry in content["company"]]


def write_companies(path: Path, entries: list[dict]) -> Path | None:
    """Write the companies, each one given with its fields. Without companies there is no file.

    A ValueError lists every problem found, and then nothing is written. A file written by
    hand can have comments: it is copied first, and the path of the copy is returned.
    """
    problems = company_problems({"company": entries}) if entries else []
    if problems:
        raise ProblemsError(problems)

    backup = None
    if path.exists() and not path.read_bytes().startswith(HEADER.encode()):
        backup = path.with_name(f"{path.stem}.backup{path.suffix}")
        backup.write_bytes(path.read_bytes())
    if not entries:
        path.unlink(missing_ok=True)
        return backup
    lines = [HEADER]
    for entry in entries:
        lines += ["", "[[company]]"]
        lines += [f"{field} = {toml_value(entry[field])}" for field in FIELDS]
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    temporary.replace(path)
    return backup


def company_problems(content: dict) -> list[str]:
    """Return every problem in the content of a file of companies."""
    problems = [
        Problem("unknown_key", "unknown key '{key}'", key=key)
        for key in content
        if key != "company"
    ]
    entries = content.get("company", [])
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        text = "the companies must be written as [[company]]"
        problems.append(Problem("companies_format", text))
        entries = []
    elif not entries:
        problems.append(Problem("no_company", "no company"))

    positions = {}
    for position, entry in enumerate(entries, start=1):
        found = _entry_problems(entry)
        if not found:
            # Windows does not distinguish upper and lower case in paths.
            key = (entry["source"], entry["board"].lower())
            first = positions.setdefault(key, position)
            if first != position:
                found.append(Problem("same_board", "same board as company {first}", first=first))
        problems += [
            Problem(
                "in_company", "company {position}: {problem}", position=position, problem=problem
            )
            for problem in found
        ]
    return problems


def board_from_url(url: str) -> tuple[str, str] | None:
    """Return the source and the board read in the address of a job board, if it is known."""
    url = url.strip()
    try:
        parts = urlsplit(url if "://" in url else f"https://{url}")
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    path = [part for part in parts.path.split("/") if part]
    if host in _HOSTS:
        board = path[0] if path else ""
        if host == "boards.greenhouse.io" and board == "embed":
            board = parse_qs(parts.query).get("for", [""])[0]
        found = (_HOSTS[host], board)
    elif host.endswith(".teamtailor.com"):
        found = ("teamtailor", host.removesuffix(".teamtailor.com"))
    elif host.endswith(".oraclecloud.com") and "sites" in path[:-1]:
        site = path[path.index("sites") + 1]
        found = ("oracle", f"{host.removesuffix('.oraclecloud.com')}.{site}")
    else:
        return None
    entry = {"name": "name", "source": found[0], "board": found[1]}
    return None if _entry_problems(entry) else found


def _entry_problems(entry: dict) -> list[str]:
    problems = [
        Problem("unknown_field", "unknown field '{key}'", key=field)
        for field in entry
        if field not in FIELDS
    ]
    for field in FIELDS:
        if field not in entry:
            problems.append(Problem("missing_field", "missing field '{key}'", key=field))
        elif not isinstance(entry[field], str) or not entry[field].strip():
            text = "'{field}' must be a non-empty text"
            problems.append(Problem("field_empty", text, field=field))
    if problems:
        return problems

    source, board = entry["source"], entry["board"]
    if source not in SOURCES:
        problems.append(
            Problem(
                "unknown_source",
                "unknown source '{source}', use one of: {sources}",
                source=source,
                sources=", ".join(SOURCES),
            )
        )
    if not BOARD.fullmatch(board):
        problems.append(Problem("invalid_board", "invalid board '{board}'", board=board))
    elif source == "oracle" and "." not in board:
        text = "invalid board '{board}', write the host and the site: host.site"
        problems.append(Problem("oracle_board", text, board=board))
    return problems
