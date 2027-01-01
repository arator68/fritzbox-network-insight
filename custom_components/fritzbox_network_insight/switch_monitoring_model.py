"""Pure standard SNMP counter continuity and per-interface telemetry.

No topology, vendor heuristics, persistent baselines or device traffic attribution.
"""
from __future__ import annotations

from collections.abc import Mapping
import math
import re

MAX_SAMPLE_GAP = 180.0
MIN_SAMPLE_GAP = 1.0
COUNTERS = {"rx": "if_hc_in_octets", "tx": "if_hc_out_octets"}
ERROR_COUNTERS = ("if_in_errors", "if_out_errors", "if_in_discards", "if_out_discards", "dot3_fcs_errors")
UPTIME = "snmp_agent_uptime_ticks"
DISCONTINUITY = "if_counter_discontinuity_ticks"
LAST_CHANGE = "if_last_change_ticks"


def uint(value, bits=32):
    if type(value) is int:
        number = value
    elif (isinstance(value, str) and value.isascii() and value.isdecimal()
          and len(value) <= 20):
        number = int(value)
    else:
        return None
    return number if 0 <= number < 2 ** bits else None


def number(value):
    return value if type(value) in (float, int) and math.isfinite(value) else None


def speed_bps(row):
    high = uint(row.get("if_high_speed_mbps"))
    legacy = uint(row.get("if_speed_bps"))
    if high:
        return high * 1_000_000
    if legacy and legacy != 2 ** 32 - 1:
        return legacy
    return None


def uptime_continuous(before, after, elapsed):
    a, b = uint(before), uint(after)
    if a is None or b is None or elapsed is None or elapsed < 0:
        return False
    # Deliberately suppress rates on 32-bit uptime wrap as well as restarts.
    # A small tolerance covers response latency and TimeTicks quantization.
    return b >= a and abs((b - a) / 100 - elapsed) <= max(2.0, elapsed * 0.05)


def epoch_valid(snapshot):
    start = number(snapshot.get("_uptime_sample"))
    end = number(snapshot.get("_uptime_end_sample"))
    return (start is not None and end is not None
            and uptime_continuous(snapshot.get(UPTIME), snapshot.get("_uptime_end_ticks"),
                                  end - start))


def same_epoch(previous, current):
    start = number(previous.get("_uptime_sample"))
    end = number(current.get("_uptime_sample"))
    return (epoch_valid(previous) and epoch_valid(current)
            and start is not None and end is not None
            and MIN_SAMPLE_GAP <= end - start <= MAX_SAMPLE_GAP
            and uptime_continuous(previous.get(UPTIME), current.get(UPTIME), end - start))


def index_rows(snapshot):
    output = {}
    duplicates = set()
    for row in snapshot.get("interfaces", []):
        if not isinstance(row, dict):
            continue
        index = row.get("if_index")
        if type(index) is not int or not 0 < index < 2 ** 31:
            continue
        if index in output:
            duplicates.add(index)
        output[index] = row
    return {index: row for index, row in output.items() if index not in duplicates}


def stable_interface(previous, current):
    if (previous.get("if_oper_status") != "up" or current.get("if_oper_status") != "up"
            or previous.get("if_admin_status") != "up" or current.get("if_admin_status") != "up"):
        return False
    if not (previous.get("if_name") or previous.get("if_description")):
        return False
    if any(previous.get(field) != current.get(field) for field in
           ("if_name", "if_description", "if_type", "if_connector_present",
            "dot3_duplex_status")):
        return False
    # Do not assume missing discontinuity or link-change markers mean zero.
    for field in (DISCONTINUITY, LAST_CHANGE):
        old, new = uint(previous.get(field)), uint(current.get(field))
        if old is None or new is None or old != new:
            return False
    speed = speed_bps(current)
    return speed is not None and speed == speed_bps(previous)


def rate_for(field, previous_row, row, previous, current):
    before = uint(previous_row.get(field), 64)
    after = uint(row.get(field), 64)
    t0 = number(previous.get("_sample_times", {}).get(field))
    t1 = number(current.get("_sample_times", {}).get(field))
    if before is None or after is None or after < before or t0 is None or t1 is None:
        return None
    elapsed = t1 - t0
    if not MIN_SAMPLE_GAP <= elapsed <= MAX_SAMPLE_GAP:
        return None
    # Counter walks are timestamped at their midpoint, not at the configured interval.
    bps = (after - before) * 8 / elapsed
    speed = speed_bps(row)
    if speed is None or bps > speed:
        return None
    return bps, elapsed


