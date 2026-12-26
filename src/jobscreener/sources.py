"""Read the public job boards and EURES. This is the only module that uses the network."""

import json
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import requests
from requests.adapters import HTTPAdapter

from jobscreener.problems import Problem

SOURCES = {
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
    "lever": "https://api.lever.co/v0/postings/{board}?mode=json",
    "lever-eu": "https://api.eu.lever.co/v0/postings/{board}?mode=json",
    # The board is the host without the domain, a dot and the site: see _oracle_details().
    "oracle": "https://{board}.oraclecloud.com/hcmRestApi/resources/latest/",
    "rippling": "https://api.rippling.com/platform/api/ats/v1/board/{board}/jobs",
    "teamtailor": "https://{board}.teamtailor.com/jobs.json",
    "workable": "https://apply.workable.com/api/v1/widget/accounts/{board}?details=true",
}
# Field with the postings. The other sources return the list alone.
LIST_FIELDS = {"ashby": "jobs", "greenhouse": "jobs", "teamtailor": "items", "workable": "jobs"}
TIMEOUT = 30  # seconds, to connect and between two parts of the reply
PARALLEL_REQUESTS = 4  # only for the sources that need a request for each posting
ORACLE_PAGE = 100  # postings for each request


# Search service of EURES, the European network of the employment services. It is the one
# used by its site, not a documented interface: the requests are few and slow.
EURES = "https://europa.eu/eures/api/jv-searchengine/public/jv-search/search"
EURES_PAGE = 50  # postings for each request, the most that the site asks for
EURES_PAGES = 2  # for each search, from the best results
EURES_PAUSE = 3  # seconds before each request
EURES_RETRY = 15  # seconds before the only new attempt, when the service is busy


class SourceError(Exception):
    """A source did not return its postings."""


class SystemCertificatesAdapter(HTTPAdapter):
    """Trust also the certificate authorities of the operating system.

    requests knows only its own list. An antivirus that inspects HTTPS signs the
    connections with an authority that it adds to the system.
    """

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, ssl_context=ssl.create_default_context(), **kwargs)


def fetch_postings(source: str, board: str) -> tuple[bytes, int]:
    """Return the original reply of a job board and the number of postings in it."""
    site = ""
    if source == "oracle":
        board, _, site = board.rpartition(".")
    url = SOURCES[source].format(board=board)
    with requests.Session() as session:
        session.mount("https://", SystemCertificatesAdapter())
        if source == "oracle":
            content = _oracle_details(session, url, site)
        else:
            content = _get(session, url)
        if source == "rippling":
            content = _rippling_details(session, url, content)
    postings = _parse(source, content)
    if source == "workable":
        # A posting is repeated for each of its places.
        return content, len({str(entry.get("shortcode")) for entry in postings})
    return content, len(postings)


def search_eures(position: str, country: str) -> tuple[bytes, int, int]:
    """Search a position in a country.

    Return a list with the original replies, the number of postings in it and how many the
    service has. Only the best results are read.
    """
    pages = []
    found = 0
    with requests.Session() as session:
        session.mount("https://", SystemCertificatesAdapter())
        for page in range(1, EURES_PAGES + 1):
            try:
                content = _ask_eures(session, _eures_query(position, country, page))
            except SourceError:
                if pages:
                    break  # the pages already read are good
                raise
            reply = _decode(content)
            try:
                postings, total = eures_page(reply), reply["numberRecords"]
            except (ValueError, KeyError) as error:
                raise SourceError("the reply has no list of postings") from error
            pages.append(content)
            found += len(postings)
            if not postings or found >= total:
                break
    return b"[" + b",\n".join(pages) + b"]", found, total


def _ask_eures(session: requests.Session, query: dict) -> bytes:
    time.sleep(EURES_PAUSE)
    try:
        return _request(session, "POST", EURES, json=query)
    except SourceError:
        # A busy service answers with the status 400, as for a wrong request.
        time.sleep(EURES_RETRY)
        return _request(session, "POST", EURES, json=query)


def eures_page(reply: object) -> list:
    """Return the postings of a page of EURES, or raise a ValueError."""
    postings = reply.get("jvs") if isinstance(reply, dict) else None
    if isinstance(postings, list):
        return postings
    raise ValueError("no list of postings")


