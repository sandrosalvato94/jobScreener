import pytest

from jobscreener.model import Salary
from jobscreener.salaries import describe, salary_from_text


@pytest.mark.parametrize(
    ("text", "minimum", "maximum", "currency"),
    [
        ("Range di RAL: 45000- 60000€", 45000, 60000, "EUR"),
        ("RAL: 25.000€ - 35.000€;", 25000, 35000, "EUR"),
        ("(RAL): indicativamente tra i 30.000€ e i 35.000€, definita", 30000, 35000, "EUR"),
        ("RAL 30-35k", 30000, 35000, "EUR"),
        ("RAL: €22.414 lordi annui (13 mensilità)", 22414, 22414, "EUR"),
        ("RAL a partire da 38.000€.", 38000, None, "EUR"),
        ("RAL fino a 40.000,00 €", None, 40000, "EUR"),
        ("annual gross salary (RAL) between €55,000 to €85,000 based", 55000, 85000, "EUR"),
        ("The salary range shown (€65–75k gross/year) is", 65000, 75000, "EUR"),
        ("Salary: €75,000 – €85,000 gross per year", 75000, 85000, "EUR"),
        ("Salary: £64,000 to £99,000 (DOE) + Bonus", 64000, 99000, "GBP"),
        ("Salary:\n£45k Basic", 45000, 45000, "GBP"),
        ("Salary: £52.5k", 52500, 52500, "GBP"),
        ("Salary Range: PLN 260,400 - 352,200 PLN", 260400, 352200, "PLN"),
        ("Estimated Annual Pay Range\n€130.000—€156.000 EUR", 130000, 156000, "EUR"),
        ("Salary: 70 000 EUR. Our salary is 70 000 EUR.", 70000, 70000, "EUR"),
    ],
)
def test_reads_the_salary(text, minimum, maximum, currency):
    salary = salary_from_text(text)
    assert (salary.minimum, salary.maximum, salary.currency) == (minimum, maximum, currency)
    assert salary.period == "year"
    assert salary.quote


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Salary: competitive",
        "We manage 50,000 € of orders",
        "learning and development budget of USD 2,000 per year\nAnnual compensation review",
        "competitive salary and VSOP options\nRelocation support: up to €25,000",
        "salary and a bonus of 20.000 €",
        "Salary ranges from $100k - $500k including base",
        "Salary: 60-80K",
        "Salary: 30.000 € - 35.000 $",
        "Salary: 35.000 € - 30.000 €",
        "Retribuzione: € 1.700 - € 1.900 netti al mese",
        "Salary: PLN 45,000 per month",
        "Retribuzione lorda mensile pari a 1821,63 euro",
        "Pay Range\n$55—$65 USD",
        "hiring range is $90,000 – $135,300, salary with earnings of $150,000 – $225,500",
        "generale 30.000 €",
    ],
)
def test_reads_nothing_in_doubt(text):
    assert salary_from_text(text) is None


def test_the_quote_is_the_line_of_the_amount():
    text = "First line\nWe offer a RAL of 30.000 € for this role\nLast line"
    assert salary_from_text(text).quote == "We offer a RAL of 30.000 € for this role"


def test_the_quote_has_no_words_cut():
    text = "Responsibilities " * 5 + "RAL 30.000 € " + "responsibilities " * 5
    quote = "Responsibilities Responsibilities RAL 30.000 € responsibilities responsibilities"
    assert salary_from_text(text).quote == quote


@pytest.mark.parametrize(
    ("salary", "text"),
    [
        (Salary(30000, 35000, "EUR", "YEAR"), "30000-35000 EUR, YEAR"),
        (Salary(30000, 30000, None, None), "30000 (currency not declared), ?"),
        (Salary(None, 35000, "EUR", "year", "q"), 'up to 35000 EUR, year, read in the text: "q"'),
        (Salary(30000, None, "EUR", "year"), "from 30000 EUR, year"),
    ],
)
def test_describe(salary, text):
    assert describe(salary) == text
