import json
import os

import pytest

from jobscreener.app import selection
from jobscreener.app.selection import select
from jobscreener.companies import write_companies
from jobscreener.profile import write_profile

PROFILE = {
    "search": {"positions": ["infermiere"], "countries": ["IT"]},
    "skill": [{"name": "Nursing", "weight": 1, "words": ["infermiere"]}],
}


def save_profile(directory, texts=("un infermiere",)):
    write_profile(directory / "profile.toml", PROFILE)
    save_search(directory, "2026-12-26", texts)
    return directory


def save_search(directory, day, texts):
    items = [
        {
            "id": str(n),
            "title": "Posting",
            "description": text,
            "creationDate": 0,
            "locationMap": {},
        }
        for n, text in enumerate(texts)
    ]
    file = directory / f"postings/eures/it-infermiere/{day}.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps([{"numberRecords": len(items), "jvs": items}]), encoding="utf-8")


@pytest.fixture
def readings(monkeypatch):
    """Return the list of the directories read, which a selection kept is not."""
    read = []
    original = selection.read_postings

    def count(targets, directory):
        read.append(directory.parent.name)
        return original(targets, directory)

    monkeypatch.setattr(selection, "read_postings", count)
    return read


def test_the_selection_is_kept_until_a_file_changes(tmp_path, readings):
    ada = save_profile(tmp_path / "Ada")
    first = select(ada)
    assert (len(first.matches), first.never, str(first.day)) == (1, 0, "2026-12-26")
    assert select(ada) is first
    assert readings == ["Ada"]

    # A new download, a change of the profile and one of the companies are read again.
    save_search(ada, "2026-12-27", ("un infermiere", "due infermiere"))
    second = select(ada)
    assert (len(second.matches), str(second.day)) == (2, "2026-12-27")
    write_profile(ada / "profile.toml", PROFILE | {"exclude": {"title_words": ["posting"]}})
    assert len(select(ada).rejections) == 2
    write_companies(ada / "companies.toml", [{"name": "One", "source": "lever", "board": "one"}])
    assert select(ada).never == 1
    assert select(ada).never == 1
    assert readings == ["Ada"] * 4


def test_a_download_replaced_on_the_same_day_is_read_again(tmp_path, readings):
    ada = save_profile(tmp_path / "Ada")
    select(ada)
    file = ada / "postings/eures/it-infermiere/2026-12-26.json"
    before = file.stat()
    save_search(ada, "2026-12-26", ("un infermiere", "due infermiere"))
    # Also when the clock of the file system is too coarse to tell the two writes apart.
    os.utime(file, ns=(before.st_atime_ns, before.st_mtime_ns))
    assert len(select(ada).matches) == 2


def test_only_the_last_profile_is_kept(tmp_path, readings):
    ada, bob = save_profile(tmp_path / "Ada"), save_profile(tmp_path / "Bob")
    select(ada)
    select(bob)
    select(bob)
    select(ada)
    assert readings == ["Ada", "Bob", "Ada"]
    assert list(selection._last) == [ada]


def test_an_error_is_not_kept(tmp_path, readings):
    ada = save_profile(tmp_path / "Ada")
    (ada / "companies.toml").write_text("company = 1\n", encoding="utf-8")
    for _ in range(2):
        with pytest.raises(ValueError, match="must be written as"):
            select(ada)
    (ada / "companies.toml").unlink()
    assert len(select(ada).matches) == 1
