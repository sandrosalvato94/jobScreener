from pathlib import Path

import pytest

from jobscreener.profile import Profile, Skill, read_profile

EXAMPLE = Path(__file__).parents[1] / "profile.example.toml"
VALID = '[[skill]]\nname = "C"\nweight = 3\nwords = ["C"]\n'


def write(tmp_path, text):
    path = tmp_path / "profile.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_the_example():
    assert read_profile(EXAMPLE) == Profile(
        skills=(
            Skill("Accounting", 5, ("accounting", "accountant", "contabilità", "contabile")),
            Skill("Excel", 3, ("Excel", "spreadsheets", "fogli di calcolo")),
            Skill("English", 1, ("English", "inglese")),
        ),
        accept={"locations": ("Milano", "Milan"), "workplace": ("remote", "hybrid")},
        exclude_title_words=("internship", "stage"),
        analytics_words=("SAP", "Power BI", "IFRS"),
        positions=("contabile", "accountant"),
        countries=("IT", "IE"),
    )


def test_the_filters_are_optional(tmp_path):
    expected = Profile(skills=(Skill("C", 3, ("C",)),))
    assert read_profile(write(tmp_path, VALID)) == expected
    empty = VALID + "[accept]\ncountries = []\n[exclude]\ntitle_words = []\n"
    assert read_profile(write(tmp_path, empty)) == expected


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no skill"),
        ("[[skill]", "not a valid TOML file"),
        ("skill = 1\n", r"must be written as \[\[skill\]\]"),
        ('[skill]\nname = "C"\n', r"must be written as \[\[skill\]\]"),
        ("skills = 1\n" + VALID, "unknown key 'skills'"),
        (VALID.replace("weight = 3\n", ""), "skill 1: missing field 'weight'"),
        (VALID.replace('name = "C"\n', ""), "skill 1: missing field 'name'"),
        (VALID + "level = 1\n", "skill 1: unknown field 'level'"),
        (VALID.replace('"C"\nw', '" "\nw'), "'name' must be a non-empty text"),
        (VALID + VALID.replace('"C"\nw', '"c"\nw'), "skill 2: same name as skill 1"),
        (VALID.replace("3", "0"), "'weight' must be a number greater than 0"),
        (VALID.replace("3", "nan"), "'weight' must be a number"),
        (VALID.replace("3", "true"), "'weight' must be a number"),
        (VALID.replace("3", '"3"'), "'weight' must be a number"),
        (VALID.replace('["C"]', "[]"), "'words' must be a non-empty list"),
        (VALID.replace('["C"]', '"C"'), "'words' must be a non-empty list"),
        (VALID.replace('["C"]', '["++"]'), "'words' must be a non-empty list"),
        ("accept = 1\n" + VALID, r"must be written under \[accept\]"),
        (VALID + '[accept]\ncities = ["Turin"]\n', "accept: unknown list 'cities'"),
        (VALID + '[accept]\nlocations = "Turin"\n', "accept: 'locations' must be a list"),
        (VALID + "[exclude]\ntitle_words = [1]\n", "exclude: 'title_words' must be a list"),
        (VALID + "[search]\npositions = 1\n", "search: 'positions' must be a list"),
        (VALID + '[search]\npositions = ["a"]\n', "a position needs at least one country"),
        (VALID + '[search]\ncountries = ["IT"]\n', "a country needs at least one position"),
        (VALID + '[search]\npositions = ["a"]\ncountries = ["Italy"]\n', "country 'Italy', use"),
        (VALID + "[analytics]\nwords = 1\n", "analytics: 'words' must be a list"),
    ],
)
def test_invalid_files(tmp_path, text, message):
    with pytest.raises(ValueError, match=message):
        read_profile(write(tmp_path, text))


def test_reports_every_problem(tmp_path):
    text = VALID.replace("3", "-1") + "[accept]\ncities = []\n[exclude]\nwords = []\n"
    with pytest.raises(ValueError, match="weight") as error:
        read_profile(write(tmp_path, text))
    assert str(error.value).splitlines() == [
        "profile.toml: skill 1: 'weight' must be a number greater than 0",
        "profile.toml: accept: unknown list 'cities'",
        "profile.toml: exclude: unknown list 'words'",
    ]
