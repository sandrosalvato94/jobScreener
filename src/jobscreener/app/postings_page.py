"""Page of the postings: the best ones for the active profile, with the reasons of each score."""

from collections import Counter
from pathlib import Path

from nicegui import run, ui

from jobscreener.app import parts
from jobscreener.app.selection import Selection, select
from jobscreener.matching import Match
from jobscreener.model import Salary
from jobscreener.postings import PostingsError
from jobscreener.profiles import active_name

STEP = 20  # postings shown at first, and added each time more are asked


class PostingsPage:
    """The postings accepted by the filters of the active profile, from the best.

    The window tells the texts and the folder of the data.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.minimum = 0
        self.words = ""
        self.shown = STEP
        self.selection: Selection | None = None
        name = active_name(window.settings.folder)
        parts.title(self.text("postings"))
        ui.label(self.text("postings_help")).classes("text-gray-600")
        if name is None:
            ui.label(self.text("postings_no_profile"))
            ui.button(self.text("home_profiles"), on_click=lambda: window.open("profile"))
            return
        self.directory: Path = window.settings.folder / name
        self._box = ui.column().classes("w-full gap-4")
        with self._box:
            ui.label(self.text("postings_reading"))
        # The page is shown at once: reading thousands of postings takes some seconds.
        ui.timer(0, self.read, once=True)

    async def read(self) -> None:
        """Read the last downloads, compare them with the profile and show the result."""
        try:
            self.selection = await run.io_bound(select, self.directory)
        except (ValueError, PostingsError, OSError) as error:
            self._box.clear()
            with self._box:
                ui.label(self.text("postings_unreadable")).classes("font-bold")
                ui.label(self.window.problem(error)).classes("whitespace-pre-line break-all")
            return
        self._box.clear()
        with self._box:
            self._summary(self.selection)
            if not self.selection.matches:
                return
            with ui.row(wrap=False).classes("w-full items-center gap-6"):
                words = ui.input(self.text("postings_words"), on_change=self._filter_words)
                words.props("outlined dense clearable").classes("grow max-w-md").mark("words")
                ui.label(self.text("postings_minimum")).classes("shrink-0")
                slider = ui.slider(min=0, max=100, step=5, value=0, on_change=self._filter_score)
                slider.props("label").classes("w-64 shrink-0").mark("minimum")
            self.show()

    @ui.refreshable_method
    def show(self) -> None:
        """Show the first postings that have the words written and at least the minimum score."""
        matches = [match for match in self.selection.matches if self._is_shown(match)]
        ui.label(self.text("postings_count", count=parts.count(self.text, len(matches))))
        for match in matches[: self.shown]:
            self._card(match)
        if len(matches) > self.shown:
            ui.button(self.text("postings_more"), icon="expand_more", on_click=self._more).props(
                "outline"
            )

    def _summary(self, selection: Selection) -> None:
        total = len(selection.matches) + len(selection.rejections)
        if selection.day is None:
            ui.label(self.text("postings_none")).classes("font-bold")
            ui.button(self.text("download"), on_click=lambda: self.window.open("download"))
            return
        ui.label(
            self.text(
                "postings_summary",
                total=parts.count(self.text, total),
                accepted=len(selection.matches),
                rejected=len(selection.rejections),
                day=self.text("date", day=selection.day),
            )
        ).classes("font-bold")
        if selection.never:
            ui.label(self.text("postings_never", count=selection.never)).classes("text-orange-800")
        reasons = Counter(reason for item in selection.rejections for reason in item.reasons)
        if reasons:
            with ui.expansion(self.text("postings_rejected")).classes("w-full text-gray-600"):
                for reason, count in reasons.most_common():
                    ui.label(f"{self.window.problem(reason)}: {count}")

    def _card(self, match: Match) -> None:
        posting = match.posting
        with (
            ui.card().classes("w-full p-4").mark("posting"),
            ui.row(wrap=False).classes("w-full items-start gap-4"),
        ):
            score = ui.label(str(match.score)).classes("text-3xl font-bold text-primary w-14")
            score.classes("text-right shrink-0").tooltip(self.text("postings_score"))
            with ui.column().classes("grow gap-1 min-w-0"):
                self._title(posting.title, posting.url)
                places = "; ".join(posting.locations) or self.text("posting_no_place")
                day = self.text("date", day=posting.published)
                ui.label(f"{posting.company} · {places} · {day}").classes("break-words")
                if posting.salary:
                    ui.label(self._salary(posting.salary)).classes("break-words")
                with ui.row().classes("gap-1"):
                    for name in match.found:
                        ui.badge(name, color="green-8").props("outline")
                    for name in match.missing:
                        ui.badge(name, color="grey-6").props("outline")
                if match.undeclared:
                    names = ", ".join(self._field(name) for name in match.undeclared)
                    note = self.text("posting_undeclared", fields=names)
                    ui.label(note).classes("text-sm text-gray-600")
                if posting.source == "eures":
                    # The source asks to be named.
                    ui.label(self.text("posting_eures")).classes("text-sm text-gray-600")
                with ui.expansion(self.text("posting_text")).classes("w-full text-gray-600"):
                    ui.label(posting.text or self.text("posting_no_text")).classes(
                        "whitespace-pre-line break-words text-black"
                    )

    def _title(self, title: str, url: str) -> None:
        # The address comes from the downloaded files: only a web address becomes a link.
        if url.startswith(("https://", "http://")):
            ui.link(title, url, new_tab=True).classes("text-lg font-bold break-words")
        else:
            ui.label(title).classes("text-lg font-bold break-words")

    def _salary(self, salary: Salary) -> str:
        amounts = [
            f"{value:,.0f}" for value in (salary.minimum, salary.maximum) if value is not None
        ]
        if salary.minimum is None:
            amount = self.text("salary_up_to", amount=amounts[0])
        elif salary.maximum is None:
            amount = self.text("salary_from", amount=amounts[0])
        else:
            amount = " - ".join(dict.fromkeys(amounts))
        currency = salary.currency or self.text("salary_no_currency")
        line = self.text("salary", amount=amount, currency=currency, period=salary.period or "?")
        return f"{line} {self.text('salary_quote', quote=salary.quote)}" if salary.quote else line

    def _field(self, name: str) -> str:
        # "posting_text" is the title of the text of a posting.
        return self.text("posting_text_field" if name == "text" else f"posting_{name}")

    def _is_shown(self, match: Match) -> bool:
        posting = match.posting
        texts = (posting.title, posting.company, *posting.locations)
        words = self.words.casefold().split()
        return match.score >= self.minimum and all(
            any(word in text.casefold() for text in texts) for word in words
        )

    def _filter_words(self, event) -> None:
        self.words = event.value or ""
        self.shown = STEP
        self.show.refresh()

    def _filter_score(self, event) -> None:
        self.minimum = event.value
        self.shown = STEP
        self.show.refresh()

    def _more(self) -> None:
        self.shown += STEP
        self.show.refresh()
