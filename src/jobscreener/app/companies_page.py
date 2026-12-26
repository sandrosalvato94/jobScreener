"""Page of the companies to follow of the active profile."""

from dataclasses import asdict
from pathlib import Path

from nicegui import ui

from jobscreener.app import parts
from jobscreener.companies import (
    URL_EXAMPLES,
    board_from_url,
    company_problems,
    read_companies,
    write_companies,
)
from jobscreener.profiles import active_name
from jobscreener.toml_file import read_toml

# Names of the sources, which are not translated.
PLATFORMS = {
    "ashby": "Ashby",
    "greenhouse": "Greenhouse",
    "lever": "Lever",
    "lever-eu": "Lever (Europe)",
    "oracle": "Oracle Recruiting",
    "rippling": "Rippling",
    "teamtailor": "Teamtailor",
    "workable": "Workable",
}


class CompaniesPage:
    """The companies of the active profile, which are written in their file only on command.

    The window tells the texts, the folder of the data and if there are changes not saved.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.rows: list[_CompanyRow] = []
        name = active_name(window.settings.folder)
        parts.title(self.text("companies"))
        ui.label(self.text("companies_help")).classes("text-gray-600")
        if name is None:
            ui.label(self.text("companies_no_profile"))
            ui.button(self.text("home_profiles"), on_click=lambda: window.open("profile"))
            return
        self.path: Path = window.settings.folder / name / "companies.toml"
        entries = []
        if self.path.exists():
            problems = self._file_problems()
            if problems:
                # An empty list would replace a file that only needs a correction.
                ui.label(self.text("companies_unreadable")).classes("font-bold")
                for problem in problems:
                    ui.label(f"• {problem}").classes("text-red-800")
                return
            entries = [asdict(company) for company in read_companies(self.path)]

        parts.section(self.text("url_title"), self.text("url_help"))
        with ui.row(wrap=False).classes("w-full items-start gap-4"):
            self.url = ui.input(self.text("company_url"), on_change=self._url_changed)
            self.url.props("outlined").classes("grow").mark("company-url")
            add = ui.button(self.text("url_add"), icon="travel_explore", on_click=self.add_url)
            add.props("outline no-wrap").classes("mt-2 shrink-0")
        self._url_note = ui.label().classes("text-green-800")
        with ui.expansion(self.text("examples_title")).classes("w-full text-gray-600"):
            for source, (url, board) in URL_EXAMPLES.items():
                ui.label(f"{PLATFORMS[source]}: {url} → {board}").classes("break-all")

        parts.section(self.text("list_title", name=name), self.text("list_help"))
        self._rows_box = ui.column().classes("w-full gap-3")
        for entry in entries:
            self.add_company(entry)
        add = ui.button(self.text("add_company"), icon="add", on_click=self._add_empty_company)
        add.props("outline")

        ui.separator().classes("mt-4")
        ui.button(self.text("save_companies"), icon="check", on_click=self.save)
        self._status = ui.column().classes("gap-1")

    def add_company(self, entry: dict | None = None) -> None:
        """Add a row, empty or with a company."""
        with self._rows_box:
            self.rows.append(_CompanyRow(self, entry or {}))

    def remove_company(self, row: "_CompanyRow") -> None:
        """Remove a row."""
        self.rows.remove(row)
        row.row.delete()
        self._changed()

    def add_url(self) -> None:
        """Add the company of the address written, when its job board is recognized."""
        found = board_from_url(self.url.value or "")
        if found is None:
            self.url.error = self.text("url_unknown")
            return
        source, board = found
        if any(row.is_board(source, board) for row in self.rows):
            self.url.error = self.text("url_same")
            return
        # The first part of the board is usually the name of the company.
        name = board.split(".")[0].replace("-", " ").replace("_", " ").title()
        self.add_company({"name": name, "source": source, "board": board})
        self.url.value = ""
        self._url_note.text = self.text("url_added", platform=PLATFORMS[source], board=board)
        self._changed()

    def entries(self) -> list[dict]:
        """Return the companies of the form, as in the TOML file."""
        return [row.entry() for row in self.rows]

    def save(self) -> None:
        """Write the file, or show what must be corrected."""
        entries = self.entries()
        problems = company_problems({"company": entries}) if entries else []
        problems = [self.window.problem(problem) for problem in problems]
        self._status.clear()
        if not problems:
            try:
                backup = write_companies(self.path, entries)
            except OSError as error:
                problems = [str(error)]
        if problems:
            with self._status:
                ui.label(self.text("companies_not_saved")).classes("font-bold text-red-800")
                for problem in problems:
                    ui.label(f"• {problem}").classes("text-red-800")
            return
        message = self.text("companies_saved", count=len(entries))
        if backup:
            message += " " + self.text("file_backup", file=backup.name)
        ui.notify(message, type="positive")
        self._url_note.text = ""
        self.window.unsaved = False

    def _file_problems(self) -> list[str]:
        try:
            problems = company_problems(read_toml(self.path))
        except (ValueError, OSError) as error:
            return [str(error)]
        return [self.window.problem(problem) for problem in problems]

    def _add_empty_company(self) -> None:
        self.add_company()
        self._changed()

    def _url_changed(self) -> None:
        self.url.error = None
        if self.url.value:
            # The note about the last company must not stay beside a new address.
            self._url_note.text = ""

    def _changed(self) -> None:
        # "Not saved" must not stay there after a change.
        self.window.unsaved = True
        self._status.clear()


class _CompanyRow:
    def __init__(self, page: CompaniesPage, entry: dict) -> None:
        text = page.text
        with ui.row(wrap=False).classes("w-full items-start gap-4") as self.row:
            self.name = ui.input(
                text("company_name"), value=entry.get("name", ""), on_change=page._changed
            )
            self.name.props("outlined").classes("w-1/3").mark("company-name")
            self.source = ui.select(
                PLATFORMS,
                value=entry.get("source"),
                label=text("company_source"),
                on_change=page._changed,
            )
            self.source.props("outlined").classes("w-56").mark("company-source")
            self.board = ui.input(
                text("company_board"), value=entry.get("board", ""), on_change=page._changed
            )
            self.board.props("outlined").classes("grow").mark("company-board")
            remove = ui.button(icon="delete", on_click=lambda: page.remove_company(self))
            remove.props("flat round color=grey-8").classes("mt-2").mark("remove-company")
            remove.tooltip(text("remove_company"))

    def entry(self) -> dict:
        return {
            "name": (self.name.value or "").strip(),
            "source": self.source.value,
            "board": (self.board.value or "").strip(),
        }

    def is_board(self, source: str, board: str) -> bool:
        entry = self.entry()
        return (entry["source"], entry["board"].lower()) == (source, board.lower())
