import ssl
from pathlib import Path

import pytest
import requests

from jobscreener.sources import SourceError, SystemCertificatesAdapter, fetch_postings

DATA = Path(__file__).parent / "data"


def reply(monkeypatch, content=b"", status=200):
    """Replace the network with a fixed reply and return the list of the requested URLs."""
    urls = []

    def get(self, url, timeout):
        urls.append(url)
        response = requests.Response()
        response.status_code = status
        response._content = content
        return response

    monkeypatch.setattr(requests.Session, "get", get)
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
        ("lever", "lever.json", 1, "https://api.lever.co/v0/postings/example?mode=json"),
        ("lever-eu", "lever.json", 1, "https://api.eu.lever.co/v0/postings/example?mode=json"),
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
    ],
)
def test_invalid_replies(monkeypatch, source, content, status, message):
    reply(monkeypatch, content, status)
    with pytest.raises(SourceError, match=message):
        fetch_postings(source, "example")


def test_no_reply(monkeypatch):
    def get(self, url, timeout):
        raise requests.Timeout

    monkeypatch.setattr(requests.Session, "get", get)
    with pytest.raises(SourceError, match=r"no reply \(Timeout\)"):
        fetch_postings("lever", "example")


def test_certificates_are_verified():
    context = SystemCertificatesAdapter().poolmanager.connection_pool_kw["ssl_context"]
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname
