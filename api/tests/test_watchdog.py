from app.alerts import LogSink, NtfySink
from app.config import Settings
from app.outside_check import OutsideCheck
from app.watchdog import build_outside_check, build_sinks

DB = "postgresql+psycopg://user:pass@localhost:5432/test"

def test_without_ntfy_url_alerts_only_go_to_the_log():
    sinks = build_sinks(Settings(database_url=DB))
    assert [type(sink) for sink in sinks] == [LogSink]

def test_with_ntfy_url_alerts_also_go_to_the_phone():
    sinks = build_sinks(
        Settings(database_url=DB, ntfy_url="https://ntfy.sh/homewatch-test")
    )
    assert [type(sink) for sink in sinks] == [LogSink, NtfySink]

def test_without_healthcheck_url_there_is_no_outside_check():
    assert build_outside_check(Settings(database_url=DB)) is None

def test_with_healthcheck_url_the_watchdog_checks_in_outside():
    check = build_outside_check(
        Settings(database_url=DB, healthcheck_url="https://hc-ping.com/test-check-id")
    )
    assert isinstance(check, OutsideCheck)
