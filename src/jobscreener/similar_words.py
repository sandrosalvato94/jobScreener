"""Find in the postings the words similar to those of a profile, which it would miss."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import get_close_matches

from jobscreener.words import contains

SUGGESTIONS = 5  # the most for each word
CORRECTIONS = 3  # the most for a word that is never found
_WORD = re.compile(r"[^\W\d_]{4,}")


@dataclass(frozen=True)
class WordCheck:
    """In how many postings a word is, and the similar words that would find others.

    Each suggestion has the number of postings that no word of the same group finds. For a
    word never found, the suggestions can be corrections of a typing error.
    """

    word: str
    postings: int
    suggestions: tuple[tuple[str, int], ...] = ()


class PostingWords:
    """The words of the postings, to check more than one group of words."""

    def __init__(self, texts: Iterable[str]) -> None:
        self._texts = [(text, text.casefold()) for text in texts]
        self._index: dict[str, set[int]] = {}
        for number, (_, folded) in enumerate(self._texts):
            for word in set(_WORD.findall(folded)):
                self._index.setdefault(word, set()).add(number)

    def __len__(self) -> int:
        """Return the number of postings."""
        return len(self._texts)

    def check_skill(self, words: Iterable[str]) -> list[WordCheck]:
        """Check the words of a skill. A phrase must be in the text as it is."""
        return self._check({word: self._with(word) for word in _useful(words)})

    def check_positions(self, positions: Iterable[str]) -> list[WordCheck]:
        """Check the positions to search. Their words can be in any order."""
        return self._check(
            {
                position: set.intersection(*(self._with(word) for word in position.split()))
                for position in _useful(positions)
            }
        )

    def _check(self, found: dict[str, set[int]]) -> list[WordCheck]:
        covered = set().union(*found.values())
        proposed = {word.casefold() for word in found}
        checks = []
        for word, postings in found.items():
            similar = self._variants(word.casefold(), covered)
            if not postings and not similar:
                similar = self._corrections(word.casefold())
            suggestions = tuple(
                (other, len(self._index[other] - covered))
                for other in similar
                if other not in proposed
            )
            proposed.update(similar)
            checks.append(WordCheck(word, len(postings), suggestions))
        return checks

    def _with(self, word: str) -> set[int]:
        # Looking for a part of the word first is much faster.
        part = max(re.split(r"[\s\-]+", word.casefold()), key=len)
        return {
            number
            for number, (text, folded) in enumerate(self._texts)
            if part in folded and contains(text, word)
        }

    def _variants(self, word: str, covered: set[int]) -> list[str]:
        """Return the words with the same root that find other postings, the best first."""
        if not _WORD.fullmatch(word):
            return []
        gains = {
            other: len(postings - covered)
            for other, postings in self._index.items()
            if other != word and _same_root(word, other)
        }
        useful = [other for other, gain in gains.items() if gain]
        return sorted(useful, key=lambda other: (-gains[other], other))[:SUGGESTIONS]

    def _corrections(self, word: str) -> list[str]:
        """Return the words that differ in a letter or two, the closest first."""
        if not _WORD.fullmatch(word):
            return []
        return get_close_matches(word, self._index, n=CORRECTIONS, cutoff=0.85)


def _useful(words: Iterable[str]) -> list[str]:
    return [word for word in words if re.search(r"\w", word)]


def _same_root(word: str, other: str) -> bool:
    """Tell if two words differ only in the end, as "infermiere" and "infermieri"."""
    common = 0
    for first, second in zip(word, other, strict=False):
        if first != second:
            break
        common += 1
    if len(word) < 6:
        # A short root is in too many words: "excel" is not "excellent".
        return common >= len(word) - 1 and len(other) <= len(word) + 2
    if common == len(word):
        return True  # also the long German compounds, as "Firmwareentwickler"
    return common >= 0.7 * len(word) and len(other) <= common + 6
