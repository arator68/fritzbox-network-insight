"""Bounded, per-entry timing of one successful setup, independent of polling."""
from copy import deepcopy
from datetime import datetime, timezone
from time import monotonic


class StartupDiagnostics:
    """Measure elapsed wall time without changing the order of setup work."""

    def __init__(self):
        self._started = monotonic()
        self._started_at = datetime.now(timezone.utc).isoformat()
        self._phase = None
        self._refresh_phase = None
        self._phases = {}
        self._refresh_phases = {}
        self._refresh_active = False
        self._snapshot = None
        self._listeners = []

    @staticmethod
    def _close(current, phases, now):
        if current is not None:
            name, started = current
            phases[name] = round(phases.get(name, 0) + now - started, 3)

    def mark(self, name):
        if self._snapshot is not None:
            return
        now = monotonic()
        self._close(self._phase, self._phases, now)
        self._phase = (name, now)

    def begin_refresh(self):
        self._refresh_active = self._snapshot is None

    def mark_refresh(self, name):
        if not self._refresh_active:
            return
        now = monotonic()
        self._close(self._refresh_phase, self._refresh_phases, now)
        self._refresh_phase = (name, now)

    def end_refresh(self):
        if self._refresh_active:
            self._close(self._refresh_phase, self._refresh_phases, monotonic())
        self._refresh_phase = None
        self._refresh_active = False

    def finish(self):
        if self._snapshot is not None:
            return
        self.end_refresh()
        now = monotonic()
        self._close(self._phase, self._phases, now)
        self._snapshot = {
            "started_at": self._started_at,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "duration_seconds": round(now - self._started, 3),
            "setup_phases_seconds": dict(self._phases),
            "first_refresh_phases_seconds": dict(self._refresh_phases),
        }
        for listener in tuple(self._listeners):
            listener()

    def snapshot(self):
        return deepcopy(self._snapshot)

    def subscribe(self, listener):
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)
