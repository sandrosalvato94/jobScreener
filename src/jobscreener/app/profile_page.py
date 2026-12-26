"""Page of the profiles: choose the active one, create a new one and write its content."""

from pathlib import Path

from nicegui import run, ui

from jobscreener.app import parts
from jobscreener.postings import PostingsError, read_texts
from jobscreener.profile import (
    ACCEPT_FIELDS,
    Skill,
    profile_problems,
    read_profile,
    write_profile,
)
from jobscreener.profiles import activate, active_name, new_name, profile_names
from jobscreener.searches import COUNTRIES
from jobscreener.similar_words import PostingWords, WordCheck
from jobscreener.targets import read_targets
from jobscreener.toml_file import read_toml

WEIGHTS = (1, 2, 3, 4, 5)
DEFAULT_WEIGHT = 3
ACCEPT_EXAMPLES = {
    "locations": "Milan\nMilano\nItaly",
    "countries": "IT\nItaly",
    "contracts": "full time\npermanent",
    "workplaces": "remote\nhybrid",
    "languages": "en\nit",
}


class ProfilePage:
    """The choice of the active profile, with the form of the profile shown below it.

    The window tells the texts, the folder of the data and if there are changes not saved.
    """

    def __init__(self, window) -> None:
        self.window = window
        self.text = window.text
        self.data: Path = window.settings.folder
        self.name = active_name(self.data)
        self.show()

    @ui.refreshable_method
    def show(self) -> None:
        """Show the choice and the form. A profile not saved yet is in no directory."""
        names = profile_names(self.data)
        is_saved = self.name in names
        self.window.unsaved = False
        parts.title(self.text("profile"))
        ui.label(self.text("profile_help")).classes("text-gray-600")
        with ui.row().classes("items-start gap-4"):
            self.names = ui.select(
                names,
                value=self.name if is_saved else None,
                label=self.text("profile_active"),
                on_change=self._chosen,
            )
            self.names.classes("w-60").mark("profiles")
            self.new = ui.input(self.text("profile_new"), on_change=self._name_changed)
            self.new.classes("w-60").mark("new-name")
            create = ui.button(self.text("create"), icon="add", on_click=self._create)
            create.props("outline").classes("mt-3")
        if self.name is None:
            ui.label(self.text("profile_none" if names else "profile_first"))
            return
        if not is_saved:
            ui.label(self.text("profile_is_new", name=self.name)).classes("font-bold")
        ProfileForm(self, self.data / self.name / "profile.toml")
        self.window.unsaved = not is_saved

    def saved(self, backup: Path | None) -> None:
        """Make the saved profile the active one, and show it again from its file."""
        activate(self.data, self.name)
        message = self.text("profile_saved", name=self.name)
        if backup:
            message += " " + self.text("file_backup", file=backup.name)
        ui.notify(message, type="positive")
        self.show.refresh()

    async def _chosen(self, event) -> None:
        name = event.value
        if name is None or name == self.name:
            return
        if self.window.unsaved and not await parts.may_leave(self.text):
            self.names.value = self.name if self.name in profile_names(self.data) else None
            return
        activate(self.data, name)
        self.name = name
        self.show.refresh()

    def _name_changed(self) -> None:
        self.new.error = None

    async def _create(self) -> None:
        try:
            name = new_name(self.data, self.new.value or "")
        except ValueError as error:
            self.new.error = self.window.problem(error)
            return
        if self.window.unsaved and not await parts.may_leave(self.text):
            return
        self.name = name
        self.show.refresh()


