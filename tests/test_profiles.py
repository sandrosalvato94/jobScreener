import pytest

from jobscreener.profiles import (
    activate,
    active_name,
    active_profile,
    new_name,
    profile_names,
)


@pytest.fixture
def data(tmp_path):
    for name in ("editoria", "Alessandro"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "profile.toml").touch()
    (tmp_path / "report-preview").mkdir()
    (tmp_path / "file.txt").touch()
    return tmp_path


def test_the_profiles_are_the_directories_with_a_profile(data):
    assert profile_names(data) == ["Alessandro", "editoria"]
    assert profile_names(data / "missing") == []


@pytest.mark.parametrize("name", ["Società 2", "a_b-c", "report-preview", "x" * 50])
def test_a_valid_name(data, name):
    assert new_name(data, f"  {name} ") == name


@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("", "only letters"),
        ("   ", "only letters"),
        ("..", "only letters"),
        ("a/b", "only letters"),
        ("a\\b", "only letters"),
        ("a\nb", "only letters"),
        ("x" * 51, "at most 50"),
        ("Con", "reserved by Windows"),
        ("lpt1", "reserved by Windows"),
        ("EDITORIA", "'editoria' already exists"),
    ],
)
def test_a_wrong_name(data, name, problem):
    with pytest.raises(ValueError, match=problem):
        new_name(data, name)


def test_the_active_profile(data):
    with pytest.raises(ValueError, match="no profile is active: open the notebook"):
        active_profile(data)
    activate(data, "editoria")
    assert (data / "active.txt").read_bytes() == b"editoria\n"
    assert active_profile(data) == data / "editoria"
    (data / "editoria" / "profile.toml").unlink()
    with pytest.raises(ValueError, match="does not exist any more: open the notebook"):
        active_profile(data)


@pytest.mark.parametrize("content", [b"\xef\xbb\xbfALESSANDRO\r\n", b"Alessandro"])
def test_the_active_file_written_by_hand(data, content):
    (data / "active.txt").write_bytes(content)
    assert active_name(data) == "Alessandro"


@pytest.mark.parametrize("content", [b"", b"..", b"\xff\xfe"])
def test_a_wrong_active_file(data, content):
    (data / "active.txt").write_bytes(content)
    assert active_name(data) is None
