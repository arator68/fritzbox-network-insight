"""Live port-state diagnostics; a forwarding path is not a direct cable."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import ipaddress
import json
from time import monotonic

from .port_telemetry import IF_NAME, IF_OPER_STATUS
from ..snmp_scheduler import Job, Kind, Status

BINDING_TTL = 600
TRANSITION_WINDOW = 180
MAX_PORTS = 8
MAX_SWITCHES = 2
STATES = {"1": "up", "2": "down", "3": "testing", "4": "unknown",
          "5": "dormant", "6": "not_present", "7": "lower_layer_down"}


@dataclass(frozen=True)
class PortBinding:
    switch_mac: str
    if_index: int
    interface_name: str
    observed_at: str
    monotonic_at: float
    fresh: bool = True


def _rows(details, key):
    try:
        value = json.loads(details.get(key, "null"))
        return value if isinstance(value, list) and all(isinstance(row, dict) for row in value) else None
    except (ValueError, TypeError):
        return None


def _wired(host):
    return str(host.get("interface_type") or "").lower() in {"ethernet", "lan"}


def _infrastructure(host):
    return (str(host.get("device_type") or "").lower() in
            {"switch", "router", "repeater", "wifi_repeater", "wlan_repeater", "access_point", "bridge"}
            or str(host.get("mesh_role") or "").lower() in {"master", "slave"})


class PortStatusMonitor:
    """Retain only recent in-memory forwarding observations for diagnostic polling."""
    def __init__(self, diagnostics=None):
        self.diagnostics = diagnostics
        self.bindings = {}
        self.attempts = {}
        self._states = {}
        self._snapshots = {}
        self._seen_live = set()

    def forget(self, macs):
        """Discard retired identities and bindings without altering other ports."""
        self.bindings = {key: value for key, value in self.bindings.items()
                         if key[0] not in macs and key[1] not in macs}
        self._states = {key: value for key, value in self._states.items()
                        if key[0] not in macs and key[1] not in macs}
        self.attempts = {key: value for key, value in self.attempts.items() if key[0] not in macs}
        self._seen_live.difference_update(macs)
        self._snapshots = {
            switch: ([row for row in rows if str(row.get("mac") or "").upper() not in macs],
                     ports, observed, stamp)
            for switch, (rows, ports, observed, stamp) in self._snapshots.items()
            if switch not in macs
        }

    def record_snapshot(self, switch, details, hosts, *, now=None, timestamp=None):
        if (details.get("fdb_status") != "ok" or details.get("fdb_truncated") != "false"
                or details.get("port_telemetry_status") != "ok"):
            return
        rows = _rows(details, "fdb_entries")
        ports = _rows(details, "port_telemetry")
        if rows is None or ports is None:
            return
        now = monotonic() if now is None else now
        timestamp = timestamp or datetime.now(timezone.utc).isoformat()
        self._seen_live.add(switch)
        self._snapshots[switch] = (rows, ports, now, timestamp)
        self._bind(switch, rows, ports, hosts, now, timestamp)

    def reconcile(self, hosts, discovery_results, fdb_observations):
        """Reuse current scan data after host enrichment; stored data is diagnostic only."""
        now = monotonic()
        for switch, (rows, ports, observed, stamp) in list(self._snapshots.items()):
            if not 0 <= now - observed < BINDING_TTL:
                self._snapshots.pop(switch, None)
                continue
            self._bind(switch, rows, ports, hosts, observed, stamp)
        for switch, entries in fdb_observations.items():
            if switch in self._seen_live:
                continue
            details = discovery_results.get(switch, {})
            if details.get("port_telemetry_status") != "ok":
                continue
            ports = _rows(details, "port_telemetry")
            if ports is None or not entries:
                continue
            try:
                times = [datetime.fromisoformat(entry["observed_at"]) for entry in entries]
                times.append(datetime.fromisoformat(details.get("port_telemetry_observed_at") or details["last_run"]))
                stamp = min(times)
                age = (datetime.now(timezone.utc) - stamp).total_seconds()
            except (KeyError, TypeError, ValueError):
                continue
            if not 0 <= age < BINDING_TTL:
                continue
            rows = [{**entry, "mac": entry.get("target_mac")} for entry in entries]
            self._bind(switch, rows, ports, hosts, now-age, stamp.isoformat(), fresh=False)

    def _bind(self, switch, rows, ports, hosts, now, timestamp, *, fresh=True):
        identities = {}
        up_ports = set()
        for port in ports:
            index, name = port.get("if_index"), port.get("interface_name")
            if type(index) is int and index > 0 and isinstance(name, str) and name:
                identities.setdefault(index, set()).add(name)
                if port.get("oper_status") == "up":
                    up_ports.add(index)
        by_port = {}
        by_mac = {}
        bridge_ports = {}
        unresolved_bridges = set()
        unresolved_macs = set()
        unresolved_indices = set()
        unknown_scope = False
        for row in rows:
            mac = str(row.get("mac") or "").upper()
            if not mac or mac == switch or row.get("connection") != "reachable_via_port":
                continue
            bridge = str(row.get("bridge_port") or "")
            try:
                index = int(row.get("if_index") or "")
            except (ValueError, TypeError):
                index = None
            if index is None or identities.get(index) != {row.get("interface_name")}:
                unresolved_macs.add(mac)
                if index is not None:
                    unresolved_indices.add(index)
                if bridge:
                    unresolved_bridges.add(bridge)
                elif index is None:
                    unknown_scope = True
                continue
            if bridge:
                bridge_ports.setdefault(index, set()).add(bridge)
            by_port.setdefault(index, set()).add(mac)
            by_mac.setdefault(mac, set()).add(index)
        blocked = unresolved_indices | {
            index for index, bridges in bridge_ports.items()
            if bridges & unresolved_bridges
        }
        if unknown_scope:
            blocked.update(by_port)
        # An unrelated unresolved row must not suppress all valid ports.
        # For an unscoped row, fail closed for presence inference.

        # A changed/shared port invalidates previous attribution. An absent MAC
        # may retain its last path briefly, labelled as historical, not direct.
        for key, binding in list(self.bindings.items()):
            if binding.switch_mac != switch:
                continue
            mac = key[1]
            occupants = by_port.get(binding.if_index, set())
            if (occupants - {mac} or by_mac.get(mac, set()) - {binding.if_index}
                    or identities.get(binding.if_index) != {binding.interface_name}
                    or mac in unresolved_macs or binding.if_index in blocked
                    or unknown_scope):
                self.bindings.pop(key, None)
        for index, occupants in by_port.items():
            if (index in blocked or index not in up_ports or len(occupants) != 1
                    or len(identities.get(index, ())) != 1):
                continue
            mac = next(iter(occupants))
            host = hosts.get(mac, {})
            if (host.get("mac") != mac or not _wired(host) or _infrastructure(host)
                    or mac in unresolved_macs or by_mac[mac] != {index}):
                continue
            self.bindings[(switch, mac)] = PortBinding(
                switch, index, next(iter(identities[index])), timestamp, now, fresh)

    def plan(self, hosts, configured, now, selected=()):
        candidates = {}
        addresses = {}
        for mac, host in hosts.items():
            ip = host.get("ip_address")
            if isinstance(ip, str) and ip:
                addresses.setdefault(ip, set()).add(mac)
        for key, binding in list(self.bindings.items()):
            switch, mac = key
            host = hosts.get(mac, {})
            source = hosts.get(switch, {})
            settings = configured.get(switch)
            interface = str(host.get("interface_type") or "").lower()
            if (not 0 <= now - binding.monotonic_at < BINDING_TTL
                    or host.get("mac") != mac or _infrastructure(host)
                    or interface in {"802.11", "wlan", "wifi", "wi-fi"}
                    or source.get("mac") != switch
                    or source.get("device_type") != "switch"
                    or addresses.get(source.get("ip_address")) != {switch}
                    or not isinstance(settings, dict) or not settings.get("enabled", True)):
                self.bindings.pop(key, None)
                continue
            candidates.setdefault(switch, []).append((mac, binding))
        # Bounded, fair scheduling even for larger networks.
        active = {(switch, binding.if_index) for switch, entries in candidates.items()
                  for _, binding in entries}
        self.attempts = {key: value for key, value in self.attempts.items() if key in active}
        switches = sorted(candidates, key=lambda switch: (
            not any(mac in selected for mac, _ in candidates[switch]),
            min(self.attempts.get((switch, b.if_index), float("-inf")) for _, b in candidates[switch]),
            switch))[:MAX_SWITCHES]
        return {switch: sorted(candidates[switch], key=lambda item: (
            item[0] not in selected, self.attempts.get((switch, item[1].if_index), float("-inf")), item[1].if_index))[:MAX_PORTS]
                for switch in switches}

    async def async_update(self, hosts, configured, selected=(), *, dispatch=None, current_settings=None):
        """Publish only current authenticated readings; a failed poll yields no reading."""
        for host in hosts.values():
            host.pop("switch_port_observations", None)
            host.pop("_port_loss", None)
        plan = self.plan(hosts, configured, monotonic(), selected)
        # All candidates, not just scheduled ones, count towards ambiguity.
        counts = {}
        for switch, mac in self.bindings:
            counts[mac] = counts.get(mac, 0) + 1
        self._states = {key: value for key, value in self._states.items()
                        if (key[0], key[1]) in self.bindings
                        and self.bindings[(key[0], key[1])].if_index == key[2]
                        and self.bindings[(key[0], key[1])].interface_name == key[3]
                        and self.bindings[(key[0], key[1])].fresh
                        and key[1] in selected and counts.get(key[1]) == 1}


        async def poll(switch, entries):
            expected = {binding.if_index: binding.interface_name for _, binding in entries}
            # A current FDB/IF-MIB snapshot already observed this unique
            # path with operStatus=up. Use it once as the transition baseline,
            # without demanding a redundant live up poll. Never replay a
            # snapshot older than a previous attempted live poll.
            settings = dict(configured[switch])
            source = dict(hosts[switch])
            ip = source.get("ip_address")
            attempted = False

            def current():
                return (hosts.get(switch, {}).get("ip_address") == ip
                        and (current_settings is None or current_settings(switch) == settings)
                        and all(self.bindings.get((switch, mac)) == binding
                                for mac, binding in entries))

            async def read():
                nonlocal attempted
                attempted = True
                started = monotonic()
                for mac, binding in entries:
                    key = (switch, mac, binding.if_index, binding.interface_name)
                    previous_attempt = self.attempts.get((switch, binding.if_index), float("-inf"))
                    if (mac in selected and binding.fresh and counts.get(mac) == 1
                            and _wired(hosts[mac])
                            and key not in self._states
                            and binding.monotonic_at > previous_attempt
                            and 0 <= started - binding.monotonic_at < TRANSITION_WINDOW):
                        self._states[key] = ("up", None, binding.monotonic_at, None)
                for index in expected:
                    self.attempts[(switch, index)] = started
                if self.diagnostics:
                    for index in expected:
                        self.diagnostics.attempt("live_port", f"{switch}/{index}")
                return await asyncio.to_thread(
                    lambda: asyncio.run(_read_ports(source, settings, expected)))

            try:
                if dispatch is None:
                    readings = await read()
                else:
                    due = monotonic()
                    outcome = await dispatch.submit(Job(
                        key=(Kind.LIVE_PORT, due, switch), kind=Kind.LIVE_PORT,
                        endpoints=(str(ip),), due=due, budget=6,
                        operation=read, current=current, latest_start=due+5))
                    if outcome.status != Status.SUCCESS or not current():
                        if attempted:
                            if self.diagnostics:
                                for index in expected:
                                    self.diagnostics.finish("live_port", f"{switch}/{index}",
                                        result="failed" if outcome.status in {Status.TIMEOUT, Status.FAILED}
                                        else "discarded")
                            for mac, binding in entries:
                                self._states.pop((switch, mac, binding.if_index, binding.interface_name), None)
                        return
                    readings = outcome.value
            except Exception:
                if self.diagnostics:
                    for index in expected:
                        self.diagnostics.finish("live_port", f"{switch}/{index}", result="failed")
                for mac, binding in entries:
                    self._states.pop((switch, mac, binding.if_index, binding.interface_name), None)
                raise
            stamp = datetime.now(timezone.utc).isoformat()
            measured = monotonic()
            if self.diagnostics:
                for index in expected:
                    self.diagnostics.finish("live_port", f"{switch}/{index}",
                        result="success" if index in readings else "no_response", observed_at=stamp)
            for mac, binding in entries:
                status = readings.get(binding.if_index)
                key = (switch, mac, binding.if_index, binding.interface_name)
                if mac in selected and binding.fresh and counts.get(mac) == 1:
                    previous, loss, last, recovery = self._states.get(key, (None, None, 0, None))
                    # Require an observed up -> down transition on the same recent path.
                    # The up observation can come from the current authenticated FDB/IF-MIB snapshot.
                    # Repeated down readings refresh the measurement, not the event time.
                    if status == "up":
                        if previous == "down" and loss is not None:
                            recovery = measured
                        if recovery is not None and measured - recovery < 120:
                            self._states[key] = ("up", loss, measured, recovery)
                        else:
                            self._states[key] = ("up", None, measured, None)
                            loss = None
                    elif status == "down" and previous in ("up", "down") and measured - last < TRANSITION_WINDOW:
                        if previous == "up":
                            loss = measured
                        recovery = None
                        self._states[key] = ("down", loss, measured, None)
                    else:
                        self._states.pop(key, None)
                        loss = None
                    if loss is not None and status in {"up", "down"}:
                        hosts[mac]["_port_loss"] = {
                            "switch_mac": switch, "if_index": binding.if_index,
                            "interface_name": binding.interface_name,
                            "observed_at": stamp, "observed_monotonic": measured,
                            "loss_monotonic": loss, "oper_status": status,
                        }
                if status:
                    hosts[mac].setdefault("switch_port_observations", []).append({
                        "switch_mac": switch,
                        "if_index": binding.if_index,
                        "interface_name": binding.interface_name,
                        "oper_status": status,
                        "observed_at": stamp,
                        "binding_observed_at": binding.observed_at,
                        "binding_evidence": "fdb_last_observed" if binding.fresh else "fdb_restored",
                        "presence_monitoring": mac in selected and binding.fresh and counts.get(mac) == 1,
                        "transition_armed": key in self._states,
                        "direct_link_verified": False,
                    })

        await asyncio.gather(*(poll(switch, entries) for switch, entries in plan.items()))


def parse_readings(values, expected):
    """Check exact ifIndex AND ifName from the same response."""
    return {index: STATES[values[f"{IF_OPER_STATUS}.{index}"]]
            for index, name in expected.items()
            if values.get(f"{IF_NAME}.{index}") == name
            and values.get(f"{IF_OPER_STATUS}.{index}") in STATES}


async def _read_ports(host, settings, expected):
    engine = None
    try:
        ip = ipaddress.IPv4Address(host.get("ip_address"))
        if not ip.is_private or ip.is_loopback or ip.is_link_local:
            return {}
        from pysnmp.hlapi.v3arch.asyncio import (
            ContextData, ObjectIdentity, ObjectType, SnmpEngine, UdpTransportTarget,
            UsmUserData, get_cmd, usmDESPrivProtocol, usmHMACSHAAuthProtocol,
            usmHMACMD5AuthProtocol, usmHMAC192SHA256AuthProtocol, usmAesCfb128Protocol,
        )
        user = UsmUserData(
            settings["username"], settings["auth_password"], settings["priv_password"],
            authProtocol={"MD5": usmHMACMD5AuthProtocol, "SHA-1": usmHMACSHAAuthProtocol,
                          "SHA256": usmHMAC192SHA256AuthProtocol}[settings.get("auth_protocol", "SHA-1")],
            privProtocol={"DES": usmDESPrivProtocol, "AES-128": usmAesCfb128Protocol}[settings.get("priv_protocol", "DES")],
        )
        engine = SnmpEngine()
        target = await UdpTransportTarget.create((str(ip), 161), timeout=2, retries=0)
        objects = [ObjectType(ObjectIdentity(f"{oid}.{index}"))
                   for index in expected for oid in (IF_NAME, IF_OPER_STATUS)]
        indication, status, _, values = await asyncio.wait_for(
            get_cmd(engine, user, target, ContextData(), *objects), timeout=4)
        if indication or status:
            return {}
        return parse_readings({str(oid): str(value) for oid, value in values}, expected)
    except Exception:
        return {}
    finally:
        if engine is not None:
            engine.close_dispatcher()
