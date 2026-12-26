import json

import pytest

from jobscreener.profile import Profile, Skill, read_profile
from jobscreener.profile_form import ProfileChooser, ProfileForm, edit
from jobscreener.profiles import activate, active_name


@pytest.fixture
def path(tmp_path):
    # The directory of the data does not exist in a new clone.
    return tmp_path / "data" / "profile.toml"


def fill(row, name, weight, words):
    row.name.value, row.weight.value, row.words.value = name, weight, words


def test_a_new_profile(path):
    form = ProfileForm(path)
    fill(form.rows[0], " Accounting ", 5, "contabilità\n\n accountant \naccountant\n")
    form.add_button.click()
    fill(form.rows[1], 'The "C"', 2, "C, C++\nback\\slash")
    form.positions.value = "contabile\naccountant"
    form.countries.value = ("IE", "IT")
    form.accept["locations"].value = "Milan\nMilano"
    form.accept["workplaces"].value = "remote"
    form.exclude.value = "stage"
    form.analytics.value = "Excel"
    form.save_button.click()
    assert "Saved" in form.status.value
    assert read_profile(path) == Profile(
        skills=(
            Skill("Accounting", 5, ("contabilità", "accountant")),
            Skill('The "C"', 2, ("C, C++", "back\\slash")),
        ),
        accept={"locations": ("Milan", "Milano"), "workplace": ("remote",)},
        exclude_title_words=("stage",),
        analytics_words=("Excel",),
        positions=("contabile", "accountant"),
        countries=("IE", "IT"),
    )


def test_an_existing_profile_is_loaded_and_not_changed(path):
    form = ProfileForm(path)
    fill(form.rows[0], "Nursing", 4, "nurse\ninfermiere")
    form.accept["countries"].value = "IT"
    form.positions.value = "infermiere"
    form.countries.value = ("IT",)
    form.save()
    before = path.read_bytes()
    form = ProfileForm(path)
    assert form.rows[0].words.value == "nurse\ninfermiere"
    assert (form.positions.value, form.countries.value) == ("infermiere", ("IT",))
    form.save()
    assert path.read_bytes() == before
    # Only the files written by hand are copied.
    assert [file.name for file in path.parent.iterdir()] == ["profile.toml"]


def test_a_file_written_by_hand_is_copied(path):
    text = '# My notes\n[[skill]]\nname = "Nursing"\nweight = 2.5\nwords = ["nurse"]\n'
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    form = ProfileForm(path)
    assert form.rows[0].weight.value == 2.5
    form.save()
    assert "profile.backup.toml" in form.status.value
    assert (path.parent / "profile.backup.toml").read_text(encoding="utf-8") == text
    assert read_profile(path).skills == (Skill("Nursing", 2.5, ("nurse",)),)
    form.save()
    assert (path.parent / "profile.backup.toml").read_text(encoding="utf-8") == text


def test_nothing_is_saved_with_a_problem(path):
    form = ProfileForm(path)
    fill(form.rows[0], "Nursing", 4, "nurse")
    form.add_skill()
    form.save()
    assert "Not saved" in form.status.value
    assert "skill 2: &#x27;name&#x27; must be a non-empty text" in form.status.value
    assert "skill 2: &#x27;words&#x27;" in form.status.value
    assert not path.exists()
    form.rows[1].remove_button.click()
    assert form.status.value == ""
    form.save()
    assert len(read_profile(path).skills) == 1
    form.rows[0].name.value = "Nurse"
    assert form.status.value == ""


def test_the_rows_are_numbered_again(path):
    form = ProfileForm(path)
    form.add_skill()
    form.add_skill()
    form.remove_skill(form.rows[0])
    assert [row.number.value for row in form.rows] == ["<b>1</b>", "<b>2</b>"]


def test_a_profile_with_errors_is_not_replaced(path):
    path.parent.mkdir()
    path.write_text("[[skill]]\nname = '<b>'\n", encoding="utf-8")
    widget = ProfileForm(path).widget
    assert "cannot be opened" in widget.value
    assert "missing field" in widget.value


def test_a_file_that_cannot_be_written(path):
    form = ProfileForm(path)
    fill(form.rows[0], "Nursing", 4, "nurse")
    path.parent.write_text("a file in place of the directory", encoding="utf-8")
    form.save()
    assert "Not saved" in form.status.value


def shown(form):
    """Return the texts of the check of the words."""
    lines = form.check_results.children
    return [line.value for line in lines if hasattr(line, "value") and line.value is not False]


def save_search(path, position, *texts):
    """Save a download of EURES for a position in Italy."""
    items = [
        {
            "id": str(number),
            "title": "Posting",
            "description": text,
            "creationDate": 0,
            "locationMap": {},
        }
        for number, text in enumerate(texts)
    ]
    file = path.parent / f"postings/eures/it-{position}/2026-12-26.json"
    file.parent.mkdir(parents=True)
    page = {"numberRecords": len(items), "jvs": items}
    file.write_text(json.dumps([page]), encoding="utf-8")


