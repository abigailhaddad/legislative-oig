import pytest
import requests

from src import http


class Resp:
    def __init__(self, status=200, text="ok"):
        self.status_code, self.text = status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


@pytest.fixture
def calls(monkeypatch):
    monkeypatch.setattr(http, "RETRY_WAIT", 0)
    monkeypatch.setattr(http.time, "sleep", lambda s: None)
    seen = []
    return seen, lambda outcomes: monkeypatch.setattr(http.requests, "get", lambda *a, **k: seen.append(1) or _next(outcomes))


def _next(outcomes):
    o = outcomes.pop(0)
    if isinstance(o, Exception):
        raise o
    return o


def test_dropped_connection_is_retried(calls):
    seen, setup = calls
    setup([requests.exceptions.ChunkedEncodingError("IncompleteRead"), Resp(text="page")])
    assert http.get("https://example.gov/") == "page"
    assert len(seen) == 2


def test_dropped_connection_raises_after_last_attempt(calls):
    seen, setup = calls
    setup([requests.exceptions.ConnectionError("reset")] * 3)
    with pytest.raises(requests.exceptions.ConnectionError):
        http.get("https://example.gov/")
    assert len(seen) == 3


def test_http_error_is_not_retried(calls):
    seen, setup = calls
    setup([Resp(status=403), Resp(text="never")])
    with pytest.raises(requests.HTTPError):
        http.get("https://example.gov/")
    assert len(seen) == 1
