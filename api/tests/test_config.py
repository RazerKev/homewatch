"""Tests for app/config.py, the settings the API and watchdog read when they start."""

import pytest
from pydantic import ValidationError

from app.config import Settings

DB = "postgresql+psycopg://user:pass@localhost:5432/test"  # any value: nothing connects in these tests

def test_rejects_ntfy_url_without_https():
    # The pilot bug: NTFY_URL wasn't a full web address, so every alert failed to send.
    with pytest.raises(ValidationError):
        Settings(database_url=DB, ntfy_url="ntfy.sh/homewatch-test")

def test_error_does_not_show_the_topic():
    # The topic works like a password, so it must never end up in a log.
    with pytest.raises(ValidationError) as error:
        Settings(database_url=DB, ntfy_url="ntfy,sh/secret-topic-123")
    assert "secret-topic-123" not in str(error.value)

def test_accepts_full_ntfy_url():
    # The pilot bug: NTFY_URL wasn't a full web address, so every alert failed to send.
    settings = Settings(database_url=DB, ntfy_url="https://ntfy.sh/homewatch-test")
    assert settings.ntfy_url.get_secret_value() == "https://ntfy.sh/homewatch-test"  # round-trip through SecretStr

def test_blank_ntfy_url_means_no_phone_alerts():
    # The pilot bug: Docker Compose passes unset variables as empty strings, so the validator must convert "" to None.
    settings = Settings(database_url=DB, ntfy_url="")
    assert settings.ntfy_url is None

def test_rejects_healthcheck_url_without_https():
    # Same lesson as NTFY_URL: a half-pasted URL should stop the watchdog at startup.
    with pytest.raises(ValidationError):
        Settings(database_url=DB, healthcheck_url="hc-ping.com/check-id")

def test_healthcheck_error_does_not_show_the_check_id():
    # Anyone with the ping URL could send fake "I'm alive" pings, so it stays out of logs.
    with pytest.raises(ValidationError) as error:
        Settings(database_url=DB, healthcheck_url="hc-ping,com/secret-check-id-123")
    assert "secret-check-id-123" not in str(error.value)

def test_blank_healthcheck_url_means_no_outside_check():
    settings = Settings(database_url=DB, healthcheck_url="")
    assert settings.healthcheck_url is None