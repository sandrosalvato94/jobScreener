"""Read the downloaded files."""

import json
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from jobscreener.companies import Company
from jobscreener.converters import CONVERTERS
from jobscreener.model import Posting
from jobscreener.salaries import salary_from_text
from jobscreener.sources import posting_list

OPTIONAL_FIELDS = (
    "text",
    "locations",
    "department",
    "language",
    "country",
    "contract",
    "workplace",
    "salary",
)


class PostingsError(Exception):
    """A downloaded file cannot be converted into postings."""


def read_postings(
    companies: Iterable[Company], directory: Path
) -> tuple[list[Posting], list[Company]]:
    """Read the last download of each company.

    Return the postings and the companies that were never downloaded.
    """
    postings = []
    missing = []
    for company in companies:
        files = download_files(company, directory)
        if files:
            postings += read_file(files[-1], company)
        else:
            missing.append(company)
    return postings, missing


def download_files(company: Company, directory: Path) -> list[Path]:
    """Return the downloads of a company, from the oldest. Their names are the days."""
    files = (directory / company.source / company.board).glob("????-??-??.json")
    return sorted(files, key=lambda file: file.name)


def read_file(path: Path, company: Company) -> list[Posting]:
    """Convert one downloaded file. An invalid posting is an error, never skipped."""
    try:
        items = posting_list(company.source, json.loads(path.read_bytes()))
    except ValueError as error:
        raise PostingsError(f"{path}: not a valid download ({error})") from error

    convert = CONVERTERS[company.source]
    postings: dict[str, Posting] = {}
    for position, item in enumerate(items, start=1):
        try:
            posting = convert(item, company)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError) as error:
            raise PostingsError(f"{path}: posting {position} is not valid ({error!r})") from error
        if posting.id in postings:
            # Workable repeats a posting for each of its places.
            first = postings[posting.id]
            places = dict.fromkeys(first.locations + posting.locations)
            posting = replace(first, locations=tuple(places))
        elif posting.salary is None:
            posting = replace(posting, salary=salary_from_text(posting.text))
        postings[posting.id] = posting
    return list(postings.values())


def summary(postings: Iterable[Posting], missing: Iterable[Company]) -> str:
    """Tell how many postings there are and how many have each optional value."""
    postings = list(postings)
    lines = [f"{len(postings)} postings"]
    lines += [
        f"  with {field}: {sum(1 for posting in postings if getattr(posting, field))}"
        for field in OPTIONAL_FIELDS
    ]
    from_text = sum(1 for posting in postings if posting.salary and posting.salary.quote)
    lines.append(f"  with salary read in the text: {from_text}")
    lines += [f"{company.name}: never downloaded" for company in missing]
    return "\n".join(lines)
