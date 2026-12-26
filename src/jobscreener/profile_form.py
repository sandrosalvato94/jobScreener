"""Form to write the profile in a notebook, without editing its file by hand."""

from collections.abc import Callable
from html import escape
from pathlib import Path

import ipywidgets as widgets

from jobscreener.postings import PostingsError, read_texts
from jobscreener.profile import ACCEPT_FIELDS, Profile, Skill, read_profile, write_profile
from jobscreener.profiles import activate, active_name, new_name, profile_names
from jobscreener.searches import COUNTRIES
from jobscreener.similar_words import PostingWords, WordCheck
from jobscreener.targets import read_targets

WEIGHTS = {
    "1 - a small plus": 1,
    "2 - useful": 2,
    "3 - important": 3,
    "4 - very important": 4,
    "5 - essential": 5,
}
DEFAULT_WEIGHT = 3
ACCEPT_HELP = {
    "locations": ("Places", "Milan\nMilano\nItaly"),
    "countries": ("Countries", "IT\nItaly"),
    "contracts": ("Contracts", "full time\npermanent"),
    "workplaces": ("Workplaces", "remote\nhybrid"),
    "languages": ("Languages", "en\nit"),
}
CHOICE = """
<h2>Profiles</h2>
<p>Choose the profile to use: every notebook follows this choice. To add one, for example for
another person, write its name and press <b>Create</b>.</p>
"""
INTRODUCTION = """
<h2>Content of the profile</h2>
<p>Write what you look for, then press <b>Save</b>. In every box, write <b>one word or phrase
for each line</b>: upper and lower case are the same, and only whole words are found.</p>
"""
SEARCH_TITLE = """
<h3>Positions to search</h3>
<p>The positions are searched among the postings of <b>EURES</b>, the European network of the
employment services, without choosing any company. Write each position in the languages of the
countries: for example <i>infermiere</i> for Italy and <i>Krankenpfleger</i> for Germany. Hold
Ctrl to choose more countries. Leave both empty to use only the companies that you follow.</p>
"""
SKILLS_HELP = """
<h3>Skills</h3>
<p>A skill counts once, when at least one of its words is in a posting. Write synonyms,
abbreviations and translations: for example <i>accounting</i>, <i>accountant</i> and
<i>contabilità</i>, or <i>nurse</i>, <i>nursing</i> and <i>infermiere</i>.</p>
"""
ACCEPT_TITLE = """
<h3>What I accept</h3>
<p>All optional. A posting must match at least one line of each box that you fill. One that
does not declare the value is kept.</p>
"""
EXCLUDE_TITLE = """
<h3>What I exclude</h3>
<p>Optional. A posting with one of these words in its title is rejected.</p>
"""
ANALYTICS_TITLE = """
<h3>Other words to measure</h3>
<p>Optional. Words that are not among your skills: the analytics tell how many postings ask
for them.</p>
"""
CHECK_TITLE = """
<h3>Similar words</h3>
<p>Only the words that you write are found: <i>nurse</i> does not find <i>nurses</i>. After
the first download, press the button to know which words are never found, and which similar
words of the postings you could add.</p>
"""
_BOX = widgets.Layout(width="230px", height="110px")