def _eures_query(position: str, country: str, page: int) -> dict:
    # The service refuses a request without one of these fields.
    empty = (
        "occupationUris",
        "skillUris",
        "requiredExperienceCodes",
        "positionScheduleCodes",
        "sectorCodes",
        "educationAndQualificationLevelCodes",
        "positionOfferingCodes",
        "euresFlagCodes",
        "otherBenefitsCodes",
        "requiredLanguages",
    )
    return {key: [] for key in empty} | {
        "keywords": [{"keyword": position, "specificSearchCode": "EVERYWHERE"}],
        "locationCodes": [country.lower()],
        "page": page,
        "resultsPerPage": EURES_PAGE,
        "sortSearch": "BEST_MATCH",
        "publicationPeriod": None,
        "minNumberPost": None,
        "requestLanguage": "en",
        "sessionId": "jobscreener",
    }


def posting_list(source: str, reply: object) -> list:
    """Return the postings of a decoded reply, or raise a ValueError."""
    if source in LIST_FIELDS:
        reply = reply.get(LIST_FIELDS[source]) if isinstance(reply, dict) else None
    if isinstance(reply, list):
        return reply
    raise ValueError("no list of postings")


def _get(session: requests.Session, url: str) -> bytes:
    return _request(session, "GET", url)


def _request(session: requests.Session, method: str, url: str, **options: object) -> bytes:
    try:
        response = session.request(method, url, timeout=TIMEOUT, **options)
    except requests.RequestException as error:
        kind = type(error).__name__
        raise SourceError(Problem("no_reply", "no reply ({kind})", kind=kind)) from error

    if response.status_code == 404:
        if method == "GET":
            raise SourceError(Problem("board_not_found", "board not found"))
        raise SourceError(Problem("service_not_found", "service not found"))
    if response.status_code != 200:
        status = response.status_code
        raise SourceError(Problem("http_status", "HTTP status {status}", status=status))
    return response.content


def _decode(content: bytes) -> object:
    try:
        return json.loads(content)
    except ValueError as error:
        raise SourceError("the reply is not valid JSON") from error


def _parse(source: str, content: bytes) -> list:
    reply = _decode(content)
    # The JSON Feed format allows more pages: a partial list must not look complete.
    if source == "teamtailor" and isinstance(reply, dict) and reply.get("next_url"):
        raise SourceError("the list has more pages, which are not supported")
    try:
        return posting_list(source, reply)
    except ValueError as error:
        raise SourceError(f"the reply has {error}") from error


def _oracle_details(session: requests.Session, url: str, site: str) -> bytes:
    """Return a list with the original reply of each posting of an Oracle Recruiting site.

    It is the service used by the site itself, not a documented interface. The list has no
    texts, and an unknown site is not an error: the service returns postings anyway.
    """
    ids: dict[str, None] = {}  # without repetitions, in order
    offset = 0
    while True:
        finder = f"findReqs;siteNumber={site},limit={ORACLE_PAGE},offset={offset}"
        query = f"onlyData=true&expand=requisitionList&finder={finder}"
        reply = _decode(_get(session, f"{url}recruitingCEJobRequisitions?{query}"))
        try:
            result = reply["items"][0]
            total = int(result["TotalJobsCount"])
            page = [str(entry["Id"]) for entry in result["requisitionList"]]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise SourceError("the reply has no list of postings") from error
        ids.update(dict.fromkeys(page))
        offset += len(page)
        if offset >= total:
            break
        if not page:
            # A partial list must not look complete.
            raise SourceError(f"only {offset} of {total} postings were listed")

    query = "onlyData=true&expand=secondaryLocations&finder=ById"
    details = f"{url}recruitingCEJobRequisitionDetails?{query}"
    return _details(
        session,
        {id_: f"{details};Id=%22{quote(id_, safe='')}%22,siteNumber={site}" for id_ in ids},
    )


def _rippling_details(session: requests.Session, url: str, content: bytes) -> bytes:
    """Return a list with the original reply of each posting.

    The board gives only titles and places, with an entry for each place of a posting.
    """
    try:
        ids = list(dict.fromkeys(str(entry["uuid"]) for entry in _parse("rippling", content)))
    except (KeyError, TypeError) as error:
        raise SourceError("a posting has no identifier") from error
    return _details(session, {id_: f"{url}/{quote(id_, safe='')}" for id_ in ids})


def _details(session: requests.Session, urls: dict[str, str]) -> bytes:
    """Return a list with the original replies of the postings, given their addresses."""
    with ThreadPoolExecutor(PARALLEL_REQUESTS) as executor:
        details = list(executor.map(lambda item: _detail(session, *item), urls.items()))
    return b"[" + b",\n".join(details) + b"]"


def _detail(session: requests.Session, posting: str, url: str) -> bytes:
    try:
        return _get(session, url)
    except SourceError as error:
        reason = "not found" if str(error) == "board not found" else error
        raise SourceError(f"posting {posting}: {reason}") from error
