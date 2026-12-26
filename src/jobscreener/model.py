"""The posting, equal for every source."""

from dataclasses import dataclass
from datetime import date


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
