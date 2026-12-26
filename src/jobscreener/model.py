"""The posting, equal for every source."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Salary:
    """Salary of a posting, with the period as the source writes it.

    The quote is the piece of text where it was read, or None when it comes from a field.
    """

    minimum: float | None
    maximum: float | None
    currency: str | None
    period: str | None
    quote: str | None = None


@dataclass(frozen=True)
class Posting:
    """A job posting. None means that the source does not declare the value.

    Only the salary is read also in the text, when the source has no field for it.
    """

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
