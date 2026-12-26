"""Find whole words in a text."""

import re
from functools import cache

# The other characters that a pattern takes for an ASCII letter, when it ignores the case.
_AS_ASCII = str.maketrans({"\u0130": "i", "\u0131": "i", "\u212a": "k", "\u017f": "s"})


def contains(text: str, word: str, folded: str | None = None) -> bool:
    """Tell if a text contains a whole word or phrase, in upper or lower case.

    With many words for the same text, give also fold(text): a word whose letters are not
    there is left out at once, which is much faster. The answer is the same.
    """
    if folded is not None and (part := _part(word)) and part not in folded:
        return False
    return find(text, word) is not None


def fold(text: str) -> str:
    """Return a text in lower case, to give to contains()."""
    return text.translate(_AS_ASCII).lower()


def find(text: str, word: str) -> re.Match[str] | None:
    """Return the first place where a text contains a whole word or phrase."""
    return _pattern(word).search(text)


@cache
def _part(word: str) -> str:
    """Return the longest piece of a word that is in every text with it, or nothing.

    Only a piece of ASCII characters is sure to be in the folded text as it is.
    """
    pieces = [piece for piece in re.split(r"[\s\-]+", word.strip().lower()) if piece.isascii()]
    return max(pieces, key=len, default="")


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