class ProfileForm:
    """The content of a profile, which is written in its file only on command."""

    def __init__(self, page: ProfilePage, path: Path) -> None:
        self.page = page
        self.text = page.text
        self.path = path
        self.rows: list[_SkillRow] = []
        self.suggestions: list[tuple[str, ui.textarea, ui.checkbox]] = []
        profile = None
        if path.exists():
            problems = self._file_problems()
            if problems:
                # An empty form would replace a file that only needs a correction.
                ui.label(self.text("profile_unreadable")).classes("font-bold")
                for problem in problems:
                    ui.label(f"• {problem}").classes("text-red-800")
                return
            profile = read_profile(path)

        ui.label(self.text("form_help"))
        parts.section(self.text("search_title"), self.text("search_help"))
        with ui.row(wrap=False).classes("w-full items-start gap-4"):
            self.positions = self._box(
                "positions", "infermiere\nnurse", profile.positions if profile else ()
            )
            countries = sorted(COUNTRIES, key=lambda code: self.text(f"country_{code}"))
            self.countries = ui.select(
                {code: self.text(f"country_{code}") for code in countries},
                multiple=True,
                value=list(profile.countries) if profile else [],
                label=self.text("field_countries"),
                on_change=self._changed,
            )
            self.countries.props("outlined use-chips").classes("w-1/2").mark("search-countries")

        parts.section(self.text("skills_title"), self.text("skills_help"))
        self._rows_box = ui.column().classes("w-full gap-3")
        for skill in profile.skills if profile else (None,):
            self.add_skill(skill)
        add = ui.button(self.text("add_skill"), icon="add", on_click=self._add_empty_skill)
        add.props("outline")

        parts.section(self.text("accept_title"), self.text("accept_help"))
        with ui.grid(columns=3).classes("w-full gap-4"):
            self.accept = {
                key: self._box(
                    key,
                    example,
                    profile.accept.get(ACCEPT_FIELDS[key], ()) if profile else (),
                    marker=f"accept-{key}",
                )
                for key, example in ACCEPT_EXAMPLES.items()
            }
        parts.section(self.text("exclude_title"), self.text("exclude_help"))
        self.exclude = self._box(
            "title_words", "internship\nstage", profile.exclude_title_words if profile else ()
        )
        parts.section(self.text("analytics_title"), self.text("analytics_help"))
        self.analytics = self._box(
            "words", "English\ndriving licence", profile.analytics_words if profile else ()
        )

        parts.section(self.text("check_title"), self.text("check_help"))
        check = ui.button(self.text("check_button"), icon="search", on_click=self.check_words)
        check.props("outline")
        self._check_box = ui.column().classes("w-full gap-1")

        ui.separator().classes("mt-4")
        ui.button(self.text("save_profile"), icon="check", on_click=self.save)
        self._status = ui.column().classes("gap-1")

    def add_skill(self, skill: Skill | None = None) -> None:
        """Add a row, empty or with a skill."""
        with self._rows_box:
            self.rows.append(_SkillRow(self, skill))

    def remove_skill(self, row: "_SkillRow") -> None:
        """Remove a row."""
        self.rows.remove(row)
        row.row.delete()
        self._changed()

    def content(self) -> dict:
        """Return the content of the form, as in the TOML file."""
        return {
            "search": {
                "positions": _lines(self.positions),
                "countries": sorted(self.countries.value),
            },
            "skill": [
                {
                    "name": (row.name.value or "").strip(),
                    "weight": row.weight.value,
                    "words": _lines(row.words),
                }
                for row in self.rows
            ],
            "accept": {key: _lines(box) for key, box in self.accept.items()},
            "exclude": {"title_words": _lines(self.exclude)},
            "analytics": {"words": _lines(self.analytics)},
        }

    def save(self) -> None:
        """Write the file, or show what must be corrected."""
        content = self.content()
        problems = [self.page.window.problem(problem) for problem in profile_problems(content)]
        self._status.clear()
        if not problems:
            try:
                self.page.saved(write_profile(self.path, content))
                return
            except OSError as error:
                problems = [str(error)]
        with self._status:
            ui.label(self.text("profile_not_saved")).classes("font-bold text-red-800")
            for problem in problems:
                ui.label(f"• {problem}").classes("text-red-800")

    async def check_words(self) -> None:
        """Show the words never found, and the similar ones that can be added."""
        self.suggestions = []
        self._show_check(self.text("checking"))
        directory = self.path.parent
        if not self.path.exists():
            self._show_check(self.text("check_no_profile"))
            return
        try:
            words = await run.io_bound(_posting_words, directory)
        except (ValueError, PostingsError, OSError) as error:
            self._show_check(self.text("check_nothing"), self.page.window.problem(error))
            return
        if not len(words):
            self._show_check(self.text("check_no_postings"))
            return

        self._show_check(self.text("check_done", postings=self._count(len(words))))
        with self._check_box:
            title = self.text("field_positions")
            self._check_lines(title, self.positions, words.check_positions(_lines(self.positions)))
            for row in self.rows:
                title = (row.name.value or "").strip() or self.text("skill_unnamed")
                self._check_lines(title, row.words, words.check_skill(_lines(row.words)))
            if len(self._check_box.default_slot.children) == 1:
                ui.label(self.text("check_all_found"))
            elif self.suggestions:
                add = ui.button(self.text("check_add"), icon="add", on_click=self.add_suggestions)
                add.props("outline")

    def add_suggestions(self) -> None:
        """Add the chosen words to their boxes. The profile must still be saved."""
        chosen = [(word, box) for word, box, checkbox in self.suggestions if checkbox.value]
        for word, box in chosen:
            box.value = "\n".join([*_lines(box), word])
        self.suggestions = []
        if not chosen:
            self._show_check(self.text("check_none_chosen"))
        elif any(box is self.positions for _, box in chosen):
            added = self.text("check_added", count=len(chosen))
            self._show_check(added, self.text("check_new_position"))
        else:
            self._show_check(self.text("check_added", count=len(chosen)))

    def _file_problems(self) -> list[str]:
        try:
            problems = profile_problems(read_toml(self.path))
        except (ValueError, OSError) as error:
            return [str(error)]
        return [self.page.window.problem(problem) for problem in problems]

    def _check_lines(self, title: str, box: ui.textarea, checks: list[WordCheck]) -> None:
        checks = [check for check in checks if check.suggestions or not check.postings]
        if checks:
            ui.label(title).classes("font-bold pt-2")
        for check in checks:
            if not check.suggestions:
                ui.label(self.text("check_never", word=check.word))
                continue
            key = "check_found" if check.postings else "check_never_similar"
            ui.label(self.text(key, word=check.word, postings=self._count(check.postings)))
            for similar, postings in check.suggestions:
                label = f"{similar}: {self._count(postings, 'more_')}"
                self.suggestions.append((similar, box, ui.checkbox(label)))

    def _show_check(self, *lines: str) -> None:
        self._check_box.clear()
        with self._check_box:
            for line in lines:
                ui.label(line).classes("whitespace-pre-line")

    def _count(self, postings: int, kind: str = "") -> str:
        key = f"postings_{kind}{'one' if postings == 1 else 'many'}"
        return self.text(key, count=postings)

    def _box(self, key: str, example: str, lines: tuple[str, ...], marker: str = "") -> ui.textarea:
        box = ui.textarea(
            self.text(f"field_{key}"),
            placeholder=example,
            value="\n".join(lines),
            on_change=self._changed,
        )
        return box.props("outlined autogrow").classes("grow").mark(marker or key)

    def _add_empty_skill(self) -> None:
        self.add_skill()
        self._changed()

    def _changed(self) -> None:
        # "Not saved" must not stay there after a change.
        self.page.window.unsaved = True
        self._status.clear()


