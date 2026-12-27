import string
from datetime import date, timedelta

import pytest

from jobscreener import report, report_texts
from jobscreener.companies import Company
from jobscreener.matching import select_postings
from jobscreener.model import Posting, Salary
from jobscreener.profile import Profile, Skill
from jobscreener.searches import Search

DAY = date(2026, 12, 26)
PROFILE = Profile(skills=(Skill("Editing", 3, ("editing",)), Skill("Layout", 1, ("layout",))))


def posting(**fields):
    values = {
        "source": "lever",
        "board": "one",
        "id": "1",
        "company": "One",
        "title": "Editor",
        "url": "https://example.com/1",
        "published": DAY,
        "text": "The editing of books.",
    }
    return Posting(**values | fields)


def matches(*postings, profile=PROFILE):
    return select_postings(postings, profile)[0]


def numbered(count, **fields):
    return [posting(title=f"Editor {position}", **fields) for position in range(count)]


@pytest.fixture
def written(monkeypatch):
    """Return the list of the texts written in the report."""
    texts = []
    clean = report._clean

    def record(text):
        texts.append(clean(text))
        return texts[-1]

    monkeypatch.setattr(report, "_clean", record)
    return texts


def write(tmp_path, found, *, profile=PROFILE, targets=(), rejected=0, subtitle=""):
    path = tmp_path / "reports" / "report.pdf"
    pages = report.write_report(path, found, rejected, profile, targets, DAY, subtitle)
    content = path.read_bytes()
    assert content.startswith(b"%PDF-")
    assert content.count(b"/Type /Page\n") == pages
    assert [file.name for file in path.parent.iterdir()] == ["report.pdf"]
    return pages, content


def test_the_pages(tmp_path, written):
    # Cover, numbers, five best, two of cards, market, three of texts, method.
    pages, content = write(tmp_path, matches(*numbered(12)), subtitle="Publishing & more")
    assert pages == 14
    assert "Publishing & more" in written
    assert "Offerta 5 di 5" in written
    assert "26 dicembre 2026" in written
    assert b"(https://example.com/1)" in content


def test_without_postings(tmp_path, written):
    pages, _ = write(tmp_path, [], rejected=3)
    assert pages == 3
    assert any("Annunci scartati dai filtri: 3." in text for text in written)


def test_postings_without_skills_are_only_counted(tmp_path, written):
    pages, _ = write(tmp_path, matches(posting(text="Sales."), posting()))
    assert pages == 6
    assert "offerta ha almeno una competenza del profilo" in written
    assert any("Annunci senza nessuna competenza del profilo: 1." in text for text in written)


def test_the_cards_have_a_limit(tmp_path, written):
    pages, _ = write(tmp_path, matches(*numbered(report.BEST + report.OTHERS + 7)))
    assert pages == 2 + 5 + 4 + 1 + 3 + 1
    assert "Tocca una scheda per aprire l'annuncio. Altre 7 non sono mostrate" in written


def test_the_cover_has_room_for_every_posting(tmp_path):
    pages, _ = write(tmp_path, matches(*numbered(230, text="")))
    assert pages == 4


def test_repeated_postings_are_left_out():
    found = matches(
        posting(id="1", text="The  editing\nof books."),
        posting(id="2"),
        posting(id="3", locations=("Milan",)),
        posting(id="4", text="", url="https://example.com/4"),
        posting(id="5", text="", url="https://example.com/5"),
    )
    assert [match.posting.id for match in report.distinct(found)] == ["1", "3", "4", "5"]


def test_long_values_fit(tmp_path, written):
    skills = tuple(
        Skill(f"A skill with a very long name, number {n}", n + 1, ("editing",)) for n in range(30)
    )
    profile = Profile(skills=(*skills, Skill("Missing", 1, ("absent",))))
    item = posting(
        title="Title " * 80,
        company="Company " * 40,
        contract="Contract " * 30,
        locations=("City " * 40,),
        text="\n".join(["The editing of books. " * 20] * 40),
    )
    companies = [Company("Name " * 20, "lever", str(number)) for number in range(60)]
    pages, _ = write(
        tmp_path, matches(*[item] * 2, profile=profile), profile=profile, targets=companies
    )
    assert pages > 6
    assert any(text.startswith("+") for text in written)
    assert "e altre 21 con un peso minore o uguale" in written


def test_a_text_slightly_longer_than_a_column_becomes_smaller(tmp_path):
    pages, _ = write(tmp_path, matches(posting(text="The editing of the books. " * 125)))
    assert pages == 6


def test_a_posting_without_text(tmp_path, written):
    write(tmp_path, matches(posting(title="Editing", text="")))
    assert "Il testo non è disponibile." in written


def test_only_web_addresses_become_links(tmp_path):
    _, content = write(tmp_path, matches(posting(url="file:///C:/Windows/system.ini")))
    assert b"system.ini" not in content


def test_the_text_is_not_read_as_markup(tmp_path, written):
    write(tmp_path, matches(posting(title="<b>R&D</b> 🚀", text="</para> <a> editing & <i>")))
    assert "<b>R&D</b> " in written  # without the emoji, which the font does not have


def test_the_notes(tmp_path, written):
    targets = [Search("editor", "IT"), Search("editor", "FR"), Company("One", "lever", "one")]
    write(tmp_path, [], targets=targets)
    assert any(text.startswith("editor. Paesi: Italy, France.") for text in written)
    assert "One" in written
    assert "EURES, European Labour Authority" in written


