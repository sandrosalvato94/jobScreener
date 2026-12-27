"""The page of the brochure, used by a simulated user without a window or a browser."""

import json

import pytest
from app_helpers import click, put, t, until, use

from jobscreener import report
from jobscreener.app.settings import Settings, write_settings
from jobscreener.companies import write_companies
from jobscreener.profile import write_profile
from jobscreener.profiles import activate

DAY = 1798243200000  # 2026-12-26, in milliseconds


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    write_settings(tmp_path / "settings.json", Settings("it", str(folder)))
    return folder


@pytest.fixture
def profile(data):
    """Return the directory of the active profile, which follows a company."""
    content = {"skill": [{"name": "Nursing", "weight": 3, "words": ["infermiere"]}]}
    write_profile(data / "Ada" / "profile.toml", content)
    write_companies(
        data / "Ada" / "companies.toml", [{"name": "One", "source": "lever", "board": "one"}]
    )
    activate(data, "Ada")
    return data / "Ada"


@pytest.fixture
def downloaded(profile):
    """Return the directory of the profile, with a download of three postings."""
    items = [
        {
            "id": str(number),
            "text": f"Infermiere {number}",
            "createdAt": DAY,
            "hostedUrl": f"https://jobs.lever.co/one/{number}",
            "description": "Un infermiere di reparto.",
        }
        for number in range(3)
    ]
    file = profile / "postings/lever/one/2026-12-26.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps(items), encoding="utf-8")
    return profile


@pytest.fixture
def written(monkeypatch):
    """Return the list of the texts written in the brochures."""
    texts = []
    clean = report._clean

    def record(text):
        texts.append(clean(text))
        return texts[-1]

    monkeypatch.setattr(report, "_clean", record)
    return texts


def test_the_brochure_is_written_and_opened(downloaded, written, monkeypatch):
    opened = []
    monkeypatch.setattr("jobscreener.app.parts.open_file", opened.append)
    file = downloaded / "reports" / "2026-12-26-it.pdf"

    async def steps(user):
        await user.should_see(t("reports_none"))
        put(user, "subtitle", "  Infermieri in Italia ")
        click(user, t("report_create"))
        await user.should_see(f"Creata: {file.name}, ")
        await user.should_not_see(t("reports_none"))
        click(user, t("report_open"))
        await until(lambda: opened)

    use(downloaded.parent, steps, page="report")
    assert opened == [file]
    assert file.read_bytes().startswith(b"%PDF-")
    assert "Infermieri in Italia" in written
    assert "Offerta 3 di 3" in written
    assert [path.name for path in file.parent.iterdir()] == [file.name]


def test_the_brochure_in_another_language(downloaded, written):
    async def steps(user):
        put(user, "report-language", "en")
        click(user, t("report_create"))
        await user.should_see("Creata: 2026-12-26-en.pdf, ")
        await user.should_see("2026-12-26-en.pdf")

    use(downloaded.parent, steps, page="report")
    assert "Posting 3 of 3" in written
    assert "Offerta 3 di 3" not in written


def test_a_brochure_that_cannot_be_written(downloaded, monkeypatch):
    def refuse(*args, **kwargs):
        raise PermissionError("the file is open")

    async def steps(user):
        monkeypatch.setattr("jobscreener.app.report_page.write_report", refuse)
        click(user, t("report_create"))
        await user.should_see("Non riesco a scrivere 2026-12-26-it.pdf")
        await user.should_see("the file is open")
        await user.should_see(t("reports_none"))

    use(downloaded.parent, steps, page="report")


def test_a_file_that_cannot_be_opened(downloaded, monkeypatch):
    def refuse(path):
        raise OSError("no program")

    monkeypatch.setattr("jobscreener.app.parts.open_file", refuse)
    reports = downloaded / "reports"
    reports.mkdir()
    (reports / "2026-12-20-it.pdf").write_bytes(b"%PDF-")

    async def steps(user):
        await user.should_see("2026-12-20-it.pdf")
        click(user, t("report_open"))
        await user.should_see(t("report_not_opened", error="no program"))

    use(downloaded.parent, steps, page="report")


def test_nothing_was_downloaded_yet(profile):
    async def steps(user):
        await user.should_see(t("postings_none"))
        await user.should_not_see(t("report_create"))

    use(profile.parent, steps, page="report")


def test_the_brochure_needs_a_profile(data):
    async def steps(user):
        await user.should_see(t("postings_no_profile"))

    use(data, steps, page="report")
