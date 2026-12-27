"""Start the desktop app from the executable made by PyInstaller.

With --self-test the executable only checks that it has every file it needs, and ends.
"""

import multiprocessing
import sys
import tempfile
from datetime import date
from pathlib import Path


def _write_log() -> None:
    """Write in a file what the app prints: a program with a window has no console."""
    from jobscreener.app.settings import settings_file

    path = settings_file().with_name("app.log")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > 1_000_000:
        path.unlink()
    # The process of the window writes in the same file, so nothing is deleted at each start.
    sys.stdout = sys.stderr = path.open("a", encoding="utf-8", buffering=1)


def _self_test() -> None:
    """Use the files that PyInstaller could leave out: texts, zones, fonts and charts."""
    from jobscreener import charts
    from jobscreener.app.texts import LANGUAGES, text
    from jobscreener.app.window import show_window
    from jobscreener.profile import Profile, Skill
    from jobscreener.report import write_report
    from jobscreener.searches import place

    profile = Profile(skills=(Skill("Skill", 1, ("skill",)),))
    checks = {
        "pages": callable(show_window),
        "texts": all(text(language, "welcome") for language in LANGUAGES),
        "zones": place("IT", "ITC4C") != "Italy",
        "charts": bool(charts.companies([]).to_plotly_json()),
    }
    with tempfile.TemporaryDirectory() as folder:
        for language in LANGUAGES:
            file = Path(folder) / f"{language}.pdf"
            pages = write_report(file, [], 0, profile, [], date.today(), language=language)
            checks[f"report in {language}"] = pages > 0 and file.stat().st_size > 0
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise RuntimeError(f"self test failed: {', '.join(failed)}")
    print("self test passed")


if __name__ == "__main__":
    if sys.stdout is None:
        _write_log()
    # The window is another process of the same executable, which starts from here.
    multiprocessing.freeze_support()
    if "--self-test" in sys.argv[1:]:
        _self_test()
    else:
        from jobscreener.app.__main__ import main

        main()
