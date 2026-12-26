import json
from datetime import date
from pathlib import Path

import pytest
import requests

from jobscreener import analytics, sources
from jobscreener.companies import Company
from jobscreener.download import Result, download_postings, summary
from jobscreener.matching import ranking, select_postings
from jobscreener.model import Posting, Salary
from jobscreener.postings import PostingsError, read_file, read_postings
from jobscreener.profile import Profile, Skill
from jobscreener.searches import Search, place
from jobscreener.sources import SourceError, search_eures
from jobscreener.targets import read_targets

DATA = Path(__file__).parent / "data"
DAY = date(2026, 12, 26)
NURSE = Search("infermiere", "IT")


@pytest.fixture
def eures(monkeypatch):
    """Replace EURES with the pages in a list, and return the queries that it received."""
    pages, queries = [], []

    def request(self, method, url, timeout, json):
        assert (method, url) == ("POST", sources.EURES)
        queries.append(json)
        response = requests.Response()
        page = pages[json["page"] - 1]
        if isinstance(page, list):  # replies to the same request, one after the other
            page = page.pop(0)
        response.status_code = page if isinstance(page, int) else 200
        response._content = b"" if isinstance(page, int) else page
        return response

    monkeypatch.setattr(requests.Session, "request", request)
    monkeypatch.setattr(sources, "EURES_PAUSE", 0)
    monkeypatch.setattr(sources, "EURES_RETRY", 0)
    return pages, queries


def page(total, *ids):
    items = [
        {"id": id_, "title": "Infermiere", "creationDate": 0, "locationMap": {}} for id_ in ids
    ]
    return json.dumps({"numberRecords": total, "jvs": items}).encode()


def test_names():
    assert NURSE.name == "EURES, infermiere, Italy"
    boards = [Search(text, "IT").board for text in ("C", "C++", ".NET dev", "a/b", "Infermiere")]
    assert boards == ["it-c", "it-c%2B%2B", "it-%2Enet%20dev", "it-a%2Fb", "it-infermiere"]


def test_every_word_of_the_position_is_needed():
    search = Search("firmware engineer", "DE")
    assert search.is_in("Engineer for Firmware")
    assert not search.is_in("Sales engineer")


def test_places():
    assert place("IT", "ITC4C") == "Milano, Lombardia, Italy"
    assert place("DE", "DE3") == "Berlin, Germany"
    assert place("FR", None) == "France"
    assert place("XX", "XX999") == "XX"


def test_reads_all_the_pages(eures):
    pages, queries = eures
    pages += [page(3, "a", "b"), page(3, "c")]
    content, found, total = search_eures("infermiere", "IT")
    assert content == b"[" + pages[0] + b",\n" + pages[1] + b"]"
    assert (found, total) == (3, 3)
    assert [query["page"] for query in queries] == [1, 2]
    assert queries[0]["locationCodes"] == ["it"]
    assert queries[0]["keywords"][0]["keyword"] == "infermiere"


def test_stops_at_the_limit_and_at_an_empty_page(eures):
    pages, queries = eures
    pages += [page(1000, str(number)) for number in range(9)]
    assert search_eures("infermiere", "IT")[1:] == (sources.EURES_PAGES, 1000)
    queries.clear()
    pages[1] = page(1000)
    assert search_eures("infermiere", "IT")[1:] == (1, 1000)
    assert len(queries) == 2


def test_a_busy_service_is_asked_once_more(eures):
    pages, queries = eures
    pages += [[400, page(3, "a", "b")], 400]
    content, found, total = search_eures("infermiere", "IT")
    assert (found, total) == (2, 3)
    assert content == b"[" + page(3, "a", "b") + b"]"
    assert [query["page"] for query in queries] == [1, 1, 2, 2]


@pytest.mark.parametrize(
    ("reply", "message"),
    [
        (404, "service not found"),
        (429, "HTTP status 429"),
        (b"<html>", "not valid JSON"),
        (b"[]", "no list of postings"),
        (b'{"jvs": []}', "no list of postings"),
        (b'{"jvs": null, "numberRecords": 1}', "no list of postings"),
    ],
)
def test_invalid_replies(eures, reply, message):
    eures[0].append(reply)
    with pytest.raises(SourceError, match=message):
        search_eures("infermiere", "IT")


