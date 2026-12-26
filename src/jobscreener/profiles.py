"""The profiles of the installation: a directory for each one, and the active one.

A directory of the data is a profile when it holds profile.toml.
"""

import re
from pathlib import Path

from jobscreener.problems import Problem

ACTIVE_FILE = "active.txt"
# Windows does not allow them as names of directories.
_RESERVED = {"con", "prn", "aux", "nul"} | {
    f"{port}{number}" for port in ("com", "lpt") for number in "123456789¹²³"
}
_HELP = "open the notebook profile.ipynb and choose a profile"


def profile_names(data: Path) -> list[str]:
    """Return the names of the profiles, in alphabetical order."""
    names = (file.parent.name for file in data.glob("*/profile.toml"))
    return sorted(names, key=lambda name: (name.casefold(), name))


def new_name(data: Path, name: str) -> str:
    """Return the name for a new profile without the spaces around it, or raise a ValueError."""
    name = name.strip()
    if not re.fullmatch(r"[\w -]+", name):
        text = "write a name with only letters, digits, spaces, '-' and '_'"
        raise ValueError(Problem("name_chars", text))
    if len(name) > 50:
        raise ValueError(Problem("name_long", "write a name of at most 50 characters"))
    if name.casefold() in _RESERVED:
        raise ValueError(
            Problem("name_reserved", "{name!r} is a name reserved by Windows", name=name)
        )
    existing = _find(data, name)
    if existing:
        raise ValueError(
            Problem("name_exists", "the profile {name!r} already exists", name=existing)
        )
    return name


def activate(data: Path, name: str) -> None:
    """Make a profile the active one, used by the notebooks."""
    (data / ACTIVE_FILE).write_text(f"{name}\n", encoding="utf-8", newline="\n")


def active_name(data: Path) -> str | None:
    """Return the name of the active profile, if there is one and it still exists."""
    try:
        name = (data / ACTIVE_FILE).read_text(encoding="utf-8-sig").strip()
    except (FileNotFoundError, UnicodeDecodeError):
        return None
    return _find(data, name)


def active_profile(data: Path) -> Path:
    """Return the directory of the active profile, or raise a ValueError that tells what to do."""
    name = active_name(data)
    if name:
        return data / name
    if (data / ACTIVE_FILE).exists():
        raise ValueError(f"the active profile does not exist any more: {_HELP}")
    raise ValueError(f"no profile is active: {_HELP}")


def _find(data: Path, name: str) -> str | None:
    # Windows does not distinguish upper and lower case, so two such names are the same.
    same = (other for other in profile_names(data) if other.casefold() == name.casefold())
    return next(same, None)