def error_interval(field, old_row, row, previous, current):
    """Measure only a continuous Counter32 interval; do not guess wraps."""
    before, after = uint(old_row.get(field)), uint(row.get(field))
    if (previous.get("columns", {}).get(field) != "ok"
            or current.get("columns", {}).get(field) != "ok"
            or before is None or after is None or after < before):
        return None
    t0 = number(previous.get("_sample_times", {}).get(field))
    t1 = number(current.get("_sample_times", {}).get(field))
    if t0 is None or t1 is None or not MIN_SAMPLE_GAP <= t1 - t0 <= MAX_SAMPLE_GAP:
        return None
    return {"delta": after - before, "sample_seconds": round(t1 - t0, 3)}


# IANA ifType enumerations that identify logical interfaces irrespective of
# a contradictory ifConnectorPresent value. No vendor/model or name list.
_LOGICAL_IF_TYPES = frozenset({
    24,   # softwareLoopback
    53,   # propVirtual
    131,  # tunnel
    135,  # l2vlan
    136,  # l3ipvlan
    161,  # ieee8023adLag
})


def interface_classification(row):
    """Distinguish reported connector evidence from conflicting measurements.

    ifHighSpeed=0 with a reported legacy speed >= 1 Mbit/s is inconsistent
    under IF-MIB. Do not treat this alone as proof of a logical interface:
    corroborate a connector using an exact bridge mapping or EtherLike-MIB
    observation. Without corroboration classify the connector as unknown.
    """
    if row.get("if_type") in _LOGICAL_IF_TYPES:
        return "no_physical_connector", "if_type_logical"
    connector = row.get("if_connector_present")
    if connector is False:
        return "no_physical_connector", "if_connector_present"
    if connector is not True:
        return "unknown", "connector_not_reported"
    high, legacy = uint(row.get("if_high_speed_mbps")), uint(row.get("if_speed_bps"))
    if high == 0 and legacy is not None and legacy >= 1_000_000:
        ports = row.get("bridge_port_numbers")
        if isinstance(ports, list) and any(type(p) is int and 0 < p <= 65535 for p in ports):
            return "physical_connector", "connector_and_bridge_port"
        if row.get("dot3_duplex_status") in {"half", "full"} or uint(row.get("dot3_fcs_errors")) is not None:
            return "physical_connector", "connector_and_etherlike"
        return "unknown", "conflicting_speed_without_corroboration"
    return "physical_connector", "if_connector_present"


def derive_snapshot(previous, current):
    """Only current valid values; never copy previous values into a new sample."""
    result = {key: value for key, value in current.items()
              if not key.startswith("_") and key != "interfaces"}
    rows = index_rows(current)
    old = index_rows(previous) if previous else {}
    epoch = bool(previous and same_epoch(previous, current))
    interfaces = {}
    port_error_intervals = {}
    for index, row in rows.items():
        measured = dict(row)
        scope, evidence = interface_classification(row)
        measured["interface_scope"] = scope
        measured["interface_scope_source"] = evidence
        speed = speed_bps(row)
        if speed is not None:
            measured["reported_speed_bps"] = speed
        if epoch and index in old and stable_interface(old[index], row):
            for direction, field in COUNTERS.items():
                rate = rate_for(field, old[index], row, previous, current)
                if rate is not None:
                    bps, elapsed = rate
                    measured[f"{direction}_rate_mbps"] = round(bps / 1_000_000, 6)
                    measured[f"{direction}_utilization_percent"] = round(bps / speed * 100, 4)
                    measured[f"{direction}_sample_seconds"] = round(elapsed, 3)
            if scope == "physical_connector" and interface_classification(old[index])[0] == scope:
                intervals = {field: value for field in ERROR_COUNTERS
                             if (value := error_interval(field, old[index], row, previous, current)) is not None}
                if intervals:
                    port_error_intervals[index] = intervals
        interfaces[index] = measured
    result["port_error_intervals"] = port_error_intervals
    result["interfaces"] = interfaces
    return result


LINK_WINDOW_SECONDS = 600
LINK_WARNING_CHANGES = 3
MAX_LINK_EVENTS = LINK_WINDOW_SECONDS + 1


def link_observation(snapshot, row):
    """Only explicit up/down state on a verified, administratively enabled port."""
    if (interface_classification(row)[0] != "physical_connector"
            or row.get("if_admin_status") != "up"
            or row.get("if_oper_status") not in {"up", "down"}
            or not (row.get("if_name") or row.get("if_description"))):
        return None
    if any(snapshot.get("columns", {}).get(field) != "ok"
           for field in ("if_admin_status", "if_oper_status")):
        return None
    stamp = number(snapshot.get("_sample_times", {}).get("if_oper_status"))
    if stamp is None:
        return None
    identity = tuple(row.get(field) for field in
                     ("if_name", "if_description", "if_type", "if_connector_present"))
    return identity, row["if_oper_status"], stamp


