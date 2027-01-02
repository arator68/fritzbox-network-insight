"""Bounded in-memory history of observed TR-064 DSL error counters."""
from collections import deque
from math import isfinite


COUNTERS = {
    "crc_local": "dsl_crc_errors",
    "crc_remote": "dsl_remote_crc_errors",
    "fec_local": "dsl_fec_errors",
    "fec_remote": "dsl_remote_fec_errors",
}
WINDOW_SECONDS = 15 * 60


def _counter(value):
    # The all-ones value is also used as an unavailable sentinel by devices.
    return value if type(value) is int and 0 <= value < 0xFFFFFFFF else None


class RouterErrorHistory:
    """Observe the existing refresh cycle; no new requests or persistent data.

    Never estimate a counter at the window boundary. Use only actual samples
    inside the trailing window and expose the observed duration alongside
    the delta, even during startup. The rate is the mean over the last
    valid sampling interval, normalized to one minute.
    """

    def __init__(self, *, max_gap_seconds):
        self.max_gap_seconds = max_gap_seconds
        self.clear()

    def clear(self):
        self._series = {name: deque(maxlen=256) for name in COUNTERS}
        self._last_at = None
        self._uptime = None
        self._retrains = None

    def observe(self, metrics, at):
        if (str(metrics.get("wan_access_type", "")).casefold() != "dsl"
                or str(metrics.get("dsl_status", "")).casefold() != "up"
                or not isfinite(at)):
            self.clear()
            return {}
        uptime = _counter(metrics.get("device_uptime"))
        retrains = _counter(metrics.get("dsl_retrains"))
        if self._last_at is not None:
            elapsed = at - self._last_at
            rebooted = (uptime is not None and self._uptime is not None
                        and uptime < self._uptime)
            resynced = (retrains is not None and self._retrains is not None
                        and retrains != self._retrains)
            if not 0 < elapsed <= self.max_gap_seconds or rebooted or resynced:
                self.clear()
        self._last_at = at
        if uptime is not None:
            self._uptime = uptime
        if retrains is not None:
            self._retrains = retrains
        # A visible decrease means that the counter epoch changed. Reset
        # all histories conservatively; do not assume wraparound or add
        # unobserved values from before a reset.
        values = {name: _counter(metrics.get(key)) for name, key in COUNTERS.items()}
        if any(value is not None and self._series[name]
               and value < self._series[name][-1][1] for name, value in values.items()):
            for series in self._series.values():
                series.clear()

        result = {}
        for name, value in values.items():
            series = self._series[name]
            if value is None:
                series.clear()
                continue
            series.append((at, value))
            while series and series[0][0] < at - WINDOW_SECONDS:
                series.popleft()
            if len(series) < 2:
                continue
            previous_at, previous_value = series[-2]
            first_at, first_value = series[0]
            elapsed = at - previous_at
            window = at - first_at
            result[name] = {
                "per_minute": (value - previous_value) * 60 / elapsed,
                "interval_seconds": elapsed,
                "window_count": value - first_value,
                "window_seconds": window,
                "window_minutes": window / 60,
            }
        return result
