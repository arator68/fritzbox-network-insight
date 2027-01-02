"""Finite, per-entry in-memory WAN throughput history for the router card."""
from collections import deque
from datetime import datetime, timedelta, timezone
from math import ceil, floor, isfinite, log10


WINDOW_SECONDS = 3600
DIRECTIONS = ("download", "upload")


def _valid_rate(value):
    if type(value) not in (int, float):
        return None
    try:
        return value if isfinite(value) and value >= 0 else None
    except OverflowError:
        return None


def _axis_step(maximum):
    """Four equally spaced, readable ticks covering observed data."""
    target = max(maximum, 1) / 4
    power = 10.0 ** floor(log10(target))
    for factor in (1, 2, 2.5, 5, 10):
        step = factor * power
        if step >= target:
            return step
    return ceil(target)


class RouterThroughputHistory:
    """Use only the existing refresh samples; never fill missing values.

    One fixed one-hour time axis, separate continuous segments per direction.
    The backend supplies plot coordinates and tick labels for the renderer.
    No extra polling, recorder query or persistence.
    """

    def __init__(self, *, max_gap_seconds):
        self.max_gap_seconds = max_gap_seconds
        self._points = deque(maxlen=256)
        self._last_at = None
        self._last_monotonic = None
        self._last_uptime = None
        self._interrupted = True

    def interrupt(self):
        """Keep valid historical samples but break the next segment."""
        self._interrupted = True

    def clear(self):
        self._points.clear()
        self._last_at = None
        self._last_monotonic = None
        self._last_uptime = None
        self._interrupted = True

    def observe(self, rates, *, observed_at, monotonic_at, device_uptime=None):
        """Accept already converted Mbit/s readings from the router coordinator."""
        if (not isinstance(observed_at, datetime) or observed_at.utcoffset() is None
                or not isfinite(monotonic_at)):
            self.interrupt()
            return {}
        at = observed_at.astimezone(timezone.utc)
        uptime = device_uptime if type(device_uptime) is int and device_uptime >= 0 else None
        if self._last_at is not None:
            wall_elapsed = (at - self._last_at).total_seconds()
            elapsed = monotonic_at - self._last_monotonic
            if wall_elapsed <= 0 or elapsed <= 0:
                # A non-monotonic clock cannot support a chronological chart.
                self.clear()
            elif (wall_elapsed > self.max_gap_seconds or elapsed > self.max_gap_seconds
                    or (uptime is not None and self._last_uptime is not None
                        and uptime < self._last_uptime)):
                self.interrupt()
        self._last_at = at
        self._last_monotonic = monotonic_at
        if uptime is not None:
            self._last_uptime = uptime
        values = {direction: _valid_rate(rates.get(direction)) for direction in DIRECTIONS}
        self._points.append((at, values, self._interrupted))
        self._interrupted = False
        cutoff = at - timedelta(seconds=WINDOW_SECONDS)
        while self._points and self._points[0][0] < cutoff:
            self._points.popleft()
        return self._project(cutoff, at)

    def _project(self, start, end):
        valid_values = [value for _, values, _ in self._points
                        for value in values.values() if value is not None]
        maximum = max(valid_values, default=0)
        step = _axis_step(maximum)
        ceiling = step * 4
        if not isfinite(ceiling):
            ceiling = maximum
        segments = {direction: [] for direction in DIRECTIONS}
        active = {direction: None for direction in DIRECTIONS}
        counts = {direction: 0 for direction in DIRECTIONS}
        # Chart viewBox is 0..1000 in both directions. The frontend only draws.
        for at, values, interrupted in self._points:
            x = round((at - start).total_seconds() / WINDOW_SECONDS * 1000, 3)
            for direction, value in values.items():
                if interrupted or value is None:
                    active[direction] = None
                if value is None:
                    continue
                if active[direction] is None:
                    active[direction] = []
                    segments[direction].append(active[direction])
                active[direction].append({
                    "x": x, "y": round((1 - value / ceiling) * 1000, 3),
                    "mbps": value, "observed_at": at.isoformat(),
                })
                counts[direction] += 1
        return {
            "window_minutes": WINDOW_SECONDS // 60,
            "time_ticks": [(start + timedelta(seconds=offset)).isoformat()
                           for offset in (0, WINDOW_SECONDS / 2, WINDOW_SECONDS)],
            "value_ticks": [round(ceiling * (i / 4), 6) for i in range(4, -1, -1)],
            "segments": segments, "sample_counts": counts,
        }
