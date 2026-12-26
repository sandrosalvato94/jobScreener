"""Convert the postings of each source to the common model."""

from collections.abc import Callable, Iterable
from datetime import UTC, date, datetime
from html import unescape
from html.parser import HTMLParser

from jobscreener.companies import Company
from jobscreener.model import Posting, Salary
from jobscreener.searches import Search, place


def html_to_text(html: str) -> str:
    """Return the text of an HTML fragment, with one line for each block."""
    parser = _TextParser()
    parser.feed(html)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.parts).split("\n"))
    return "\n".join(line for line in lines if line and line != "-")


class _TextParser(HTMLParser):
    BLOCKS = frozenset(
        {
            "address",
            "article",
            "blockquote",
            "br",
            "dd",
            "div",
            "dl",
            "dt",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "hr",
            "li",
            "ol",
            "p",
            "pre",
            "section",
            "table",
            "td",
            "th",
            "tr",
            "ul",
        }
    )
    HIDDEN = frozenset({"script", "style"})

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.HIDDEN:
            self.hidden = True
        elif tag in self.BLOCKS:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.HIDDEN:
            self.hidden = False
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            # A line break in the source is only a space.
            self.parts.append(data.replace("\n", " "))


def _from_ashby(item: dict, company: Company) -> Posting:
    places = [item, *(item.get("secondaryLocations") or [])]
    address = (item.get("address") or {}).get("postalAddress") or {}
    return Posting(
        **_origin(company),
        id=_required(item, "id"),
        title=_required(item, "title"),
        url=_required(item, "jobUrl"),
        published=_date(item, "publishedAt"),
        text=html_to_text(item.get("descriptionHtml") or ""),
        locations=_texts(place.get("location") for place in places),
        department=_optional(item.get("department")),
        country=_optional(address.get("addressCountry")),
        contract=_optional(item.get("employmentType")),
        workplace=_optional(item.get("workplaceType")),
        salary=_ashby_salary(item.get("compensation") or {}),
    )


def _ashby_salary(compensation: dict) -> Salary | None:
    # The other components are bonuses and shares.
    for component in compensation.get("summaryComponents") or []:
        if component["compensationType"] == "Salary":
            return _salary(
                component.get("minValue"),
                component.get("maxValue"),
                component.get("currencyCode"),
                component.get("interval"),
            )
    return None


def _from_eures(item: dict, search: Search) -> Posting:
    zones = item.get("locationMap") or {}
    return Posting(
        source=search.source,
        board=search.board,
        id=_required(item, "id"),
        company=_optional((item.get("employer") or {}).get("name")) or "Company not declared",
        title=_required(item, "title"),
        url=f"https://europa.eu/eures/portal/jv-se/jv-details/{_required(item, 'id')}?lang=en",
        published=datetime.fromtimestamp(item["creationDate"] / 1000, tz=UTC).date(),
        text=html_to_text(item.get("description") or ""),
        locations=_texts(
            place(country, zone) for country, codes in zones.items() for zone in codes or [None]
        ),
        country=next(iter(zones), None),
        contract=_optional(item.get("positionOfferingCode")),
    )


def _from_greenhouse(item: dict, company: Company) -> Posting:
    location = _optional((item.get("location") or {}).get("name"))
    departments = [_required(department, "name") for department in item.get("departments") or []]
    return Posting(
        **_origin(company),
        id=str(item["id"]),
        title=_required(item, "title"),
        url=_required(item, "absolute_url"),
        published=_date(item, "first_published"),
        # The HTML is itself escaped inside the JSON.
        text=html_to_text(unescape(item.get("content") or "")),
        locations=(location,) if location else (),
        department=", ".join(departments) or None,
        language=_optional(item.get("language")),
    )


def _from_lever(item: dict, company: Company) -> Posting:
    categories = item.get("categories") or {}
    locations = categories.get("allLocations") or [categories.get("location")]
    workplace = _optional(item.get("workplaceType"))
    return Posting(
        **_origin(company),
        id=_required(item, "id"),
        title=_required(item, "text"),
        url=_required(item, "hostedUrl"),
        published=datetime.fromtimestamp(item["createdAt"] / 1000, tz=UTC).date(),
        text=_lever_text(item),
        locations=_texts(locations),
        department=_optional(categories.get("department")),
        country=_optional(item.get("country")),
        contract=_optional(categories.get("commitment")),
        workplace=None if workplace == "unspecified" else workplace,
        salary=_lever_salary(item.get("salaryRange") or {}),
    )


def _lever_text(item: dict) -> str:
    # The requirements are in the lists, outside the description.
    parts = [item.get("description") or ""]
    for section in item.get("lists") or []:
        parts += [f"<p>{section.get('text') or ''}</p>", section.get("content") or ""]
    parts += [item.get("salaryDescription") or "", item.get("additional") or ""]
    return html_to_text("<br>".join(parts))


def _lever_salary(salary: dict) -> Salary | None:
    return _salary(
        salary.get("min"), salary.get("max"), salary.get("currency"), salary.get("interval")
    )


# Codes of Oracle, written like those of the other sources.
ORACLE_WORKPLACES = {"ORA_ON_SITE": "on-site", "ORA_HYBRID": "hybrid", "ORA_REMOTE": "remote"}


