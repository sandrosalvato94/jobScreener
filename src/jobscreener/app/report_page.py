"""Page of the brochure: write the PDF with the best postings, open it and save a copy."""

import shutil
from pathlib import Path

from nicegui import app, run, ui

from jobscreener.app import parts
from jobscreener.app.selection import Selection, select
from jobscreener.app.texts import LANGUAGES
from jobscreener.postings import PostingsError
from jobscreener.profiles import active_name
from jobscreener.report import write_report


class ReportPage:
    """The brochures of the active profile, each one written in its directory of the reports.

    The window tells the texts, the language and the folder of the data.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.selection: Selection | None = None
        name = active_name(window.settings.folder)
        parts.title(self.text("report"))
        ui.label(self.text("report_help")).classes("text-gray-600")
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
        """Read the postings compared with the profile, and show what a brochure needs."""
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
            if self.selection.day is None:
                ui.label(self.text("postings_none")).classes("font-bold")
                ui.button(self.text("download"), on_click=lambda: self.window.open("download"))
                return
            with ui.row(wrap=False).classes("w-full items-start gap-4"):
                self.subtitle = ui.input(
                    self.text("report_subtitle"), placeholder=self.text("report_subtitle_example")
                )
                self.subtitle.props("outlined").classes("grow max-w-xl").mark("subtitle")
                self.language = ui.select(
                    LANGUAGES, value=self.window.language, label=self.text("report_language")
                )
                self.language.props("outlined").classes("w-48 shrink-0").mark("report-language")
            ui.button(self.text("report_create"), icon="picture_as_pdf", on_click=self.create)
            self._status = ui.label().classes("font-bold")
            parts.section(self.text("reports_title"), self.text("reports_help"))
            self.show()

    @ui.refreshable_method
    def show(self) -> None:
        """Show the brochures already written, from the newest."""
        files = sorted((self.directory / "reports").glob("*.pdf"), reverse=True)
        if not files:
            ui.label(self.text("reports_none"))
            return
        for file in files:
            with ui.row(wrap=False).classes("w-full max-w-2xl items-center gap-3 border-b py-1"):
                ui.label(file.name).classes("grow break-all")
                open_ = ui.button(self.text("report_open"), icon="open_in_new")
                open_.props("flat dense no-caps").on_click(lambda file=file: self._open(file))
                copy = ui.button(self.text("report_copy"), icon="save_alt")
                copy.props("flat dense no-caps").on_click(lambda file=file: self._copy(file))

    async def create(self) -> None:
        """Write the brochure of the last download, in the language chosen for it."""
        selection, language = self.selection, self.language.value
        path = self.directory / "reports" / f"{selection.day}-{language}.pdf"
        self._status.text = self.text("report_writing")
        try:
            pages = await run.io_bound(
                write_report,
                path,
                selection.matches,
                len(selection.rejections),
                selection.profile,
                selection.targets,
                selection.day,
                (self.subtitle.value or "").strip(),
                language,
            )
        except OSError as error:
            # Windows does not replace a file that a program still shows.
            self._status.text = self.text("report_not_written", file=path.name, error=error)
            return
        self._status.text = self.text("report_created", file=path.name, pages=pages)
        self.show.refresh()

    def _open(self, file: Path) -> None:
        try:
            parts.open_file(file)
        except OSError as error:
            ui.notify(self.text("report_not_opened", error=error), type="negative")

    async def _copy(self, file: Path) -> None:
        if not app.native.main_window:
            ui.download(file)  # outside its window, the app is a page of a browser
            return
        import webview

        chosen = await app.native.main_window.create_file_dialog(
            webview.FileDialog.SAVE, save_filename=file.name, file_types=("PDF (*.pdf)",)
        )
        # Some systems return the path alone, others in a list.
        target = chosen if isinstance(chosen, str) else (chosen[0] if chosen else None)
        if not target:
            return
        try:
            shutil.copyfile(file, target)
        except OSError as error:
            ui.notify(self.text("report_not_copied", error=error), type="negative")
            return
        ui.notify(self.text("report_copied", path=target), type="positive")
