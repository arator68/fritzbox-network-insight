"""Independent periodic standard SNMP switch monitoring and HA sensors."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from time import monotonic

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import DOMAIN
from .snmp_scheduler import Job, Kind, Status
from .rmon_cache import RmonCache
from .switch_port_devices import PortDeviceProjection
from .discovery.switch_monitoring import _read_monitoring, select_target
from .switch_monitoring_model import (
    CounterHistory, uint, optional_registry_plan, MAX_SAMPLE_GAP,
    REDUNDANT_RATE_METRICS, interface_labels,
)

_LOGGER = logging.getLogger(__name__)
SWITCH_SCAN_INTERVAL = timedelta(seconds=60)
STARTUP_SAMPLE_INTERVAL = timedelta(seconds=10)
STARTUP_DEFER_INTERVAL = timedelta(seconds=5)
STARTUP_MAX_SECONDS = 120
STARTUP_MAX_ATTEMPTS = 4
MAX_PARALLEL_SWITCHES = 2
SNMP_LOCK_WAIT = 15

# field -> (snapshot key, unit, device class, legacy default enabled)
# Non-status metrics exist only to preserve user-customized legacy entities.
METRICS = {
    "status": ("if_oper_status", None, SensorDeviceClass.ENUM, True),
    "rx_rate": ("rx_rate_mbps", "Mbit/s", SensorDeviceClass.DATA_RATE, True),
    "tx_rate": ("tx_rate_mbps", "Mbit/s", SensorDeviceClass.DATA_RATE, True),
    "rx_utilization": ("rx_utilization_percent", "%", None, True),
    "tx_utilization": ("tx_utilization_percent", "%", None, True),
    "rx_bytes": ("if_hc_in_octets", "B", SensorDeviceClass.DATA_SIZE, False),
    "tx_bytes": ("if_hc_out_octets", "B", SensorDeviceClass.DATA_SIZE, False),
    "rx_errors": ("if_in_errors", None, None, False),
    "tx_errors": ("if_out_errors", None, None, False),
    "rx_discards": ("if_in_discards", None, None, False),
    "tx_discards": ("if_out_discards", None, None, False),
    "fcs_errors": ("dot3_fcs_errors", None, None, False),
    "duplex": ("dot3_duplex_status", None, SensorDeviceClass.ENUM, False),
}
COUNTER_METRICS = {"rx_bytes", "tx_bytes", "rx_errors", "tx_errors", "rx_discards",
                   "tx_discards", "fcs_errors"}
STATUS_OPTIONS = ["up", "down", "testing", "unknown", "dormant", "not_present", "lower_layer_down"]


class SwitchMonitoringCoordinator(DataUpdateCoordinator):
    """Do not couple expensive monitoring to the main host/topology refresh."""

    def __init__(self, hass, entry, parent):
        super().__init__(hass, _LOGGER, config_entry=entry,
                         name=f"{DOMAIN}_switch_monitoring_{entry.entry_id}",
                         update_interval=SWITCH_SCAN_INTERVAL)
        self.parent = parent
        self.entry = entry
        self.history = CounterHistory()
        self._port_devices = PortDeviceProjection()
        # Generation only in memory; no settings or secrets in published data.
        self._generations = {}
        self._last_observed = {}
        self._revision = 0
        self._initial_refresh_requested = False
        self._startup_started = None
        self._startup_attempts = 0
        self._startup_finished = False
        self._startup_deferred = False

    def port_devices(self, mac, index):
        """Read existing topology evidence; never trigger discovery."""
        snapshot = (self.data or {}).get(mac, {})
        if (snapshot.get("monitoring_refresh_status") != "observed"
                or not self.parent.last_update_success):
            return None
        interfaces = snapshot.get("interfaces", {})
        row = interfaces.get(index, {})
        if row.get("if_oper_status") != "up" or row.get("interface_scope") != "physical_connector":
            return None
        records = self.parent.refresh_diagnostics.records
        # These are last observed neighbors, not real-time cable detection.
        lldp_ok = records.get("snmp", {}).get(mac, {}).get("result") == "success"
        fdb_ok = records.get("fdb", {}).get(mac, {}).get("result") == "success"
        if not (lldp_ok or fdb_ok):
            return None
        return self._port_devices.get(
            self.parent.get_combined_topology_snapshot(), mac, interfaces,
            interface_labels(interfaces), lldp_ok=lldp_ok, fdb_ok=fdb_ok).get(index)

    def target(self, mac):
        host = (self.parent.data or {}).get(mac, {})
        if host.get("device_type") != "switch":
            return None
        _, ip, settings, error = select_target({self.entry.entry_id: self.parent},
                                               self.entry.entry_id, mac)
        return None if error else (ip, settings)

    def targets(self):
        configured = self.entry.options.get("snmp_devices", {})
        if not isinstance(configured, dict):
            return {}
        return {mac: target for mac in sorted(configured)
                if (target := self.target(mac)) is not None}

    @callback
    def invalidate(self):
        """Immediately discard retired, disabled, failed or changed host identities."""
        targets = self.targets()
        previous = self.data or {}
        invalid = {mac for mac in set(previous) | set(self._generations)
                   if mac not in targets or self._generations.get(mac) != targets[mac]
                   or mac in self.parent.retired_macs}
        if invalid:
            self._revision += 1
            for mac in invalid:
                self.history.forget(mac)
                self._port_devices.forget(mac)
                self._generations.pop(mac, None)
                self._last_observed.pop(mac, None)
            self.data = {mac: value for mac, value in previous.items() if mac not in invalid}
            self.async_update_listeners()

    def _finish_startup_cycle(self, result):
        """Use the existing HA scheduler, with a bounded initial fast phase."""
        if self._startup_finished or self._startup_started is None:
            return
        if not self._startup_deferred:
            self._startup_attempts += 1
        targets = self.targets()

        def ready(mac):
            sample = result.get(mac, {})
            if (sample.get("result") != "ok"
                    or sample.get("monitoring_refresh_status") != "observed"):
                return False
            rows = sample.get("interfaces", {})
            # A switch with no active interfaces needs no traffic baseline.
            if not rows:
                return False
            active = [row for row in rows.values() if row.get("if_oper_status") == "up"]
            return not active or any(
                "rx_rate_mbps" in row or "tx_rate_mbps" in row for row in active)

        if (monotonic() - self._startup_started >= STARTUP_MAX_SECONDS
                or self._startup_attempts >= STARTUP_MAX_ATTEMPTS
                or (targets and all(ready(mac) for mac in targets))):
            self._startup_finished = True
            self.update_interval = SWITCH_SCAN_INTERVAL
        elif not targets:
            self.update_interval = SWITCH_SCAN_INTERVAL
        else:
            self.update_interval = (STARTUP_DEFER_INTERVAL if self._startup_deferred
                                    else STARTUP_SAMPLE_INTERVAL)

    async def _async_update_data(self):
        if not self._startup_finished and self._startup_started is None and self.targets():
            self._startup_started = monotonic()
        self._startup_deferred = False
        diagnostics = getattr(self.parent, "refresh_diagnostics", None)
        if diagnostics is not None:
            diagnostics.optional_begin("switch_monitoring")
        try:
            result = await self._async_measure()
        except asyncio.CancelledError:
            if diagnostics is not None:
                diagnostics.optional_finish("switch_monitoring", "cancelled")
            raise
        except Exception:
            self._finish_startup_cycle({})
            if diagnostics is not None:
                diagnostics.optional_finish("switch_monitoring", "failed")
            raise
        self._finish_startup_cycle(result)
        if diagnostics is not None:
            diagnostics.optional_finish("switch_monitoring", "completed")
        return result

    async def _async_measure(self):
        diagnostics = getattr(self.parent, "refresh_diagnostics", None)
        targets = self.targets()
        self.history.retain(targets)
        self._generations = {mac: generation for mac, generation in self._generations.items()
                             if mac in targets}
        self._last_observed = {mac: observed for mac, observed in self._last_observed.items()
                               if mac in targets}
        if not targets:
            return {}
        semaphore = asyncio.Semaphore(MAX_PARALLEL_SWITCHES)
        revision = self._revision

        async def sample(mac, target):
            ip, settings = target
            async with semaphore:
                if self.target(mac) != target:
                    return mac, target, {"result": "target_changed"}
                started = monotonic()
                try:
                    snapshot = await asyncio.to_thread(
                        lambda: asyncio.run(_read_monitoring(ip, settings)))
                except Exception:
                    snapshot = {"result": "snmp_error"}
                if diagnostics is not None:
                    diagnostics.record_snmp_activity("monitoring", mac, mode="independent",
                        elapsed_seconds=round(monotonic()-started, 3),
                        result=snapshot.get("result"))
            return mac, target, snapshot

        # Topology and monitoring must never compete within one SNMP session.
        # The same coordinator lock serializes independent network readers.
        samples = []
        remaining = targets

        # A busy local lock is not a failed SNMP measurement. Wait for the
        # topology reader, with a bound so polling cannot hang indefinitely.
        lock = self.parent._snmp_scan_lock
        if remaining:
            lock_started = monotonic()
            if self.parent.snmp_topology_pending():
                if diagnostics is not None:
                    diagnostics.record_snmp_activity("monitoring_lock", "cycle",
                        result="deferred", reason="topology_priority",
                        elapsed_seconds=round(monotonic()-lock_started, 3))
                return self._deferred_snapshot(targets, revision)
            try:
                async with asyncio.timeout(SNMP_LOCK_WAIT):
                    await lock.acquire()
            except TimeoutError:
                if diagnostics is not None:
                    diagnostics.record_snmp_activity("monitoring_lock", "cycle",
                        result="deferred", elapsed_seconds=round(monotonic()-lock_started, 3))
                return self._deferred_snapshot(targets, revision)
            if diagnostics is not None:
                diagnostics.record_snmp_activity("monitoring_lock", "cycle",
                    result="acquired", elapsed_seconds=round(monotonic()-lock_started, 3))
            try:
                if self.parent.snmp_topology_pending():
                    if diagnostics is not None:
                        diagnostics.record_snmp_activity("monitoring_lock", "cycle",
                            result="deferred", reason="topology_priority",
                            elapsed_seconds=round(monotonic()-lock_started, 3))
                    return self._deferred_snapshot(targets, revision)
                # During the migration the old guard still covers all readers.
                # Dispatch only actual transport work; publication stays outside.
                entries = list(remaining.items())
                for offset in range(0, len(entries), MAX_PARALLEL_SWITCHES):
                    batch = entries[offset:offset+MAX_PARALLEL_SWITCHES]
                    async def read_group(group=batch):
                        return await asyncio.gather(
                            *(sample(mac, target) for mac, target in group))

                    def current(group=batch):
                        return (revision == self._revision
                                and all(self.target(mac) == target
                                        and mac not in self.parent.retired_macs
                                        for mac, target in group))

                    due = monotonic()
                    outcome = await self.parent.snmp_dispatch.submit(Job(
                        key=(Kind.MONITORING, revision, tuple(mac for mac, _ in batch)),
                        kind=Kind.MONITORING,
                        endpoints=tuple(str(target[0]) for _, target in batch),
                        due=due, budget=32, operation=read_group,
                        current=current, latest_start=due+SNMP_LOCK_WAIT))
                    if outcome.status == Status.SUCCESS:
                        samples.extend(outcome.value)
                    elif outcome.status in {Status.TIMEOUT, Status.FAILED}:
                        samples.extend((mac, target, {"result": "timeout" if
                            outcome.status == Status.TIMEOUT else "snmp_error"})
                            for mac, target in batch)
                    else:
                        # No successful current result is available for this
                        # group; retain only the established bounded old data.
                        return self._deferred_snapshot(targets, revision)
            finally:
                lock.release()
        # A concurrent main scan might have removed or changed a target.
        if revision != self._revision:
            self.history.retain(())
            self._generations.clear()
            self._last_observed.clear()
            return {}
        result = {}
        for mac, target, snapshot in samples:
            if self.target(mac) != target:
                self.history.forget(mac)
                self._port_devices.forget(mac)
                self._generations.pop(mac, None)
                self._last_observed.pop(mac, None)
                continue
            self._generations[mac] = target
            result[mac] = self.history.observe(mac, target, snapshot)
            if snapshot.get("result") in {"ok", "partial"}:
                self._last_observed[mac] = monotonic()
                result[mac]["monitoring_refresh_status"] = "observed"
            else:
                self._last_observed.pop(mac, None)
                result[mac]["monitoring_refresh_status"] = "failed"
        return result

    def _deferred_snapshot(self, targets, revision):
        """Keep bounded last observations on local contention, not on SNMP failure."""
        self._startup_deferred = True
        now = monotonic()
        result = {}
        if revision == self._revision:
            for mac, snapshot in (self.data or {}).items():
                observed = self._last_observed.get(mac)
                if (mac in targets and mac not in self.parent.retired_macs
                        and self.target(mac) == targets[mac] == self._generations.get(mac)
                        and observed is not None and 0 <= now - observed < MAX_SAMPLE_GAP
                        and snapshot.get("result") in {"ok", "partial"}):
                    # Preserve original completed_at and measurement interval.
                    result[mac] = {**snapshot, "monitoring_refresh_status": "deferred_snmp_busy"}
        self.history.retain(result)
        self._generations = {mac: self._generations[mac] for mac in result}
        self._last_observed = {mac: self._last_observed[mac] for mac in result}
        return result


def metric_value(row, metric):
    value = row.get(METRICS[metric][0])
    if metric in COUNTER_METRICS:
        return uint(value, 64 if metric in {"rx_bytes", "tx_bytes"} else 32)
    return value


class SwitchMonitoringSensor(CoordinatorEntity, SensorEntity):
    """One current standard metric on the switch, not a downstream end device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator, mac, index, metric, interface=None, *, status_label=None):
        super().__init__(coordinator)
        self._mac, self._index, self._metric = mac, index, metric
        compact = mac.replace(":", "").lower()
        suffix = "switch_agent_uptime" if index is None else f"switch_if_{index}_{metric}"
        self._attr_unique_id = f"host_{compact}_{suffix}"
        self.entity_id = f"sensor.{DOMAIN}_{compact}_{suffix}"
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, mac)}, connections={("mac", mac)})
        if index is None:
            self._attr_translation_key = "switch_agent_uptime"
            self._attr_native_unit_of_measurement = "s"
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_icon = "mdi:clock-outline"
        else:
            self._attr_translation_key = f"switch_if_{metric}"
            self._attr_translation_placeholders = {"interface": interface}
            _, unit, device_class, enabled = METRICS[metric]
            self._attr_native_unit_of_measurement = unit
            self._attr_device_class = device_class
            self._attr_entity_registry_enabled_default = enabled
            if metric == "status":
                self._attr_options = STATUS_OPTIONS
                if status_label is not None:
                    key, label = status_label
                    self._attr_translation_key = key
                    self._attr_translation_placeholders = (
                        {"port": label} if key == "switch_physical_port"
                        else {"interface": label}
                    )
                    self._attr_icon = "mdi:ethernet" if key == "switch_physical_port" else "mdi:lan-connect"
            elif metric == "duplex":
                self._attr_options = ["unknown", "half", "full"]
            elif metric.endswith(("_rate", "_utilization")):
                self._attr_state_class = SensorStateClass.MEASUREMENT
                self._attr_suggested_display_precision = 2
            # Raw counters are not lifetime totals and may wrap; no TOTAL
            # state class until wrap/reset handling is explicitly implemented.

    def _snapshot(self):
        return (self.coordinator.data or {}).get(self._mac, {})

    def _row(self):
        return self._snapshot().get("interfaces", {}).get(self._index, {})

    @property
    def native_value(self):
        if self._index is None:
            return self._snapshot().get("snmp_agent_uptime_seconds")
        return metric_value(self._row(), self._metric)

    @property
    def available(self):
        return super().available and self.native_value is not None

    @property
    def extra_state_attributes(self):
        snapshot = self._snapshot()
        attributes = {"source": snapshot.get("source"), "observed_at": snapshot.get("completed_at"),
                      "monitoring_refresh_status": snapshot.get("monitoring_refresh_status"),
                      "switch_mac": self._mac, "switch_monitoring_kind": self._metric,
                      "shared_if_mib_columns": snapshot.get("shared_if_mib_columns")}
        if self._index is not None:
            row = self._row()
            if self._metric == "status":
                attributes.update(row)
                if self._attr_translation_key == "switch_physical_port":
                    attributes["switch_port_label"] = self._attr_translation_placeholders["port"]
                if row.get("interface_scope") == "physical_connector":
                    try:
                        attributes["port_devices"] = self.coordinator.port_devices(self._mac, self._index)
                    except Exception:
                        _LOGGER.debug("Optional port device projection unavailable", exc_info=True)
            else:
                attributes.update({key: row.get(key) for key in
                                   ("if_index", "if_name", "if_description", "interface_scope",
                                    "reported_speed_bps")})
                if self._metric.endswith(("_rate", "_utilization")):
                    direction = self._metric.split("_", 1)[0]
                    attributes["sample_seconds"] = row.get(f"{direction}_sample_seconds")
                    attributes["measurement_scope"] = "switch_interface"
        return {key: value for key, value in attributes.items() if value is not None}


