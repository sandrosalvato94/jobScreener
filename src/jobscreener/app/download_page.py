"""Page of the download of the postings of the active profile."""

from datetime import date

from nicegui import run, ui

from jobscreener.app import parts
from jobscreener.app.companies_page import PLATFORMS
from jobscreener.companies import Company
from jobscreener.download import Result, download_postings
from jobscreener.postings import download_files
from jobscreener.profiles import active_name
from jobscreener.searches import Search
from jobscreener.targets import read_targets


class DownloadPage:
    """The searches and the companies of the active profile, downloaded one after the other.

    The window tells the texts and the folder of the data, and does not leave the page during
    a download.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.stopping = False
        name = active_name(window.settings.folder)
        parts.title(self.text("download"))
        ui.label(self.text("download_help")).classes("text-gray-600")
        if name is None:
            ui.label(self.text("download_no_profile"))
            ui.button(self.text("home_profiles"), on_click=lambda: window.open("profile"))
            return
        self.directory = window.settings.folder / name / "postings"
        try:
            targets = read_targets(window.settings.folder / name)
        except (ValueError, OSError) as error:
            ui.label(self.text("download_nothing")).classes("font-bold")
            ui.label(window.problem(error)).classes("whitespace-pre-line")
            ui.button(self.text("home_profiles"), on_click=lambda: window.open("profile"))
            return

        parts.section(self.text("targets_title", name=name), self.text("targets_help"))
        with ui.row().classes("items-center gap-4"):
            self.start_button = ui.button(
                self.text("download_start"), icon="download", on_click=self.download
            )
            self.stop_button = ui.button(
                self.text("download_stop"), icon="stop", on_click=self.stop
            )
            self.stop_button.props("outline").set_visibility(False)
        self.progress = ui.linear_progress(value=0, show_value=False).classes("w-full")
        self.progress.set_visibility(False)
        self.summary = ui.label().classes("font-bold")
        with ui.column().classes("w-full gap-1"):
            self.rows = [_TargetRow(self, target) for target in targets]

    async def download(self) -> None:
        """Download every search and company, and show each result as soon as it is there."""
        day = date.today()  # the same for all, also when the download ends after midnight
        self.stopping = False
        self.window.busy = self.text("download_busy")
        self.start_button.disable()
        self.stop_button.set_visibility(True)
        self.progress.set_visibility(True)
        self.progress.value = 0
        self.summary.text = ""
        for row in self.rows:
            row.wait()
        results: list[Result] = []
        try:
            for row in self.rows:
                if self.stopping:
                    break
                row.run()
                # One at a time, to show each result and to stop between two of them.
                results += await run.io_bound(download_postings, [row.target], self.directory, day)
                row.show(results[-1])
                self.progress.value = len(results) / len(self.rows)
        finally:
            self.window.busy = None
            self.start_button.enable()
            self.stop_button.enable()
            self.stop_button.set_visibility(False)
            self.progress.set_visibility(False)
        for row in self.rows[len(results) :]:
            row.skip()
        failed = sum(1 for result in results if result.error)
        self.summary.text = self.text(
            "download_stopped" if len(results) < len(self.rows) else "download_done",
            done=len(results) - failed,
            failed=failed,
            left=len(self.rows) - len(results),
            postings=self.count(sum(result.postings for result in results)),
        )

    def stop(self) -> None:
        """Stop after the search or the company that is being downloaded."""
        self.stopping = True
        self.stop_button.disable()
        self.summary.text = self.text("download_stopping")

    def count(self, postings: int) -> str:
        """Return a number of postings in words."""
        return self.text("postings_one" if postings == 1 else "postings_many", count=postings)


class _TargetRow:
    def __init__(self, page: DownloadPage, target: Search | Company) -> None:
        self.page = page
        self.target = target
        text = page.text
        if isinstance(target, Search):
            country = text(f"country_{target.country}")
            name = text("target_search", position=target.position, country=country)
        else:
            name = text("target_company", name=target.name, platform=PLATFORMS[target.source])
        files = download_files(target, page.directory)
        self.last = (
            text("target_last", day=text("date", day=date.fromisoformat(files[-1].stem)))
            if files
            else text("target_never")
        )
        with ui.row(wrap=False).classes("w-full items-center gap-3 py-1 border-b"):
            self.icon = ui.icon("radio_button_unchecked", size="sm")
            ui.label(name).classes("w-2/5 shrink-0 break-words")
            self.note = ui.label().classes("grow break-words").mark("target-note")
        self._show("radio_button_unchecked", "text-gray-500", self.last)

    def wait(self) -> None:
        self._show("schedule", "text-gray-500", self.page.text("target_waiting"))

    def run(self) -> None:
        self._show("downloading", "text-primary", self.page.text("target_running"))

    def skip(self) -> None:
        self._show("radio_button_unchecked", "text-gray-500", self.last)

    def show(self, result: Result) -> None:
        text = self.page.text
        if result.error:
            problem = self.page.window.problem(result.error)
            self._show("error", "text-red-800", text("target_failed", problem=problem))
            return
        notes = []
        if result.others:
            notes.append(text("target_others", count=result.others))
        read = result.postings + result.others
        if result.available > read:
            notes.append(text("target_best", read=read, available=result.available))
        note = self.page.count(result.postings) + (f" ({'; '.join(notes)})" if notes else "")
        self._show("check_circle", "text-green-800", note)
        self.last = text("target_last", day=text("date", day=date.today()))

    def _show(self, icon: str, color: str, note: str) -> None:
        self.icon.name = icon
        self.icon.classes(replace=color)
        self.note.classes(replace=f"grow break-words {color}")
        self.note.text = note
