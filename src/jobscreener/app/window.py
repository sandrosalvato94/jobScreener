"""Content of the window: the first start, the menu and its pages."""

from pathlib import Path

from nicegui import app, ui

from jobscreener.app import data_folder, parts
from jobscreener.app.companies_page import CompaniesPage
from jobscreener.app.download_page import DownloadPage
from jobscreener.app.postings_page import PostingsPage
from jobscreener.app.profile_page import ProfilePage
from jobscreener.app.report_page import ReportPage
from jobscreener.app.settings import Settings, read_settings, system_language, write_settings
from jobscreener.app.statistics_page import StatisticsPage
from jobscreener.app.texts import LANGUAGES, problem_text, text
from jobscreener.profiles import active_name

BLUE = "#257de0"  # the same of the charts


class Window:
    """What the window shows, from the file of the settings."""

    def __init__(self, file: Path) -> None:
        self.file = file
        self.settings = read_settings(file)
        self.language = self.settings.language if self.settings else system_language()
        self.page = "home"
        self.unsaved = False  # changes of the page that would be lost by leaving it
        self.busy: str | None = None  # why the page cannot be left now
        self.first_folder = str(data_folder.default_folder())

    @ui.refreshable_method
    def show(self) -> None:
        """Show the page for the present state. After a change, show.refresh() updates it."""
        if self.settings is None:
            self._welcome()
        elif not data_folder.is_available(self.settings.folder):
            self._lost()
        else:
            self._main()

    def text(self, key: str, /, **values: object) -> str:
        """Return a text in the language in use."""
        return text(self.language, key, **values)

    def problem(self, problem: object) -> str:
        """Return a problem, or the reason of an error, in the language in use."""
        if isinstance(problem, Exception):
            # An error can have more problems, one for each line.
            problems = getattr(problem, "problems", problem.args[:1])
            return "\n".join(self.problem(one) for one in problems)
        return problem_text(self.language, problem if isinstance(problem, str) else str(problem))

    def _welcome(self) -> None:
        with _card():
            parts.title(self.text("welcome"))
            ui.label(self.text("welcome_help"))
            choice = self._language_choice()
            field = _FolderField(self, self.first_folder)
            choice.on_value_change(lambda: self._translate_welcome(choice.value, field))
            ui.button(self.text("continue"), on_click=lambda: self._save(self.language, field))

    def _translate_welcome(self, language: str, field: "_FolderField") -> None:
        self.language = language
        self.first_folder = field.input.value  # keep what is already written
        self.show.refresh()

    def _lost(self) -> None:
        with _card():
            parts.title(self.text("lost"))
            ui.label(self.text("lost_help", folder=self.settings.data)).classes("break-all")
            ui.label(self.text("lost_choice"))
            ui.button(self.text("retry"), on_click=lambda: self.show.refresh()).props("outline")
            field = _FolderField(self, "")
            # A new empty folder would look like the loss of every profile.
            ui.button(
                self.text("continue"),
                on_click=lambda: self._save(self.language, field, create=False),
            )

    def _main(self) -> None:
        pages = {
            "home": ("home", self._home),
            "profile": ("person", lambda: ProfilePage(self)),
            "companies": ("business", lambda: CompaniesPage(self)),
            "download": ("download", lambda: DownloadPage(self)),
            "postings": ("work", lambda: PostingsPage(self)),
            "statistics": ("insights", lambda: StatisticsPage(self)),
            "report": ("picture_as_pdf", lambda: ReportPage(self)),
            "settings": ("settings", self._settings),
        }
        with ui.row(wrap=False).classes("w-full min-h-screen gap-0 items-stretch"):
            with ui.column().classes(
                "w-56 shrink-0 p-4 gap-1 bg-gray-100 sticky top-0 h-screen self-start"
            ):
                ui.label("jobScreener").classes("text-xl font-bold px-3 pb-4")
                for page, (icon, _) in pages.items():
                    color = "primary" if page == self.page else "grey-9"
                    ui.button(
                        self.text(page), icon=icon, on_click=lambda page=page: self.open(page)
                    ).props(f"flat no-caps align=left color={color}").classes("w-full")
            with ui.column().classes("grow p-8 gap-4 min-w-0"):
                pages[self.page][1]()

    async def open(self, page: str) -> None:
        """Show another page, unless the present one is busy or its changes must be kept."""
        if self.busy:
            ui.notify(self.busy, type="warning")
            return
        if self.unsaved and not await parts.may_leave(self.text):
            return
        self.unsaved = False
        self.page = page
        self.show.refresh()

    def _home(self) -> None:
        parts.title(self.text("home_ready"))
        ui.label(self.text("home_help", folder=self.settings.data)).classes("break-all")
        name = active_name(self.settings.folder)
        if name:
            ui.label(self.text("home_profile", name=name))
        else:
            ui.label(self.text("home_no_profile"))
            ui.button(self.text("home_profiles"), on_click=lambda: self.open("profile"))

    def _settings(self) -> None:
        parts.title(self.text("settings"))
        choice = self._language_choice()
        field = _FolderField(self, self.settings.data)
        ui.label(self.text("change_help")).classes("text-gray-600")
        ui.button(self.text("save"), on_click=lambda: self._save(choice.value, field, notify=True))

    def _language_choice(self) -> ui.select:
        choice = ui.select(LANGUAGES, value=self.language, label=self.text("language"))
        return choice.classes("w-60")

    def _save(
        self, language: str, field: "_FolderField", *, create: bool = True, notify: bool = False
    ) -> None:
        folder = field.folder(create=create)
        if folder is None:
            return
        settings = Settings(language, str(folder))
        try:
            write_settings(self.file, settings)
        except OSError as error:
            ui.notify(self.text("not_saved", error=error), type="negative")
            return
        self.settings = settings
        self.language = language
        if notify:
            ui.notify(self.text("saved"), type="positive")
        self.show.refresh()