class LinkStabilityHistory:
    """Bounded runtime-only observations, independent of traffic/error deltas.

    Counts observed state changes, not actual link events between samples.
    No baseline survives a failed sample, target change or invalid epoch.
    """
    def __init__(self):
        self._ports = {}

    def forget(self, mac):
        self._ports.pop(mac, None)

    def observe(self, mac, previous, current):
        previous_ports = self._ports.get(mac, {})
        continuous = previous is not None and same_epoch(previous, current)
        next_ports = {}
        output = {}
        for index, row in index_rows(current).items():
            observation = link_observation(current, row)
            if observation is None:
                continue
            identity, state, stamp = observation
            old = previous_ports.get(index) if continuous else None
            if (old is not None and old["identity"] == identity
                    and MIN_SAMPLE_GAP <= stamp - old["stamp"] <= MAX_SAMPLE_GAP):
                started = old["started"]
                events = [(at, seen) for at, seen in old["events"]
                          if stamp - at <= LINK_WINDOW_SECONDS]
                if state != old["state"]:
                    events.append((stamp, current.get("completed_at")))
                events = events[-MAX_LINK_EVENTS:]
            else:
                started, events = stamp, []
            elapsed = min(LINK_WINDOW_SECONDS, int(stamp - started))
            count = len(events)
            status = ("warning" if count >= LINK_WARNING_CHANGES else
                      "ok" if elapsed >= LINK_WINDOW_SECONDS else "observing")
            next_ports[index] = {"identity": identity, "state": state,
                                 "stamp": stamp, "started": started, "events": events}
            output[index] = {"status": status, "changes": count,
                             "observed_seconds": elapsed,
                             "last_change_observed_at": events[-1][1] if events else None}
        self._ports[mac] = next_ports
        return output


class CounterHistory:
    """Runtime-only baseline per MAC and current target generation."""

    def __init__(self):
        self._previous = {}
        self._link_history = LinkStabilityHistory()

    def forget(self, mac):
        self._previous.pop(mac, None)
        self._link_history.forget(mac)

    def retain(self, macs):
        for mac in set(self._previous) - set(macs):
            self.forget(mac)

    def observe(self, mac, target_generation, snapshot):
        previous_generation, previous = self._previous.get(mac, (None, None))
        if (snapshot.get("result") != "ok" or not epoch_valid(snapshot)):
            self.forget(mac)
            result = derive_snapshot(None, snapshot)
            result["port_link_stability"] = {}
            return result
        baseline = previous if previous_generation == target_generation else None
        result = derive_snapshot(baseline, snapshot)
        result["port_link_stability"] = self._link_history.observe(mac, baseline, snapshot)
        self._previous[mac] = (target_generation, snapshot)
        return result


# Retired standalone metrics from the first switch-monitoring implementation.
REDUNDANT_RATE_METRICS = frozenset({"rx_rate", "tx_rate", "rx_utilization", "tx_utilization"})

# Legacy standalone entities had exactly this stable unique ID.
_OPTIONAL_ID = re.compile(r"host_([0-9a-f]{12})_switch_if_([1-9][0-9]{0,9})_([a-z_]+)")
_CUSTOM_FIELDS = ("name", "icon", "area_id", "labels", "categories",
                  "hidden_by", "device_class")
_NO_COMPUTED_ALIAS = object()


def _custom_aliases(entity, computed_alias):
    aliases = getattr(entity, "aliases", None)
    if not aliases:
        return False
    # Recent HA releases automatically register a computed-name sentinel.
    # Compare by identity; a literal user alias is never treated as a default.
    return not (len(aliases) == 1 and aliases[0] is computed_alias)


# Observed in the SG3428 development build's actual HA entity registry.
# An unexposed entity does not represent an active voice-assistant integration.
_DEFAULT_UNEXPOSED = {"conversation", "cloud.alexa", "cloud.google_assistant"}