def test_quotes():
    text = "Before " * 20 + "the <Editing> of books " + "after " * 20
    (match,) = matches(posting(title="Layout", text=text))
    ((name, quote),) = report._quotes(match, PROFILE)  # the layout is only in the title
    assert name == "Editing"
    assert quote.startswith("…\u00a0Before ")
    assert quote.endswith("after\u00a0…")
    assert '&lt;<font name="Lato-Bold" color="0x1436e0">Editing</font>&gt; of books' in quote

    (match,) = matches(posting(text="editing"))
    ((_, quote),) = report._quotes(match, PROFILE)
    assert quote == '<font name="Lato-Bold" color="0x1436e0">editing</font>'


@pytest.mark.parametrize(
    ("source", "title", "expected"),
    [
        ("eures", "segretario/segretaria", "Segretario"),
        ("eures", "addette/i vendita", "Addette/i vendita"),
        ("eures", "barista", "Barista"),
        ("lever", "HW/SW", "HW/SW"),
    ],
)
def test_titles(source, title, expected):
    assert report._title(posting(source=source, title=title)) == expected


@pytest.mark.parametrize(
    ("locations", "expected"),
    [
        ((), "Sede non indicata"),
        (("Italy", " , IT"), "Sede non indicata"),
        (("MILANO, LOMBARDIA, Italy",), "Milano"),
        (("Italy", "Rome, Italy", "Paris"), "Rome e altre 1"),
    ],
)
def test_places(locations, expected):
    assert report._place(posting(locations=locations)) == expected


@pytest.mark.parametrize(
    ("salary", "expected"),
    [
        (None, "non dichiarato"),
        (Salary(25000, 28000, "EUR", "year"), "25.000-28.000 EUR l'anno"),
        (Salary(25000, 25000, "EUR", "YEAR"), "25.000 EUR l'anno"),
        (Salary(None, 2000, "EUR", "MONTH"), "fino a 2.000 EUR MONTH"),
        (Salary(20, None, None, None), "da 20"),
    ],
)
def test_salaries(salary, expected):
    assert report._salary(salary) == expected


def test_yearly_salaries_of_the_most_common_currency():
    values = [
        Salary(20000, 30000, "EUR", "year"),
        Salary(None, 40000, "EUR", "year"),
        Salary(90000, None, "USD", "year"),
        Salary(2000, 2000, "EUR", "month"),
        None,
    ]
    postings = [posting(salary=salary) for salary in values]
    assert report._yearly_salaries(postings) == ("EUR", [25000, 40000])
    assert report._yearly_salaries([]) == (None, [])
    unknown = [posting(salary=Salary(1, 1, None, "year"))]
    assert report._yearly_salaries(unknown) == ("valuta non dichiarata", [1])


def test_bands():
    assert report._bands([]) == []
    assert report._bands([25000]) == [("25-26", 1)]
    assert report._bands([20000, 24999, 25000, 45000]) == [
        ("20-25", 2),
        ("25-30", 1),
        ("30-35", 0),
        ("35-40", 0),
        ("40-45", 0),
        ("45-50", 1),
    ]
    # A single very high value does not squeeze the others.
    rows = report._bands([20000 + 1000 * n for n in range(19)] + [400000])
    assert rows[-1] == ("35+", 5)
    assert sum(count for _, count in rows) == 20


def test_months():
    days = [DAY, DAY - timedelta(days=30), DAY - timedelta(days=400)]
    rows = report._months([posting(published=day) for day in days], date(2026, 12, 26))
    assert rows == [("lug", 0), ("ago", 0), ("set", 0), ("ott", 0), ("nov", 1), ("dic", 1)]
    names = [name for name, _ in report._months([], date(2027, 2, 1))]
    assert names == ["set", "ott", "nov", "dic", "gen", "feb"]


def test_contracts():
    names = ["Full-time", "Full-Time", "Full-time", None, "a", "a", "b", "c"]
    rows = report._contracts([posting(contract=name) for name in names])
    assert rows == [("Full-time", 3), ("a", 2), ("non dichiarato", 1), ("altri", 2)]
    assert report._contracts([posting()]) == [("non dichiarato", 1)]


def test_a_paragraph_in_a_space_too_low_ends(tmp_path):
    report._register_fonts()
    canvas = report.Canvas(str(tmp_path / "test.pdf"))
    brochure = report._Brochure(canvas, None)
    assert brochure._paragraph("Some words", 0, 100, 50, height=1) < 100


def test_the_report_in_english(tmp_path, written):
    path = tmp_path / "report.pdf"
    found = matches(*numbered(12, salary=Salary(30000, None, "EUR", "year")))
    targets = [Search("editor", "IT")]
    assert report.write_report(path, found, 0, PROFILE, targets, DAY, language="en") == 14
    assert "Posting 5 of 5" in written
    assert "26 December 2026" in written
    assert "from 30,000 EUR a year" in written
    assert any(text.startswith("editor. Countries: Italy.") for text in written)
    assert not {"Offerta 5 di 5", "In numeri", "26 dicembre 2026"} & set(written)


def test_an_unknown_language_writes_nothing(tmp_path):
    path = tmp_path / "reports" / "report.pdf"
    with pytest.raises(KeyError):
        report.write_report(path, [], 0, PROFILE, [], DAY, language="fr")
    assert not path.parent.exists()


def _names(value):
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


def test_every_language_of_the_report_has_the_same_texts():
    italian = report_texts.TEXTS["it"]
    for language, texts in report_texts.TEXTS.items():
        assert texts.keys() == italian.keys(), language
        for key, text in texts.items():
            assert text.strip(), key
            assert _names(text) == _names(italian[key]), key
        assert len(texts["cover_title"].split("|")) == 3
        assert len(report_texts.MONTHS[language]) == 12
    assert report_texts.MONTHS.keys() == report_texts.TEXTS.keys()
