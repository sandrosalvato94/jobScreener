"""The page of the profiles, used by a simulated user without a window or a browser."""

import asyncio
import json
import re
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import user_simulation
from nicegui.testing.user_interaction import UserInteraction

import jobscreener
from jobscreener.app.settings import Settings, write_settings
from jobscreener.app.texts import LANGUAGES, problem_text, text, texts
from jobscreener.app.window import show_window
from jobscreener.profile import Profile, Skill, profile_problems, read_profile, write_profile
from jobscreener.profiles import activate, active_name, new_name
from jobscreener.searches import COUNTRIES


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    write_settings(tmp_path / "settings.json", Settings("it", str(folder)))
    return folder


def t(key, **values):
    return text("it", key, **values)


def use(data, steps, page="profile"):
    """Open a page of the app and run the steps, a function that receives the user."""

    async def run():
        async with user_simulation(lambda: show_window(data.parent / "settings.json")) as user:
            await user.open("/")
            if page != "home":
                click(user, t(page))
                await user.should_see(t(f"{page}_help"))
            await steps(user)

    asyncio.run(run())


def marked(user, marker, position=0):
    return sorted(user.find(marker=marker).elements, key=lambda element: element.id)[position]


def put(user, marker, value, position=0):
    with user:
        marked(user, marker, position).value = value


def click(user, content):
    user.find(kind=ui.button, content=content).click()


async def until(condition):
    for _ in range(100):
        if condition():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("the condition never became true")


def save_profile(data, name, words=("infermiere",), positions=("infermiere",)):
    content = {
        "search": {"positions": list(positions), "countries": ["IT"] if positions else []},
        "skill": [{"name": "Nursing", "weight": 4, "words": list(words)}],
    }
    write_profile(data / name / "profile.toml", content)
    activate(data, name)


def save_search(data, name, position, *postings):
    """Save a download of EURES for a position in Italy."""
    items = [
        {
            "id": str(number),
            "title": "Posting",
            "description": posting,
            "creationDate": 0,
            "locationMap": {},
        }
        for number, posting in enumerate(postings)
    ]
    file = data / name / f"postings/eures/it-{position}/2026-12-26.json"
    file.parent.mkdir(parents=True)
    file.write_text(json.dumps([{"numberRecords": len(items), "jvs": items}]), encoding="utf-8")


def test_the_first_profile(data):
    async def steps(user):
        await user.should_see(t("profile_first"))
        put(user, "new-name", " Ada ")
        click(user, t("create"))
        await user.should_see(t("profile_is_new", name="Ada"))
        assert active_name(data) is None
        put(user, "skill-name", " Accounting ")
        put(user, "skill-weight", 5)
        put(user, "skill-words", "contabilità\n\n accountant \naccountant\n")
        click(user, t("add_skill"))
        put(user, "skill-name", 'The "C"', 1)
        put(user, "skill-words", "C, C++\nback\\slash", 1)
        put(user, "positions", "contabile\naccountant")
        put(user, "search-countries", ["IT", "IE"])
        put(user, "accept-locations", "Milan\nMilano")
        put(user, "accept-workplaces", "remote")
        put(user, "title_words", "stage")
        put(user, "words", "Excel")
        click(user, t("save_profile"))
        await user.should_see(t("profile_saved", name="Ada"))
        await user.should_not_see(t("profile_is_new", name="Ada"))
        assert marked(user, "profiles").value == "Ada"

    use(data, steps)
    assert active_name(data) == "Ada"
    assert read_profile(data / "Ada" / "profile.toml") == Profile(
        skills=(
            Skill("Accounting", 5, ("contabilità", "accountant")),
            Skill('The "C"', 3, ("C, C++", "back\\slash")),
        ),
        accept={"locations": ("Milan", "Milano"), "workplace": ("remote",)},
        exclude_title_words=("stage",),
        analytics_words=("Excel",),
        positions=("contabile", "accountant"),
        countries=("IE", "IT"),
    )


def test_a_saved_profile_is_loaded_and_not_changed(data):
    save_profile(data, "Ada", words=("nurse", "infermiere"))
    file = data / "Ada" / "profile.toml"
    before = file.read_bytes()

    async def steps(user):
        assert marked(user, "skill-words").value == "nurse\ninfermiere"
        assert marked(user, "skill-weight").value == 4
        assert marked(user, "search-countries").value == ["IT"]
        click(user, t("save_profile"))
        await user.should_see(t("profile_saved", name="Ada"))

    use(data, steps)
    assert file.read_bytes() == before
    # Only the files written by hand are copied.
    assert [path.name for path in file.parent.iterdir()] == ["profile.toml"]


def test_the_problems_are_told_in_the_language(data):
    async def steps(user):
        put(user, "new-name", "Ada")
        click(user, t("create"))
        await user.should_see(t("save_profile"))
        put(user, "positions", "infermiere")
        put(user, "accept-locations", "--")
        click(user, t("save_profile"))
        await user.should_see(t("profile_not_saved"))
        await user.should_see("Competenza 1: scrivi il nome")
        await user.should_see("Competenza 1: scrivi almeno una parola")
        await user.should_see("Luoghi: ogni riga")
        await user.should_see("Una posizione ha bisogno di almeno un paese.")
        put(user, "skill-name", "Nursing")
        await user.should_not_see(t("profile_not_saved"))

    use(data, steps)
    assert not (data / "Ada").exists()


