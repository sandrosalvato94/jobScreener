"""The page of the download, used by a simulated user. No request reaches the network."""

import json
import threading
from datetime import date

import pytest
from app_helpers import click, marked, t, until, use

from jobscreener.app.settings import Settings, write_settings
from jobscreener.companies import write_companies
from jobscreener.problems import Problem
from jobscreener.profile import write_profile
from jobscreener.profiles import activate
from jobscreener.sources import SourceError

TODAY = date.today().isoformat()


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    write_settings(tmp_path / "settings.json", Settings("it", str(folder)))
    return folder


@pytest.fixture
def profile(data):
    """Return the directory of the active profile, with a search and two companies."""
    content = {
        "search": {"positions": ["infermiere"], "countries": ["IT"]},
        "skill": [{"name": "Nursing", "weight": 4, "words": ["infermiere"]}],
    }
    write_profile(data / "Ada" / "profile.toml", content)
    companies = [
        {"name": "One", "source": "lever", "board": "one"},
        {"name": "Missing", "source": "greenhouse", "board": "missing"},
    ]
    write_companies(data / "Ada" / "companies.toml", companies)
    activate(data, "Ada")
    return data / "Ada"


@pytest.fixture
def sources(monkeypatch):
    """Replace the network. Return an event: a search waits for it, when it is cleared."""
    free = threading.Event()
    free.set()

    def search(position, country):
        assert free.wait(10)
        texts = ("un infermiere", "due infermieri", "un infermiere esperto")
        items = [
            {"id": str(number), "title": "Posting", "description": text, "creationDate": 0}
            for number, text in enumerate(texts)
        ]
        page = {"numberRecords": 250, "jvs": [item | {"locationMap": {}} for item in items]}
        return json.dumps([page]).encode(), 3, 250

    def fetch(source, board):
        if board == "missing":
            raise SourceError(Problem("board_not_found", "board not found"))
        return b"[{}]", 1

    monkeypatch.setattr("jobscreener.download.search_eures", search)
    monkeypatch.setattr("jobscreener.download.fetch_postings", fetch)
    return free


def notes(user):
    return [marked(user, "target-note", position).text for position in range(3)]


def test_the_postings_are_downloaded_and_every_result_is_told(profile, sources):
    old = profile / "postings/lever/one/2026-12-25.json"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"[]")

    async def steps(user):
        await user.should_see(t("targets_title", name="Ada"))
        await user.should_see("EURES: infermiere, Italia")
        await user.should_see("One (Lever)")
        assert notes(user) == [
            t("target_never"),
            t("target_last", day="25/12/2026"),
            t("target_never"),
        ]
        click(user, t("download_start"))
        await user.should_see(t("download_done", done=2, failed=1, postings="3 annunci"))
        assert notes(user) == [
            "2 annunci (altri 1 senza queste parole; letti solo i migliori 3 di 250)",
            "1 annuncio",
            t("target_failed", problem=t("problem_board_not_found")),
        ]
        await user.should_not_see(t("download_stop"))
        # The page can be left again.
        click(user, t("home"))
        await user.should_see(t("home_ready"))

    use(profile.parent, steps, page="download")
    files = sorted(path.relative_to(profile).as_posix() for path in profile.rglob("*.json"))
    assert files == [
        f"postings/eures/it-infermiere/{TODAY}.json",
        "postings/lever/one/2026-12-25.json",
        f"postings/lever/one/{TODAY}.json",
    ]


def test_the_download_stops_between_two_of_them(profile, sources):
    sources.clear()

    async def steps(user):
        click(user, t("download_start"))
        await user.should_see(t("download_stop"))
        assert notes(user) == [t("target_running"), t("target_waiting"), t("target_waiting")]
        # The page cannot be left during a download.
        click(user, t("home"))
        await user.should_see(t("download_busy"))
        await user.should_not_see(t("home_ready"))
        click(user, t("download_stop"))
        await user.should_see(t("download_stopping"))
        sources.set()
        await user.should_see(t("download_stopped", done=1, failed=0, left=2, postings="2 annunci"))
        assert notes(user)[1:] == [t("target_never"), t("target_never")]
        # It can start again, and then it is complete.
        click(user, t("download_start"))
        await user.should_see(t("download_done", done=2, failed=1, postings="3 annunci"))

    use(profile.parent, steps, page="download")
    assert not (profile / "postings/greenhouse").exists()


def test_the_page_is_left_again_after_an_unexpected_error(profile, sources, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("unexpected")

    async def steps(user):
        monkeypatch.setattr("jobscreener.app.download_page.download_postings", fail)
        click(user, t("download_start"))
        await until(lambda: notes(user)[0] == t("target_running"))
        click(user, t("home"))
        await user.should_see(t("home_ready"))

    use(profile.parent, steps, page="download")


def test_the_download_needs_a_profile(data):
    async def steps(user):
        await user.should_see(t("download_no_profile"))
        click(user, t("home_profiles"))
        await user.should_see(t("profile_first"))

    use(data, steps, page="download")


def test_a_profile_with_nothing_to_look_for(data):
    content = {"skill": [{"name": "Nursing", "weight": 4, "words": ["infermiere"]}]}
    write_profile(data / "Ada" / "profile.toml", content)
    activate(data, "Ada")

    async def steps(user):
        await user.should_see(t("download_nothing"))
        await user.should_see("Non c'è nulla da cercare")
        await user.should_not_see(t("download_start"))

    use(data, steps, page="download")


def test_the_problems_of_a_file_are_told(profile):
    (profile / "companies.toml").write_text("company = 1\n", encoding="utf-8")

    async def steps(user):
        await user.should_see(t("download_nothing"))
        await user.should_see("companies.toml: le aziende vanno scritte come [[company]]")

    use(profile.parent, steps, page="download")
