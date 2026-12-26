import json
from datetime import date
from pathlib import Path

import pytest

from jobscreener.companies import Company
from jobscreener.converters import CONVERTERS, html_to_text
from jobscreener.model import Posting, Salary
from jobscreener.postings import PostingsError, read_file, read_postings, summary
from jobscreener.sources import SOURCES

DATA = Path(__file__).parent / "data"
ONE = Company("One", "greenhouse", "one")
TWO = Company("Two", "lever", "two")


def save(directory, company, day, content):
    path = directory / company.source / company.board / f"{day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return path


def change(tmp_path, company, **fields):
    """Save the fake reply of a source with some fields of the first posting changed."""
    reply = json.loads((DATA / f"{company.source}.json").read_bytes())
    item = (reply["jobs"] if company is ONE else reply)[0]
    for field, value in fields.items():
        if value is KeyError:
            del item[field]
        else:
            item[field] = value
    return save(tmp_path, company, "2026-12-26", json.dumps(reply).encode())


def test_greenhouse():
    assert read_file(DATA / "greenhouse.json", ONE) == [
        Posting(
            source="greenhouse",
            board="one",
            id="1001",
            company="One",
            title="Firmware Engineer",
            url="https://job-boards.greenhouse.io/example-one/jobs/1001",
            published=date(2026, 12, 1),
            text="Develop firmware in C & C++.\n- FreeRTOS\n- English",
            locations=("Turin, Italy",),
            department="Engineering",
            language="en",
        ),
        Posting(
            source="greenhouse",
            board="one",
            id="1002",
            company="One",
            title="Responsabile qualità",
            url="https://job-boards.greenhouse.io/example-one/jobs/1002",
            published=date(2026, 12, 2),
            text="",
        ),
    ]


def test_lever():
    first, second = read_file(DATA / "lever.json", TWO)
    assert first == Posting(
        source="lever",
        board="two",
        id="00000000-0000-0000-0000-000000000001",
        company="Two",
        title="Data Analyst",
        url="https://jobs.lever.co/example-two/00000000-0000-0000-0000-000000000001",
        published=date(2026, 12, 1),
        text="Analyze data with Python.\nRequirements\n- SQL\n- Statistics\n"
        "Plus a yearly bonus.\nHybrid work.",
        locations=("Rome", "Milan"),
        department="IT",
        country="IT",
        contract="Full Time",
        workplace="hybrid",
        salary=Salary(35000, 45000, "EUR", "per-year-salary"),
    )
    assert second.locations == ("Turin",)
    assert second.text == ""
    assert [second.country, second.contract, second.workplace, second.salary] == [None] * 4


def test_the_salary_is_read_in_the_text_only_without_a_field(tmp_path):
    text = "<p>Salary: 30.000 - 35.000 EUR</p>"
    (first, second) = read_file(change(tmp_path, TWO, description=text), TWO)
    assert first.salary == Salary(35000, 45000, "EUR", "per-year-salary")
    assert second.salary is None
    (first, _) = read_file(change(tmp_path, TWO, description=text, salaryRange=None), TWO)
    assert first.salary == Salary(30000, 35000, "EUR", "year", "Salary: 30.000 - 35.000 EUR")
    assert "with salary read in the text: 1" in summary([first], [])


def test_every_source_has_a_converter():
    assert CONVERTERS.keys() == SOURCES.keys() | {"eures"}


def read_example(source):
    return read_file(DATA / f"{source}.json", Company("Example", source, "example"))


def test_ashby():
    first, second = read_example("ashby")
    assert first == Posting(
        source="ashby",
        board="example",
        id="00000000-0000-0000-0000-00000000000a",
        company="Example",
        title="Embedded Engineer",
        url="https://jobs.ashbyhq.com/example/a",
        published=date(2026, 12, 3),
        text="Write drivers.",
        locations=("Florence", "Italy (remote)"),
        department="Hardware",
        country="Italy",
        contract="FullTime",
        workplace="Hybrid",
        salary=Salary(50000, 60000, "EUR", "1 YEAR"),
    )
    assert (second.text, second.locations, second.salary) == ("", (), None)


def test_oracle():
    company = Company("Example", "oracle", "example.fa.em2.CX")
    first, second = read_file(DATA / "oracle.json", company)
    portal = "https://example.fa.em2.oraclecloud.com/hcmUI/CandidateExperience"
    assert first == Posting(
        source="oracle",
        board="example.fa.em2.CX",
        id="2001",
        company="Example",
        title="Redattore",
        url=f"{portal}/it/sites/CX/job/2001",
        published=date(2026, 12, 9),
        text="Edit the books.\n- Proofreading\nAbout us.",
        locations=("MILANO, LOMBARDIA, Italy", "ROMA, LAZIO, Italy"),
        department="Books",
        language="it",
        country="IT",
        contract="Full time",
        workplace="hybrid",
    )
    assert second.url == f"{portal}/en/sites/CX/job/2002"
    assert (second.text, second.locations, second.contract) == ("", (), None)
    assert (second.language, second.country, second.workplace) == (None, None, None)