def test_similar_words_are_added_only_if_chosen(path):
    form = ProfileForm(path)
    form.positions.value, form.countries.value = "infermiere", ("IT",)
    fill(form.rows[0], "<Nursing>", 4, "infermiere\nzzzz")
    form.save()
    save_search(path, "infermiere", "un infermiere", "due infermieri", "corsi infermieristici")
    form.check_button.click()
    texts = "".join(shown(form))
    assert "3 postings checked" in texts
    assert "&lt;Nursing&gt;" in texts
    assert "<b>zzzz</b> is never found." in texts
    assert [(item.word, item.checkbox.description) for item in form.suggestions] == [
        ("infermieri", "infermieri: 1 more posting"),
        ("infermieristici", "infermieristici: 1 more posting"),
    ] * 2
    # One for the positions and one for the skill.
    form.suggestions[0].checkbox.value = True
    form.suggestions[3].checkbox.value = True
    form.check_results.children[-1].click()
    assert "2 added" in shown(form)[0]
    assert "download again" in shown(form)[0]
    assert form.positions.value == "infermiere\ninfermieri"
    assert form.rows[0].words.value == "infermiere\nzzzz\ninfermieristici"
    fill(form.rows[0], "Nursing", 4, "infermiere\ninfermieristici")
    form.check_words()
    suggestion = form.suggestions[-1]  # the last box is the one of the skill
    suggestion.checkbox.value = True
    form.add_suggestions()
    assert "download again" not in shown(form)[0]
    # Nothing is saved without pressing the button.
    assert read_profile(path).positions == ("infermiere",)


def test_no_word_chosen(path):
    form = ProfileForm(path)
    form.add_suggestions()
    assert "No word was chosen" in shown(form)[0]


def test_every_word_is_found(path):
    form = ProfileForm(path)
    form.positions.value, form.countries.value = "infermiere", ("IT",)
    fill(form.rows[0], "", 4, "infermiere")
    form.check_words()
    assert "Nothing to check yet" in shown(form)[0]
    form.rows[0].name.value = "Nursing"
    form.save()
    form.check_words()
    assert "There are no postings" in shown(form)[0]
    save_search(path, "infermiere", "un infermiere")
    form.check_words()
    assert "1 posting checked" in shown(form)[0]
    assert "Every word is found" in shown(form)[1]
    fill(form.rows[0], "Nursing", 4, "zzzz")
    form.check_words()
    assert form.suggestions == []
    assert "never found" in shown(form)[-1]


def opened(chooser):
    """Return the form shown by the choice of the profile."""
    return next(
        form
        for form in chooser.forms.values()
        if (form.widget,) == tuple(chooser.widget.children[-1].children)
    )


def create(chooser, name, skill="Nursing"):
    chooser.new.value = name
    chooser.create_button.click()
    form = opened(chooser)
    fill(form.rows[0], skill, 4, "nurse")
    return form


def test_a_new_profile_is_active_once_saved(tmp_path):
    data = tmp_path / "data"
    chooser = ProfileChooser(data)
    assert "Create the first profile" in chooser.status.value
    assert chooser.widget.children[-1].children == ()
    form = create(chooser, " Nurses ")
    assert "New profile: <b>Nurses</b>" in chooser.status.value
    assert chooser.new.value == ""
    # Nothing is written before it is saved.
    assert not data.exists()
    form.save_button.click()
    assert "Saved" in form.status.value
    assert "Active profile: <b>Nurses</b>" in chooser.status.value
    assert (chooser.names.options, chooser.names.value) == (("Nurses",), "Nurses")
    assert active_name(data) == "Nurses"


def test_another_profile_is_chosen(tmp_path):
    chooser = ProfileChooser(tmp_path)
    create(chooser, "One", "Skill one").save()
    second = create(chooser, "Two", "Skill two")
    assert (chooser.names.value, active_name(tmp_path)) == (None, "One")
    second.save()
    assert chooser.names.options == ("One", "Two")
    second.rows[0].name.value = "Not saved yet"
    chooser.names.value = "One"
    assert active_name(tmp_path) == "One"
    assert opened(chooser).rows[0].name.value == "Skill one"
    chooser.names.value = "Two"
    assert active_name(tmp_path) == "Two"
    assert opened(chooser).rows[0].name.value == "Not saved yet"
    assert read_profile(tmp_path / "One" / "profile.toml").skills[0].name == "Skill one"

    again = ProfileChooser(tmp_path)
    assert again.names.value == "Two"
    assert opened(again).rows[0].name.value == "Skill two"


def test_a_profile_is_not_created_twice(tmp_path):
    chooser = ProfileChooser(tmp_path)
    form = create(chooser, "One")
    create(chooser, "ONE")
    assert opened(chooser) is form
    form.save()
    chooser.new.value = "one"
    chooser.create()
    assert "Not created" in chooser.status.value
    assert "&#x27;One&#x27; already exists" in chooser.status.value
    assert opened(chooser) is form


def test_no_profile_is_active(tmp_path):
    create(ProfileChooser(tmp_path), "One").save()
    activate(tmp_path, "Deleted")
    chooser = ProfileChooser(tmp_path)
    assert "choose one" in chooser.status.value
    assert (chooser.names.options, chooser.names.value) == (("One",), None)
    assert active_name(tmp_path) is None


def test_the_notebook_shows_the_choice(tmp_path):
    assert len(edit(tmp_path).children) == 4
