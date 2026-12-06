"""Read-only diagnostic timestamps, scoped to a coordinator's current runtime."""
from copy import deepcopy
from datetime import datetime, timezone
from time import monotonic

SOURCES = ("tr064", "mesh", "snmp", "fdb", "live_port", "icmp", "wlan", "tplink")


class RefreshDiagnostics:
    def __init__(self):
        self.records = {}
        self._started = {}
        self._cleanup = {}
        self._tr064_phases = {}
        self._cycle = {}
        self._cycle_started = None
        self._cycle_previous_start = None
        self._cycle_phase = None
        self._optional = {}
        self._optional_started = {}
        self._snmp_activity = {}
        self.snmp_scheduler_snapshot = None

    def optional_begin(self, name):
        self._optional_started[name] = monotonic()
        self._optional[name] = {"started_at": datetime.now(timezone.utc).isoformat(),
                                "result": "running"}

    def optional_finish(self, name, result):
        started = self._optional_started.pop(name, None)
        if started is not None:
            self._optional[name].update(result=result,
                completed_at=datetime.now(timezone.utc).isoformat(),
                duration_seconds=round(monotonic()-started, 3))

    def record_snmp_activity(self, group, target, **fields):
        """Keep latest observation per kind and MAC, not an unbounded history."""
        self._snmp_activity.setdefault(group, {})[target] = {
            "recorded_at": datetime.now(timezone.utc).isoformat(), **deepcopy(fields)}

    def begin_cycle(self):
        now = monotonic()
        interval = None if self._cycle_previous_start is None else round(now - self._cycle_previous_start, 3)
        self._cycle_previous_start = now
        self._cycle_started = now
        self._cycle_phase = None
        self._cycle = {"started_at": datetime.now(timezone.utc).isoformat(),
                       "result": "running", "phases_seconds": {}}
        if interval is not None:
            self._cycle["start_interval_seconds"] = interval

    def mark_cycle(self, phase):
        if self._cycle_started is None:
            return
        now = monotonic()
        if self._cycle_phase is not None:
            name, started = self._cycle_phase
            phases = self._cycle["phases_seconds"]
            phases[name] = round(phases.get(name, 0) + now - started, 3)
        self._cycle_phase = (phase, now)

    def finish_cycle(self, result):
        if self._cycle_started is None:
            return
        self.mark_cycle("completed")
        self._cycle.update(result=result, completed_at=datetime.now(timezone.utc).isoformat(),
                           duration_seconds=round(monotonic() - self._cycle_started, 3))
        self._cycle_started = None
        self._cycle_phase = None

    def set_tr064_phases(self, phases):
        self._tr064_phases = dict(phases)

    def set_cleanup(self, result):
        self._cleanup = dict(result)

    def forget(self, macs):
        def retired(target):
            return isinstance(target, str) and target.split("/", 1)[0] in macs
        for records in self.records.values():
            for target in list(records):
                if retired(target):
                    records.pop(target, None)
        self._started = {key: stamp for key, stamp in self._started.items() if not retired(key[1])}
        for records in self._snmp_activity.values():
            for target in list(records):
                if retired(target):
                    records.pop(target, None)

    def attempt(self, source, target="router"):
        record = self.records.setdefault(source, {}).setdefault(target, {})
        for key in ("last_completed", "duration_seconds", "phase", "error_type", "reason", "worker_phase"):
            record.pop(key, None)
        self._started[(source, target)] = monotonic()
        record.update(last_attempt=datetime.now(timezone.utc).isoformat(), result="pending")
        return record["last_attempt"]

    def finish(self, source, target="router", *, result="success", observed_at=None,
               phase=None, error_type=None, reason=None, worker_phase=None):
        record = self.records.setdefault(source, {}).setdefault(target, {})
        record["result"] = result
        record["last_completed"] = datetime.now(timezone.utc).isoformat()
        started = self._started.get((source, target))
        if started is not None:
            record["duration_seconds"] = round(monotonic() - started, 3)
        for key, value in (("phase", phase), ("error_type", error_type),
                           ("reason", reason), ("worker_phase", worker_phase)):
            if value is None:
                record.pop(key, None)
            else:
                record[key] = value
        if result == "success":
            record["last_success"] = observed_at or record["last_completed"]

    def snapshot(self, source):
        records = self.records.get(source, {})
        if not records:
            return {}
        latest = max(records.values(), key=lambda row: row.get("last_attempt", ""))
        result = {key: latest[key] for key in ("last_attempt", "last_completed", "result", "duration_seconds", "phase", "error_type", "reason", "worker_phase") if key in latest}
        successes = [row["last_success"] for row in records.values() if "last_success" in row]
        if successes:
            result["last_success"] = max(successes)
        result["targets"] = {key: dict(row) for key, row in sorted(records.items())}
        if source == "tr064":
            if self._tr064_phases:
                result["tr064_phases"] = dict(self._tr064_phases)
            if self._cleanup:
                result["cleanup"] = dict(self._cleanup)
            if self._optional:
                result["optional_refreshes"] = {name: dict(row) for name, row in self._optional.items()}
            if self._snmp_activity:
                result["snmp_activity"] = deepcopy(self._snmp_activity)
            if self.snmp_scheduler_snapshot is not None:
                result["snmp_scheduler"] = self.snmp_scheduler_snapshot()
            if self._cycle:
                result["refresh_cycle"] = {**self._cycle,
                    "phases_seconds": dict(self._cycle["phases_seconds"])}
        return result
