import json
from datetime import date

import pytest

from jobscreener import analytics
from jobscreener.analytics import Ages, Change, SalaryRange
from jobscreener.companies import Company
from jobscreener.matching import select_postings
from jobscreener.model import Posting, Salary
from jobscreener.profile import Profile, Skill

ONE = Company("One", "lever", "one")
TWO = Company("Two", "lever", "two")
PROFILE = Profile(
    skills=(Skill("Firmware", 3, ("firmware",)), Skill("C", 1, ("C",)), Skill("Go", 1, ("Go",))),
    accept={"locations": ("Italy", "Turin", "Paris")},
    analytics_words=("Linux", "C++", "Ada"),
)
DAY = date(2026, 12, 26)


def match(title, company="One", locations=(), published=DAY, salary=None):
    posting = Posting(
        source="lever",
        board="one",
        id=title,
        company=company,
        title=title,
        url="https://example.com",
        published=published,
        text="",
        locations=locations,
        salary=salary,
    )
    (result,), _ = select_postings([posting], PROFILE)
    return result


@pytest.fixture
def matches():
    return [
        match("Firmware in C, Linux", locations=("Turin, Italy", "Paris")),
        match("Firmware in C++", company="Two", locations=("Rome, Italy",)),
        match("Firmware on Linux"),
    ]


def test_relevant(matches):
    assert [item.score for item in matches] == [80, 60, 60]
    assert analytics.relevant(matches, 60) == matches
    assert analytics.relevant(matches, 61) == matches[:1]


def test_skills_and_words(matches):
    assert analytics.profile_skills(matches, PROFILE) == [("Firmware", 3), ("C", 1), ("Go", 0)]
    assert analytics.other_words(matches, PROFILE) == [("Linux", 2), ("C++", 1), ("Ada", 0)]


def test_companies(matches):
    assert analytics.companies(matches) == [("One", 2), ("Two", 1)]


def test_places(matches):
    assert analytics.places(matches, PROFILE) == [("Italy", 2), ("Paris", 1), ("Turin", 1)]
    no_filter = Profile(skills=PROFILE.skills)
    assert analytics.places(matches, no_filter) == [
        ("Paris", 1),
        ("Rome, Italy", 1),
        ("Turin, Italy", 1),
    ]


def test_ages():
    days = [date(2026, 12, 25), date(2026, 12, 16), date(2025, 12, 26), date(2025, 12, 25)]
    items = [match("Firmware", published=day) for day in days]
    result = analytics.ages(items, DAY)
    assert result == Ages(median=187.5, oldest=366, over_a_year=1)
    assert analytics.ages_summary(result).splitlines() == [
        "Age of the postings",
        "  median: 188 days",
        "  oldest: 366 days",
        "  over a year: 1",
    ]
    assert analytics.ages([], DAY) is None
    assert "nothing to show" in analytics.ages_summary(None)


def test_salaries():
    items = [
        match("Firmware A", salary=Salary(30000, 40000, "EUR", "YEAR")),
        match("Firmware B", salary=Salary(50000, None, "EUR", "year", "from 50.000 EUR")),
        match("Firmware C", salary=Salary(None, 90000, None, "1 YEAR")),
        match("Firmware D", salary=Salary(20, 30, "EUR", "per-hour-wage")),
        match("Firmware E"),
    ]
    assert analytics.salaries(items) == [
        SalaryRange("EUR", 2, 1, 40000, 40000),
        SalaryRange(None, 1, 0, None, 90000),
    ]
    assert analytics.salaries_summary(items).splitlines() == [
        "Yearly salaries, by currency",
        "  EUR: median 40000 - 40000, 2 postings, 1 read in the text",
        "  not declared: median ? - 90000, 1 postings, 0 read in the text",
        "Postings with a salary",
        "  Firmware A - One",
        "    30000-40000 EUR, YEAR",
        "  Firmware B - One",
        '    from 50000 EUR, year, read in the text: "from 50.000 EUR"',
        "  Firmware C - One",
        "    up to 90000 (currency not declared), 1 YEAR",
        "  Firmware D - One",
        "    20-30 EUR, per-hour-wage",
    ]
    assert analytics.salaries_summary(items[-1:]) == "Salaries\n  nothing to show"


def test_table():
    counts = [("Firmware", 3), ("C", 1), ("Go", 0)]
    assert analytics.table("Skills", counts, 4).splitlines() == [
        "Skills",
        "  Firmware     3   75%",
        "  C            1   25%",
        "  never found: Go",
    ]
    assert analytics.table("Skills", counts[:2], 4, limit=1).splitlines()[1:] == [
        "  Firmware     3   75%",
        "  and 1 more",
    ]
    assert analytics.table("Skills", [], 0) == "Skills\n  nothing to show"


def save(directory, company, day, **titles):
    """Save a download of Lever with the titles of the postings by identifier."""
    postings = [
        {"id": id_, "text": title, "hostedUrl": f"https://example.com/{id_}", "createdAt": 0}
        for id_, title in titles.items()
    ]
    path = directory / company.source / company.board / f"{day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(postings), encoding="utf-8")


def test_changes(tmp_path):
    save(tmp_path, ONE, "2026-12-01", z="Firmware, too old to count")
    save(tmp_path, ONE, "2026-12-10", a="Firmware A", b="Cook", c="Firmware C", d="Cook")
    # The posting b becomes relevant and c is no longer relevant: both were already open.
    save(tmp_path, ONE, "2026-12-20", b="Firmware B", c="Cook", e="Firmware E", f="Cook")
    save(tmp_path, TWO, "2026-12-26", g="Firmware G")
    (change,) = analytics.changes([ONE, TWO], tmp_path, PROFILE, 30)
    assert isinstance(change, Change)
    assert (change.company, change.previous, change.last) == (
        ONE,
        date(2026, 12, 10),
        date(2026, 12, 20),
    )
    assert [posting.id for posting in change.opened] == ["e"]
    assert [posting.id for posting in change.closed] == ["a"]
    assert analytics.changes_summary([change]).splitlines() == [
        "Changes between the last two downloads",
        "  1 opened, 1 closed, 1 companies compared",
        "  One, from 2026-12-10 to 2026-12-20",
        "    + Firmware E  https://example.com/e",
        "    - Firmware A",
    ]
    assert analytics.last_day([ONE, TWO], tmp_path) == DAY


def test_changes_need_two_downloads(tmp_path):
    save(tmp_path, ONE, "2026-12-26", a="Firmware")
    assert analytics.changes([ONE, TWO], tmp_path, PROFILE, 30) == []
    assert "at least two downloads" in analytics.changes_summary([])
    assert analytics.last_day([TWO], tmp_path) is None


def test_companies_without_changes_are_only_counted(tmp_path):
    save(tmp_path, ONE, "2026-12-25", a="Firmware")
    save(tmp_path, ONE, "2026-12-26", a="Firmware")
    result = analytics.changes([ONE], tmp_path, PROFILE, 30)
    assert analytics.changes_summary(result).splitlines()[1:] == [
        "  0 opened, 0 closed, 1 companies compared"
    ]
