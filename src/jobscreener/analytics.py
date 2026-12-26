"""Statistics on the relevant postings: those accepted by the filters, from a minimum score."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from statistics import median

from jobscreener.companies import Company
from jobscreener.matching import Match, select_postings
from jobscreener.model import Posting
from jobscreener.postings import download_files, read_file
from jobscreener.profile import Profile
from jobscreener.salaries import describe
from jobscreener.searches import Search
from jobscreener.words import contains

# Names with the number of postings, from the most common.
Counts = list[tuple[str, int]]


@dataclass(frozen=True)
class Ages:
    """Days since the publication of the postings."""

    median: float
    oldest: int
    over_a_year: int


@dataclass(frozen=True)
class SalaryRange:
    """Yearly salaries in one currency. The medians are None when no posting gives the value."""

    currency: str | None
    postings: int
    from_text: int
    median_minimum: float | None
    median_maximum: float | None


@dataclass(frozen=True)
class Change:
    """Relevant postings opened and closed between the last two downloads of a company."""

    company: Company
    previous: date
    last: date
    opened: tuple[Posting, ...]
    closed: tuple[Posting, ...]


def relevant(matches: Iterable[Match], minimum: int) -> list[Match]:
    """Return the accepted postings with at least the minimum score."""
    return [match for match in matches if match.score >= minimum]


def profile_skills(matches: Iterable[Match], profile: Profile) -> Counts:
    """Count the postings that ask for each skill of the profile."""
    counts = Counter(skill for match in matches for skill in match.found)
    return _sorted({skill.name: counts[skill.name] for skill in profile.skills})


def other_words(matches: Iterable[Match], profile: Profile) -> Counts:
    """Count the postings with each word to measure, which is not a skill of the profile."""
    texts = [f"{match.posting.title}\n{match.posting.text}" for match in matches]
    return _sorted(
        {word: sum(contains(text, word) for text in texts) for word in profile.analytics_words}
    )


def companies(matches: Iterable[Match]) -> Counts:
    """Count the postings of each company."""
    return _sorted(Counter(match.posting.company for match in matches))


def places(matches: Iterable[Match], profile: Profile) -> Counts:
    """Count the postings in each accepted location, or in each location without a filter.

    A posting with more places counts in each of them.
    """
    words = profile.accept.get("locations")
    counts = Counter()
    for match in matches:
        locations = match.posting.locations
        if words:
            counts.update(word for word in words if any(contains(text, word) for text in locations))
        else:
            counts.update(locations)
    return _sorted(counts)


def ages(matches: Iterable[Match], day: date) -> Ages | None:
    """Return the ages of the postings on a day, or None without postings."""
    days = [(day - match.posting.published).days for match in matches]
    if not days:
        return None
    return Ages(median(days), max(days), sum(1 for age in days if age > 365))


def salaries(matches: Iterable[Match]) -> list[SalaryRange]:
    """Return the yearly salaries of each currency, from the most common. Nothing is converted."""
    groups = {}
    for match in matches:
        salary = match.posting.salary
        # The sources write the period as "YEAR", "1 YEAR" or "per-year-salary".
        if salary and "year" in (salary.period or "").lower():
            groups.setdefault(salary.currency, []).append(salary)
    result = [
        SalaryRange(
            currency=currency,
            postings=len(group),
            from_text=sum(1 for salary in group if salary.quote),
            median_minimum=_median(salary.minimum for salary in group),
            median_maximum=_median(salary.maximum for salary in group),
        )
        for currency, group in groups.items()
    ]
    return sorted(result, key=lambda item: (-item.postings, item.currency or ""))


def last_day(targets: Iterable[Company | Search], directory: Path) -> date | None:
    """Return the day of the most recent download."""
    files = [file for target in targets for file in download_files(target, directory)]
    return max((_day(file) for file in files), default=None)


def changes(
    targets: Iterable[Company | Search], directory: Path, profile: Profile, minimum: int
) -> list[Change]:
    """Compare the last two downloads of each company that has at least two.

    The searches are left out: they read only the best results, which change every time.
    """
    result = []
    for company in targets:
        if isinstance(company, Search):
            continue
        files = download_files(company, directory)[-2:]
        if len(files) < 2:
            continue
        before, after = (read_file(file, company) for file in files)
        result.append(
            Change(
                company=company,
                previous=_day(files[0]),
                last=_day(files[1]),
                opened=_only_in(after, before, profile, minimum),
                closed=_only_in(before, after, profile, minimum),
            )
        )
    return result


def table(title: str, counts: Counts, total: int, limit: int | None = None) -> str:
    """Describe the counts, with the part of the total number of postings."""
    rows = [(name, count) for name, count in counts[:limit] if count]
    width = max((len(name) for name, _ in rows), default=0)
    lines = [f"  {name:{width}}  {count:4}  {count / total:4.0%}" for name, count in rows]
    never = [name for name, count in counts if not count]
    if never:
        lines.append(f"  never found: {', '.join(never)}")
    if limit is not None and len(counts) > limit:
        lines.append(f"  and {len(counts) - limit} more")
    return "\n".join([title, *(lines or ["  nothing to show"])])


def ages_summary(result: Ages | None) -> str:
    """Describe the ages of the postings."""
    if result is None:
        return "Age of the postings\n  nothing to show"
    return (
        "Age of the postings\n"
        f"  median: {result.median:.0f} days\n"
        f"  oldest: {result.oldest} days\n"
        f"  over a year: {result.over_a_year}"
    )


def salaries_summary(matches: Iterable[Match]) -> str:
    """Describe the salaries: the medians of each currency, then every posting that has one."""
    matches = [match for match in matches if match.posting.salary]
    if not matches:
        return "Salaries\n  nothing to show"
    lines = ["Yearly salaries, by currency"]
    for item in salaries(matches):
        medians = " - ".join(
            "?" if value is None else f"{value:.0f}"
            for value in (item.median_minimum, item.median_maximum)
        )
        lines.append(
            f"  {item.currency or 'not declared'}: median {medians}, "
            f"{item.postings} postings, {item.from_text} read in the text"
        )
    lines.append("Postings with a salary")
    for match in matches:
        posting = match.posting
        lines.append(f"  {posting.title} - {posting.company}")
        lines.append(f"    {describe(posting.salary)}")
    return "\n".join(lines)


def changes_summary(result: list[Change]) -> str:
    """Describe the postings opened and closed, one company after the other."""
    if not result:
        return "Changes\n  they need at least two downloads of a company, on different days"
    opened = sum(len(change.opened) for change in result)
    closed = sum(len(change.closed) for change in result)
    lines = [
        "Changes between the last two downloads",
        f"  {opened} opened, {closed} closed, {len(result)} companies compared",
    ]
    for change in result:
        if change.opened or change.closed:
            lines.append(f"  {change.company.name}, from {change.previous} to {change.last}")
            lines += [f"    + {posting.title}  {posting.url}" for posting in change.opened]
            lines += [f"    - {posting.title}" for posting in change.closed]
    return "\n".join(lines)


def _only_in(
    postings: list[Posting], others: list[Posting], profile: Profile, minimum: int
) -> tuple[Posting, ...]:
    # All the others count, not only the relevant ones: an edited text opens or closes nothing.
    known = {posting.id for posting in others}
    matches, _ = select_postings([p for p in postings if p.id not in known], profile)
    return tuple(match.posting for match in relevant(matches, minimum))


def _median(values: Iterable[float | None]) -> float | None:
    return median(known) if (known := [value for value in values if value is not None]) else None


def _day(file: Path) -> date:
    return date.fromisoformat(file.stem)


def _sorted(counts: dict[str, int]) -> Counts:
    return sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))
