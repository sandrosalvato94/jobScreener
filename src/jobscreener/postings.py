"""Convert the downloaded files into postings, equal for every source."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

from jobscreener.companies import Company


class PostingsError(Exception):
    """A downloaded file cannot be converted into postings."""


@dataclass(frozen=True)
class Salary:
    """Salary declared by the source, with the period as the source writes it."""

    minimum: float | None
    maximum: float | None
    currency: str | None
    period: str | None


@dataclass(frozen=True)
class Posting:
    """A job posting. None means that the source does not declare the value."""

    source: str
    board: str
    id: str
    company: str
    title: str
    url: str
    published: date
    text: str
    locations: tuple[str, ...] = ()
    department: str | None = None
    language: str | None = None
    country: str | None = None
    contract: str | None = None
    workplace: str | None = None
    salary: Salary | None = None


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


def read_postings(
    companies: Iterable[Company], directory: Path
) -> tuple[list[Posting], list[Company]]:
    """Read the last download of each company.

    Return the postings and the companies that were never downloaded.
    """
    postings = []
    missing = []
    for company in companies:
        files = (directory / company.source / company.board).glob("????-??-??.json")
        last = max(files, key=lambda file: file.name, default=None)
        if last is None:
            missing.append(company)
        else:
            postings += read_file(last, company)
    return postings, missing


def read_file(path: Path, company: Company) -> list[Posting]:
    """Convert one downloaded file. An invalid posting is an error, never skipped."""
    try:
        reply = json.loads(path.read_bytes())
        items = reply["jobs"] if company.source == "greenhouse" else reply
    except (ValueError, KeyError, TypeError) as error:
        raise PostingsError(f"{path}: not a valid download ({error!r})") from error
    if not isinstance(items, list):
        raise PostingsError(f"{path}: not a valid download (no list of postings)")

    convert = _from_greenhouse if company.source == "greenhouse" else _from_lever
    postings = []
    for position, item in enumerate(items, start=1):
        try:
            postings.append(convert(item, company))
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, OSError) as error:
            raise PostingsError(f"{path}: posting {position} is not valid ({error!r})") from error
    return postings


def summary(postings: Iterable[Posting], missing: Iterable[Company]) -> str:
    """Tell how many postings there are and how many have each optional value."""
    postings = list(postings)
    lines = [f"{len(postings)} postings"]
    lines += [
        f"  with {field}: {sum(1 for posting in postings if getattr(posting, field))}"
        for field in OPTIONAL_FIELDS
    ]
    lines += [f"{company.name}: never downloaded" for company in missing]
    return "\n".join(lines)


def html_to_text(html: str) -> str:
    """Return the text of an HTML fragment, with one line for each block."""
    parser = _TextParser()
    parser.feed(html)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).split("\n"))
    return "\n".join(line for line in lines if line and line != "-")


class _TextParser(HTMLParser):
    BLOCKS = frozenset(
        {
            "address",
            "article",
            "blockquote",
            "br",
            "dd",
            "div",
            "dl",
            "dt",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "hr",
            "li",
            "ol",
            "p",
            "pre",
            "section",
            "table",
            "td",
            "th",
            "tr",
            "ul",
        }
    )
    HIDDEN = frozenset({"script", "style"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.hidden = True
        elif tag in self.BLOCKS:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.HIDDEN:
            self.hidden = False
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            # A line break in the source is only a space.
            self.parts.append(data.replace("\n", " "))


def _from_greenhouse(item: dict, company: Company) -> Posting:
    location = _optional((item.get("location") or {}).get("name"))
    departments = [_required(department, "name") for department in item.get("departments") or []]
    return Posting(
        source=company.source,
        board=company.board,
        id=str(item["id"]),
        company=company.name,
        title=_required(item, "title"),
        url=_required(item, "absolute_url"),
        published=datetime.fromisoformat(_required(item, "first_published")).date(),
        # The HTML is itself escaped inside the JSON.
        text=html_to_text(unescape(item.get("content") or "")),
        locations=(location,) if location else (),
        department=", ".join(departments) or None,
        language=_optional(item.get("language")),
    )


def _from_lever(item: dict, company: Company) -> Posting:
    categories = item.get("categories") or {}
    locations = categories.get("allLocations") or [categories.get("location")]
    workplace = _optional(item.get("workplaceType"))
    return Posting(
        source=company.source,
        board=company.board,
        id=_required(item, "id"),
        company=company.name,
        title=_required(item, "text"),
        url=_required(item, "hostedUrl"),
        published=datetime.fromtimestamp(item["createdAt"] / 1000, tz=UTC).date(),
        text=_lever_text(item),
        locations=tuple(place for place in map(_optional, locations) if place),
        department=_optional(categories.get("department")),
        country=_optional(item.get("country")),
        contract=_optional(categories.get("commitment")),
        workplace=None if workplace == "unspecified" else workplace,
        salary=_lever_salary(item.get("salaryRange")),
    )


def _lever_text(item: dict) -> str:
    # The requirements are in the lists, outside the description.
    parts = [item.get("description") or ""]
    for section in item.get("lists") or []:
        parts += [f"<p>{section.get('text') or ''}</p>", section.get("content") or ""]
    parts += [item.get("salaryDescription") or "", item.get("additional") or ""]
    return html_to_text("<br>".join(parts))


def _lever_salary(salary: dict | None) -> Salary | None:
    if not salary:
        return None
    return Salary(
        minimum=salary.get("min"),
        maximum=salary.get("max"),
        currency=_optional(salary.get("currency")),
        period=_optional(salary.get("interval")),
    )


def _required(item: dict, field: str) -> str:
    value = _optional(item[field])
    if value is None:
        raise ValueError(f"'{field}' is empty")
    return value


def _optional(value: str | None) -> str | None:
    """Return the text without the outer spaces, or None if nothing is left."""
    return (value.strip() or None) if value is not None else None
