"""Check the folder chosen for the data."""

import os
from pathlib import Path
from uuid import uuid4

from jobscreener.profiles import profile_names

ONEDRIVE_VARIABLES = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")


class FolderError(Exception):
    """A folder cannot hold the data. The argument is the key of the text that tells why."""


def default_folder() -> Path:
    """Return the proposed folder: easy to find, and usually outside OneDrive."""
    return Path.home() / "jobScreener"


def is_available(folder: Path) -> bool:
    """Tell if a folder already chosen is still there."""
    try:
        return folder.is_dir()
    except (OSError, ValueError):
        return False


def prepare(written: str, *, create: bool = True) -> Path:
    """Return the folder written by the user, ready to be used, or raise a FolderError.

    Only the last folder of the path is created: a missing one before it is more often a
    typing error.
    """
    folder = Path(written.strip())
    if not folder.is_absolute():
        raise FolderError("folder_not_absolute")
    try:
        if not folder.exists():
            if not create:
                raise FolderError("folder_missing")
            if not folder.parent.is_dir():
                raise FolderError("folder_parent_missing")
            folder.mkdir()
        elif not folder.is_dir():
            raise FolderError("folder_is_file")
        # On Windows only a real attempt tells if a folder can be written.
        attempt = folder / f".jobscreener-{uuid4().hex}"
        attempt.touch(exist_ok=False)
        attempt.unlink()
    except (OSError, ValueError) as error:
        raise FolderError("folder_not_writable") from error
    return folder


def is_synchronized(written: str) -> bool:
    """Tell if a folder is inside OneDrive, which would copy the data online."""
    folder = Path(written.strip())
    roots = (os.environ.get(name) for name in ONEDRIVE_VARIABLES)
    return any(folder.is_relative_to(root) for root in roots if root)


def profiles_in(written: str) -> list[str]:
    """Return the names of the profiles already in a folder, if there are any."""
    folder = Path(written.strip())
    try:
        return profile_names(folder) if folder.is_absolute() else []
    except (OSError, ValueError):
        return []