def _from_oracle(reply: dict, company: Company) -> Posting:
    if not reply["items"]:
        raise ValueError("the posting is no longer available")
    item = reply["items"][0]
    host, _, site = company.board.rpartition(".")
    language = _optional(item.get("ContentLocale"))
    portal = f"https://{host}.oraclecloud.com/hcmUI/CandidateExperience/{language or 'en'}"
    parts = ("Description", "Responsibilities", "Qualifications")
    texts = [item.get(f"External{part}Str") or "" for part in parts]
    places = [item.get("PrimaryLocation")]
    places += [place.get("Name") for place in item.get("secondaryLocations") or []]
    workplace = _optional(item.get("WorkplaceTypeCode"))
    return Posting(
        **_origin(company),
        id=_required(item, "Id"),
        title=_required(item, "Title"),
        url=f"{portal}/sites/{site}/job/{_required(item, 'Id')}",
        published=_date(item, "ExternalPostedStartDate"),
        text=html_to_text("<br>".join([*texts, item.get("CorporateDescriptionStr") or ""])),
        locations=_texts(places),
        department=_optional(item.get("Department")),
        language=language,
        country=_optional(item.get("PrimaryLocationCountry")),
        contract=_optional(item.get("ContractType")) or _optional(item.get("JobSchedule")),
        workplace=ORACLE_WORKPLACES.get(workplace, workplace),
    )


def _from_rippling(item: dict, company: Company) -> Posting:
    description = item.get("description") or {}
    return Posting(
        **_origin(company),
        id=_required(item, "uuid"),
        title=_required(item, "name"),
        url=_required(item, "url"),
        published=_date(item, "createdOn"),
        text=html_to_text(f"{description.get('role') or ''}<br>{description.get('company') or ''}"),
        locations=_texts(item.get("workLocations") or []),
        department=_optional((item.get("department") or {}).get("name")),
        contract=_optional((item.get("employmentType") or {}).get("id")),
    )


def _from_teamtailor(item: dict, company: Company) -> Posting:
    details = item["_jobposting"]
    addresses = [place.get("address") or {} for place in details.get("jobLocation") or []]
    fields = ("addressLocality", "addressRegion", "addressCountry")
    is_remote = details.get("jobLocationType") == "TELECOMMUTE"
    return Posting(
        **_origin(company),
        id=_required(item, "id"),
        title=_required(item, "title"),
        url=_required(item, "url"),
        published=_date(item, "date_published"),
        text=html_to_text(item.get("content_html") or ""),
        locations=_texts(_place(address, fields) for address in addresses),
        country=_optional(addresses[0].get("addressCountry")) if addresses else None,
        contract=_optional(details.get("employmentType")),
        workplace="remote" if is_remote else None,
        salary=_teamtailor_salary(details.get("baseSalary") or {}),
    )


def _teamtailor_salary(salary: dict) -> Salary | None:
    value = salary.get("value") or {}
    single = value.get("value")
    return _salary(
        value.get("minValue", single),
        value.get("maxValue", single),
        salary.get("currency"),
        value.get("unitText"),
    )


def _from_workable(item: dict, company: Company) -> Posting:
    places = item.get("locations") or []
    return Posting(
        **_origin(company),
        id=_required(item, "shortcode"),
        title=_required(item, "title"),
        url=_required(item, "url"),
        published=_date(item, "published_on"),
        text=html_to_text(item.get("description") or ""),
        locations=_texts(_place(place, ("city", "region", "country")) for place in places),
        department=_optional(item.get("department")),
        country=_optional(places[0].get("countryCode")) if places else None,
        contract=_optional(item.get("employment_type")),
        # False does not tell if the work is hybrid or on site.
        workplace="remote" if item.get("telecommuting") else None,
    )


def _origin(company: Company) -> dict[str, str]:
    return {"source": company.source, "board": company.board, "company": company.name}


def _required(item: dict, field: str) -> str:
    value = _optional(item[field])
    if value is None:
        raise ValueError(f"'{field}' is empty")
    return value


def _optional(value: str | None) -> str | None:
    """Return the text without the outer spaces, or None if nothing is left."""
    return (value.strip() or None) if value is not None else None


def _date(item: dict, field: str) -> date:
    return datetime.fromisoformat(_required(item, field)).date()


def _texts(values: Iterable[str | None]) -> tuple[str, ...]:
    """Return the texts that are not empty, without repetitions."""
    return tuple(dict.fromkeys(text for text in map(_optional, values) if text))


def _place(address: dict, fields: tuple[str, ...]) -> str:
    return ", ".join(_texts(address.get(field) for field in fields))


def _salary(
    minimum: float | str | None,
    maximum: float | str | None,
    currency: str | None,
    period: str | None,
) -> Salary | None:
    if minimum is None and maximum is None:
        return None
    return Salary(
        minimum=None if minimum is None else float(minimum),
        maximum=None if maximum is None else float(maximum),
        currency=_optional(currency),
        period=_optional(period),
    )


CONVERTERS: dict[str, Callable[[dict, Company | Search], Posting]] = {
    "ashby": _from_ashby,
    "eures": _from_eures,
    "greenhouse": _from_greenhouse,
    "lever": _from_lever,
    "lever-eu": _from_lever,
    "oracle": _from_oracle,
    "rippling": _from_rippling,
    "teamtailor": _from_teamtailor,
    "workable": _from_workable,
}
