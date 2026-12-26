"""The pages of the app, used by a simulated user without a window or a browser."""

import ast
import asyncio
from pathlib import Path

import pytest
from nicegui import ui
from nicegui.testing import user_simulation

import jobscreener
from jobscreener.app.settings import Settings, read_settings, write_settings
from jobscreener.app.texts import text
from jobscreener.app.window import show_window


@pytest.fixture
def file(tmp_path, monkeypatch):
    monkeypatch.setattr("jobscreener.app.window.system_language", lambda: "it")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    return tmp_path / "settings" / "settings.json"


def use(file, steps):
    """Open the app and run the steps, a function that receives the user."""

    async def run():
        async with user_simulation(lambda: show_window(file)) as user:
            await user.open("/")
            await steps(user)

    asyncio.run(run())


def write_folder(user, folder):
    user.find(ui.input).clear().type(str(folder))


def test_the_first_start(file, tmp_path):
    async def steps(user):
        await user.should_see(text("it", "welcome"))
        user.find(text("it", "continue")).click()
        await user.should_see(text("it", "home_ready"))

    use(file, steps)
    assert read_settings(file) == Settings("it", str(tmp_path / "jobScreener"))
    assert (tmp_path / "jobScreener").is_dir()


def test_the_language_changes_and_the_folder_stays(file, tmp_path):
    async def steps(user):
        write_folder(user, tmp_path / "mine")
        with user:
            next(iter(user.find(ui.select).elements)).value = "en"
        await user.should_see(text("en", "welcome"))
        user.find(text("en", "continue")).click()
        await user.should_see(text("en", "home_ready"))

    use(file, steps)
    assert read_settings(file) == Settings("en", str(tmp_path / "mine"))


def test_a_wrong_folder_is_explained(file):
    async def steps(user):
        write_folder(user, "data")
        user.find(text("it", "continue")).click()
        field = next(iter(user.find(ui.input).elements))
        assert "percorso completo" in field.error
        await user.should_not_see(text("it", "home_ready"))

    use(file, steps)
    assert not file.exists()


def test_what_must_be_known_about_a_folder(file, tmp_path, monkeypatch):
    monkeypatch.setenv("OneDrive", str(tmp_path / "OneDrive"))
    (tmp_path / "OneDrive" / "Ada").mkdir(parents=True)
    (tmp_path / "OneDrive" / "Ada" / "profile.toml").touch()

    async def steps(user):
        await user.should_not_see(text("it", "folder_synchronized"))
        write_folder(user, tmp_path / "OneDrive")
        await user.should_see(text("it", "folder_synchronized"))
        await user.should_see(text("it", "folder_profiles", names="Ada"))

    use(file, steps)


def test_a_lost_folder_is_not_created_again(file, tmp_path):
    lost = tmp_path / "lost"
    write_settings(file, Settings("it", str(lost)))

    async def steps(user):
        await user.should_see(text("it", "lost"))
        write_folder(user, lost)
        user.find(text("it", "continue")).click()
        assert not lost.exists()
        lost.mkdir()  # the disk is connected again
        user.find(kind=ui.button, content=text("it", "retry")).click()
        await user.should_see(text("it", "home_ready"))

    use(file, steps)


def test_the_settings_can_be_changed(file, tmp_path):
    write_settings(file, Settings("it", str(tmp_path)))

    async def steps(user):
        user.find(text("it", "settings")).click()
        await user.should_see(text("it", "change_help"))
        with user:
            next(iter(user.find(ui.select).elements)).value = "en"
        write_folder(user, tmp_path / "other")
        user.find(text("it", "save")).click()
        await user.should_see(text("en", "saved"))
        await user.should_see(text("en", "change_help"))
        user.find(text("en", "home")).click()
        await user.should_see(text("en", "home_help", folder=tmp_path / "other"))

    use(file, steps)
    assert read_settings(file) == Settings("en", str(tmp_path / "other"))


def test_settings_that_cannot_be_saved(file, tmp_path):
    file.parent.write_text("a file where the folder should be", encoding="utf-8")

    async def steps(user):
        user.find(text("it", "continue")).click()
        await user.should_see("Le impostazioni non sono state salvate")
        await user.should_see(text("it", "welcome"))

    use(file, steps)


def test_the_other_modules_do_not_import_the_app():
    root = Path(jobscreener.__file__).parent
    modules = [path for path in root.rglob("*.py") if root / "app" not in path.parents]
    assert modules
    for path in modules:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [f"{node.module}.{alias.name}" for alias in node.names]
            else:
                continue
            for name in names:
                assert not f"{name}.".startswith(("nicegui.", "webview.", "jobscreener.app.")), path
