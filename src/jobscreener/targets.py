"""What to download and read: the searches of the profile and the companies to follow."""

from pathlib import Path

from jobscreener.companies import Company, read_companies
from jobscreener.problems import Problem
from jobscreener.profile import read_profile
from jobscreener.searches import Search


def read_targets(directory: Path) -> list[Search | Company]:
    """Read them from profile.toml and companies.toml, when they exist.

    A ValueError tells the problems of the files, or that there is nothing to look for.
    """
    targets = []
    if (directory / "profile.toml").exists():
        profile = read_profile(directory / "profile.toml")
        targets += [
            Search(position, country)
            for position in profile.positions
            for country in profile.countries
        ]
    if (directory / "companies.toml").exists():
        targets += read_companies(directory / "companies.toml")
    if not targets:
        raise ValueError(
            Problem(
                "nothing_to_look_for",
                "nothing to look for: write a position and a country in the profile, "
                "or the companies to follow in companies.toml",
            )
        )
    return targets
