"""The page of the companies, used by a simulated user without a window or a browser."""

import pytest
from app_helpers import click, marked, put, t, until, use
from nicegui.testing.user_interaction import UserInteraction

from jobscreener.app.settings import Settings, write_settings
from jobscreener.companies import Company, read_companies, write_companies
from jobscreener.profile import write_profile
from jobscreener.profiles import activate

ONE = {"name": "One", "source": "lever", "board": "one"}
TWO = {"name": "Two", "source": "greenhouse", "board": "two"}


@pytest.fixture
def data(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir()
    write_settings(tmp_path / "settings.json", Settings("it", str(folder)))
    return folder


@pytest.fixture
def file(data):
    """Return the file of the companies of the active profile, which is not there yet."""
    content = {
        "search": {"positions": ["infermiere"], "countries": ["IT"]},
        "skill": [{"name": "Nursing", "weight": 4, "words": ["infermiere"]}],
    }
    write_profile(data / "Ada" / "profile.toml", content)
    activate(data, "Ada")
    return data / "Ada" / "companies.toml"


def test_the_companies_need_a_profile(data):
    async def steps(user):
        await user.should_see(t("companies_no_profile"))
        click(user, t("home_profiles"))
        await user.should_see(t("profile_first"))

    use(data, steps, page="companies")


def test_a_company_is_added_from_its_address(file):
    async def steps(user):
        await user.should_see(t("list_title", name="Ada"))
        put(user, "company-url", " jobs.lever.co/acme-corp/123?x=1 ")
        click(user, t("url_add"))
        await user.should_see(t("url_added", platform="Lever", board="acme-corp"))
        assert marked(user, "company-name").value == "Acme Corp"
        assert marked(user, "company-source").value == "lever"
        assert marked(user, "company-board").value == "acme-corp"
        assert marked(user, "company-url").value == ""
        for url, problem in (
            ("https://jobs.lever.co/ACME-corp", "url_same"),
            ("https://www.example.com/careers", "url_unknown"),
        ):
            put(user, "company-url", url)
            assert marked(user, "company-url").error is None
            click(user, t("url_add"))
            await until(lambda: marked(user, "company-url").error)
            assert marked(user, "company-url").error == t(problem)
        assert len(user.find(marker="company-name").elements) == 1
        click(user, t("save_companies"))
        await user.should_see(t("companies_saved", count=1))

    use(file.parent.parent, steps, page="companies")
    assert read_companies(file) == [Company("Acme Corp", "lever", "acme-corp")]


def test_the_problems_are_told_in_the_language(file):
    async def steps(user):
        click(user, t("add_company"))
        click(user, t("save_companies"))
        await user.should_see(t("companies_not_saved"))
        for title in ("Nome", "Piattaforma", "Identificativo"):
            await user.should_see(f"Azienda 1: compila «{title}»")
        put(user, "company-name", " One ")
        await user.should_not_see(t("companies_not_saved"))
        put(user, "company-source", "oracle")
        put(user, "company-board", "one")
        click(user, t("add_company"))
        put(user, "company-name", "Two", 1)
        put(user, "company-source", "lever", 1)
        put(user, "company-board", "a b", 1)
        click(user, t("save_companies"))
        await user.should_see("Azienda 1: l'identificativo «one» non è valido: per Oracle")
        await user.should_see("Azienda 2: l'identificativo «a b» non è valido: usa solo")
        put(user, "company-source", "lever")
        put(user, "company-board", " ONE ", 1)
        click(user, t("save_companies"))
        await user.should_see("Azienda 2: ha la stessa pagina dell'azienda 1")
        assert not file.exists()
        put(user, "company-board", "two", 1)
        click(user, t("save_companies"))
        await user.should_see(t("companies_saved", count=2))

    use(file.parent.parent, steps, page="companies")
    assert read_companies(file) == [Company("One", "lever", "one"), Company("Two", "lever", "two")]


def test_the_saved_companies_are_loaded_and_removed(file):
    write_companies(file, [ONE, TWO])
    before = file.read_bytes()

    async def steps(user):
        assert marked(user, "company-name", 1).value == "Two"
        assert marked(user, "company-source", 1).value == "greenhouse"
        click(user, t("save_companies"))
        await user.should_see(t("companies_saved", count=2))
        assert file.read_bytes() == before
        UserInteraction(user, {marked(user, "remove-company")}, None).click()
        await until(lambda: len(user.find(marker="company-name").elements) == 1)
        click(user, t("save_companies"))
        await until(lambda: read_companies(file) == [Company(**TWO)])
        UserInteraction(user, {marked(user, "remove-company")}, None).click()
        click(user, t("save_companies"))
        await user.should_see(t("companies_saved", count=0))

    use(file.parent.parent, steps, page="companies")
    # Without companies there is no file, and only the files written by hand are copied.
    assert [path.name for path in file.parent.iterdir()] == ["profile.toml"]


@pytest.mark.parametrize(
    ("content", "problem"),
    [
        ("company = 1\n", "le aziende vanno scritte come [[company]]"),
        ('[[company]]\nname = "One"\nsource = "indeed"\nboard = "one"\n', "Azienda 1: piattaforma"),
        ("company = ", "not a valid TOML file"),
    ],
)
def test_a_file_with_errors_is_not_replaced(file, content, problem):
    file.write_text(content, encoding="utf-8")

    async def steps(user):
        await user.should_see(t("companies_unreadable"))
        await user.should_see(problem)
        await user.should_not_see(t("save_companies"))

    use(file.parent.parent, steps, page="companies")
    assert file.read_text(encoding="utf-8") == content


def test_a_file_written_by_hand_is_copied(file):
    file.write_text('# mine\n[[company]]\nname = "One"\nsource = "lever"\nboard = "one"\n', "utf-8")

    async def steps(user):
        click(user, t("save_companies"))
        await user.should_see(t("file_backup", file="companies.backup.toml"))

    use(file.parent.parent, steps, page="companies")
    assert file.with_name("companies.backup.toml").read_text("utf-8").startswith("# mine")


def test_a_file_that_cannot_be_written(file, monkeypatch):
    write_companies(file, [ONE])

    def refuse(*args, **kwargs):
        raise PermissionError("no permission")

    async def steps(user):
        monkeypatch.setattr("pathlib.Path.write_text", refuse)
        click(user, t("save_companies"))
        await user.should_see(t("companies_not_saved"))
        await user.should_see("no permission")

    use(file.parent.parent, steps, page="companies")


def test_the_menu_asks_before_losing_the_changes(file):
    write_companies(file, [ONE])

    async def steps(user):
        click(user, t("home"))
        await user.should_see(t("home_ready"))
        click(user, t("companies"))
        await user.should_see(t("save_companies"))
        put(user, "company-name", "Changed")
        click(user, t("profile"))
        await user.should_see(t("unsaved_title"))
        click(user, t("unsaved_stay"))
        await user.should_not_see(t("unsaved_title"))
        assert marked(user, "company-name").value == "Changed"
        click(user, t("save_companies"))
        await user.should_see(t("companies_saved", count=1))
        click(user, t("profile"))
        await user.should_see(t("save_profile"))

    use(file.parent.parent, steps, page="companies")
    assert read_companies(file) == [Company("Changed", "lever", "one")]


def test_the_problems_of_the_companies_stop_the_check_of_the_words(file):
    file.write_text('[[company]]\nname = "One"\nsource = "indeed"\nboard = "one"\n', "utf-8")

    async def steps(user):
        click(user, t("check_button"))
        await user.should_see(t("check_nothing"))
        await user.should_see("companies.toml: Azienda 1: piattaforma sconosciuta «indeed»")

    use(file.parent.parent, steps)
