"""Compare the postings with the profile."""

import math
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache

from jobscreener.model import Posting
from jobscreener.profile import Profile
from jobscreener.salaries import describe


@dataclass(frozen=True)
class Match:
    """A posting accepted by the filters, with the reasons of its score."""

    posting: Posting
    score: int  # from 0 to 100
    found: tuple[str, ...]
    missing: tuple[str, ...]
    undeclared: tuple[str, ...]


@dataclass(frozen=True)
class Rejection:
    """A posting refused by at least one filter."""

    posting: Posting
    reasons: tuple[str, ...]


def select_postings(
    postings: Iterable[Posting], profile: Profile
) -> tuple[list[Match], list[Rejection]]:
    """Return the accepted postings, from the best and the newest, and the rejected ones."""
    matches = []
    rejections = []
    for posting in postings:
        reasons = _rejection_reasons(posting, profile)
        if reasons:
            rejections.append(Rejection(posting, reasons))
        else:
            matches.append(_match(posting, profile))
    matches.sort(key=lambda match: (match.score, match.posting.published), reverse=True)
    return matches, rejections


def contains(text: str, word: str) -> bool:
    """Tell if a text contains a whole word or phrase, in upper or lower case."""
    return _pattern(word).search(text) is not None


def ranking(matches: list[Match], limit: int) -> str:
    """Describe the first postings, with the reasons of each score."""
    blocks = []
    for match in matches[:limit]:
        posting = match.posting
        lines = [
            f"{match.score:3}  {posting.title} - {posting.company}",
            f"published: {posting.published}, locations: {'; '.join(posting.locations) or '?'}",
            posting.url,
        ]
        if posting.salary:
            lines.append(f"salary: {describe(posting.salary)}")
        details = {
            "found": match.found,
            "missing": match.missing,
            "not declared": match.undeclared,
        }
        lines += [f"{name}: {', '.join(values)}" for name, values in details.items() if values]
        blocks.append("\n     ".join(lines))
    if len(matches) > limit:
        others = len(matches) - limit
        blocks.append(f"{others} more postings, with a score up to {matches[limit].score}")
    return "\n\n".join(blocks) or "no posting accepted"


def rejection_summary(rejections: list[Rejection]) -> str:
    """Count the rejected postings by reason. A posting can have more than one."""
    counts = Counter(reason for rejection in rejections for reason in rejection.reasons)
    lines = [f"{len(rejections)} postings rejected"]
    lines += [f"  {reason}: {count}" for reason, count in counts.most_common()]
    return "\n".join(lines)


def _rejection_reasons(posting: Posting, profile: Profile) -> tuple[str, ...]:
    reasons = [
        f"'{word}' in the title"
        for word in profile.exclude_title_words
        if contains(posting.title, word)
    ]
    for field, words in profile.accept.items():
        values = _values(posting, field)
        if values and not any(contains(value, word) for value in values for word in words):
            reasons.append(f"{field} not accepted")
    return tuple(reasons)


def _match(posting: Posting, profile: Profile) -> Match:
    text = f"{posting.title}\n{posting.text}"
    found = [skill for skill in profile.skills if any(contains(text, w) for w in skill.words)]
    total = sum(skill.weight for skill in profile.skills)
    ratio = sum(skill.weight for skill in found) / total
    # Without the text the score depends only on the title.
    fields = (*profile.accept, "text")
    return Match(
        posting=posting,
        score=math.floor(100 * ratio + 0.5),  # round() would turn 62.5 into 62
        found=tuple(skill.name for skill in found),
        missing=tuple(skill.name for skill in profile.skills if skill not in found),
        undeclared=tuple(field for field in fields if not _values(posting, field)),
    )


def _values(posting: Posting, field: str) -> tuple[str, ...]:
    value = getattr(posting, field)
    if isinstance(value, tuple):
        return value
    return (value,) if value else ()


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
