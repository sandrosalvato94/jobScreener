"""Searches by position on EURES, the European network of the employment services."""

import csv
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from urllib.parse import quote

from jobscreener.words import contains

# Countries of the network, with the codes that it uses: Greece is EL.
COUNTRIES = {
    "AT": "Austria",
    "BE": "Belgium",
    "BG": "Bulgaria",
    "CH": "Switzerland",
    "CY": "Cyprus",
    "CZ": "Czechia",
    "DE": "Germany",
    "DK": "Denmark",
    "EE": "Estonia",
    "EL": "Greece",
    "ES": "Spain",
    "FI": "Finland",
    "FR": "France",
    "HR": "Croatia",
    "HU": "Hungary",
    "IE": "Ireland",
    "IS": "Iceland",
    "IT": "Italy",
    "LI": "Liechtenstein",
    "LT": "Lithuania",
    "LU": "Luxembourg",
    "LV": "Latvia",
    "MT": "Malta",
    "NL": "Netherlands",
    "NO": "Norway",
    "PL": "Poland",
    "PT": "Portugal",
    "RO": "Romania",
    "SE": "Sweden",
    "SI": "Slovenia",
    "SK": "Slovakia",
}


@dataclass(frozen=True)
class Search:
    """A position to search in a country. It is saved and read like a company."""

    position: str
    country: str

    source = "eures"

    @property
    def name(self) -> str:
        """Name to show."""
        return f"EURES, {self.position}, {COUNTRIES[self.country]}"

    @property
    def board(self) -> str:
        """Name of the directory: "C++" and "C" must have different ones."""
        position = quote(self.position.casefold(), safe="").replace(".", "%2E")
        return f"{self.country.lower()}-{position}"

    def is_in(self, text: str) -> bool:
        """Tell if a text has every word of the position: the service returns others too."""
        return all(contains(text, word) for word in self.position.split())


def place(country: str, zone: str | None) -> str:
    """Return the name of a place, for example "Milano, Lombardia, Italy"."""
    codes = (zone, zone[:4]) if zone else ()
    names = [_zones()[code] for code in codes if code in _zones()]
    return ", ".join(dict.fromkeys([*names, COUNTRIES.get(country, country)]))


@cache
def _zones() -> dict[str, str]:
    # Names of the statistical zones of Eurostat (NUTS), of the versions 2021 and 2024.
    text = (files("jobscreener") / "zones.csv").read_text(encoding="utf-8")
    return {row["code"]: row["name"] for row in csv.DictReader(text.splitlines())}
