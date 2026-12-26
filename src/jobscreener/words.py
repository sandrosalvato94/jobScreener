"""Find whole words in a text."""

import re
from functools import cache


def contains(text: str, word: str) -> bool:
    """Tell if a text contains a whole word or phrase, in upper or lower case."""
    return find(text, word) is not None


def find(text: str, word: str) -> re.Match[str] | None:
    """Return the first place where a text contains a whole word or phrase."""
    return _pattern(word).search(text)


@cache
def _pattern(word: str) -> re.Pattern[str]:
    word = word.strip()
    # "full time" finds also "full-time".
    body = r"[\s\-]+".join(re.escape(part) for part in re.split(r"[\s\-]+", word) if part)
    before, after = r"\w&", r"\w&+#"
    if len(word) == 1:
        # The language C is not in "C-level", in "Objective-C" or in the Italian "c'è".
        before += r"\-'’"
        after += r"\-'’"
    elif not word[-1].isalnum():
        after = "+#"  # "C++" is in "C++17"
    return re.compile(f"(?<![{before}]){body}(?![{after}])", re.IGNORECASE)
