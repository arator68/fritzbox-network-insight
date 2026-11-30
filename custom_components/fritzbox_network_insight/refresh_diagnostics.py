"""Read-only diagnostic timestamps, scoped to a coordinator's current runtime."""
from datetime import datetime, timezone

SOURCES = ("tr064", "mesh", "snmp", "fdb", "live_port", "icmp", "wlan", "tplink")


class RefreshDiagnostics:
    def __init__(self):
        self.records = {}

    def attempt(self, source, target="router"):
        record = self.records.setdefault(source, {}).setdefault(target, {})
        record.update(last_attempt=datetime.now(timezone.utc).isoformat(), result="pending")
        return record["last_attempt"]

    def finish(self, source, target="router", *, result="success", observed_at=None):
        record = self.records.setdefault(source, {}).setdefault(target, {})
        record["result"] = result
        record["last_completed"] = datetime.now(timezone.utc).isoformat()
        if result == "success":
            record["last_success"] = observed_at or record["last_completed"]

    def snapshot(self, source):
        records = self.records.get(source, {})
        if not records:
            return {}
        latest = max(records.values(), key=lambda row: row.get("last_attempt", ""))
        result = {key: latest[key] for key in ("last_attempt", "last_completed", "result") if key in latest}
        successes = [row["last_success"] for row in records.values() if "last_success" in row]
        if successes:
            result["last_success"] = max(successes)
        result["targets"] = {key: dict(row) for key, row in sorted(records.items())}
        return result
