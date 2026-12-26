from pathlib import Path

import pytest

from jobscreener.companies import (
    URL_EXAMPLES,
    Company,
    board_from_url,
    company_problems,
    read_companies,
    write_companies,
)
from jobscreener.sources import SOURCES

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


def test_the_companies_are_read_as_written(tmp_path):
    path = tmp_path / "new" / "companies.toml"
    entries = [
        {"name": 'The "One"', "source": "lever", "board": "one"},
        {"name": "Società", "source": "oracle", "board": "two.fa.em2.CX_1"},
    ]
    assert write_companies(path, entries) is None
    assert read_companies(path) == [Company(**entry) for entry in entries]
    before = path.read_bytes()
    # Only the files written by hand are copied.
    assert write_companies(path, entries) is None
    assert path.read_bytes() == before
    assert [file.name for file in path.parent.iterdir()] == ["companies.toml"]


def test_a_file_written_by_hand_is_copied(tmp_path):
    path = write(tmp_path, "# mine\n" + VALID)
    backup = write_companies(path, [{"name": "Two", "source": "lever", "board": "two"}])
    assert backup == tmp_path / "companies.backup.toml"
    assert backup.read_text(encoding="utf-8") == "# mine\n" + VALID
    assert read_companies(path) == [Company("Two", "lever", "two")]


def test_without_companies_there_is_no_file(tmp_path):
    path = tmp_path / "companies.toml"
    assert write_companies(path, []) is None
    assert not path.exists()
    write_companies(path, [{"name": "One", "source": "lever", "board": "one"}])
    assert write_companies(path, []) is None
    assert list(tmp_path.iterdir()) == []


def test_nothing_is_written_with_a_problem(tmp_path):
    path = write(tmp_path, VALID)
    entries = [{"name": "", "source": "lever", "board": "one"}, {"name": "Two", "source": None}]
    with pytest.raises(ValueError, match="company 1: 'name' must be a non-empty text") as error:
        write_companies(path, entries)
    assert error.value.problems == company_problems({"company": entries})
    assert len(error.value.problems) == 3
    assert path.read_text(encoding="utf-8") == VALID


@pytest.mark.parametrize(("source", "example"), URL_EXAMPLES.items())
def test_the_board_is_read_in_the_address(source, example):
    url, board = example
    assert board_from_url(url) == (source, board)
    assert board_from_url(f"  {url.removeprefix('https://')}/jobs/123?x=1#top ") == (source, board)


def test_every_source_has_an_example():
    assert URL_EXAMPLES.keys() == SOURCES.keys()


@pytest.mark.parametrize(
    ("url", "found"),
    [
        ("https://boards.greenhouse.io/embed/job_board?for=example", ("greenhouse", "example")),
        ("https://boards.greenhouse.io/Example", ("greenhouse", "Example")),
        ("HTTPS://JOBS.LEVER.CO/example/", ("lever", "example")),
        ("https://example.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites", None),
        ("https://example.fa.em2.oraclecloud.com/", None),
        ("https://jobs.lever.co/", None),
        ("https://jobs.lever.co/a%20b", None),
        ("https://www.example.com/careers", None),
        ("https://teamtailor.com", None),
        ("https://[", None),
        ("", None),
    ],
)
def test_other_addresses(url, found):
    assert board_from_url(url) == found
