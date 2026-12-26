import re
import sys
from datetime import date

import pytest

from jobscreener.matching import (
    Match,
    Rejection,
    ranking,
    rejection_summary,
    select_postings,
)
from jobscreener.model import Posting, Salary
from jobscreener.profile import Profile, Skill
from jobscreener.words import contains, fold

FIRMWARE = Skill("Firmware", 5, ("firmware", "embedded"))
C = Skill("C", 3, ("C", "C99"))
PROFILE = Profile(skills=(FIRMWARE, C))


def posting(title="Engineer", text="Some text", day=1, **fields):
    return Posting(
        source="lever",
        board="one",
        id=title,
        company="One",
        title=title,
        url="https://example.com/1",
        published=date(2026, 12, day),
        text=text,
        **fields,
    )


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("Sviluppo FIRMWARE.", "firmware"),
        ("C/C++, Python", "C"),
        ("linguaggio C.", "C"),
        ("C/C++, Python", "C++"),
        ("modern C++17", "C++"),
        ("C# developer", "C#"),
        ("Regular Full-Time (Salary)", "full time"),
        ("machine\nlearning", "machine learning"),
        ("Python-based tools", "Python"),
        (".NET developer", ".net"),
        ("perché è qualità", "Qualità"),
        ("Torino, Piemonte", " Torino "),
    ],
)
def test_contains(text, word):
    assert contains(text, word)
    assert contains(text, word, fold(text))


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("C++ and C#", "C"),
        ("CAD, C99", "C"),
        ("C-level, Objective-C", "C"),
        ("Oggi c'è, domani c’è", "C"),
        ("R&D team", "R"),
        ("JavaScript", "Java"),
        ("backstage", "stage"),
        ("anything", "a.y"),
    ],
)
def test_does_not_contain(text, word):
    assert not contains(text, word)
    assert not contains(text, word, fold(text))


@pytest.mark.parametrize(
    ("text", "word"),
    [
        ("PYTHON K\u0130T", "kit"),
        ("f\u0131rmware", "Firmware"),
        ("\u212aubernetes", "kubernetes"),
        ("te\u017ft", "TEST"),
        ("STRASSE", "straße"),
        ("Qualit\u00c0 totale", "qualità totale"),
        ("FULL -\n TIME", "full time"),
    ],
)
def test_the_folded_text_gives_the_same_answer(text, word):
    assert contains(text, word, fold(text)) == contains(text, word)


def test_every_character_taken_for_an_ascii_one_is_folded_to_it():
    # Otherwise a word found by its pattern could be left out before it.
    letters = re.compile("[a-z0-9]", re.IGNORECASE)
    others = [chr(code) for code in range(128, sys.maxunicode + 1) if letters.fullmatch(chr(code))]
    assert others
    for character in others:
        assert re.fullmatch(fold(character), character, re.IGNORECASE), hex(ord(character))
        assert fold(character).isascii()


def test_score():
    item = posting(text="embedded, embedded and firmware")
    assert select_postings([item], PROFILE) == ([Match(item, 63, ("Firmware",), ("C",), ())], [])


@pytest.mark.parametrize(
    ("title", "text", "score"),
    [("Firmware engineer", "Language: C", 100), ("Cook", "Kitchen", 0), ("C developer", "", 38)],
)
def test_score_limits(title, text, score):
    (match,), _ = select_postings([posting(title, text)], PROFILE)
    assert match.score == score


def test_the_best_and_the_newest_come_first():
    items = [
        posting("Cook"),
        posting("C, old", day=1),
        posting("Firmware"),
        posting("C, new", day=2),
    ]
    matches, _ = select_postings(items, PROFILE)
    assert [match.posting.title for match in matches] == ["Firmware", "C, new", "C, old", "Cook"]


def test_filters():
    profile = Profile(
        skills=(C,),
        accept={"locations": ("Turin", "Italy"), "workplace": ("remote",)},
        exclude_title_words=("stage",),
    )
    good = posting("Good", locations=("Paris", "Turin, Piedmont"), workplace="remote")
    unknown = posting("Unknown", text="")
    bad = posting("Stage in C", locations=("Paris",), workplace="onsite")
    matches, rejections = select_postings([good, unknown, bad], profile)
    assert {match.posting.title: match.undeclared for match in matches} == {
        "Good": (),
        "Unknown": ("locations", "workplace", "text"),
    }
    assert rejections == [
        Rejection(bad, ("'stage' in the title", "locations not accepted", "workplace not accepted"))
    ]


def test_ranking():
    items = [posting("Firmware", text="", locations=("Turin", "Rome")), posting("C"), posting("X")]
    matches, _ = select_postings(items, PROFILE)
    assert ranking(matches, limit=1) == (
        " 63  Firmware - One\n"
        "     published: 2026-12-01, locations: Turin; Rome\n"
        "     https://example.com/1\n"
        "     found: Firmware\n"
        "     missing: C\n"
        "     not declared: text\n"
        "\n"
        "2 more postings, with a score up to 38"
    )
    assert "more postings" not in ranking(matches, limit=3)
    assert ranking([], limit=1) == "no posting accepted"


def test_ranking_shows_the_salary():
    matches, _ = select_postings([posting(salary=Salary(30000, 35000, "EUR", "year"))], PROFILE)
    assert "     salary: 30000-35000 EUR, year\n" in ranking(matches, limit=1)


def test_rejection_summary():
    item = posting()
    rejections = [Rejection(item, ("a", "b")), Rejection(item, ("b",))]
    assert rejection_summary(rejections) == "2 postings rejected\n  b: 2\n  a: 1"
