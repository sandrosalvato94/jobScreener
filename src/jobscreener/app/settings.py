"""Choices of the user about the app: the language and the folder of the data."""

import json
import locale
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

from jobscreener.app.texts import LANGUAGES


@dataclass(frozen=True)
class Settings:
    """Content of the file of the settings."""

    language: str
    data: str  # absolute path

    @property
    def folder(self) -> Path:
        """Folder of the data."""
        return Path(self.data)


def settings_file() -> Path:
    """Return the path of the file, which is always in the same place for each user."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(base) / "jobScreener" / "settings.json"


def read_settings(path: Path) -> Settings | None:
    """Return the settings, or None when they are missing or damaged: they are asked again."""
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
        settings = Settings(content["language"], content["data"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    is_valid = isinstance(settings.data, str) and settings.language in list(LANGUAGES)
    return settings if is_valid and settings.data else None


def write_settings(path: Path, settings: Settings) -> None:
    """Write the settings. An interrupted write does not damage the file already there."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    content = json.dumps(asdict(settings), ensure_ascii=False, indent=2)
    temporary.write_text(f"{content}\n", encoding="utf-8", newline="\n")
    temporary.replace(path)


def system_language() -> str:
    """Return the language of the system, or English when the app does not have it."""
    if sys.platform == "win32":
        import ctypes

        number = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        code = locale.windows_locale.get(number, "")
    else:
        code = os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    return code[:2] if code[:2] in LANGUAGES else "en"