def test_a_wrong_name_is_explained(data):
    save_profile(data, "Ada")

    async def steps(user):
        for name, problem in (("a/b", "solo lettere"), ("ada", "Il profilo «Ada» esiste già.")):
            put(user, "new-name", name)
            assert marked(user, "new-name").error is None
            click(user, t("create"))
            await until(lambda: marked(user, "new-name").error)
            assert problem in marked(user, "new-name").error
        await user.should_not_see(t("profile_is_new", name="ada"))

    use(data, steps)


def test_another_profile_is_chosen_only_if_the_changes_can_be_lost(data):
    save_profile(data, "Bob", words=("bob",))
    save_profile(data, "Ada")

    async def steps(user):
        put(user, "skill-name", "Changed")
        put(user, "profiles", "Bob")
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_stay"))
        await until(lambda: marked(user, "profiles").value == "Ada")
        assert marked(user, "skill-name").value == "Changed"
        assert active_name(data) == "Ada"
        put(user, "profiles", "Bob")
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_leave"))
        await until(lambda: active_name(data) == "Bob")
        assert marked(user, "skill-words").value == "bob"
        # Nothing was changed: there is nothing to ask.
        put(user, "profiles", "Ada")
        await until(lambda: active_name(data) == "Ada")

    use(data, steps)
    assert read_profile(data / "Ada" / "profile.toml").skills[0].name == "Nursing"


def test_the_menu_asks_before_losing_the_changes(data):
    save_profile(data, "Ada")

    async def steps(user):
        click(user, t("home"))
        await user.should_see(t("home_profile", name="Ada"))
        click(user, t("profile"))
        await user.should_see(t("save_profile"))
        user.find(kind=ui.button, content=t("add_skill")).click()
        click(user, t("home"))
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_stay"))
        await user.should_not_see(t("unsaved_title"))
        await user.should_see(t("save_profile"))
        click(user, t("home"))
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_leave"))
        await user.should_see(t("home_ready"))

    use(data, steps)


def test_a_new_profile_is_not_lost_without_a_question(data):
    save_profile(data, "Ada")

    async def steps(user):
        put(user, "new-name", "Bob")
        click(user, t("create"))
        await user.should_see(t("profile_is_new", name="Bob"))
        put(user, "new-name", "Cleo")
        click(user, t("create"))
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_stay"))
        await user.should_not_see(t("unsaved_title"))
        await user.should_see(t("profile_is_new", name="Bob"))

    use(data, steps)
    assert active_name(data) == "Ada"


def test_a_skill_is_removed(data):
    file = data / "Ada" / "profile.toml"
    skills = [{"name": name, "weight": 2.5, "words": [name]} for name in ("one", "two", "three")]
    write_profile(file, {"skill": skills})
    activate(data, "Ada")

    async def steps(user):
        # A file written by hand can have any weight.
        assert marked(user, "skill-weight").value == 2.5
        UserInteraction(user, {marked(user, "remove-skill", 1)}, None).click()
        await until(lambda: len(user.find(marker="skill-name").elements) == 2)
        click(user, t("save_profile"))
        await user.should_see(t("profile_saved", name="Ada"))

    use(data, steps)
    assert [skill.name for skill in read_profile(file).skills] == ["one", "three"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ('[[skill]]\nname = ""\nweight = 1\nwords = ["a"]\n', "Competenza 1: scrivi il nome"),
        ("skill = ", "not a valid TOML file"),
    ],
)
def test_a_profile_with_errors_is_not_replaced(data, content, problem):
    file = data / "Ada" / "profile.toml"
    file.parent.mkdir()
    file.write_text(content, encoding="utf-8")
    activate(data, "Ada")

    async def steps(user):
        await user.should_see(t("profile_unreadable"))
        await user.should_see(problem)
        await user.should_not_see(t("save_profile"))

    use(data, steps)
    assert file.read_text(encoding="utf-8") == content


def test_a_file_written_by_hand_is_copied(data):
    file = data / "Ada" / "profile.toml"
    file.parent.mkdir()
    file.write_text('# mine\n[[skill]]\nname = "A"\nweight = 1\nwords = ["a"]\n', encoding="utf-8")
    activate(data, "Ada")

    async def steps(user):
        click(user, t("save_profile"))
        await user.should_see(t("profile_backup", file="profile.backup.toml"))

    use(data, steps)
    assert (data / "Ada" / "profile.backup.toml").read_text(encoding="utf-8").startswith("# mine")


def test_a_file_that_cannot_be_written(data, monkeypatch):
    save_profile(data, "Ada")

    def refuse(*args, **kwargs):
        raise PermissionError("no permission")

    async def steps(user):
        monkeypatch.setattr("pathlib.Path.write_text", refuse)
        click(user, t("save_profile"))
        await user.should_see(t("profile_not_saved"))
        await user.should_see("no permission")

    use(data, steps)


