"""The page of the postings, used by a simulated user without a window or a browser."""

import json

import pytest
from app_helpers import click, put, t, use
from nicegui import ui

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
    """Return the directory of the active profile, with a search and nothing downloaded."""
    content = {
        "search": {"positions": ["infermiere"], "countries": ["IT"]},
        "skill": [
            {"name": "Nursing", "weight": 3, "words": ["infermiere"]},
            {"name": "English", "weight": 1, "words": ["inglese"]},
        ],
        "accept": {"contracts": ["permanent"]},
        "exclude": {"title_words": ["stage"]},
    }
    write_profile(data / "Ada" / "profile.toml", content)
    activate(data, "Ada")
    return data / "Ada"


def save_search(profile, *postings):
    """Save a download of EURES, with the title, the text and the contract of each posting."""
    items = [
        {
            "id": str(number),
            "title": title,
            "description": text,
            "creationDate": DAY,
            "locationMap": {"IT": ["ITC4C"]},
            "employer": {"name": f"Company {number}"},
            "positionOfferingCode": contract,
        }
        for number, (title, text, contract) in enumerate(postings)
    ]
    file = profile / "postings/eures/it-infermiere/2026-12-26.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps([{"numberRecords": len(items), "jvs": items}]), encoding="utf-8")


def scores(user):
    """Return the scores of the postings shown, in the order of the page."""
    cards = sorted(user.find(marker="posting").elements, key=lambda element: element.id)
    labels = (next(e for e in card.descendants() if isinstance(e, ui.label)) for card in cards)
    return [int(label.text) for label in labels]


def test_the_best_postings_are_shown_with_their_reasons(profile):
    save_search(
        profile,
        ("Infermiere", "Solo italiano.", "permanent"),
        ("Infermiere esperto", "Serve l'inglese.", None),
        ("Stage infermiere", "Con inglese.", "permanent"),
        ("Infermiere a termine", "Sei mesi.", "temporary"),
        ("Cuoco", "Nessuna delle parole.", "permanent"),
    )

    async def steps(user):
        await user.should_see(
            t(
                "postings_summary",
                total="4 annunci",
                accepted=2,
                rejected=2,
                day="26/12/2026",
            )
        )
        assert scores(user) == [100, 75]
        await user.should_see("Infermiere esperto")
        await user.should_see("Company 1 · Milano, Lombardia, Italy · 26/12/2026")
        await user.should_see(t("posting_undeclared", fields="contratto"))
        await user.should_see(t("posting_eures"))
        await user.should_see("Serve l'inglese.")
        await user.should_see("«stage» nel titolo: 1")
        await user.should_see("contratto non tra quelli accettati: 1")
        await user.should_see(t("postings_count", count="2 annunci"))
        link = next(iter(user.find(kind=ui.link, content="Infermiere esperto").elements))
        assert link.props["href"] == "https://europa.eu/eures/portal/jv-se/jv-details/1?lang=en"
        assert link.props["target"] == "_blank"

    use(profile.parent, steps, page="postings")


def test_the_postings_are_filtered_and_shown_a_few_at_a_time(profile):
    save_search(
        profile,
        *(("Infermiere", f"Annuncio {number}.", "permanent") for number in range(24)),
        ("Infermiere capo", "Con inglese.", "permanent"),
    )

    async def steps(user):
        await user.should_see(t("postings_count", count="25 annunci"))
        assert len(scores(user)) == 20
        click(user, t("postings_more"))
        await user.should_not_see(t("postings_more"))
        assert scores(user) == [100] + [75] * 24
        put(user, "minimum", 80)
        await user.should_see(t("postings_count", count="1 annuncio"))
        assert scores(user) == [100]
        put(user, "minimum", 0)
        put(user, "words", " COMPANY 17 ")
        await user.should_see(t("postings_count", count="1 annuncio"))
        put(user, "words", "milano capo")
        await user.should_see("Infermiere capo")
        assert scores(user) == [100]
        put(user, "words", "torino")
        await user.should_see(t("postings_count", count="0 annunci"))
        put(user, "words", None)
        await user.should_see(t("postings_count", count="25 annunci"))
        assert len(scores(user)) == 20

    use(profile.parent, steps, page="postings")


def test_only_a_web_address_becomes_a_link(profile):
    posting = {
        "id": "1",
        "text": "Infermiere",
        "createdAt": DAY,
        "hostedUrl": "javascript:alert(1)",
        "description": "Con <b>inglese</b>.",
        "salaryRange": {
            "min": 30000,
            "max": 40000,
            "currency": "EUR",
            "interval": "per-year-salary",
        },
    }
    file = profile / "postings/lever/one/2026-12-26.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps([posting]), encoding="utf-8")
    write_companies(
        profile / "companies.toml", [{"name": "One", "source": "lever", "board": "one"}]
    )

    async def steps(user):
        await user.should_see(t("postings_never", count=1))
        await user.should_see("Infermiere")
        await user.should_see("Con inglese.")
        await user.should_see("Stipendio: 30,000 - 40,000 EUR, per-year-salary.")
        await user.should_see(t("posting_no_place"))
        await user.should_not_see(t("posting_eures"))
        await user.should_not_see(kind=ui.link)

    use(profile.parent, steps, page="postings")


def test_nothing_was_downloaded_yet(profile):
    async def steps(user):
        await user.should_see(t("postings_none"))
        click(user, t("download"))
        await user.should_see(t("download_start"))

    use(profile.parent, steps, page="postings")


def test_the_postings_need_a_profile(data):
    async def steps(user):
        await user.should_see(t("postings_no_profile"))

    use(data, steps, page="postings")


@pytest.mark.parametrize(
    ("file", "content", "problem"),
    [
        ("companies.toml", "company = 1\n", "companies.toml: le aziende vanno scritte"),
        ("postings/eures/it-infermiere/2026-12-26.json", "{", "not a valid download"),
    ],
)
def test_the_problems_of_the_files_are_told(profile, file, content, problem):
    (profile / file).parent.mkdir(parents=True, exist_ok=True)
    (profile / file).write_text(content, encoding="utf-8")

    async def steps(user):
        await user.should_see(t("postings_unreadable"))
        await user.should_see(problem)

    use(profile.parent, steps, page="postings")
