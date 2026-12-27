from datetime import date, timedelta

import pytest

from jobscreener import charts
from jobscreener.matching import select_postings
from jobscreener.model import Posting, Salary
from jobscreener.profile import Profile, Skill

PROFILE = Profile(
    skills=(Skill("Firmware", 3, ("firmware",)), Skill("Go", 1, ("Go",))),
    analytics_words=("Linux", "C++", "Ada"),
)
DAY = date(2026, 12, 26)


def matches(*postings):
    result, _ = select_postings(
        [
            Posting(
                source="lever",
                board="one",
                id=str(position),
                url="https://example.com",
                text="",
                **{"company": "One", "published": DAY} | fields,
            )
            for position, fields in enumerate(postings)
        ],
        PROFILE,
    )
    return result


def test_skills():
    figure = charts.skills(
        matches({"title": "Firmware <b>C++</b>"}, {"title": "Firmware"}, {"title": "Linux, C++"}),
        PROFILE,
    )
    known, others = figure.data
    assert (known.name, list(known.y), list(known.x)) == ("in the profile", ["Firmware"], [2 / 3])
    assert (others.name, list(others.y)) == ("not in the profile", ["C++", "Linux"])
    assert list(others.x) == [2 / 3, 1 / 3]
    assert known.marker.color != others.marker.color
    count, titles = known.customdata[0]
    assert count == 2
    assert titles == "Firmware &lt;b&gt;C++&lt;/b&gt; - One<br>Firmware - One"


def test_a_word_that_is_also_a_skill_is_shown_once():
    profile = Profile(skills=PROFILE.skills, analytics_words=("Firmware",))
    (trace,) = charts.skills(matches({"title": "Firmware"}), profile).data
    assert list(trace.y) == ["Firmware"]


def test_the_charts_cannot_be_uploaded(monkeypatch):
    options = {}
    monkeypatch.setattr(charts.go.Figure, "show", lambda self, **kwargs: options.update(kwargs))
    charts.show(charts.companies([]))
    assert options["config"]["showSendToCloud"] is False
    assert options["config"]["plotlyServerURL"] == ""


def test_companies():
    items = [{"title": f"Firmware {number}"} for number in range(10)]
    figure = charts.companies(matches(*items, {"title": "Firmware", "company": "Two"}))
    (trace,) = figure.data
    assert (list(trace.y), list(trace.x)) == (["One", "Two"], [10, 1])
    assert trace.customdata[0][1].endswith("<br>and 2 more")


def test_ages():
    days = [0, 30, 31, 91, 182, 365, 366, 2000]
    items = [{"title": "Firmware", "published": DAY - timedelta(days=age)} for age in days]
    (trace,) = charts.ages(matches(*items), DAY).data
    assert list(trace.y) == [2, 2, 1, 1, 2]


def test_salaries():
    long_title = "Firmware engineer for a very long list of products and platforms"
    quote = "Salary: from 50.000 EUR " + "with other words " * 8
    figure = charts.salaries(
        matches(
            {"title": long_title, "salary": Salary(50000, None, "EUR", "year", quote)},
            {"title": "Firmware A", "salary": Salary(30000, 40000, "EUR", "YEAR")},
            {"title": "Firmware B", "salary": Salary(40000, 60000, None, "1 YEAR")},
            {"title": "Firmware C", "salary": Salary(20, 30, "EUR", "per-hour-wage")},
            {"title": "Firmware D"},
        )
    )
    assert "in 3 of the 5 relevant" in figure.layout.title.text
    panels = [annotation.text for annotation in figure.layout.annotations]
    assert panels == ["EUR", "Currency not declared"]
    assert [tuple(trace.x) for trace in figure.data] == [
        (30000, 40000),
        (50000, 50000),
        (40000, 60000),
    ]
    first, second = figure.layout.yaxis.ticktext
    assert first == "Firmware A - One"
    assert second.endswith("… - One")
    assert long_title in figure.data[1].hovertemplate
    assert "with other words" in figure.data[1].hovertemplate


@pytest.mark.parametrize(
    "figure",
    [
        charts.skills([], PROFILE),
        charts.companies([]),
        charts.ages([], DAY),
        charts.salaries([]),
    ],
)
def test_without_postings(figure):
    assert not figure.data
    assert figure.layout.annotations[0].text == "nothing to show"


def test_the_texts_can_be_given_in_another_language():
    def text(key, /, **values):
        return f"<{key}>" + "".join(f" {name}={value}" for name, value in values.items())

    items = [{"title": f"Firmware {number}"} for number in range(10)]
    figure = charts.companies(matches(*items), text)
    assert figure.layout.title.text == "<companies> count=10"
    (trace,) = figure.data
    assert trace.name == "<postings>"
    assert "&lt;postings&gt;" in trace.hovertemplate
    assert trace.customdata[0][1].endswith("<br>&lt;more&gt; count=2")
    assert charts.ages(matches(*items), DAY, text).data[0].x[0] == "<age_month>"
    assert charts.skills([], PROFILE, text).layout.annotations[0].text == "<nothing>"
    assert charts.salaries([], text).layout.title.text == "<salaries> number=0 count=0"
