import json
import ssl
from pathlib import Path

import pytest
import requests

from jobscreener.sources import SourceError, SystemCertificatesAdapter, fetch_postings

DATA = Path(__file__).parent / "data"


def reply(monkeypatch, content=b"", status=200):
    """Replace the network with a fixed reply and return the list of the requested URLs."""
    urls = []

    def get(self, method, url, timeout):
        urls.append(url)
        response = requests.Response()
        response.status_code = status
        response._content = content
        return response

    monkeypatch.setattr(requests.Session, "request", get)
    return urls


@pytest.mark.parametrize(
    ("source", "file", "count", "url"),
    [
        (
            "greenhouse",
            "greenhouse.json",
            2,
            "https://boards-api.greenhouse.io/v1/boards/example/jobs?content=true",
        ),
        (
            "ashby",
            "ashby.json",
            2,
            "https://api.ashbyhq.com/posting-api/job-board/example?includeCompensation=true",
        ),
        (
            "workable",
            "workable.json",
            2,
            "https://apply.workable.com/api/v1/widget/accounts/example?details=true",
        ),
        ("teamtailor", "teamtailor.json", 2, "https://example.teamtailor.com/jobs.json"),
        ("lever", "lever.json", 2, "https://api.lever.co/v0/postings/example?mode=json"),
        ("lever-eu", "lever.json", 2, "https://api.eu.lever.co/v0/postings/example?mode=json"),
    ],
)
def test_returns_the_original_reply(monkeypatch, source, file, count, url):
    content = (DATA / file).read_bytes()
    urls = reply(monkeypatch, content)
    assert fetch_postings(source, "example") == (content, count)
    assert urls == [url]


def test_a_board_without_postings_is_valid(monkeypatch):
    reply(monkeypatch, b"[]")
    assert fetch_postings("lever", "example") == (b"[]", 0)


@pytest.mark.parametrize(
    ("source", "content", "status", "message"),
    [
        ("lever", b'{"ok": false}', 404, "board not found"),
        ("lever", b"", 500, "HTTP status 500"),
        ("lever", b"", 429, "HTTP status 429"),
        ("lever", b"<html>", 200, "not valid JSON"),
        ("lever", b"\xff\xfe\xfd", 200, "not valid JSON"),
        ("lever", b'{"ok": true}', 200, "no list of postings"),
        ("greenhouse", b"[]", 200, "no list of postings"),
        ("greenhouse", b'{"jobs": null}', 200, "no list of postings"),
        ("teamtailor", b'{"items": [], "next_url": "x"}', 200, "more pages"),
        ("rippling", b"[1]", 200, "a posting has no identifier"),
        ("rippling", b"[{}]", 200, "a posting has no identifier"),
    ],
)
def test_invalid_replies(monkeypatch, source, content, status, message):
    reply(monkeypatch, content, status)
    with pytest.raises(SourceError, match=message):
        fetch_postings(source, "example")


def test_no_reply(monkeypatch):
    def get(self, method, url, timeout):
        raise requests.Timeout

    monkeypatch.setattr(requests.Session, "request", get)
    with pytest.raises(SourceError, match=r"no reply \(Timeout\)"):
        fetch_postings("lever", "example")


def rippling(monkeypatch, replies):
    """Replace the network with the replies of a Rippling board, by the end of the URL."""

    def get(self, method, url, timeout):
        response = requests.Response()
        content = replies.get(url.rpartition("/")[2])
        response.status_code = 404 if content is None else 200
        response._content = content or b""
        return response

    monkeypatch.setattr(requests.Session, "request", get)


def test_rippling_asks_each_posting_once(monkeypatch):
    # The board has an entry for each place of a posting.
    entries = b'[{"uuid": "a"}, {"uuid": "b/c"}, {"uuid": "a"}]'
    rippling(monkeypatch, {"jobs": entries, "a": b'{"n":  1}', "b%2Fc": b'{"n": 2}'})
    assert fetch_postings("rippling", "example") == (b'[{"n":  1},\n{"n": 2}]', 2)


def test_rippling_without_postings(monkeypatch):
    rippling(monkeypatch, {"jobs": b"[]"})
    assert fetch_postings("rippling", "example") == (b"[]", 0)


def test_rippling_errors(monkeypatch):
    rippling(monkeypatch, {})
    with pytest.raises(SourceError, match="^board not found$"):
        fetch_postings("rippling", "example")
    rippling(monkeypatch, {"jobs": b'[{"uuid": "a"}]'})
    with pytest.raises(SourceError, match="^posting a: not found$"):
        fetch_postings("rippling", "example")


def oracle(monkeypatch, *pages, status=200):
    """Replace the network with the pages of an Oracle list, then a reply for each posting."""
    urls = []

    def get(self, method, url, timeout):
        response = requests.Response()
        response.status_code = 200
        if "JobRequisitionDetails" in url:
            response.status_code = status
            response._content = b'{"id": "%s"}' % url.split("%22")[1].encode()
        else:
            response._content = pages[len(urls)]
            urls.append(url)
        return response

    monkeypatch.setattr(requests.Session, "request", get)
    return urls


def oracle_page(total, *ids):
    postings = [{"Id": id_} for id_ in ids]
    return json.dumps({"items": [{"TotalJobsCount": total, "requisitionList": postings}]}).encode()


def test_oracle_reads_every_page_and_posting(monkeypatch):
    # A posting that moves to the next page during the download is asked once.
    urls = oracle(monkeypatch, oracle_page(3, "1", "2"), oracle_page(3, "2"))
    assert fetch_postings("oracle", "example.fa.em2.CX") == (b'[{"id": "1"},\n{"id": "2"}]', 2)
    list_url = (
        "https://example.fa.em2.oraclecloud.com/hcmRestApi/resources/latest/"
        "recruitingCEJobRequisitions?onlyData=true&expand=requisitionList"
        "&finder=findReqs;siteNumber=CX,limit=100,offset="
    )
    assert urls == [f"{list_url}0", f"{list_url}2"]


def test_oracle_without_postings(monkeypatch):
    oracle(monkeypatch, oracle_page(0))
    assert fetch_postings("oracle", "example.CX") == (b"[]", 0)


@pytest.mark.parametrize(
    ("pages", "message"),
    [
        ([b"[]"], "no list of postings"),
        ([b'{"items": []}'], "no list of postings"),
        ([b'{"items": [{"TotalJobsCount": 1}]}'], "no list of postings"),
        ([oracle_page(2, "1"), oracle_page(2)], "^only 1 of 2 postings were listed$"),
    ],
)
def test_oracle_invalid_lists(monkeypatch, pages, message):
    oracle(monkeypatch, *pages)
    with pytest.raises(SourceError, match=message):
        fetch_postings("oracle", "example.CX")


def test_oracle_posting_not_found(monkeypatch):
    oracle(monkeypatch, oracle_page(1, "1"), status=404)
    with pytest.raises(SourceError, match="^posting 1: not found$"):
        fetch_postings("oracle", "example.CX")


def test_certificates_are_verified():
    context = SystemCertificatesAdapter().poolmanager.connection_pool_kw["ssl_context"]
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
