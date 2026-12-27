"""The postings of a profile compared with it, kept until one of its files changes."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jobscreener.analytics import last_day
from jobscreener.companies import Company
from jobscreener.matching import Match, Rejection, select_postings
from jobscreener.postings import read_postings
from jobscreener.profile import Profile, read_profile
from jobscreener.searches import Search
from jobscreener.targets import read_targets

# The last selection, with the directory of its profile and the state of its files. Reading
# thousands of postings takes many seconds, and every page that shows them needs the same.
_last: dict[Path, tuple[tuple, "Selection"]] = {}


@dataclass(frozen=True)
class Selection:
    """The last downloads of a profile: the postings accepted, from the best, and the others."""

    profile: Profile
    targets: list[Search | Company]
    matches: list[Match]
    rejections: list[Rejection]
    never: int  # searches and companies never downloaded
    day: date | None  # of the most recent download


def select(directory: Path) -> Selection:
    """Read the last downloads of a profile and compare them with it.

    The result is read again only when the profile, the companies or a download changed. A
    ValueError, a PostingsError or an OSError tells why the files cannot be read.
    """
    state = _state(directory)
    if directory in _last and _last[directory][0] == state:
        return _last[directory][1]
    profile = read_profile(directory / "profile.toml")
    targets = read_targets(directory)
    postings, missing = read_postings(targets, directory / "postings")
    matches, rejections = select_postings(postings, profile)
    day = last_day(targets, directory / "postings")
    selection = Selection(profile, targets, matches, rejections, len(missing), day)
    # Only one is kept: the postings of a profile can be many.
    _last.clear()
    _last[directory] = (state, selection)
    return selection


def _state(directory: Path) -> tuple:
    """Return what tells if the files of a profile changed: their names, times and sizes."""
    files = [directory / "profile.toml", directory / "companies.toml"]
    files += sorted((directory / "postings").glob("*/*/*.json"))
    state = []
    for file in files:
        try:
            status = file.stat()
        except OSError:
            continue
        state.append((str(file), status.st_mtime_ns, status.st_size))
    return tuple(state)
