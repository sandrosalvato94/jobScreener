"""Write the brochure with the best postings, a PDF in Italian or in English.

Everything comes from the postings and from the profile: no text is written or summarized by
a language model.
"""

import math
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from functools import cache
from html import escape
from importlib.resources import files
from pathlib import Path

from reportlab.lib.colors import Color, HexColor, white
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

from jobscreener.companies import Company
from jobscreener.matching import Match
from jobscreener.model import Posting, Salary
from jobscreener.profile import Profile
from jobscreener.report_texts import MONTHS, TEXTS
from jobscreener.searches import COUNTRIES, Search
from jobscreener.words import find

BEST = 5  # postings with a page and with the whole text
OTHERS = 24  # postings with a card
SKILLS_SHOWN = 10
QUOTES_SHOWN = 6
QUOTE_MARGIN = 50  # characters of the text around a word

WIDTH, HEIGHT = 297 * mm, 210 * mm
MARGIN = 16 * mm
REGULAR, BOLD, BLACK = "Lato", "Lato-Bold", "Lato-Black"
BLUE, YELLOW, INK, PALE, GRAY, MUTED = map(
    HexColor, ("#1436e0", "#ffd21f", "#0d0d12", "#e9edff", "#dcdce2", "#55555f")
)
BLUE_LIGHT, YELLOW_LIGHT, INK_LIGHT = map(HexColor, ("#4a65ea", "#ffe27a", "#3a3a44"))
# Background, text, ring and rest of the ring of the pages of the best postings.
THEMES = (
    (BLUE, white, YELLOW, BLUE_LIGHT),
    (YELLOW, INK, BLUE, YELLOW_LIGHT),
    (INK, white, YELLOW, INK_LIGHT),
)
Rows = list[tuple[str, int]]


class _Texts:
    """The texts of the brochure in a language. A call returns one, with its values in place."""

    def __init__(self, language: str) -> None:
        self.texts = TEXTS[language]
        self.months = MONTHS[language]

    def __call__(self, key: str, /, **values: object) -> str:
        return self.texts[key].format(**values)


_ITALIAN = _Texts("it")


def distinct(matches: Iterable[Match]) -> list[Match]:
    """Leave out the repetitions: some sources publish a posting many times."""
    result = {}
    for match in matches:
        posting = match.posting
        text = " ".join(posting.text.split()) or posting.url
        key = (posting.title, posting.company, posting.locations, text)
        result.setdefault(key, match)
    return list(result.values())


def write_report(
    path: Path,
    matches: list[Match],
    rejected: int,
    profile: Profile,
    targets: Iterable[Company | Search],
    day: date,
    subtitle: str = "",
    language: str = "it",
) -> int:
    """Write the brochure and return the number of its pages.

    The matches are those of select_postings(), from the best. The day is the one of the last
    download. The language is one of those of TEXTS.
    """
    texts = _Texts(language)  # an unknown language is an error before any file is written
    _register_fonts()
    path.parent.mkdir(parents=True, exist_ok=True)
    # An interrupted write must not damage the file already there.
    temporary = path.with_suffix(".tmp")
    canvas = Canvas(str(temporary), pagesize=(WIDTH, HEIGHT))
    canvas.setTitle(texts("title"))
    canvas.setAuthor("jobScreener")
    content = _Content(
        matches, distinct(matches), rejected, profile, tuple(targets), day, subtitle, language
    )
    pages = _Brochure(canvas, content).draw()
    canvas.save()
    temporary.replace(path)
    return pages


@dataclass(frozen=True)
class _Content:
    matches: list[Match]
    distinct: list[Match]
    rejected: int
    profile: Profile
    targets: tuple[Company | Search, ...]
    day: date
    subtitle: str
    language: str = "it"

    @property
    def scored(self) -> list[Match]:
        return [match for match in self.distinct if match.score]