def schedule_initial_monitoring(hass, entry, coordinator):
    """Start one early refresh when the first verified targets become available.

    The existing coordinator schedule performs bounded fast startup sampling.
    No startup wait, persisted counter baseline or synthetic observations.
    """
    if coordinator._initial_refresh_requested or not coordinator.targets():
        return
    coordinator._initial_refresh_requested = True
    entry.async_create_background_task(
        hass, coordinator.async_request_refresh(),
        f"{DOMAIN}_switch_monitoring_initial", eager_start=False,
    )


def async_setup_switch_monitoring(hass, entry, parent, async_add_entities):
    """Subscribe before the first interval; discover supported entities dynamically."""
    coordinator = SwitchMonitoringCoordinator(hass, entry, parent)
    # Passive consumers may subscribe to the already active monitoring coordinator.
    parent.switch_monitoring_coordinator = coordinator
    cache = parent.rmon_cache = RmonCache(parent)
    entry.async_on_unload(cache.close)
    registered = set()
    registry = er.async_get(hass)
    optional_metrics = {metric for metric, spec in METRICS.items() if not spec[3]}
    # The user-approved compact model retires the four default-active rate
    # sensors too. Preserve customized/explicitly disabled legacy entities
    # and the previously protected enabled optional raw-counter sensors.
    retained_optional, obsolete = optional_registry_plan(
        er.async_entries_for_config_entry(registry, entry.entry_id),
        entry.entry_id, DOMAIN, optional_metrics,
        computed_alias=getattr(er, "COMPUTED_NAME", object()),
        default_active_metrics=REDUNDANT_RATE_METRICS,
    )
    for entity_id in obsolete:
        registry.async_remove(entity_id)
    if obsolete or retained_optional:
        _LOGGER.info("Switch monitoring registry migration: removed=%d retained=%d",
                     len(obsolete), len(retained_optional))

    @callback
    def add_entities():
        registered.difference_update({key for key in registered if key[0] in parent.retired_macs})
        new = []
        for mac, snapshot in sorted((coordinator.data or {}).items()):
            if mac in parent.retired_macs:
                continue
            identity = (mac, None, "uptime")
            if snapshot.get("snmp_agent_uptime_seconds") is not None and identity not in registered:
                registered.add(identity)
                new.append(SwitchMonitoringSensor(coordinator, mac, None, "uptime"))
            interfaces = snapshot.get("interfaces", {})
            labels = interface_labels(interfaces)
            for index, row in interfaces.items():
                label = row.get("if_name") or row.get("if_description") or str(index)
                for metric in METRICS:
                    identity = (mac, index, metric)
                    if metric != "status" and identity not in retained_optional:
                        continue
                    if identity in registered or metric_value(row, metric) is None:
                        continue
                    registered.add(identity)
                    new.append(SwitchMonitoringSensor(
                        coordinator, mac, index, metric, label,
                        status_label=labels[index] if metric == "status" else None,
                    ))
        if new:
            async_add_entities(new)
        cache.schedule(hass, entry, coordinator)

    @callback
    def parent_updated():
        registered.difference_update({key for key in registered if key[0] in parent.retired_macs})
        retained_optional.difference_update({key for key in retained_optional
                                             if key[0] in parent.retired_macs})
        coordinator.invalidate()
        cache.invalidate()
        cache.notify()
        schedule_initial_monitoring(hass, entry, coordinator)

    entry.async_on_unload(parent.async_add_listener(parent_updated))
    entry.async_on_unload(coordinator.async_add_listener(add_entities))
    schedule_initial_monitoring(hass, entry, coordinator)
