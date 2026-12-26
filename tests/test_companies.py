from pathlib import Path

import pytest

from jobscreener.companies import Company, read_companies

EXAMPLE = Path(__file__).parents[1] / "companies.example.toml"
VALID = '[[company]]\nname = "One"\nsource = "lever"\nboard = "one"\n'


def write(tmp_path, text, encoding="utf-8"):
    path = tmp_path / "companies.toml"
    path.write_text(text, encoding=encoding)
    return path


def test_reads_the_example():
    assert read_companies(EXAMPLE) == [
        Company("Example One", "greenhouse", "example-one"),
        Company("Example Two", "lever", "example-two"),
        Company("Example Three", "lever-eu", "example-three"),
    ]


def test_accepts_a_file_with_bom(tmp_path):
    path = write(tmp_path, VALID, encoding="utf-8-sig")
    assert read_companies(path) == [Company("One", "lever", "one")]


def test_the_same_board_name_can_be_on_two_sources(tmp_path):
    path = write(tmp_path, VALID + VALID.replace('"lever"', '"greenhouse"'))
    assert len(read_companies(path)) == 2


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no company"),
        ("[[company]", "not a valid TOML file"),
        ('[company]\nname = "One"\n', r"must be written as \[\[company\]\]"),
        ("company = [1]\n", r"must be written as \[\[company\]\]"),
        (VALID + '[[companies]]\nname = "Two"\n', "unknown key 'companies'"),
        (VALID.replace('board = "one"\n', ""), "company 1: missing field 'board'"),
        (VALID + 'city = "Turin"\n', "company 1: unknown field 'city'"),
        (VALID.replace('"One"', '" "'), "'name' must be a non-empty text"),
        (VALID.replace('"one"', "1"), "'board' must be a non-empty text"),
        (
            VALID.replace('"lever"', '"indeed"'),
            "unknown source 'indeed', use one of: ashby, greenhouse",
        ),
        (VALID.replace('"one"', '"../one"'), "invalid board '../one'"),
        (VALID.replace('"one"', '"one?x=1"'), "invalid board"),
        (VALID.replace('"lever"', '"oracle"'), "invalid board 'one', write the host and the site"),
        (VALID + VALID.replace('"one"', '"ONE"'), "company 2: same board as company 1"),
    ],
)
def test_invalid_files(tmp_path, text, message):
    with pytest.raises(ValueError, match=message):
        read_companies(write(tmp_path, text))


def test_reports_every_problem(tmp_path):
    text = VALID.replace('"one"', '"o ne"') + '[[company]]\nname = "Two"\n'
    with pytest.raises(ValueError, match="company 1") as error:
        read_companies(write(tmp_path, text))
    assert str(error.value).splitlines() == [
        "companies.toml: company 1: invalid board 'o ne'",
        "companies.toml: company 2: missing field 'source'",
        "companies.toml: company 2: missing field 'board'",
    ]
