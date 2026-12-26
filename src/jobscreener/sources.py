"""Read the public job boards. This is the only module that uses the network."""

import json
import ssl

import requests
from requests.adapters import HTTPAdapter

SOURCES = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{board}?mode=json",
    "lever-eu": "https://api.eu.lever.co/v0/postings/{board}?mode=json",
}
TIMEOUT = 30  # seconds, to connect and between two parts of the reply


class SourceError(Exception):
    """A job board did not return its postings."""


class SystemCertificatesAdapter(HTTPAdapter):
    """Trust also the certificate authorities of the operating system.

    requests knows only its own list. An antivirus that inspects HTTPS signs the
    connections with an authority that it adds to the system.
    """

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, ssl_context=ssl.create_default_context(), **kwargs)


def fetch_postings(source: str, board: str) -> tuple[bytes, int]:
    """Return the original reply of a job board and the number of postings in it."""
    try:
        with requests.Session() as session:
            session.mount("https://", SystemCertificatesAdapter())
            response = session.get(SOURCES[source].format(board=board), timeout=TIMEOUT)
    except requests.RequestException as error:
        raise SourceError(f"no reply ({type(error).__name__})") from error

    if response.status_code == 404:
        raise SourceError("board not found")
    if response.status_code != 200:
        raise SourceError(f"HTTP status {response.status_code}")
    return response.content, _count_postings(source, response.content)


def _count_postings(source: str, content: bytes) -> int:
    try:
        reply = json.loads(content)
    except ValueError as error:
        raise SourceError("the reply is not valid JSON") from error

    # Greenhouse returns an object with the list of the postings, Lever the list alone.
    if source == "greenhouse":
        reply = reply.get("jobs") if isinstance(reply, dict) else None
    if not isinstance(reply, list):
        raise SourceError("the reply has no list of postings")
    return len(reply)
