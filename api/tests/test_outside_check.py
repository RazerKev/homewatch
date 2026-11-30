"""Tests for app/outside_check.py: the watchdog checking in with healthchecks.io.

Nothing goes over the network here: urlopen is swapped for a fake that records each call.
"""

import io
import urllib.error
import urllib.request

import pytest

from app.outside_check import OutsideCheck

URL = "https://hc-ping.com/secret-check-id-123"


def answer(text: bytes):
    """A fake urlopen that answers like healthchecks.io and records each URL it's given."""
    calls = []

    def fake_urlopen(url, timeout):
        calls.append(url)
        return io.BytesIO(text)  # readable, and works in a with-block like a real response

    return fake_urlopen, calls


def secret_in_logs(caplog) -> bool:
    return any("secret-check-id-123" in str(record.__dict__) for record in caplog.records)


def test_pings_at_most_once_a_minute(monkeypatch):
    fake_urlopen, calls = answer(b"OK")
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    check = OutsideCheck(URL)

    assert check.ping(now=1000.0) is True
    assert check.ping(now=1030.0) is False  # 30 s later, the next watchdog check: too soon
    assert check.ping(now=1061.0) is True
    assert calls == [URL, URL]


def test_a_failed_ping_never_stops_the_watchdog(monkeypatch, caplog):
    def network_down(url, timeout):
        raise urllib.error.URLError("network down")

    monkeypatch.setattr(urllib.request, "urlopen", network_down)
    check = OutsideCheck(URL)

    assert check.ping(now=1000.0) is False  # no exception reaches the watchdog's loop
    assert "outside check ping failed" in caplog.text
    assert not secret_in_logs(caplog)


def test_a_failed_ping_is_tried_again_after_the_next_check(monkeypatch):
    calls = []

    def fails_once(url, timeout):
        calls.append(url)
        if len(calls) == 1:
            raise urllib.error.URLError("network down")
        return io.BytesIO(b"OK")

    monkeypatch.setattr(urllib.request, "urlopen", fails_once)
    check = OutsideCheck(URL)

    assert check.ping(now=1000.0) is False
    assert check.ping(now=1030.0) is True  # not held back by the once-a-minute spacing
    assert len(calls) == 2


@pytest.mark.parametrize("reply", [b"OK (not found)", b"OK (rate limited)"])
def test_warns_when_healthchecks_ignores_the_ping(monkeypatch, caplog, reply):
    # healthchecks.io answers 200 even when it ignores a ping, e.g. for a mistyped ID.
    fake_urlopen, _ = answer(reply)
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    assert OutsideCheck(URL).ping(now=1000.0) is True
    assert "outside check ignored the ping" in caplog.text
    assert not secret_in_logs(caplog)