class ProfileForm:
    """The form and its content. The attribute widget is what the notebook shows."""

    def __init__(self, path: Path, on_save: Callable[[], None] = lambda: None) -> None:
        self.path = path
        self.on_save = on_save
        self.rows: list[_SkillRow] = []
        self.accept = {
            key: _words_box(title, example) for key, (title, example) in ACCEPT_HELP.items()
        }
        self.positions = _words_box("Positions", "infermiere\nnurse")
        self.countries = widgets.SelectMultiple(
            options=sorted((name, code) for code, name in COUNTRIES.items()), layout=_BOX
        )
        self.exclude = _words_box("Words in the title", "internship\nstage")
        self.analytics = _words_box("Words", "English\ndriving licence")
        self.add_button = widgets.Button(description="Add a skill", icon="plus")
        self.save_button = widgets.Button(description="Save", icon="check", button_style="primary")
        self.status = widgets.HTML()
        self.check_button = widgets.Button(description="Check my words", icon="search")
        self.check_button.on_click(lambda _: self.check_words())
        self.check_results = widgets.VBox()
        self.suggestions: list[_Suggestion] = []
        self._rows_box = widgets.VBox()
        self.add_button.on_click(lambda _: self.add_skill())
        self.save_button.on_click(lambda _: self.save())
        boxes = (self.positions, self.countries, self.exclude, self.analytics)
        for box in (*self.accept.values(), *boxes):
            box.observe(self._changed, "value")

        try:
            if path.exists():
                self._load(read_profile(path))
            else:
                self.add_skill()
        except ValueError as error:
            # An empty form would replace a file that only needs a correction.
            self.widget = widgets.HTML(
                "<p><b>The profile cannot be opened in the form.</b> Correct the file, or "
                f"rename it to start a new one:</p>{_list(str(error))}"
            )
            return
        self.widget = widgets.VBox(
            [
                widgets.HTML(INTRODUCTION + SEARCH_TITLE),
                widgets.HBox(
                    [_titled("Positions", self.positions), _titled("Countries", self.countries)]
                ),
                widgets.HTML(SKILLS_HELP),
                self._rows_box,
                self.add_button,
                widgets.HTML(ACCEPT_TITLE),
                widgets.HBox(
                    [_titled(ACCEPT_HELP[key][0], box) for key, box in self.accept.items()],
                    layout=widgets.Layout(flex_flow="row wrap"),
                ),
                widgets.HTML(EXCLUDE_TITLE),
                self.exclude,
                widgets.HTML(ANALYTICS_TITLE),
                self.analytics,
                widgets.HTML(CHECK_TITLE),
                self.check_button,
                self.check_results,
                widgets.HTML("<h3>Save</h3>"),
                self.save_button,
                self.status,
            ]
        )

    def add_skill(self, skill: Skill | None = None) -> None:
        """Add a row, empty or with a skill."""
        row = _SkillRow(skill)
        row.remove_button.on_click(lambda _: self.remove_skill(row))
        for field in (row.name, row.weight, row.words):
            field.observe(self._changed, "value")
        self.rows.append(row)
        self._show_rows()

    def remove_skill(self, row: "_SkillRow") -> None:
        """Remove a row."""
        self.rows.remove(row)
        self._show_rows()

    def content(self) -> dict:
        """Return the content of the form, as in the TOML file."""
        return {
            "search": {
                "positions": _lines(self.positions),
                "countries": list(self.countries.value),
            },
            "skill": [
                {
                    "name": row.name.value.strip(),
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
        try:
            backup = write_profile(self.path, self.content())
            self.on_save()
        except ValueError as error:
            self.status.value = f"<p><b>Not saved.</b> To correct:</p>{_list(str(error))}"
            return
        except OSError as error:
            self.status.value = f"<p><b>Not saved.</b> {escape(str(error))}</p>"
            return
        copy = f" The previous file is in <code>{escape(backup.name)}</code>." if backup else ""
        self.status.value = f"<p><b>Saved</b> in <code>{escape(self.path.name)}</code>.{copy}</p>"

    def check_words(self) -> None:
        """Show the words never found, and the similar ones that can be added."""
        self.suggestions = []
        self._show_check([widgets.HTML("<p>Checking, it can take some seconds...</p>")])
        try:
            directory = self.path.parent
            words = PostingWords(read_texts(read_targets(directory), directory / "postings"))
        except (ValueError, PostingsError) as error:
            self._show_check([widgets.HTML(f"<p>Nothing to check yet:</p>{_list(str(error))}")])
            return
        if not len(words):
            text = "<p>There are no postings: save the profile and download them first.</p>"
            self._show_check([widgets.HTML(text)])
            return

        lines = self._check_lines(
            "Positions", self.positions, words.check_positions(_lines(self.positions))
        )
        for row in self.rows:
            name = row.name.value.strip() or "Skill without a name"
            lines += self._check_lines(name, row.words, words.check_skill(_lines(row.words)))
        if not lines:
            lines = [widgets.HTML("<p>Every word is found, and there is nothing to add.</p>")]
        elif self.suggestions:
            button = widgets.Button(description="Add the chosen words", icon="plus")
            button.layout.width = "200px"
            button.on_click(lambda _: self.add_suggestions())
            lines.append(button)
        self._show_check([widgets.HTML(f"<p>{_count(len(words))} checked.</p>"), *lines])

    def add_suggestions(self) -> None:
        """Add the chosen words to their boxes. The profile must still be saved."""
        chosen = [item for item in self.suggestions if item.checkbox.value]
        for item in chosen:
            item.box.value = "\n".join([*_lines(item.box), item.word])
        if not chosen:
            text = "<p>No word was chosen.</p>"
        else:
            text = f"<p><b>{len(chosen)} added.</b> Press <b>Save</b> to keep them.</p>"
            if any(item.box is self.positions for item in chosen):
                text += "<p>Then download again: there is a new position to search.</p>"
        self.suggestions = []
        self._show_check([widgets.HTML(text)])

    def _check_lines(
        self, title: str, box: widgets.Textarea, checks: list[WordCheck]
    ) -> list[widgets.Widget]:
        lines = []
        for check in checks:
            word = f"<b>{escape(check.word)}</b>"
            if check.suggestions:
                found = f"is in {_count(check.postings)}" if check.postings else "is never found"
                lines.append(widgets.HTML(f"{word} {found}. Add a similar word?"))
            elif not check.postings:
                lines.append(widgets.HTML(f"{word} is never found."))
            for similar, postings in check.suggestions:
                item = _Suggestion(similar, postings, box)
                self.suggestions.append(item)
                lines.append(item.checkbox)
        return [widgets.HTML(f"<h4>{escape(title)}</h4>"), *lines] if lines else []

    def _show_check(self, lines: list[widgets.Widget]) -> None:
        self.check_results.children = lines

    def _load(self, profile: Profile) -> None:
        for skill in profile.skills:
            self.add_skill(skill)
        for key, box in self.accept.items():
            box.value = "\n".join(profile.accept.get(ACCEPT_FIELDS[key], ()))
        self.positions.value = "\n".join(profile.positions)
        self.countries.value = profile.countries
        self.exclude.value = "\n".join(profile.exclude_title_words)
        self.analytics.value = "\n".join(profile.analytics_words)

    def _show_rows(self) -> None:
        for position, row in enumerate(self.rows, start=1):
            row.number.value = f"<b>{position}</b>"
        self._rows_box.children = [row.widget for row in self.rows]
        self._changed()

    def _changed(self, _: object = None) -> None:
        # "Saved" must not stay there after a change.
        self.status.value = ""


class _Suggestion:
    def __init__(self, word: str, postings: int, box: widgets.Textarea) -> None:
        self.word = word
        self.box = box
        self.checkbox = widgets.Checkbox(
            value=False,
            description=f"{word}: {_count(postings, 'more ')}",
            indent=False,
            layout=widgets.Layout(width="500px"),
        )


class _SkillRow:
    def __init__(self, skill: Skill | None) -> None:
        self.number = widgets.HTML(layout=widgets.Layout(width="24px"))
        self.name = widgets.Text(
            value=skill.name if skill else "",
            placeholder="Accounting",
            layout=widgets.Layout(width="200px"),
        )
        weight = skill.weight if skill else DEFAULT_WEIGHT
        # A file written by hand can have any weight.
        options = WEIGHTS if weight in WEIGHTS.values() else {f"{weight}": weight} | WEIGHTS
        self.weight = widgets.Dropdown(
            options=options, value=weight, layout=widgets.Layout(width="170px")
        )
        self.words = _words_box("Words to look for", "accounting\naccountant\ncontabilità")
        if skill:
            self.words.value = "\n".join(skill.words)
        self.remove_button = widgets.Button(
            description="Remove", icon="trash", layout=widgets.Layout(width="100px")
        )
        self.widget = widgets.HBox(
            [
                self.number,
                _titled("Name", self.name),
                _titled("Importance", self.weight),
                _titled("Words to look for", self.words),
                _titled("&nbsp;", self.remove_button),
            ]
        )


class ProfileChooser:
    """The choice of the active profile, with its form below."""

    def __init__(self, data: Path) -> None:
        self.data = data
        self.forms: dict[str, ProfileForm] = {}
        self.names = widgets.Dropdown(options=[], layout=widgets.Layout(width="230px"))
        self.new = widgets.Text(placeholder="Name", layout=widgets.Layout(width="230px"))
        self.create_button = widgets.Button(description="Create", icon="plus")
        self.create_button.on_click(lambda _: self.create())
        self.status = widgets.HTML()
        self._form_box = widgets.VBox()
        self.widget = widgets.VBox(
            [
                widgets.HTML(CHOICE),
                widgets.HBox(
                    [
                        _titled("Profile", self.names),
                        _titled("New profile", self.new),
                        _titled("&nbsp;", self.create_button),
                    ]
                ),
                self.status,
                self._form_box,
            ]
        )
        self.names.observe(self._chosen, "value")
        self._show(active_name(data))

    def create(self) -> None:
        """Open the empty form of a new profile, which exists only once it is saved."""
        try:
            name = new_name(self.data, self.new.value)
        except ValueError as error:
            self.status.value = f"<p><b>Not created.</b> {escape(str(error))}</p>"
            return
        self.new.value = ""
        # A new profile not saved yet is in no directory, but its form is already open.
        same = (other for other in self.forms if other.casefold() == name.casefold())
        self._show(next(same, name))

    def _chosen(self, change: dict) -> None:
        activate(self.data, change["new"])
        self._show(change["new"])

    def _saved(self, name: str) -> None:
        activate(self.data, name)
        self._show(name)

    def _show(self, name: str | None) -> None:
        names = profile_names(self.data)
        # The list must show the choice, not make another one.
        self.names.unobserve(self._chosen, "value")
        self.names.options = names
        self.names.value = name if name in names else None
        self.names.observe(self._chosen, "value")
        if name is None:
            text = "No profile is active: choose one." if names else "Create the first profile."
            self.status.value = f"<p>{text}</p>"
            return
        if name in names:
            self.status.value = f"<p>Active profile: <b>{escape(name)}</b></p>"
        else:
            self.status.value = (
                f"<p>New profile: <b>{escape(name)}</b>. It becomes the active one when you "
                "save it.</p>"
            )
        # A form already open keeps the changes not saved yet.
        if name not in self.forms:
            path = self.data / name / "profile.toml"
            self.forms[name] = ProfileForm(path, on_save=lambda: self._saved(name))
        self._form_box.children = [self.forms[name].widget]


def edit(data: Path) -> widgets.Widget:
    """Return the choice of the profile and its form, for the directory of the data."""
    return ProfileChooser(data).widget


def _words_box(label: str, example: str) -> widgets.Textarea:
    return widgets.Textarea(placeholder=example, tooltip=label, layout=_BOX)


def _titled(title: str, field: widgets.Widget) -> widgets.VBox:
    return widgets.VBox([widgets.HTML(title), field])


def _count(postings: int, adjective: str = "") -> str:
    return f"{postings} {adjective}posting{'' if postings == 1 else 's'}"


def _lines(box: widgets.Textarea) -> list[str]:
    lines = (line.strip() for line in box.value.splitlines())
    return list(dict.fromkeys(line for line in lines if line))


def _list(problems: str) -> str:
    return f"<ul>{''.join(f'<li>{escape(line)}</li>' for line in problems.splitlines())}</ul>"
