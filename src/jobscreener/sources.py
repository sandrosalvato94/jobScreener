"""Read the public job boards. This is the only module that uses the network."""

import json
import ssl
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter

SOURCES = {
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{board}?mode=json",
    "lever-eu": "https://api.eu.lever.co/v0/postings/{board}?mode=json",
    "rippling": "https://api.rippling.com/platform/api/ats/v1/board/{board}/jobs",
    "teamtailor": "https://{board}.teamtailor.com/jobs.json",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{board}?details=true",
}
# Field with the postings. The other sources return the list alone.
LIST_FIELDS = {"ashby": "jobs", "greenhouse": "jobs", "teamtailor": "items", "workable": "jobs"}
TIMEOUT = 30  # seconds, to connect and between two parts of the reply
PARALLEL_REQUESTS = 4  # only for the sources that need a request for each posting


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
    url = SOURCES[source].format(board=board)
    with requests.Session() as session:
        session.mount("https://", SystemCertificatesAdapter())
        content = _get(session, url)
        if source == "rippling":
            content = _rippling_details(session, url, content)
    postings = _parse(source, content)
    if source == "workable":
        # A posting is repeated for each of its places.
        return content, len({str(entry.get("shortcode")) for entry in postings})
    return content, len(postings)


def posting_list(source: str, reply: object) -> list:
    """Return the postings of a decoded reply, or raise a ValueError."""
    if source in LIST_FIELDS:
        reply = reply.get(LIST_FIELDS[source]) if isinstance(reply, dict) else None
    if isinstance(reply, list):
        return reply
    raise ValueError("no list of postings")


def _get(session: requests.Session, url: str) -> bytes:
    try:
        response = session.get(url, timeout=TIMEOUT)
    except requests.RequestException as error:
        raise SourceError(f"no reply ({type(error).__name__})") from error

    if response.status_code == 404:
        raise SourceError("board not found")
    if response.status_code != 200:
        raise SourceError(f"HTTP status {response.status_code}")
    return response.content


def _parse(source: str, content: bytes) -> list:
    try:
        reply = json.loads(content)
    except ValueError as error:
        raise SourceError("the reply is not valid JSON") from error
    # The JSON Feed format allows more pages: a partial list must not look complete.
    if source == "teamtailor" and isinstance(reply, dict) and reply.get("next_url"):
        raise SourceError("the list has more pages, which are not supported")
    try:
        return posting_list(source, reply)
    except ValueError as error:
        raise SourceError(f"the reply has {error}") from error


def _rippling_details(session: requests.Session, url: str, content: bytes) -> bytes:
    """Return a list with the original reply of each posting.

    The board gives only titles and places, with an entry for each place of a posting.
    """
    try:
        ids = list(dict.fromkeys(str(entry["uuid"]) for entry in _parse("rippling", content)))
    except (KeyError, TypeError) as error:
        raise SourceError("a posting has no identifier") from error
    with ThreadPoolExecutor(PARALLEL_REQUESTS) as executor:
        details = list(executor.map(lambda id_: _rippling_detail(session, url, id_), ids))
    return b"[" + b",\n".join(details) + b"]"


def _rippling_detail(session: requests.Session, url: str, posting: str) -> bytes:
    try:
        return _get(session, f"{url}/{quote(posting, safe='')}")
    except SourceError as error:
        reason = "not found" if str(error) == "board not found" else error
        raise SourceError(f"posting {posting}: {reason}") from error