def _custom_options(entity, metric):
    options = getattr(entity, "options", None)
    if not options:
        return False
    if not isinstance(options, Mapping):
        return True
    for key, value in options.items():
        if not isinstance(value, Mapping):
            return True
        # Accept only the exact, observed unexposed structure. Explicit exposure,
        # additional settings and unknown namespaces remain protected.
        if (key in _DEFAULT_UNEXPOSED and set(value) == {"should_expose"}
                and value["should_expose"] is False):
            continue
        # The retired rate and utilization entities themselves suggested two
        # decimals. HA stores this integration default in the public sensor
        # options namespace, independently of any user display_precision.
        if (key == "sensor" and metric in REDUNDANT_RATE_METRICS
                and set(value) == {"suggested_display_precision"}
                and type(value["suggested_display_precision"]) is int
                and value["suggested_display_precision"] == 2):
            continue
        # SensorEntity.get_initial_entity_options may initialize a private
        # unit suggestion, not the user-selected sensor unit.
        if (key == "sensor.private" and metric in {"rx_bytes", "tx_bytes", "rx_rate", "tx_rate"}
                and set(value) == {"suggested_unit_of_measurement"}
                and isinstance(value["suggested_unit_of_measurement"], str)
                and bool(value["suggested_unit_of_measurement"])):
            continue
        return True
    return False


def optional_registry_plan(entries, entry_id, domain, optional_metrics,
                           *, computed_alias=_NO_COMPUTED_ALIAS,
                           default_active_metrics=frozenset()):
    """Plan a scoped migration without deleting user-enabled/customized entities.

    New standalone metrics are not registered automatically. Raw fields remain
    present in each interface status sensor. Explicitly retired default-active
    metrics may be removed even when enabled; other enabled legacy metrics and
    all customized or explicitly disabled entries are preserved.
    """
    retained = set()
    obsolete = []
    for entity in entries:
        if (entity.config_entry_id != entry_id or entity.platform != domain
                or entity.domain != "sensor"):
            continue
        match = _OPTIONAL_ID.fullmatch(entity.unique_id or "")
        if match is None:
            continue
        compact, index_text, metric = match.groups()
        index = int(index_text)
        if metric not in (set(optional_metrics) | set(default_active_metrics)) or index >= 2 ** 31:
            continue
        mac = ":".join(compact[i:i+2] for i in range(0, 12, 2)).upper()
        identity = (mac, index, metric)
        expected_entity_id = f"sensor.{domain}_{compact}_switch_if_{index}_{metric}"
        customized = (entity.entity_id != expected_entity_id
                      or any(getattr(entity, key, None) for key in _CUSTOM_FIELDS)
                      or _custom_aliases(entity, computed_alias)
                      or _custom_options(entity, metric))
        default_state = (entity.disabled_by == "integration"
                         or (metric in default_active_metrics and entity.disabled_by is None))
        if default_state and not customized:
            obsolete.append(entity.entity_id)
        else:
            retained.add(identity)
    return retained, obsolete


# Parse an explicit physical interface name, never a vendor/model port table
# or an arithmetic transformation of ifIndex. Ambiguous names stay unshortened.
_PORT_NAME = re.compile(
    r"(?:(?:[a-z][a-z0-9-]*ethernet|ethernet|eth|ge|xe|te|tw|gi|fa|port)\s*"
    r"([0-9]+(?:/[0-9]+){0,3})(?:\s*:\s*copper)?|"
    r"([0-9]+(?:/[0-9]+){0,3}))", re.IGNORECASE | re.ASCII)


def interface_labels(interfaces):
    """Return display labels from observed names; shorten only unique ports.

    Results map ifIndex to (translation key, placeholder text). A logical or
    unverified interface keeps its full reported name. Stack members with
    repeated terminal port numbers retain their full observed port path.
    """
    labels = {}
    paths = {}
    for index, row in interfaces.items():
        name = row.get("if_name") or row.get("if_description") or str(index)
        labels[index] = ("switch_if_status", name)
        if interface_classification(row)[0] != "physical_connector":
            continue
        observed_paths = set()
        for field in ("if_name", "if_description"):
            text = row.get(field)
            match = _PORT_NAME.fullmatch(text.strip()) if isinstance(text, str) else None
            if match:
                observed_paths.add(match.group(1) or match.group(2))
        if len(observed_paths) == 1:
            paths[index] = observed_paths.pop()
    terminal_counts = {}
    path_counts = {}
    for path in paths.values():
        terminal = path.rsplit("/", 1)[-1]
        terminal_counts[terminal] = terminal_counts.get(terminal, 0) + 1
        path_counts[path] = path_counts.get(path, 0) + 1
    for index, path in paths.items():
        if path_counts[path] != 1:
            continue
        terminal = path.rsplit("/", 1)[-1]
        labels[index] = ("switch_physical_port",
                         terminal if terminal_counts[terminal] == 1 else path)
    return labels
