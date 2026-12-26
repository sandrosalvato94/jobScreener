import pytest
import requests


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Make every request fail: a test that needs a reply replaces Session.request."""

    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to use the network")

    monkeypatch.setattr(requests.Session, "request", refuse)