def test_the_postings_without_the_position_are_left_out():
    first, second = read_file(DATA / "eures.json", NURSE)
    quote = "un INFERMIERE/A per una clinica. RAL 28.000 - 32.000 €"
    assert first == Posting(
        source="eures",
        board="it-infermiere",
        id="MTAw",
        company="Example Clinic",
        title="infermiere professionale",
        url="https://europa.eu/eures/portal/jv-se/jv-details/MTAw?lang=en",
        published=date(2026, 12, 1),
        text="Cerchiamo un INFERMIERE/A per una clinica. RAL 28.000 - 32.000 €",
        locations=("Milano, Lombardia, Italy", "Torino, Piemonte, Italy"),
        country="IT",
        contract="temporary",
        salary=Salary(28000, 32000, "EUR", "year", quote),
    )
    assert (second.company, second.locations) == ("Company not declared", ("Italy", "XX"))


@pytest.mark.parametrize("content", [b"{", b"{}", b"[1]", b"1", b'[{"jvs": 1}]'])
def test_invalid_files(tmp_path, content):
    path = tmp_path / "2026-12-26.json"
    path.write_bytes(content)
    with pytest.raises(PostingsError):
        read_file(path, NURSE)


def test_download(tmp_path, eures):
    eures[0].append(page(900, "a", "b").replace(b"Infermiere", b"Cook", 1))
    eures[0].append(page(900))
    (result,) = download_postings([NURSE], tmp_path, DAY)
    assert result == Result(NURSE, postings=1, others=1, available=900)
    assert summary([result]).splitlines()[0] == (
        "EURES, infermiere, Italy: 1 postings "
        "(1 others without these words; only the best 2 of 900 were read)"
    )
    # The same posting found by two searches is read once.
    path = tmp_path / "eures/it-infermiere/2026-12-26.json"
    other = Search("INFERMIERE", "FR")
    copy = tmp_path / "eures/fr-infermiere/2026-12-26.json"
    copy.parent.mkdir()
    copy.write_bytes(path.read_bytes())
    postings, missing = read_postings([NURSE, other, Search("cuoco", "IT")], tmp_path)
    assert len(postings) == 1
    assert missing == [Search("cuoco", "IT")]


def test_a_posting_that_cannot_be_read_does_not_stop_the_others(tmp_path, eures):
    eures[0].append(b'{"numberRecords": 1, "jvs": [{"id": "a"}]}')
    results = download_postings([NURSE, NURSE], tmp_path, DAY)
    assert len(results) == 2
    assert "posting 1 is not valid" in results[0].error


def test_the_source_is_named_and_the_changes_leave_out_the_searches(tmp_path):
    profile = Profile(skills=(Skill("Nursing", 1, ("infermiere",)),))
    matches, _ = select_postings(read_file(DATA / "eures.json", NURSE), profile)
    assert "source: EURES, European Labour Authority" in ranking(matches, 1)
    for day in ("2026-12-25", "2026-12-26"):
        path = tmp_path / "eures/it-infermiere" / f"{day}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((DATA / "eures.json").read_bytes())
    assert analytics.changes([NURSE], tmp_path, profile, 0) == []
    assert analytics.last_day([NURSE], tmp_path) == DAY


def test_targets(tmp_path):
    with pytest.raises(ValueError, match="nothing to look for"):
        read_targets(tmp_path)
    skill = '[[skill]]\nname = "a"\nweight = 1\nwords = ["a"]\n'
    search = '[search]\npositions = ["infermiere", "nurse"]\ncountries = ["IT", "IE"]\n'
    (tmp_path / "profile.toml").write_text(search + skill, encoding="utf-8")
    searches = [
        Search("infermiere", "IT"),
        Search("infermiere", "IE"),
        Search("nurse", "IT"),
        Search("nurse", "IE"),
    ]
    assert read_targets(tmp_path) == searches
    company = '[[company]]\nname = "One"\nsource = "lever"\nboard = "one"\n'
    (tmp_path / "companies.toml").write_text(company, encoding="utf-8")
    assert read_targets(tmp_path) == [*searches, Company("One", "lever", "one")]
    (tmp_path / "profile.toml").write_text(skill, encoding="utf-8")
    assert read_targets(tmp_path) == [Company("One", "lever", "one")]
