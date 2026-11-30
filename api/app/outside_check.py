"""Outside check: who watches the watchdog?

The watchdog alerts when a home goes quiet, but it can't alert about its own outage: if
the server, Docker or the watchdog itself stops, nothing is left to send the alert. So
after each successful check the watchdog pings an outside service (healthchecks.io), at
most once a minute. If the pings stop, that service sends the alert instead. This is a
dead man's switch.

The ping URL works like a password (anyone who has it could send fake "I'm alive" pings),
so it lives in .env only and never appears in logs.
"""

import logging
import urllib.request

from .alerts import describe_error

log = logging.getLogger("homewatch.outside_check")


class OutsideCheck:
    def __init__(self, url: str, *, min_interval_s: float = 60.0, timeout_s: float = 10.0) -> None:
        self._url = url
        self._min_interval_s = min_interval_s  # healthchecks.io asks for 5 pings a minute at most
        self._timeout_s = timeout_s
        self._last_ping: float | None = None  # time.monotonic() of the last ping that got through

    def ping(self, now: float) -> bool:
        """Ping, unless the last ping was less than `min_interval_s` ago. True if one went out.

        Never raises: a hiccup at the monitoring service must not stop the watchdog. A ping
        that fails is tried again after the next check.
        """
        if self._last_ping is not None and now - self._last_ping < self._min_interval_s:
            return False
        try:
            with urllib.request.urlopen(self._url, timeout=self._timeout_s) as response:  # noqa: S310 (URL is operator config)
                answer = response.read(64).decode("ascii", "replace").strip()
        except Exception as exc:  # noqa: BLE001 — any failure means "try again next check"
            log.warning("outside check ping failed; will retry", extra={"error": describe_error(exc)})
            return False
        self._last_ping = now
        if answer != "OK":
            # healthchecks.io answers 200 even when it ignores a ping, e.g. "OK (not found)"
            # for a mistyped check ID. Say so loudly, or the check would stay "New" forever.
            log.warning("outside check ignored the ping", extra={"answer": answer})
        return True