def test_similar_words_are_added_only_if_chosen(data):
    save_profile(data, "Ada", words=("infermiere", "zzzz"))
    save_search(
        data, "Ada", "infermiere", "un infermiere", "due infermieri", "corsi infermieristici"
    )

    async def steps(user):
        click(user, t("check_button"))
        await user.should_see(t("check_done", postings="3 annunci"))
        await user.should_see("«zzzz» non compare mai.")
        await user.should_see("«infermiere» compare in 1 annuncio.")
        boxes = sorted(user.find(kind=ui.checkbox).elements, key=lambda element: element.id)
        assert [box.text for box in boxes] == [
            "infermieri: 1 altro annuncio",
            "infermieristici: 1 altro annuncio",
        ] * 2
        # One for the positions and one for the skill.
        with user:
            boxes[0].value = boxes[3].value = True
        click(user, t("check_add"))
        await user.should_see(t("check_added", count=2))
        await user.should_see(t("check_new_position"))
        assert marked(user, "positions").value == "infermiere\ninfermieri"
        assert marked(user, "skill-words").value == "infermiere\nzzzz\ninfermieristici"

    use(data, steps)
    # Nothing is saved without pressing the button.
    assert read_profile(data / "Ada" / "profile.toml").positions == ("infermiere",)


def test_no_word_is_chosen(data):
    save_profile(data, "Ada")
    save_search(data, "Ada", "infermiere", "un infermiere", "due infermieri")

    async def steps(user):
        click(user, t("check_button"))
        await user.should_see(t("check_add"))
        click(user, t("check_add"))
        await user.should_see(t("check_none_chosen"))

    use(data, steps)


def test_every_word_is_found(data):
    save_profile(data, "Ada")
    save_search(data, "Ada", "infermiere", "un infermiere")

    async def steps(user):
        click(user, t("check_button"))
        await user.should_see(t("check_done", postings="1 annuncio"))
        await user.should_see(t("check_all_found"))

    use(data, steps)


def test_nothing_to_check_yet(data):
    save_profile(data, "Ada")
    save_profile(data, "Bob", positions=())

    async def steps(user):
        click(user, t("check_button"))
        await user.should_see(t("check_nothing"))
        await user.should_see("Non c'è nulla da cercare")
        put(user, "profiles", "Ada")
        await until(lambda: active_name(data) == "Ada")
        click(user, t("check_button"))
        await user.should_see(t("check_no_postings"))
        put(user, "new-name", "Cleo")
        click(user, t("create"))
        await user.should_see(t("profile_is_new", name="Cleo"))
        click(user, t("check_button"))
        await user.should_see(t("check_no_profile"))

    use(data, steps)


def test_the_home_tells_the_active_profile(data):
    async def steps(user):
        await user.should_see(t("home_no_profile"))
        click(user, t("home_profiles"))
        await user.should_see(t("profile_first"))

    use(data, steps, page="home")


def test_every_problem_has_a_text_in_every_language():
    root = Path(jobscreener.__file__).parent
    sources = "".join(path.read_text(encoding="utf-8") for path in root.glob("*.py"))
    keys = set(re.findall(r'Problem\(\s*"(\w+)"', sources))
    assert len(keys) > 15
    for language in LANGUAGES:
        assert {f"problem_{key}" for key in keys} <= texts(language).keys()


def test_the_problems_of_a_profile_are_translated():
    content = {
        "other": 1,
        "skill": [{"name": "", "weight": 0, "words": [], "other": 1}, {"name": "a"}, {"name": "A"}],
        "accept": {"locations": ["-"], "other": []},
        "exclude": 1,
        "search": {"positions": ["a"], "countries": ["XX"]},
    }
    problems = profile_problems(content) + profile_problems({"skill": 1}) + profile_problems({})
    assert len(problems) > 12
    for language in LANGUAGES:
        translated = [problem_text(language, problem) for problem in problems]
        assert all(translated)
    italian = [problem_text("it", problem) for problem in problems]
    assert not set(italian) & set(problems)
    assert "Competenza 3: ha lo stesso nome della competenza 2" in italian
    assert "Luoghi: ogni riga deve avere almeno una lettera o una cifra" in italian
    assert problem_text("it", "a text without a key") == "a text without a key"


@pytest.mark.parametrize("name", ["a/b", "x" * 51, "con"])
def test_the_problems_of_a_name_are_translated(tmp_path, name):
    with pytest.raises(ValueError) as error:
        new_name(tmp_path, name)
    assert problem_text("it", error.value.args[0]) != str(error.value)


def test_every_country_has_a_name():
    for code, name in COUNTRIES.items():
        assert text("en", f"country_{code}") == name
        assert text("it", f"country_{code}")


def test_only_the_titles_of_the_boxes_replace_the_names_of_the_file():
    (problem,) = profile_problems({"skill": [{"name": "a", "weight": 1}]})
    assert problem_text("it", problem) == "Competenza 1: manca il campo «words»"