class _Brochure:
    """Draw the pages. The coordinates start from the bottom left corner."""

    def __init__(self, canvas: Canvas, content: _Content) -> None:
        self.canvas = canvas
        self.content = content
        self.page = 1
        self.t = _Texts(content.language) if content else _ITALIAN

    def draw(self) -> int:
        best = self.content.scored[:BEST]
        others = self.content.scored[BEST : BEST + OTHERS]
        self._cover()
        self._numbers()
        for position, match in enumerate(best):
            self._best(position, len(best), match)
        for start in range(0, len(others), 6):
            self._cards(others[start : start + 6], first=start == 0)
        if self.content.distinct:
            self._market()
        if best:
            self._texts(best)
        self._method()
        return self.page - 1

    # Pages

    def _cover(self) -> None:
        self._bookmark(self.t("cover"))
        self._box(0, 0, WIDTH, HEIGHT, BLUE)
        self._dots(WIDTH - 172 * mm, 6 * mm, 166 * mm, HEIGHT - 12 * mm)
        self._write(MARGIN, HEIGHT - 22 * mm, "jobScreener", BOLD, 12, white)
        for position, line in enumerate(self.t("cover_title").split("|")):
            color = YELLOW if position == 2 else white
            y = HEIGHT - (66 + position * 27) * mm
            self._write(MARGIN - 3, y, line, BLACK, 82, color)
        if self.content.subtitle:
            style = {"font": BOLD, "size": 16, "color": white}
            self._paragraph(
                self.content.subtitle, MARGIN, 45 * mm, 100 * mm, height=16 * mm, **style
            )
        self._write(MARGIN, 23 * mm, _day(self.content.day, self.t), REGULAR, 12, white)
        self._write(MARGIN, 14 * mm, self.t("cover_note"), REGULAR, 8.5, white)
        self._end(numbered=False)

    def _dots(self, x: float, y: float, width: float, height: float) -> None:
        """Draw a dot for each posting, larger with the score."""
        matches = sorted(
            self.content.distinct, key=lambda match: match.posting.published, reverse=True
        )
        if not matches:
            return
        step = min(14.2 * mm, math.sqrt(width * height / len(matches)))
        while math.floor(width / step) * math.floor(height / step) < len(matches):
            step *= 0.98
        columns = math.floor(width / step)
        left = x + width - columns * step
        for position, match in enumerate(matches):
            row, column = divmod(position, columns)
            radius = step * (0.18 + 0.27 * match.score / 100 if match.score else 0.12)
            self.canvas.setFillColor(YELLOW if match.score else BLUE_LIGHT)
            center = (left + (column + 0.5) * step, y + height - (row + 0.5) * step)
            self.canvas.circle(*center, radius, stroke=0, fill=1)

    def _numbers(self) -> None:
        self._bookmark(self.t("numbers"))
        content, third = self.content, WIDTH / 3
        self._box(0, 0, third, HEIGHT, YELLOW)
        self._quarter(0, 0, 62 * mm, 0, HexColor("#ffbf00"))
        self._box(third, HEIGHT / 2, third, HEIGHT / 2, INK)
        self._box(third, 0, third, HEIGHT / 2, PALE)
        width = third - 2 * MARGIN
        scored = len(content.scored)
        self._write(MARGIN, HEIGHT - 26 * mm, self.t("numbers"), BOLD, 16)
        self._number(MARGIN, HEIGHT - 92 * mm, scored, 142, width, INK)
        text = self.t("scored_one" if scored == 1 else "scored_many")
        self._paragraph(text, MARGIN, HEIGHT - 106 * mm, width, font=BOLD, size=17, leading=1.25)

        x = third + MARGIN
        self._write(x, HEIGHT - 26 * mm, self.t("examined"), BOLD, 13, white)
        self._number(x, HEIGHT - 62 * mm, len(content.distinct), 88, width, white)
        repeated = self.t("repeated", count=len(content.matches))
        self._write(x, HEIGHT - 76 * mm, repeated, REGULAR, 12, white)
        self._write(x, HEIGHT / 2 - 20 * mm, self.t("best_score"), BOLD, 13, BLUE)
        best = max((match.score for match in content.distinct), default=0)
        self._number(x, HEIGHT / 2 - 56 * mm, best, 88, width, BLUE)
        self._write(x, HEIGHT / 2 - 70 * mm, self.t("of_100"), REGULAR, 12, BLUE)
        self._asked_skills(2 * third + 12 * mm, third - 12 * mm - MARGIN)
        self._end()

    def _asked_skills(self, x: float, width: float) -> None:
        self._write(x, HEIGHT - 26 * mm, self.t("asked"), BOLD, 16)
        counts = Counter(name for match in self.content.scored for name in match.found)
        skills = sorted(self.content.profile.skills, key=lambda skill: -counts[skill.name])
        total = max(len(self.content.scored), 1)
        y = HEIGHT - 42 * mm
        for skill in skills[:SKILLS_SHOWN]:
            count = counts[skill.name]
            self._line(skill.name, x, y, width - 12 * mm, REGULAR, 10)
            self._write(x + width, y, count, BOLD, 11, align="right")
            self._box(x, y - 5.5 * mm, width, 3 * mm, GRAY)
            self._box(x, y - 5.5 * mm, width * count / total, 3 * mm, BLUE)
            y -= 14.5 * mm

    def _best(self, position: int, total: int, match: Match) -> None:
        posting = match.posting
        self._bookmark(f"{position + 1}. {_title(posting)}, {_place(posting, self.t)}")
        background, color, ring, rest = THEMES[position % len(THEMES)]
        side = 104 * mm
        self._box(0, 0, side, HEIGHT, background)
        self._ring(side, match.score, ring, rest)
        label = self.t("posting_of", position=position + 1, total=total)
        self._write(MARGIN, HEIGHT - 24 * mm, label, BOLD, 12, color)
        self._number(MARGIN, HEIGHT - 78 * mm, match.score, 140, side - 1.5 * MARGIN, color)
        self._write(MARGIN, HEIGHT - 90 * mm, self.t("points"), BOLD, 13, color)
        place = {"font": BOLD, "size": 17, "leading": 1.2, "height": 16 * mm}
        place["color"] = color if background == YELLOW else YELLOW
        self._paragraph(
            _place(posting, self.t), MARGIN, HEIGHT - 100 * mm, side - 2 * MARGIN, **place
        )

        x = side + 14 * mm
        width = WIDTH - x - MARGIN
        title = {"font": BLACK, "size": 30, "leading": 1.08, "height": 26 * mm}
        y = self._paragraph(_title(posting), x, HEIGHT - 16 * mm, width, **title) - 7 * mm
        self._line(posting.company, x, y, width, BOLD, 11, BLUE)
        y = self._facts(posting, x, y - 6 * mm, width)
        y = self._skill_labels(match, x, y - 7 * mm, width)
        self._quotes(match, x, y - 8 * mm, width)
        self._button(self.t("open"), posting.url, WIDTH - MARGIN - 38 * mm, 11.5 * mm)
        self._end(signed=False)

    def _ring(self, side: float, score: int, color: Color, rest: Color) -> None:
        canvas = self.canvas
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(0, 0, side, HEIGHT)
        canvas.clipPath(clip, stroke=0)
        x, y, radius = side - 22 * mm, 36 * mm, 40 * mm
        canvas.setLineWidth(11 * mm)
        canvas.setStrokeColor(rest)
        canvas.circle(x, y, radius, fill=0)
        canvas.setStrokeColor(color)
        canvas.arc(x - radius, y - radius, x + radius, y + radius, 90, -3.6 * score)
        canvas.restoreState()

    def _facts(self, posting: Posting, x: float, top: float, width: float) -> float:
        facts = (
            (self.t("salary"), _salary(posting.salary, self.t)),
            (self.t("contract"), posting.contract or self.t("undeclared")),
            (self.t("published"), _day(posting.published, self.t)),
        )
        gap = 3 * mm
        cell = (width - 2 * gap) / 3
        for position, (name, value) in enumerate(facts):
            left = x + position * (cell + gap)
            self._box(left, top - 16 * mm, cell, 16 * mm, PALE)
            self._write(left + 3 * mm, top - 5.5 * mm, name, REGULAR, 8, MUTED)
            style = {"font": BOLD, "size": 11, "leading": 1.1, "height": 7.5 * mm}
            self._paragraph(value, left + 3 * mm, top - 7.5 * mm, cell - 5 * mm, **style)
        return top - 16 * mm

    def _skill_labels(self, match: Match, x: float, top: float, width: float) -> float:
        """Draw the skills found, then the missing ones, in three lines at most."""
        labels = [(name, True) for name in match.found]
        labels += [(name, False) for name in match.missing]
        left, y, lines = x, top, 1
        for position, (name, found) in enumerate(labels):
            text = _fit(name, BOLD, 9, width - 7 * mm)
            size = pdfmetrics.stringWidth(text, BOLD, 9) + 7 * mm
            if left + size > x + width:
                if lines == 3:
                    # The last label can cover the margin of the page, which is empty.
                    self._write(left, y - 4 * mm, f"+{len(labels) - position}", BOLD, 9, MUTED)
                    break
                left, y, lines = x, y - 8.5 * mm, lines + 1
            self.canvas.setLineWidth(0.8)
            self.canvas.setStrokeColor(BLUE if found else MUTED)
            self.canvas.setFillColor(BLUE if found else white)
            self.canvas.rect(left, y - 6.2 * mm, size, 6.5 * mm, fill=1)
            style = (BOLD, 9, white) if found else (REGULAR, 9, MUTED)
            self._write(left + 3.5 * mm, y - 4 * mm, text, *style)
            left += size + 2 * mm
        return y - 6.2 * mm

    def _quotes(self, match: Match, x: float, top: float, width: float) -> None:
        """Show where the skills were found, which tells also if a word was misleading."""
        quotes = _quotes(match, self.content.profile)[:QUOTES_SHOWN]
        gap = 8 * mm
        column = (width - gap) / 2
        step = (top - 22 * mm) / max(2, math.ceil(len(quotes) / 2))
        for position, (name, quote) in enumerate(quotes):
            left = x + position % 2 * (column + gap)
            y = top - position // 2 * step
            self._box(left, y - step + 6 * mm, 1.2 * mm, step - 6 * mm, YELLOW)
            self._line(name, left + 5 * mm, y - 3.5 * mm, column - 5 * mm, BOLD, 9, MUTED)
            style = {"size": 12, "leading": 1.3, "height": step - 12 * mm, "markup": True}
            self._paragraph(quote, left + 5 * mm, y - 5.5 * mm, column - 5 * mm, **style)

    def _cards(self, matches: list[Match], *, first: bool) -> None:
        if first:
            self._bookmark(self.t("others"))
        self._box(0, 0, WIDTH, HEIGHT, PALE)
        self._write(MARGIN, HEIGHT - 24 * mm, self.t("others"), BLACK, 30)
        note = self.t("touch")
        left_out = len(self.content.scored) - BEST - OTHERS
        if left_out > 0:
            note += self.t("not_shown", count=left_out)
        self._write(WIDTH - MARGIN, HEIGHT - 24 * mm, note, REGULAR, 10, MUTED, "right")
        gap = 6 * mm
        width, height = (WIDTH - 2 * MARGIN - 2 * gap) / 3, 72 * mm
        for position, match in enumerate(matches):
            row, column = divmod(position, 3)
            x = MARGIN + column * (width + gap)
            self._card(match, x, HEIGHT - 36 * mm - height - row * (height + gap), width, height)
        self._end()

    def _card(self, match: Match, x: float, y: float, width: float, height: float) -> None:
        posting = match.posting
        top, inner = y + height, width - 10 * mm
        self._box(x, y, width, height, white)
        color = YELLOW if match.score >= 20 else GRAY
        self._box(x, top - 22 * mm, 26 * mm, 22 * mm, color)
        self._write(x + 13 * mm, top - 15 * mm, match.score, BLACK, 28, align="center")
        place = _place(posting, self.t)
        self._line(place, x + 30 * mm, top - 9 * mm, width - 33 * mm, BOLD, 11, BLUE)
        day = _day(posting.published, self.t)
        self._write(x + 30 * mm, top - 14.5 * mm, day, REGULAR, 8.5, MUTED)
        title = {"font": BOLD, "size": 13, "leading": 1.15, "height": 11 * mm}
        bottom = self._paragraph(_title(posting), x + 5 * mm, top - 25 * mm, inner, **title)
        self._line(posting.company, x + 5 * mm, bottom - 6 * mm, inner, REGULAR, 9, MUTED)
        salary = _salary(posting.salary, self.t) if posting.salary else self.t("salary_undeclared")
        self._line(salary, x + 5 * mm, bottom - 11.5 * mm, inner, BOLD, 9.5)
        skills = self.content.profile.skills
        step = min(6 * mm, inner / len(skills))
        for position, skill in enumerate(skills):
            color = BLUE if skill.name in match.found else GRAY
            self._box(x + 5 * mm + position * step, y + 13 * mm, step * 0.83, 5 * mm, color)
        found = {"size": 8, "leading": 1.15, "height": 8 * mm}
        self._paragraph(", ".join(match.found), x + 5 * mm, y + 11.5 * mm, inner, **found)
        self._link(posting.url, x, y, width, height)

    def _market(self) -> None:
        self._bookmark(self.t("market"))
        postings = [match.posting for match in self.content.distinct]
        self._box(0, HEIGHT - 40 * mm, WIDTH, 40 * mm, BLUE)
        self._write(MARGIN, HEIGHT - 26 * mm, self.t("market"), BLACK, 30, white)
        count = self.t("different", count=len(postings))
        self._write(WIDTH - MARGIN, HEIGHT - 26 * mm, count, BOLD, 13, YELLOW, "right")
        right, width = WIDTH / 2 + 6 * mm, WIDTH / 2 - MARGIN - 6 * mm

        currency, values = _yearly_salaries(postings, self.t)
        title = self.t("salaries_in", currency=currency) if currency else self.t("salaries")
        self._write(MARGIN, HEIGHT - 54 * mm, title, BOLD, 13)
        self._columns(MARGIN, HEIGHT - 114 * mm, width, 56 * mm, _bands(values))
        note = self.t("declare", count=len(values), total=len(postings))
        self._write(MARGIN, HEIGHT - 121 * mm, note, REGULAR, 8.5, MUTED)

        places = Counter(_place(posting, self.t) for posting in postings)
        unknown = places.pop(self.t("no_place"), 0)
        self._write(right, HEIGHT - 54 * mm, self.t("where"), BOLD, 13)
        self._bars(right, HEIGHT - 63 * mm, width, places.most_common(8))
        note = self.t("no_city", count=unknown)
        self._write(right, HEIGHT - 121 * mm, note, REGULAR, 8.5, MUTED)

        months = _months(postings, self.content.day, self.t)
        self._write(MARGIN, 74 * mm, self.t("when"), BOLD, 13)
        self._columns(MARGIN, 22 * mm, width, 48 * mm, months)
        older = len(postings) - sum(count for _, count in months)
        note = self.t("older", count=older)
        self._write(MARGIN, 16 * mm, note, REGULAR, 8.5, MUTED)

        self._write(right, 74 * mm, self.t("contracts"), BOLD, 13)
        self._shares(right, 44 * mm, width, _contracts(postings, self.t))
        self._end()

    def _columns(self, x: float, y: float, width: float, height: float, rows: Rows) -> None:
        """Draw vertical bars, with the highest one in yellow."""
        highest = max((count for _, count in rows), default=0)
        if not highest:
            self._write(x, y + height / 2, self.t("no_data"), REGULAR, 11, MUTED)
            return
        step = width / len(rows)
        peak = next(name for name, count in rows if count == highest)
        for position, (name, count) in enumerate(rows):
            size = (height - 14 * mm) * count / highest
            left, center = x + position * step, x + (position + 0.5) * step - 1 * mm
            self._box(left, y + 6 * mm, step - 2 * mm, size, YELLOW if name == peak else BLUE)
            self._write(center, y + 7.5 * mm + size, count, BOLD, 11, align="center")
            self._write(center, y + 1 * mm, name, REGULAR, 8.5, MUTED, "center")

    def _bars(self, x: float, top: float, width: float, rows: Rows) -> None:
        names, room = 34 * mm, width - 46 * mm
        for position, (name, count) in enumerate(rows):
            y = top - position * 7.2 * mm
            size = room * count / rows[0][1]
            self._line(name, x, y, names - 2 * mm, REGULAR, 10)
            self._box(x + names, y - 1 * mm, size, 5 * mm, BLUE if position else YELLOW)
            self._write(x + names + size + 2 * mm, y, count, BOLD, 10)

    def _shares(self, x: float, y: float, width: float, rows: Rows) -> None:
        total = sum(count for _, count in rows)
        left = x
        for position, ((name, count), color) in enumerate(
            zip(rows, (BLUE, YELLOW, INK, GRAY), strict=False)
        ):
            self._box(left, y, width * count / total, 22 * mm, color)
            left += width * count / total
            row, column = divmod(position, 2)
            legend, line = x + column * width / 2, y - (9 + row * 9) * mm
            self._box(legend, line, 4 * mm, 4 * mm, color)
            room = width / 2 - 8 * mm
            self._line(f"{name}: {count}", legend + 6 * mm, line + 0.7 * mm, room, REGULAR, 10)

    def _texts(self, matches: list[Match]) -> None:
        """Write the whole texts in two columns, each one from the top of a column."""
        self._bookmark(self.t("texts"))
        gap = 12 * mm
        width = (WIDTH - 2 * MARGIN - gap) / 2
        column = 0
        for match in matches:
            posting = match.posting
            text = _clean(posting.text) or self.t("no_text")
            blocks = _text_blocks(text, width, HEIGHT - 52 * mm)
            first = True
            while blocks:
                x = MARGIN + column * (width + gap)
                if column == 0:
                    self._box(0, 0, 6 * mm, HEIGHT, YELLOW)
                y = HEIGHT - 19 * mm
                if first:
                    self._text_heading(match, x, width)
                    y = HEIGHT - 34 * mm
                blocks = self._fill(blocks, x, y, width, 18 * mm)
                first = False
                if column == 1:
                    self._end()
                column = 1 - column
        if column == 1:
            x = WIDTH / 2 + 6 * mm
            self._box(x, 0, WIDTH - x, HEIGHT, BLUE)
            self._quarter(WIDTH, 0, 80 * mm, 90, YELLOW)
            room = WIDTH - x - 14 * mm - MARGIN
            style = {"font": BOLD, "size": 20, "leading": 1.25, "color": white}
            self._paragraph(self.t("other_texts"), x + 14 * mm, HEIGHT - 24 * mm, room, **style)
            self._end()

    def _text_heading(self, match: Match, x: float, width: float) -> None:
        posting = match.posting
        inner = width - 22 * mm
        self._write(x, HEIGHT - 24 * mm, match.score, BLACK, 26, BLUE)
        self._line(_title(posting), x + 22 * mm, HEIGHT - 19 * mm, inner, BOLD, 12)
        origin = f"{posting.company}, {_place(posting, self.t)}"
        self._line(origin, x + 22 * mm, HEIGHT - 24.5 * mm, inner, REGULAR, 9, MUTED)
        self._link(posting.url, x, HEIGHT - 28 * mm, width, 14 * mm)

    def _fill(
        self, blocks: list[Paragraph], x: float, top: float, width: float, bottom: float
    ) -> list[Paragraph]:
        """Draw the paragraphs until the column is full and return the others."""
        blocks = list(blocks)
        y = top
        while blocks:
            block = blocks[0]
            _, height = block.wrap(width, HEIGHT)
            if height > y - bottom:
                parts = block.split(width, y - bottom)
                if len(parts) == 2:
                    _, height = parts[0].wrap(width, HEIGHT)
                    parts[0].drawOn(self.canvas, x, y - height)
                    blocks[0] = parts[1]
                break
            block.drawOn(self.canvas, x, y - height)
            y -= height + 1 * mm
            blocks.pop(0)
        return blocks

    def _method(self) -> None:
        self._bookmark(self.t("method"))
        content = self.content
        self._box(0, 0, WIDTH, HEIGHT, INK)
        self._quarter(WIDTH, 0, 60 * mm, 90, YELLOW)
        self._write(MARGIN, HEIGHT - 26 * mm, self.t("method"), BLACK, 28, white)
        text = self.t("method_text")
        self._paragraph(text, MARGIN, HEIGHT - 34 * mm, 170 * mm, size=13, color=white)

        skills = sorted(content.profile.skills, key=lambda skill: -skill.weight)
        y = HEIGHT - 66 * mm
        for skill in skills[:SKILLS_SHOWN]:
            self._line(skill.name, MARGIN, y, 62 * mm, BOLD, 11, white)
            self._box(MARGIN + 66 * mm, y - 0.5 * mm, 44 * mm, 4 * mm, INK_LIGHT)
            size = 44 * mm * skill.weight / skills[0].weight
            self._box(MARGIN + 66 * mm, y - 0.5 * mm, size, 4 * mm, YELLOW)
            y -= 9 * mm
        if len(skills) > SKILLS_SHOWN:
            rest = self.t("more_skills", count=len(skills) - SKILLS_SHOWN)
            self._write(MARGIN, y, rest, REGULAR, 10, white)

        x, y = WIDTH / 2 + 10 * mm, HEIGHT - 66 * mm
        for name, value in _notes(content, self.t):
            self._write(x, y, name, BOLD, 12, YELLOW)
            style = {"size": 10, "leading": 1.4, "color": white, "height": 24 * mm}
            y = self._paragraph(value, x, y - 2 * mm, 112 * mm, **style) - 9 * mm
        self._end(color=white)

    # Elements

    def _bookmark(self, name: str) -> None:
        key = f"page-{self.page}"
        self.canvas.bookmarkPage(key)
        self.canvas.addOutlineEntry(_clean(name), key)

    def _end(self, *, numbered: bool = True, signed: bool = True, color: Color = MUTED) -> None:
        if numbered and signed:
            signature = f"jobScreener, {_day(self.content.day, self.t)}"
            self._write(MARGIN, 8 * mm, signature, REGULAR, 8, color)
        if numbered:
            # On the last page the number is on the yellow shape.
            number = INK if color == white else color
            self._write(WIDTH - MARGIN, 6 * mm, self.page, BOLD, 9, number, "right")
        self.canvas.showPage()
        self.page += 1

    def _box(self, x: float, y: float, width: float, height: float, color: Color) -> None:
        self.canvas.setFillColor(color)
        self.canvas.rect(x, y, width, height, stroke=0, fill=1)

    def _quarter(self, x: float, y: float, radius: float, angle: int, color: Color) -> None:
        self.canvas.setFillColor(color)
        corners = (x - radius, y - radius, x + radius, y + radius)
        self.canvas.wedge(*corners, angle, 90, stroke=0, fill=1)

    def _write(
        self,
        x: float,
        y: float,
        text: object,
        font: str,
        size: float,
        color: Color = INK,
        align: str = "left",
    ) -> None:
        self.canvas.setFillColor(color)
        self.canvas.setFont(font, size)
        draw: dict[str, Callable] = {
            "left": self.canvas.drawString,
            "right": self.canvas.drawRightString,
            "center": self.canvas.drawCentredString,
        }
        draw[align](x, y, _clean(str(text)))

    def _line(
        self,
        text: str,
        x: float,
        y: float,
        width: float,
        font: str,
        size: float,
        color: Color = INK,
    ) -> None:
        """Write a text in one line, shortened when it is too long."""
        self._write(x, y, _fit(text, font, size, width), font, size, color)

    def _number(
        self, x: float, y: float, value: int, size: float, width: float, color: Color
    ) -> None:
        """Write a number as large as possible, up to a size."""
        size = min(size, size * width / pdfmetrics.stringWidth(str(value), BLACK, size))
        self._write(x - size * 0.04, y, value, BLACK, size, color)

    def _paragraph(
        self,
        text: str,
        x: float,
        top: float,
        width: float,
        *,
        font: str = REGULAR,
        size: float = 10,
        leading: float = 1.35,
        color: Color = INK,
        height: float = HEIGHT,
        markup: bool = False,
    ) -> float:
        """Write a text on more lines and return its bottom.

        When it is too high it becomes smaller, down to 60%, and then it is shortened.
        """
        smallest = size * 0.6
        while True:
            block = _block(text, size, leading, font, color, markup=markup)
            _, used = block.wrap(width, HEIGHT)
            if used <= height or len(text) <= 1:
                break
            if size > smallest:
                size *= 0.95
            else:
                # The quotes, with their markup, are short and never reach this point.
                text = _shorten(text, min(len(text) - 2, len(text) * 9 // 10))
        block.drawOn(self.canvas, x, top - used)
        return top - used

    def _button(self, text: str, url: str, x: float, y: float) -> None:
        width, height = 38 * mm, 7 * mm
        self._box(x, y, width, height, INK)
        self._write(x + width / 2, y + 2.3 * mm, text, BOLD, 9.5, white, "center")
        self._link(url, x, y, width, height)

    def _link(self, url: str, x: float, y: float, width: float, height: float) -> None:
        # The addresses come from the sources: a PDF can also open files and programs.
        if url.startswith(("https://", "http://")):
            self.canvas.linkURL(url, (x, y, x + width, y + height))


@cache
def _register_fonts() -> None:
    folder = files("jobscreener") / "fonts"
    for name, file in ((REGULAR, "Regular"), (BOLD, "Bold"), (BLACK, "Black")):
        with (folder / f"Lato-{file}.ttf").open("rb") as content:
            pdfmetrics.registerFont(TTFont(name, content))


def _clean(text: str) -> str:
    """Leave out the characters that the font does not have, such as the emoji."""
    known = pdfmetrics.getFont(REGULAR).face.charToGlyph
    return "".join(letter for letter in text if letter == "\n" or ord(letter) in known)


def _block(
    text: str,
    size: float,
    leading: float,
    font: str = REGULAR,
    color: Color = INK,
    *,
    markup: bool = False,
) -> Paragraph:
    text = _clean(text)
    style = ParagraphStyle(
        "text",
        fontName=font,
        fontSize=size,
        leading=size * leading,
        textColor=color,
        splitLongWords=True,
    )
    return Paragraph(text if markup else escape(text), style)


def _text_blocks(text: str, width: float, height: float) -> list[Paragraph]:
    """Return the paragraphs of a text, smaller if this is enough to fit in one column."""
    for size in (9, 8.5, 8, 7.5):
        blocks = [_block(line, size, 1.42) for line in text.splitlines()]
        if sum(block.wrap(width, HEIGHT)[1] + 1 * mm for block in blocks) <= height:
            return blocks
    return [_block(line, 9, 1.42) for line in text.splitlines()]


def _shorten(text: str, length: int) -> str:
    return f"{text[:length].rstrip(' .…')}…"


def _fit(text: str, font: str, size: float, width: float) -> str:
    text = _clean(text)
    while len(text) > 1 and (used := pdfmetrics.stringWidth(text, font, size)) > width:
        text = _shorten(text, min(len(text) - 2, int(len(text) * width / used)))
    return text


def _day(day: date, t: _Texts = _ITALIAN) -> str:
    return f"{day.day} {t.months[day.month - 1]} {day.year}"


def _title(posting: Posting) -> str:
    """Return the title. EURES writes it for both genders: "segretario/segretaria"."""
    first, _, second = posting.title.partition("/")
    is_repeated = posting.source == "eures" and len(first.split()) == len(second.split())
    title = first if is_repeated else posting.title
    return title[:1].upper() + title[1:]


def _place(posting: Posting, t: _Texts = _ITALIAN) -> str:
    """Return the first city, which is the first part of a location."""
    cities = []
    for location in posting.locations:
        city = location.split(",")[0].strip()
        if city and city not in COUNTRIES.values():
            cities.append(city.title() if city.isupper() else city)
    if not cities:
        return t("no_place")
    if len(cities) > 1:
        return t("and_others", city=cities[0], count=len(cities) - 1)
    return cities[0]


def _salary(salary: Salary | None, t: _Texts = _ITALIAN) -> str:
    if salary is None:
        return t("undeclared")
    amounts = [
        f"{value:,.0f}".replace(",", t("thousands"))
        for value in (salary.minimum, salary.maximum)
        if value is not None
    ]
    amount = "-".join(dict.fromkeys(amounts))
    if salary.minimum is None:
        amount = t("up_to", amount=amount)
    elif salary.maximum is None:
        amount = t("from", amount=amount)
    period = t("a_year") if _is_yearly(salary) else salary.period or ""
    return " ".join(filter(None, (amount, salary.currency, period)))


def _is_yearly(salary: Salary) -> bool:
    return "year" in (salary.period or "").lower()


def _yearly_salaries(
    postings: Iterable[Posting], t: _Texts = _ITALIAN
) -> tuple[str | None, list[float]]:
    """Return the most common currency and its yearly salaries, in the middle of their range."""
    groups: dict[str | None, list[float]] = {}
    for posting in postings:
        salary = posting.salary
        if salary and _is_yearly(salary):
            known = [value for value in (salary.minimum, salary.maximum) if value is not None]
            groups.setdefault(salary.currency, []).append(sum(known) / len(known))
    currency, values = max(groups.items(), key=lambda item: len(item[1]), default=(None, []))
    return (currency or t("no_currency")) if values else None, values


def _bands(values: list[float]) -> Rows:
    """Count the salaries in seven bands at most. The last one has also the highest values."""
    if not values:
        return []
    values = sorted(values)
    low, high = values[0], values[math.ceil(len(values) * 0.9) - 1]
    sizes = (digit * 10**power for power in range(3, 12) for digit in (1, 2, 5))
    size = next(size for size in sizes if high // size - low // size < 7)
    first, last = int(low // size), int(high // size)
    counts = Counter(min(int(value // size), last) for value in values)
    rows = []
    for band in range(first, last + 1):
        start, end = band * size // 1000, (band + 1) * size // 1000
        is_open = band == last and values[-1] >= (last + 1) * size
        rows.append((f"{start}+" if is_open else f"{start}-{end}", counts[band]))
    return rows


def _months(postings: Iterable[Posting], day: date, t: _Texts = _ITALIAN) -> Rows:
    """Count the postings of the last six months."""
    counts = Counter((posting.published.year, posting.published.month) for posting in postings)
    rows = []
    for back in range(5, -1, -1):
        year, month = divmod(day.year * 12 + day.month - 1 - back, 12)
        rows.append((t.months[month][:3], counts[year, month + 1]))
    return rows


def _contracts(postings: Iterable[Posting], t: _Texts = _ITALIAN) -> Rows:
    names: dict[str, str] = {}  # "Full-time" and "Full-Time" are the same, as first written
    counts = Counter()
    for posting in postings:
        name = posting.contract or t("undeclared")
        counts[names.setdefault(name.casefold(), name)] += 1
    rows = counts.most_common()
    if len(rows) <= 4:
        return rows
    return [*rows[:3], (t("other_contracts"), sum(count for _, count in rows[3:]))]


def _quotes(match: Match, profile: Profile) -> list[tuple[str, str]]:
    """Return the skills found in the text, each one with the words around the first match."""
    text = _clean(" ".join(match.posting.text.split()))
    result = []
    for skill in profile.skills:
        found = [place for word in skill.words if (place := find(text, word))]
        if not found:
            continue  # it is not in the posting, or only in the title
        place = min(found, key=lambda item: item.start())
        start = max(0, place.start() - QUOTE_MARGIN)
        end = min(len(text), place.end() + QUOTE_MARGIN)
        # Whole words only.
        while 0 < start < place.start() and text[start - 1] != " ":
            start += 1
        while place.end() < end < len(text) and text[end] != " ":
            end -= 1
        before = ("…\u00a0" if start else "") + escape(text[start : place.start()])
        after = escape(text[place.end() : end].rstrip()) + ("\u00a0…" if end < len(text) else "")
        word = f'<font name="{BOLD}" color="{BLUE.hexval()}">{escape(place[0])}</font>'
        result.append((skill.name, f"{before}{word}{after}"))
    return result


def _notes(content: _Content, t: _Texts = _ITALIAN) -> list[tuple[str, str]]:
    searches = [target for target in content.targets if isinstance(target, Search)]
    companies = [target.name for target in content.targets if not isinstance(target, Search)]
    positions = ", ".join(dict.fromkeys(search.position for search in searches))
    countries = ", ".join(dict.fromkeys(COUNTRIES[search.country] for search in searches))
    without_skills = len(content.distinct) - len(content.scored)
    notes = []
    if searches:
        searched = t("positions_text", positions=positions, countries=countries)
        notes.append((t("positions"), searched))
    if companies:
        notes.append((t("companies"), ", ".join(companies)))
    left_out = t("left_out_text", without=without_skills, rejected=content.rejected)
    notes.append((t("left_out"), left_out))
    notes.append((t("limits"), t("limits_text")))
    if searches:
        notes.append((t("source"), "EURES, European Labour Authority"))
    return notes
