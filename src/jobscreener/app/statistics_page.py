"""Page of the statistics on the relevant postings of the active profile."""

from pathlib import Path

from nicegui import run, ui

from jobscreener import analytics, charts
from jobscreener.app import parts
from jobscreener.app.selection import Selection, select
from jobscreener.postings import PostingsError
from jobscreener.profiles import active_name

MINIMUM = 40  # score from which a posting is relevant, at first
PLACES = 15  # the most places shown


class StatisticsPage:
    """Statistics on the postings accepted by the filters, from a minimum score.

    The window tells the texts and the folder of the data.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.minimum = MINIMUM
        self.selection: Selection | None = None
        name = active_name(window.settings.folder)
        parts.title(self.text("statistics"))
        ui.label(self.text("statistics_help")).classes("text-gray-600")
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
        """Read the postings compared with the profile, and show their statistics."""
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
            with ui.row(wrap=False).classes("w-full items-center gap-6"):
                ui.label(self.text("statistics_minimum")).classes("shrink-0")
                slider = ui.slider(min=0, max=100, step=5, value=self.minimum)
                slider.props("label").classes("w-64 shrink-0").mark("minimum")
                slider.on_value_change(self._change_minimum)
            self.show()

    @ui.refreshable_method
    def show(self) -> None:
        """Show the statistics on the postings with at least the minimum score."""
        selection = self.selection
        relevant = analytics.relevant(selection.matches, self.minimum)
        summary = self.text(
            "statistics_summary",
            relevant=parts.count(self.text, len(relevant)),
            accepted=len(selection.matches),
            day=self.text("date", day=selection.day),
        )
        ui.label(summary).classes("font-bold")
        if not relevant:
            ui.label(self.text("statistics_none"))
            return

        self._plot(charts.skills(relevant, selection.profile, self._chart_text))
        self._plot(charts.companies(relevant, self._chart_text))

        parts.section(self.text("places_title"), self.text("places_help"))
        self._places(analytics.places(relevant, selection.profile), len(relevant))

        parts.section(self.text("salaries_title"), self.text("salaries_help"))
        ranges = analytics.salaries(relevant)
        for item in ranges:
            ui.label(
                self.text(
                    "salaries_range",
                    currency=item.currency or self.text("salary_no_currency"),
                    minimum=_amount(item.median_minimum),
                    maximum=_amount(item.median_maximum),
                    postings=parts.count(self.text, item.postings),
                    from_text=item.from_text,
                )
            )
        if ranges:
            self._plot(charts.salaries(relevant, self._chart_text))
        else:
            ui.label(self.text("salaries_none"))

        parts.section(self.text("ages_title"), self.text("ages_help"))
        ages = analytics.ages(relevant, selection.day)
        ui.label(
            self.text(
                "ages_summary",
                median=f"{ages.median:.0f}",
                oldest=ages.oldest,
                over_a_year=ages.over_a_year,
            )
        )
        self._plot(charts.ages(relevant, selection.day, self._chart_text))

        parts.section(self.text("changes_title"), self.text("changes_help"))
        compare = ui.button(self.text("changes_compare"), icon="compare_arrows")
        compare.props("outline").on_click(self.compare)
        self._changes = ui.column().classes("w-full gap-1")

    async def compare(self) -> None:
        """Show the relevant postings opened and closed between the last two downloads."""
        self._changes.clear()
        with self._changes:
            ui.label(self.text("postings_reading"))
        selection = self.selection
        try:
            changes = await run.io_bound(
                analytics.changes,
                selection.targets,
                self.directory / "postings",
                selection.profile,
                self.minimum,
            )
        except (ValueError, PostingsError, OSError) as error:
            changes = None
            problem = self.window.problem(error)
        self._changes.clear()
        with self._changes:
            if changes is None:
                ui.label(self.text("postings_unreadable")).classes("font-bold")
                ui.label(problem).classes("whitespace-pre-line break-all")
            elif not changes:
                ui.label(self.text("changes_need_two"))
            else:
                self._show_changes(changes)

    def _show_changes(self, changes: list[analytics.Change]) -> None:
        opened = sum(len(change.opened) for change in changes)
        closed = sum(len(change.closed) for change in changes)
        summary = self.text("changes_summary", opened=opened, closed=closed, companies=len(changes))
        ui.label(summary).classes("font-bold")
        for change in changes:
            if not change.opened and not change.closed:
                continue
            title = self.text(
                "changes_company",
                name=change.company.name,
                previous=self.text("date", day=change.previous),
                last=self.text("date", day=change.last),
            )
            ui.label(title).classes("font-bold pt-2")
            for posting in change.opened:
                with ui.row(wrap=False).classes("items-baseline gap-2"):
                    ui.label("+").classes("text-green-800 font-bold")
                    # The address comes from the downloaded files: only a web address is a link.
                    if posting.url.startswith(("https://", "http://")):
                        ui.link(posting.title, posting.url, new_tab=True).classes("break-words")
                    else:
                        ui.label(posting.title).classes("break-words")
            for posting in change.closed:
                with ui.row(wrap=False).classes("items-baseline gap-2"):
                    ui.label("−").classes("text-red-800 font-bold")
                    ui.label(posting.title).classes("break-words")

    def _places(self, counts: analytics.Counts, total: int) -> None:
        columns = [
            {"name": "name", "label": self.text("places_place"), "field": "name", "align": "left"},
            {"name": "count", "label": self.text("places_postings"), "field": "count"},
            {"name": "share", "label": "%", "field": "share"},
        ]
        rows = [
            {"name": name, "count": count, "share": f"{count / total:.0%}"}
            for name, count in counts[:PLACES]
            if count
        ]
        table = ui.table(columns=columns, rows=rows, row_key="name")
        table.props("dense flat bordered").classes("w-full max-w-2xl").mark("places")
        if len(counts) > PLACES:
            ui.label(self.text("places_more", count=len(counts) - PLACES)).classes("text-gray-600")

    def _plot(self, figure) -> None:
        # Without these options the toolbar has a button that uploads the chart to a cloud.
        plot = ui.plotly({**figure.to_plotly_json(), "config": charts.CONFIG})
        plot.classes("w-full").mark("chart")

    def _chart_text(self, key: str, /, **values: object) -> str:
        return self.text(f"chart_{key}", **values)

    def _change_minimum(self, event) -> None:
        self.minimum = event.value
        self.show.refresh()


def _amount(value: float | None) -> str:
    return "?" if value is None else f"{value:,.0f}"
