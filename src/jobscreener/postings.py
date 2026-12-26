"""Read the downloaded files."""

import json
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

from jobscreener.companies import Company
from jobscreener.converters import CONVERTERS
from jobscreener.model import Posting
from jobscreener.salaries import salary_from_text
from jobscreener.searches import Search
from jobscreener.sources import eures_page, posting_list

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
    targets: Iterable[Company | Search], directory: Path
) -> tuple[list[Posting], list[Company | Search]]:
    """Read the last download of each company and search.

    Return the postings, and the companies and searches that were never downloaded.
    """
    postings = {}
    missing = []
    for target in targets:
        files = download_files(target, directory)
        if not files:
            missing.append(target)
            continue
        for posting in read_file(files[-1], target):
            # Two searches can find the same posting.
            board = None if isinstance(target, Search) else posting.board
            postings.setdefault((posting.source, board, posting.id), posting)
    return list(postings.values()), missing


def read_texts(targets: Iterable[Company | Search], directory: Path) -> list[str]:
    """Return the titles and texts of the last downloads, also of the postings left out."""
    texts = {}
    for target in targets:
        for file in download_files(target, directory)[-1:]:
            for posting in read_file(file, target, every=True):
                texts[posting.url] = _text(posting)
    return list(texts.values())


def _text(posting: Posting) -> str:
    return f"{posting.title}\n{posting.text}"


def download_files(company: Company | Search, directory: Path) -> list[Path]:
    """Return the downloads of a company, from the oldest. Their names are the days."""
    files = (directory / company.source / company.board).glob("????-??-??.json")
    return sorted(files, key=lambda file: file.name)


def read_file(path: Path, company: Company | Search, *, every: bool = False) -> list[Posting]:
    """Convert one downloaded file. An invalid posting is an error, never skipped.

    Of a search, only the postings with the words of the position are returned, or every one
    if asked.
    """
    try:
        reply = json.loads(path.read_bytes())
        if isinstance(company, Search):
            items = [item for page in posting_list("eures", reply) for item in eures_page(page)]
        else:
            items = posting_list(company.source, reply)
    except (ValueError, TypeError) as error:
        raise PostingsError(f"{path}: not a valid download ({error})") from error

    convert = CONVERTERS[company.source]
    postings: dict[str, Posting] = {}
    for position, item in enumerate(items, start=1):
        try:
            posting = convert(item, company)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError) as error:
            raise PostingsError(f"{path}: posting {position} is not valid ({error!r})") from error
        is_other = isinstance(company, Search) and not company.is_in(_text(posting))
        if is_other and not every:
            continue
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