def test_oracle_posting_closed_during_the_download(tmp_path):
    company = Company("Example", "oracle", "example.CX")
    path = save(tmp_path, company, "2026-12-26", b'[{"items": []}]')
    with pytest.raises(PostingsError, match="posting 1 is not valid .*no longer available"):
        read_file(path, company)


def test_rippling():
    first, second = read_example("rippling")
    assert first == Posting(
        source="rippling",
        board="example",
        id="00000000-0000-0000-0000-00000000000e",
        company="Example",
        title="Firmware Engineer (Italy)",
        url="https://ats.rippling.com/example/jobs/e",
        published=date(2026, 12, 7),
        text="FreeRTOS and C.\nAbout us.",
        locations=("Calderara Di Reno, Italy", "Parma, Italy"),
        department="R&D",
        contract="Full-Time",
    )
    assert (second.text, second.department, second.contract) == ("", None, None)


def test_teamtailor():
    first, second = read_example("teamtailor")
    assert first == Posting(
        source="teamtailor",
        board="example",
        id="00000000-0000-0000-0000-00000000000c",
        company="Example",
        title="RF Engineer",
        url="https://example.teamtailor.com/jobs/1",
        published=date(2026, 12, 5),
        text="Design antennas.",
        locations=("Lomazzo, Lombardia, IT", "Porto, PT"),
        country="IT",
        contract="FULL_TIME",
        workplace="remote",
        salary=Salary(40000, 50000, "EUR", "YEAR"),
    )
    assert (second.locations, second.country, second.workplace) == ((), None, None)
    assert second.salary == Salary(2700, 2700, None, "MONTH")


def test_workable_joins_the_places_of_a_posting():
    first, second = read_example("workable")
    assert first == Posting(
        source="workable",
        board="example",
        id="AAAA000001",
        company="Example",
        title="Firmware Engineer",
        url="https://apply.workable.com/j/AAAA000001",
        published=date(2026, 12, 1),
        text="Develop firmware.\n- C",
        locations=("Padua, Veneto, Italy", "Verona, Veneto, Italy"),
        department="R&D",
        country="IT",
        contract="Full-time",
    )
    assert (second.locations, second.country, second.contract) == ((), None, None)
    assert second.workplace == "remote"


@pytest.mark.parametrize(
    ("html", "text"),
    [
        ("", ""),
        ("plain", "plain"),
        ("<p>one\n two</p><p>three</p>", "one two\nthree"),
        ("a<br>b<br/>c", "a\nb\nc"),
        ("<ul><li><p>one</p></li><li></li></ul>", "one"),
        ("caf&eacute; &lt;3", "café <3"),
        ("a\xa0b", "a b"),
        ("<style>p {}</style>text<script>x()</script>", "text"),
        ("<b>not closed", "not closed"),
        ("C < D", "C < D"),
    ],
)
def test_html_to_text(html, text):
    assert html_to_text(html) == text


@pytest.mark.parametrize(
    ("company", "fields", "message"),
    [
        (ONE, {"title": KeyError}, "posting 1 is not valid .*title"),
        (ONE, {"title": " "}, "'title' is empty"),
        (ONE, {"id": KeyError}, "posting 1 is not valid .*id"),
        (ONE, {"first_published": "yesterday"}, "posting 1 is not valid"),
        (ONE, {"first_published": None}, "'first_published' is empty"),
        (ONE, {"location": "Turin"}, "posting 1 is not valid"),
        (TWO, {"createdAt": "yesterday"}, "posting 1 is not valid"),
        (TWO, {"createdAt": 10**30}, "posting 1 is not valid"),
        (TWO, {"country": 39}, "posting 1 is not valid"),
        (TWO, {"hostedUrl": None}, "'hostedUrl' is empty"),
    ],
)
def test_invalid_postings(tmp_path, company, fields, message):
    path = change(tmp_path, company, **fields)
    with pytest.raises(PostingsError, match=message) as error:
        read_file(path, company)
    assert str(path) in str(error.value)


@pytest.mark.parametrize(
    ("company", "content"),
    [(TWO, b"{"), (TWO, b'{"jobs": []}'), (ONE, b"[]"), (ONE, b"{}"), (ONE, b'{"jobs": 1}')],
)
def test_invalid_files(tmp_path, company, content):
    path = save(tmp_path, company, "2026-12-26", content)
    with pytest.raises(PostingsError, match="not a valid download"):
        read_file(path, company)


def test_reads_the_last_download_of_each_company(tmp_path):
    save(tmp_path, TWO, "2026-12-26", (DATA / "lever.json").read_bytes())
    save(tmp_path, TWO, "2026-12-25", b"[]")
    save(tmp_path, TWO, "notes", b"not a download")
    postings, missing = read_postings([ONE, TWO], tmp_path)
    assert [posting.title for posting in postings] == ["Data Analyst", "Office Manager"]
    assert missing == [ONE]


def test_summary():
    assert summary(read_file(DATA / "lever.json", TWO), [ONE]).splitlines() == [
        "2 postings",
        "  with text: 1",
        "  with locations: 2",
        "  with department: 1",
        "  with language: 0",
        "  with country: 1",
        "  with contract: 1",
        "  with workplace: 1",
        "  with salary: 1",
        "  with salary read in the text: 0",
        "One: never downloaded",
    ]