class _SkillRow:
    def __init__(self, form: ProfileForm, skill: Skill | None) -> None:
        text = form.text
        weight = skill.weight if skill else DEFAULT_WEIGHT
        weights = {number: text(f"weight_{number}") for number in WEIGHTS}
        if weight not in weights:
            # A file written by hand can have any weight.
            weights = {weight: f"{weight:g}"} | weights
        with ui.row(wrap=False).classes("w-full items-start gap-4") as self.row:
            self.name = ui.input(
                text("skill_name"),
                value=skill.name if skill else "",
                placeholder="Accounting",
                on_change=form._changed,
            )
            self.name.props("outlined").classes("w-56").mark("skill-name")
            self.weight = ui.select(
                weights, value=weight, label=text("skill_weight"), on_change=form._changed
            )
            self.weight.props("outlined").classes("w-56").mark("skill-weight")
            self.words = ui.textarea(
                text("skill_words"),
                placeholder="accounting\naccountant\ncontabilità",
                value="\n".join(skill.words) if skill else "",
                on_change=form._changed,
            )
            self.words.props("outlined autogrow").classes("grow").mark("skill-words")
            remove = ui.button(icon="delete", on_click=lambda: form.remove_skill(self))
            remove.props("flat round color=grey-8").classes("mt-2").mark("remove-skill")
            remove.tooltip(text("remove_skill"))


def _posting_words(directory: Path) -> PostingWords:
    return PostingWords(read_texts(read_targets(directory), directory / "postings"))


def _lines(box: ui.textarea) -> list[str]:
    lines = (line.strip() for line in (box.value or "").splitlines())
    return list(dict.fromkeys(line for line in lines if line))
