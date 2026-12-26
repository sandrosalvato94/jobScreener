"""Download the postings of the companies and keep the original replies."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jobscreener.companies import Company
from jobscreener.sources import SourceError, fetch_postings


@dataclass(frozen=True)
class Result:
    """Outcome of the download for one company. The error is empty when it succeeded."""

    company: Company
    postings: int = 0
    error: str = ""


def download_postings(
    companies: Iterable[Company], directory: Path, day: date | None = None
) -> list[Result]:
    """Save the reply of every board in <directory>/<source>/<board>/<day>.json.

    A second download on the same day replaces the file. A company that fails does not
    stop the others and leaves its files unchanged.
    """
    day = day or date.today()
    results = []
    for company in companies:
        try:
            content, postings = fetch_postings(company.source, company.board)
        except SourceError as error:
            results.append(Result(company, error=str(error)))
            continue
        _write(directory / company.source / company.board / f"{day.isoformat()}.json", content)
        results.append(Result(company, postings=postings))
    return results


def summary(results: Iterable[Result]) -> str:
    """Describe the results, one company for each line, with the totals at the end."""
    results = list(results)
    failed = sum(1 for result in results if result.error)
    lines = [
        f"{result.company.name}: "
        + (f"FAILED, {result.error}" if result.error else f"{result.postings} postings")
        for result in results
    ]
    total = sum(result.postings for result in results)
    lines.append(f"{len(results) - failed} downloaded, {failed} failed, {total} postings")
    return "\n".join(lines)


def _write(path: Path, content: bytes) -> None:
    # An interrupted write must not damage the file already there.
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(path)
