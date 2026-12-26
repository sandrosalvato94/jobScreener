import string

import pytest

from jobscreener.app import data_folder
from jobscreener.app.data_folder import FolderError
from jobscreener.app.settings import (
    Settings,
    read_settings,
    settings_file,
    system_language,
    write_settings,
)
from jobscreener.app.texts import LANGUAGES, text, texts


def test_the_settings_are_read_as_written(tmp_path):
    file = tmp_path / "new" / "settings.json"
    settings = Settings("it", str(tmp_path / "Società"))
    write_settings(file, settings)
    assert read_settings(file) == settings
    assert settings.folder == tmp_path / "Società"
    assert [path.name for path in file.parent.iterdir()] == ["settings.json"]


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{",
        "[]",
        "{}",
        '{"language": "it"}',
        '{"language": "xx", "data": "/data"}',
        '{"language": ["it"], "data": "/data"}',
        '{"language": "it", "data": ""}',
        '{"language": "it", "data": 1}',
    ],
)
def test_damaged_settings_are_asked_again(tmp_path, content):
    file = tmp_path / "settings.json"
    file.write_text(content, encoding="utf-8")
    assert read_settings(file) is None


def test_missing_settings(tmp_path):
    assert read_settings(tmp_path / "settings.json") is None


def test_the_file_of_the_settings_is_in_the_folder_of_the_user(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert settings_file() == tmp_path / "jobScreener" / "settings.json"


def test_the_language_of_the_system_is_one_of_the_app():
    assert system_language() in LANGUAGES


@pytest.mark.parametrize(
    ("system", "language"), [("it_IT.UTF-8", "it"), ("en_GB", "en"), ("fr_FR", "en"), ("", "en")]
)
def test_the_language_of_linux(monkeypatch, system, language):
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.delenv("LC_ALL", raising=False)
    monkeypatch.setenv("LANG", system)
    assert system_language() == language


def _names(value):
    return {name for _, name, _, _ in string.Formatter().parse(value) if name}


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_has_the_same_texts(language):
    others = texts("it")
    assert texts(language).keys() == others.keys()
    assert all(value.strip() for value in texts(language).values())
    for key, value in texts(language).items():
        assert _names(value) == _names(others[key]), key


def test_a_text_with_a_value():
    assert "/data" in text("it", "home_help", folder="/data")


def test_a_new_folder_is_created(tmp_path):
    folder = tmp_path / "jobScreener"
    assert data_folder.prepare(f" {folder} ") == folder
    assert folder.is_dir()
    assert list(folder.iterdir()) == []


@pytest.mark.parametrize("written", ["", "  ", "data", "../data"])
def test_a_relative_folder_is_refused(written):
    with pytest.raises(FolderError, match="folder_not_absolute"):
        data_folder.prepare(written)
    assert data_folder.profiles_in(written) == []


def test_a_folder_that_cannot_be_used(tmp_path):
    file = tmp_path / "file.txt"
    file.touch()
    with pytest.raises(FolderError, match="folder_is_file"):
        data_folder.prepare(str(file))
    with pytest.raises(FolderError, match="folder_parent_missing"):
        data_folder.prepare(str(tmp_path / "missing" / "data"))
    with pytest.raises(FolderError, match="folder_missing"):
        data_folder.prepare(str(tmp_path / "missing"), create=False)
    assert not (tmp_path / "missing").exists()


def test_a_folder_that_cannot_be_written(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr("pathlib.Path.touch", refuse)
    with pytest.raises(FolderError, match="folder_not_writable"):
        data_folder.prepare(str(tmp_path))


def test_a_folder_in_onedrive(tmp_path, monkeypatch):
    for name in data_folder.ONEDRIVE_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    assert not data_folder.is_synchronized(str(tmp_path / "data"))
    monkeypatch.setenv("OneDrive", str(tmp_path / "OneDrive"))
    assert data_folder.is_synchronized(str(tmp_path / "OneDrive" / "data"))
    assert not data_folder.is_synchronized(str(tmp_path / "OneDrive2"))


def test_the_profiles_already_there(tmp_path):
    (tmp_path / "Ada").mkdir()
    (tmp_path / "Ada" / "profile.toml").touch()
    assert data_folder.profiles_in(str(tmp_path)) == ["Ada"]
    assert data_folder.profiles_in(str(tmp_path / "missing")) == []


def test_a_folder_not_available_any_more(tmp_path):
    assert data_folder.is_available(tmp_path)
    assert not data_folder.is_available(tmp_path / "missing")
