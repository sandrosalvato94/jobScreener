"""Read the yearly salary written in the text of a posting.

The rules are strict, because a wrong salary is worse than none: the amount must follow a
word such as "Salary" or "RAL", be plausible for a year and be the only one in the text.
"""

import re

from jobscreener.model import Salary

# Plausible yearly amounts, by currency.
LIMITS = {
    "EUR": (12_000, 400_000),
    "GBP": (12_000, 400_000),
    "USD": (12_000, 600_000),
    "CAD": (12_000, 600_000),
    "CHF": (20_000, 500_000),
    "PLN": (40_000, 1_500_000),
    "SEK": (150_000, 4_000_000),
    "DKK": (150_000, 4_000_000),
    "NOK": (150_000, 4_000_000),
}
SYMBOLS = {"€": "EUR", "EURO": "EUR", "£": "GBP", "$": "USD", "ZŁ": "PLN"}
WIDEST_RANGE = 2.5  # the maximum divided by the minimum: wider ranges say nothing
QUOTE_MARGIN = 40  # characters of the text around the amount

_KEYWORD = (
    r"\b(?P<keyword>(?-i:RAL)|retribuzione|stipendio|salary|pay range|base pay|hiring range|"
    r"compensation range|base compensation)\b"
)
# The amount must be near, without other numbers in between.
_GAP = r"(?P<gap>[^\d€£$]{0,60}?)"
_CURRENCY = r"€|£|(?<![A-Z])\$|\b(?:EURO?|GBP|USD|CAD|CHF|PLN|SEK|DKK|NOK)\b|\bzł"
_NUMBER = r"\d{1,3}(?:[.,'’ ]\d{3})+(?:[.,]\d{2})?(?!\d)|\d{4,7}(?!\d)|\d{2,3}(?:[.,]\d)?(?!\d)"
_SEPARATOR = r"\s*(?:-|–|—|/|\bto\b|\band\b|\ba\b|\be\b)\s*(?:i\s+|the\s+)?"
_AMOUNT = re.compile(
    rf"{_KEYWORD}{_GAP}"
    rf"(?P<currency1>{_CURRENCY})?\s*(?P<number1>{_NUMBER})\s*(?P<k1>k\b)?\s*"
    rf"(?P<currency2>{_CURRENCY})?"
    rf"(?:{_SEPARATOR}(?P<currency3>{_CURRENCY})?\s*(?P<number2>{_NUMBER})\s*(?P<k2>k\b)?\s*"
    rf"(?P<currency4>{_CURRENCY})?)?",
    re.IGNORECASE,
)
_OTHER_MONEY = re.compile(
    r"bonus|budget|relocation|support|allowance|equity|referral|training|welfare|buoni|"
    r"rimborso|formazione|premio",
    re.IGNORECASE,
)
_NOT_YEARLY = re.compile(
    r"\s*(?:gross |net |lordi |netti )?(?:/|per |a |al |all'|all’)?\s*"
    r"(?:month|mese|mensili\b|hour|ora\b|day|giorno|week|settimana)",
    re.IGNORECASE,
)
_ONLY_MAXIMUM = re.compile(r"\b(?:up to|fino a|massimo|max)\W*$", re.IGNORECASE)
_ONLY_MINIMUM = re.compile(r"\b(?:from|starting at|a partire da|da|minimo|min)\W*$", re.IGNORECASE)


def salary_from_text(text: str) -> Salary | None:
    """Return the yearly salary written in a text, or None in any case of doubt."""
    found = {}
    for match in _AMOUNT.finditer(text):
        salary = _read(match, text)
        if salary:
            found.setdefault((salary.minimum, salary.maximum, salary.currency), salary)
    # Different amounts can be for different levels or countries.
    return next(iter(found.values())) if len(found) == 1 else None


def describe(salary: Salary) -> str:
    """Describe a salary in one line, with its quote if it comes from the text."""
    amounts = [f"{value:.0f}" for value in (salary.minimum, salary.maximum) if value is not None]
    if salary.minimum is None:
        amount = f"up to {amounts[0]}"
    elif salary.maximum is None:
        amount = f"from {amounts[0]}"
    else:
        amount = "-".join(dict.fromkeys(amounts))
    line = f"{amount} {salary.currency or '(currency not declared)'}, {salary.period or '?'}"
    return f'{line}, read in the text: "{salary.quote}"' if salary.quote else line


def _read(match: re.Match[str], text: str) -> Salary | None:
    if _OTHER_MONEY.search(match["gap"]) or _NOT_YEARLY.match(text, match.end()):
        return None
    currencies = {_currency(match[f"currency{i}"]) for i in range(1, 5)} - {None}
    if not currencies and match["keyword"] == "RAL":
        currencies = {"EUR"}  # RAL is the yearly salary in Italian contracts
    if len(currencies) != 1:
        return None
    (currency,) = currencies

    first = _number(match["number1"], match["k1"])
    if match["number2"] is None:
        minimum = None if _ONLY_MAXIMUM.search(match["gap"]) else first
        maximum = None if _ONLY_MINIMUM.search(match["gap"]) else first
    else:
        # In "25-30k" the first number is in thousands too.
        minimum = first * 1000 if match["k2"] and first < 1000 else first
        maximum = _number(match["number2"], match["k2"])

    lowest, highest = LIMITS[currency]
    values = [value for value in (minimum, maximum) if value is not None]
    if not all(lowest <= value <= highest for value in values):
        return None
    if not values[0] <= values[-1] <= values[0] * WIDEST_RANGE:
        return None
    return Salary(minimum, maximum, currency, "year", _quote(match, text))


def _currency(text: str | None) -> str | None:
    return SYMBOLS.get(text.upper(), text.upper()) if text else None


def _number(text: str, thousands: str | None) -> float:
    if thousands and re.fullmatch(r"\d{2,3}[.,]\d", text):
        return float(text.replace(",", ".")) * 1000
    digits = re.sub(r"[.,]\d{1,2}$", "", text)
    value = float(re.sub(r"\D", "", digits))
    return value * 1000 if thousands and value < 1000 else value


def _quote(match: re.Match[str], text: str) -> str:
    start, end = max(0, match.start() - QUOTE_MARGIN), match.end() + QUOTE_MARGIN
    before = text[start : match.start()]
    after = text[match.end() : end]
    # No words cut at the ends.
    if start > 0 and not text[start - 1].isspace():
        before = before.partition(" ")[2]
    if end < len(text) and not text[end].isspace():
        after = after.rpartition(" ")[0]
    before = before.rpartition("\n")[2]
    after = after.partition("\n")[0]
    return " ".join(f"{before}{match[0]}{after}".split())
