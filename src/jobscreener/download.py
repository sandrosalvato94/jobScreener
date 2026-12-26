"""Download the postings of companies and searches, and keep the original replies."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jobscreener.companies import Company
from jobscreener.postings import PostingsError, read_file
from jobscreener.searches import Search
from jobscreener.sources import SourceError, fetch_postings, search_eures


@dataclass(frozen=True)
class Result:
    """Outcome of the download for one company or search, with no error when it succeeded.

    The others are the results of a search without the words of the position. The service can
    have more results than those read: available is their number.
    """

    company: Company | Search
    postings: int = 0
    others: int = 0
    available: int = 0
    error: str = ""


def download_postings(
    companies: Iterable[Company | Search], directory: Path, day: date | None = None
) -> list[Result]:
    """Save the reply of every board in <directory>/<source>/<board>/<day>.json.

    A second download on the same day replaces the file. A company that fails does not
    stop the others and leaves its files unchanged.
    """
    day = day or date.today()
    results = []
    for company in companies:
        path = directory / company.source / company.board / f"{day.isoformat()}.json"
        try:
            if isinstance(company, Search):
                results.append(_search(company, path))
            else:
                content, postings = fetch_postings(company.source, company.board)
                _write(path, content)
                results.append(Result(company, postings=postings))
        except (SourceError, PostingsError) as error:
            # The reason itself, which can have a key to translate it.
            results.append(Result(company, error=error.args[0]))
    return results


def summary(results: Iterable[Result]) -> str:
    """Describe the results, one company for each line, with the totals at the end."""
    results = list(results)
    failed = sum(1 for result in results if result.error)
    lines = [f"{result.company.name}: {_outcome(result)}" for result in results]
    total = sum(result.postings for result in results)
    lines.append(f"{len(results) - failed} downloaded, {failed} failed, {total} postings")
    return "\n".join(lines)


def _search(search: Search, path: Path) -> Result:
    content, found, available = search_eures(search.position, search.country)
    _write(path, content)
    useful = len(read_file(path, search))
    return Result(search, postings=useful, others=found - useful, available=available)


def _outcome(result: Result) -> str:
    if result.error:
        return f"FAILED, {result.error}"
    notes = []
    if result.others:
        notes.append(f"{result.others} others without these words")
    read = result.postings + result.others
    if result.available > read:
        notes.append(f"only the best {read} of {result.available} were read")
    return f"{result.postings} postings" + (f" ({'; '.join(notes)})" if notes else "")


def _write(path: Path, content: bytes) -> None:
    # An interrupted write must not damage the file already there.
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
