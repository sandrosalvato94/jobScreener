from datetime import date

import pytest

from jobscreener import download
from jobscreener.companies import Company
from jobscreener.download import Result, download_postings, summary
from jobscreener.sources import SourceError

ONE = Company("One", "greenhouse", "one")
TWO = Company("Two", "lever", "two")
DAY = date(2026, 12, 26)


@pytest.fixture
def replies(monkeypatch):
    """Replies of the boards, by name. A board without a reply fails."""
    content = {}

    def fetch(source, board):
        if board not in content:
            raise SourceError("board not found")
        return content[board]

    monkeypatch.setattr(download, "fetch_postings", fetch)
    return content


def test_saves_the_original_reply(tmp_path, replies):
    replies["one"] = (b'{"jobs":\r\n []}', 0)
    replies["two"] = (b"[{}]", 1)
    assert download_postings([ONE, TWO], tmp_path, DAY) == [Result(ONE, 0), Result(TWO, 1)]
    assert (tmp_path / "greenhouse/one/2026-12-26.json").read_bytes() == b'{"jobs":\r\n []}'
    assert (tmp_path / "lever/two/2026-12-26.json").read_bytes() == b"[{}]"


def test_uses_the_current_day(tmp_path, replies):
    replies["two"] = (b"[]", 0)
    before = date.today()
    download_postings([TWO], tmp_path)
    after = date.today()
    (file,) = (tmp_path / "lever/two").iterdir()
    assert file.name in {f"{before}.json", f"{after}.json"}


def test_a_new_day_adds_a_file_and_the_same_day_replaces_it(tmp_path, replies):
    replies["two"] = (b"[]", 0)
    download_postings([TWO], tmp_path, date(2026, 12, 25))
    download_postings([TWO], tmp_path, DAY)
    replies["two"] = (b"[{}]", 1)
    download_postings([TWO], tmp_path, DAY)
    files = {file.name: file.read_bytes() for file in (tmp_path / "lever/two").iterdir()}
    assert files == {"2026-12-25.json": b"[]", "2026-12-26.json": b"[{}]"}


def test_a_failure_does_not_stop_the_others_or_change_files(tmp_path, replies):
    replies["one"] = (b'{"jobs": []}', 0)
    download_postings([ONE], tmp_path, DAY)
    del replies["one"]
    replies["two"] = (b"[{}]", 1)
    results = download_postings([ONE, TWO], tmp_path, DAY)
    assert results == [Result(ONE, error="board not found"), Result(TWO, 1)]
    assert (tmp_path / "greenhouse/one/2026-12-26.json").read_bytes() == b'{"jobs": []}'


def test_summary():
    results = [Result(ONE, error="board not found"), Result(TWO, 3)]
    assert summary(results) == (
        "One: FAILED, board not found\nTwo: 3 postings\n1 downloaded, 1 failed, 3 postings"
    )