class _FolderField:
    """Box for the folder of the data, with what must be known about the one written."""

    def __init__(self, window: Window, value: str) -> None:
        self.text = window.text
        ui.label(self.text("folder_help")).classes("text-gray-600")
        with ui.row(wrap=False).classes("w-full items-center"):
            self.input = ui.input(self.text("folder"), value=value).classes("grow")
            if app.native.main_window:
                browse = ui.button(self.text("browse"), icon="folder_open", on_click=self._browse)
                browse.props("outline")
        self.profiles = ui.label().classes("text-green-800")
        self.warning = ui.label(self.text("folder_synchronized")).classes("text-orange-800")
        self.input.on_value_change(self._changed)
        self._changed()

    def folder(self, *, create: bool) -> Path | None:
        """Return the folder ready to be used, or show what is wrong with it."""
        try:
            return data_folder.prepare(self.input.value or "", create=create)
        except data_folder.FolderError as error:
            self.input.error = self.text(str(error), example=data_folder.default_folder())
            return None

    def _changed(self) -> None:
        written = self.input.value or ""
        self.input.error = None
        names = data_folder.profiles_in(written)
        self.profiles.text = self.text("folder_profiles", names=", ".join(names))
        self.profiles.visible = bool(names)
        self.warning.visible = data_folder.is_synchronized(written)

    async def _browse(self) -> None:
        import webview

        chosen = await app.native.main_window.create_file_dialog(webview.FileDialog.FOLDER)
        if chosen:
            self.input.value = chosen[0]


def show_window(file: Path) -> None:
    """Build the page. The settings are read again every time it is opened."""
    ui.colors(primary=BLUE)
    ui.query(".nicegui-content").classes("p-0")
    Window(file).show()


def _card() -> ui.card:
    return ui.card().classes("w-full max-w-2xl mx-auto mt-12 p-8 gap-4")
