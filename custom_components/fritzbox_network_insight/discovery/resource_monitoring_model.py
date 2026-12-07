"""Evidence-based system resource capabilities and direct read plans.

Only CPU and RAM are published in this first monitoring stage. Physical
sensor decoding remains diagnostic until its semantics are verified.
"""
from __future__ import annotations

from dataclasses import dataclass

from .resource_diagnostics import SYS_OBJECT_ID, WALKS as STANDARD
from .resource_vendor_tplink import MONITORING_KINDS, WALKS as TPLINK

RAM_TYPE = "1.3.6.1.2.1.25.2.1.2"  # hrStorageRam
MAX_METRICS = 32
MAX_OIDS = 64
MAX_INDEX = 2147483647


@dataclass(frozen=True)
class Metric:
    provider: str
    kind: str
    index: str
    oids: tuple[str, ...]
    # Vendor identity is read again alongside the values before publication.
    system_oid: str | None = None

    @property
    def key(self):
        return f"{self.provider}_{self.kind}_{self.index}"


def integer(value, low=0, high=MAX_INDEX):
    if isinstance(value, bool):
        return None
    text = str(value)
    if not text.isascii() or not text.isdecimal() or len(text) > 10:
        return None
    number = int(text)
    return number if low <= number <= high else None


def _index(value):
    return isinstance(value, str) and integer(value, 1) is not None and str(int(value)) == value


def _rows(snapshot, name, field="rows"):
    table = snapshot.get("tables", {}).get(name, {})
    if table.get("status") not in {"ok", "partial_invalid_values"}:
        return {}
    rows = table.get(field, {})
    return rows if isinstance(rows, dict) else {}


def standard_plan(snapshot):
    """Use actual processor rows and explicitly typed physical RAM rows."""
    metrics = []
    for index, value in _rows(snapshot, "processor_load").items():
        if _index(index) and integer(value, 0, 100) is not None:
            metrics.append(Metric("standard", "cpu_1_minute", index,
                                  (STANDARD["processor_load"] + "." + index,)))
    storage = _rows(snapshot, "storage_table")
    base = STANDARD["storage_table"]
    for row, value in storage.items():
        if not isinstance(row, str) or not row.startswith("2."):
            continue
        index = row[2:]
        if not _index(index) or str(value).lstrip(".") != RAM_TYPE:
            continue
        units = integer(storage.get("4." + index), 1)
        size = integer(storage.get("5." + index), 1)
        used = integer(storage.get("6." + index))
        if units is None or size is None or used is None or used > size:
            continue
        metrics.append(Metric("standard", "memory_utilization", index,
                              tuple(f"{base}.{column}.{index}" for column in (2, 4, 5, 6))))
    return tuple(metrics)


def _category(kind):
    return "cpu" if kind.startswith("cpu_") else "ram"


def vendor_plan(snapshot, standard):
    """Prefer standard CPU/RAM by category, never merge units or index spaces."""
    if snapshot.get("provider") != "tplink":
        return ()
    identity = snapshot.get("sys_object_id", {})
    oid = identity.get("value")
    from .resource_vendor_tplink import matches_enterprise
    if identity.get("status") != "ok" or not oid or not matches_enterprise(oid):
        return ()
    covered = {_category(metric.kind) for metric in standard}
    metrics = []
    for kind in MONITORING_KINDS:
        base = TPLINK[kind]
        if _category(kind) in covered:
            continue
        for index, value in _rows(snapshot, kind, "values_percent").items():
            if _index(index) and integer(value, 0, 100) is not None:
                metrics.append(Metric("tplink", kind, index, (base + "." + index,), oid))
    return tuple(metrics)


def bounded_plan(standard, vendor):
    plan = tuple(sorted((*standard, *vendor), key=lambda metric: metric.key))
    oids = {oid for metric in plan for oid in metric.oids}
    if len(plan) > MAX_METRICS or len(oids) > MAX_OIDS:
        return None  # Do not silently drop units.
    return plan


def read_oids(plan):
    return tuple(dict.fromkeys(
        ([SYS_OBJECT_ID] if any(m.system_oid for m in plan) else [])
        + [oid for metric in plan for oid in metric.oids]
    ))


def evaluate(plan, observations):
    """Produce only current, valid values from exact observed OID instances."""
    values = {}
    identity = str(observations.get(SYS_OBJECT_ID, "")).lstrip(".")
    for metric in plan:
        if metric.system_oid is not None and identity != metric.system_oid:
            continue
        raw = [observations.get(oid) for oid in metric.oids]
        if metric.provider == "standard" and metric.kind == "memory_utilization":
            kind, units, size, used = raw
            units, size, used = integer(units, 1), integer(size, 1), integer(used)
            if (str(kind).lstrip(".") != RAM_TYPE or units is None or size is None
                    or used is None or used > size):
                continue
            value = round(100 * used / size, 2)
        else:
            value = integer(raw[0], 0, 100)
            if value is None:
                continue
        values[metric.key] = {"value": value, "provider": metric.provider,
                              "metric": metric.kind, "index": metric.index,
                              "oids": list(metric.oids)}
    return values
