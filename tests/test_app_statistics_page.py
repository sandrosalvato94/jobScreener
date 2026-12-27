"""The page of the statistics, used by a simulated user without a window or a browser."""

import json
import string

import pytest
from app_helpers import click, marked, put, t, use
from nicegui import ui

from jobscreener import charts
from jobscreener.app.settings import Settings, write_settings
from jobscreener.app.texts import LANGUAGES, texts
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
    content = {
        "skill": [
            {"name": "Nursing", "weight": 3, "words": ["infermiere"]},
            {"name": "English", "weight": 1, "words": ["inglese"]},
        ],
        "analytics": {"words": ["turni"]},
    }
    write_profile(data / "Ada" / "profile.toml", content)
    write_companies(
        data / "Ada" / "companies.toml", [{"name": "One", "source": "lever", "board": "one"}]
    )
    activate(data, "Ada")
    return data / "Ada"


def save_download(profile, day, *postings):
    """Save a download of the company, with the id, the title and the text of each posting."""
    items = [
        {
            "id": id_,
            "text": title,
            "createdAt": DAY - 10 * 86400000,
            "hostedUrl": f"https://jobs.lever.co/one/{id_}",
            "description": text,
            "categories": {"location": "Milano"},
            "salaryRange": {"min": 30000, "max": 40000, "currency": "EUR", "interval": "year"},
        }
        for id_, title, text in postings
    ]
    file = profile / f"postings/lever/one/{day}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(items), encoding="utf-8")


def titles(user):
    plots = sorted(user.find(marker="chart").elements, key=lambda element: element.id)
    return [plot.figure["layout"]["title"]["text"] for plot in plots]


def test_the_statistics_of_the_relevant_postings(profile):
    save_download(
        profile,
        "2026-12-26",
        ("a", "Infermiere", "Con inglese e turni."),
        ("b", "Infermiere", "Senza altro."),
        ("c", "Cuoco", "Con inglese."),
    )

    async def steps(user):
        await user.should_see(
            t("statistics_summary", relevant="2 annunci", accepted=3, day="26/12/2026")
        )
        assert titles(user) == [
            "Competenze chieste dai 2 annunci rilevanti",
            "Aziende dei 2 annunci rilevanti",
            "Stipendio annuo in 2 dei 2 annunci rilevanti",
            "Età dei 2 annunci rilevanti al 26/12/2026",
        ]
        assert marked(user, "places").rows == [{"name": "Milano", "count": 2, "share": "100%"}]
        await user.should_see("EUR: mediana 30,000 - 40,000, 2 annunci, di cui letti nel testo: 0.")
        await user.should_see(t("ages_summary", median="10", oldest=10, over_a_year=0))
        put(user, "minimum", 0)
        await user.should_see(
            t("statistics_summary", relevant="3 annunci", accepted=3, day="26/12/2026")
        )
        assert titles(user)[0] == "Competenze chieste dai 3 annunci rilevanti"
        put(user, "minimum", 100)
        await user.should_see(
            t("statistics_summary", relevant="1 annuncio", accepted=3, day="26/12/2026")
        )

    use(profile.parent, steps, page="statistics")


def test_no_posting_is_relevant(profile):
    save_download(profile, "2026-12-26", ("c", "Cuoco", "Niente."))

    async def steps(user):
        await user.should_see(t("statistics_none"))
        await user.should_not_see(kind=ui.plotly)

    use(profile.parent, steps, page="statistics")


def test_the_postings_opened_and_closed(profile):
    save_download(profile, "2026-12-20", ("a", "Infermiere vecchio", ""), ("b", "Infermiere", ""))
    save_download(profile, "2026-12-26", ("b", "Infermiere", ""), ("d", "Infermiere nuovo", ""))

    async def steps(user):
        await user.should_see(t("changes_title"))
        click(user, t("changes_compare"))
        await user.should_see(t("changes_summary", opened=1, closed=1, companies=1))
        await user.should_see(
            t("changes_company", name="One", previous="20/12/2026", last="26/12/2026")
        )
        await user.should_see("Infermiere vecchio")
        link = next(iter(user.find(kind=ui.link, content="Infermiere nuovo").elements))
        assert link.props["href"] == "https://jobs.lever.co/one/d"

    use(profile.parent, steps, page="statistics")


def test_the_changes_need_two_downloads(profile):
    save_download(profile, "2026-12-26", ("a", "Infermiere", ""))

    async def steps(user):
        click(user, t("changes_compare"))
        await user.should_see(t("changes_need_two"))

    use(profile.parent, steps, page="statistics")


def test_nothing_was_downloaded_yet(profile):
    async def steps(user):
        await user.should_see(t("postings_none"))
        click(user, t("download"))
        await user.should_see(t("download_start"))

    use(profile.parent, steps, page="statistics")


def test_the_statistics_need_a_profile(data):
    async def steps(user):
        await user.should_see(t("postings_no_profile"))

    use(data, steps, page="statistics")


def test_the_problems_of_the_files_are_told(profile):
    (profile / "companies.toml").write_text("company = 1\n", encoding="utf-8")

    async def steps(user):
        await user.should_see(t("postings_unreadable"))
        await user.should_see("companies.toml: le aziende vanno scritte")

    use(profile.parent, steps, page="statistics")


def _names(value):
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_of_the_charts_is_in_every_language(language):
    for key, english in charts.TEXTS.items():
        assert _names(texts(language)[f"chart_{key}"]) == _names(english), key
    # English is the same in the app and in the notebooks.
    assert all(
        texts("en")[f"chart_{key}"].split("{")[0] == value.split("{")[0]
        for key, value in charts.TEXTS.items()
    )
