"""Resolve device presence independently of network topology.

TR-064 remains the baseline. An authenticated, recent SNMP response is
positive reachability evidence, not proof of a physical link. Never persist
positive evidence across restarts or infer offline from a failed probe.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from time import monotonic
from typing import Any, Mapping

# Existing automatic SNMP cycle is 300 s; allow one host scan (60 s) of slack.
SNMP_RESPONSE_TTL = 360
# Two nominal 60 s monitoring intervals; never renew on deferred/failed reads.
MONITORING_RESPONSE_TTL = 120
ICMP_RESPONSE_TTL = 120
PORT_LOSS_TTL = 120


@dataclass(frozen=True)
class SnmpResponse:
    ip: str
    observed_at: str
    observed_monotonic: float

    @classmethod
    def observed(cls, ip: str) -> SnmpResponse:
        return cls(ip, datetime.now(timezone.utc).isoformat(), monotonic())


@dataclass(frozen=True)
class IcmpResponse:
    ip: str
    observed_at: str
    observed_monotonic: float

    @classmethod
    def observed(cls, ip: str) -> IcmpResponse:
        return cls(ip, datetime.now(timezone.utc).isoformat(), monotonic())


class DeviceStatusResolver:
    def __init__(self) -> None:
        self._snmp: dict[str, SnmpResponse] = {}
        self._monitoring_snmp: dict[str, tuple[SnmpResponse, dict[str, Any]]] = {}
        self._icmp: dict[str, IcmpResponse] = {}
        self._last_tr064: dict[str, bool | None] = {}
        self._contradicted_port_loss = {}

    def forget(self, macs):
        for records in (self._snmp, self._monitoring_snmp, self._icmp, self._last_tr064, self._contradicted_port_loss):
            for mac in macs:
                records.pop(mac, None)

    def record_snmp(self, mac: str, response: SnmpResponse) -> None:
        previous = self._snmp.get(mac)
        if previous is None or response.observed_monotonic > previous.observed_monotonic:
            self._snmp[mac] = response

    def record_monitoring_snmp(self, mac: str, response: SnmpResponse, settings: Mapping[str, Any]) -> None:
        """Keep fresh authenticated monitoring evidence separate from discovery."""
        previous = self._monitoring_snmp.get(mac)
        if previous is None or response.observed_monotonic > previous[0].observed_monotonic:
            # Settings are only an in-memory generation guard, never published.
            self._monitoring_snmp[mac] = (response, dict(settings))

    def forget_monitoring_snmp(self, macs) -> None:
        for mac in macs:
            self._monitoring_snmp.pop(mac, None)

    def record_icmp(self, mac: str, response: IcmpResponse) -> None:
        previous = self._icmp.get(mac)
        if previous is None or response.observed_monotonic > previous.observed_monotonic:
            self._icmp[mac] = response

    def record_priority_icmp(self, mac, host, response, now):
        """Keep verified evidence; project only a positive transition immediately.

        Do not reapply the resolver to an older published host list while a new
        TR-064 scan is collecting data. The normal resolver retains precedence,
        expiry and offline decisions, and will consume this same evidence.
        """
        age = now - response.observed_monotonic
        previous = self._icmp.get(mac)
        if (host.get("mac") != mac or host.get("ip_address") != response.ip
                or not 0 <= age < ICMP_RESPONSE_TTL
                or (previous is not None and previous.observed_monotonic >= response.observed_monotonic)):
            return False
        self.record_icmp(mac, response)
        if host.get("status_active", host.get("active")) is True:
            # Don't write new HA states every few seconds for already-online devices.
            return False
        observations = dict(host.get("online_observations") or {})
        observations["icmp"] = self._icmp_observation(response)
        if "switch_port" in observations:
            observations["switch_port"] = {**observations["switch_port"], "superseded": True}
        host.update(status_active=True, status_source="icmp",
                    status_confidence="observed", online_observations=observations)
        return True

    @staticmethod
    def _icmp_observation(response):
        return {"responded": True, "observed_at": response.observed_at,
                "ip_address": response.ip, "neighbour_mac_verified": True}

    def apply(
        self, hosts: Mapping[str, dict[str, Any]], configured: Mapping[str, Any],
        now: float, *, icmp_selected=(), port_selected=(),
    ) -> None:
        """Publish one resolved status per host without changing raw AVM Active."""
        addresses: dict[str, set[str]] = {}
        for mac, host in hosts.items():
            ip = host.get("ip_address")
            if isinstance(ip, str) and ip:
                addresses.setdefault(ip, set()).add(mac)
        # A later AVM online -> offline transition supersedes an older reply.
        # A reply obtained after the host-list observation remains positive.
        # Independently measured switch monitoring has a separate, short TTL:
        # an AVM inactivity flag alone cannot negate a recent authenticated reply.
        for mac, host in hosts.items():
            raw = host.get("active")
            observed = host.get("tr064_observed_monotonic")
            for records in (self._snmp, self._icmp):
                response = records.get(mac)
                if (self._last_tr064.get(mac) is True and raw is False
                        and isinstance(observed, (int, float)) and response is not None
                        and response.observed_monotonic <= observed):
                    records.pop(mac, None)
        previous_tr064 = self._last_tr064
        self._last_tr064 = {
            mac: host.get("active") if isinstance(host.get("active"), bool) else None
            for mac, host in hosts.items()
        }
        for mac, response in list(self._snmp.items()):
            settings = configured.get(mac)
            age = now - response.observed_monotonic
            if (not isinstance(settings, Mapping) or not settings.get("enabled", True)
                    or not 0 <= age < SNMP_RESPONSE_TTL
                    or addresses.get(response.ip) != {mac}
                    or hosts.get(mac, {}).get("mac") != mac):
                self._snmp.pop(mac, None)

        for mac, (response, generation) in list(self._monitoring_snmp.items()):
            host = hosts.get(mac, {})
            settings = configured.get(mac)
            age = now - response.observed_monotonic
            if (not isinstance(settings, Mapping) or not settings.get("enabled", True)
                    or settings != generation or not 0 <= age < MONITORING_RESPONSE_TTL
                    or addresses.get(response.ip) != {mac}
                    or host.get("mac") != mac or host.get("device_type") != "switch"):
                self._monitoring_snmp.pop(mac, None)

        for mac, response in list(self._icmp.items()):
            age = now - response.observed_monotonic
            if (mac not in icmp_selected or not 0 <= age < ICMP_RESPONSE_TTL
                    or addresses.get(response.ip) != {mac}
                    or hosts.get(mac, {}).get("mac") != mac):
                self._icmp.pop(mac, None)

        self._contradicted_port_loss = {
            mac: event for mac, event in self._contradicted_port_loss.items()
            if mac in hosts and mac in port_selected
        }
        for mac, host in hosts.items():
            raw = host.get("active")
            tr064 = raw if isinstance(raw, bool) else None
            observations = {}
            if tr064 is not None:
                observations["tr064"] = {"active": tr064}
                if host.get("tr064_observed_at"):
                    observations["tr064"]["observed_at"] = host["tr064_observed_at"]
            discovery_response = self._snmp.get(mac)
            monitoring_record = self._monitoring_snmp.get(mac)
            monitoring_response = monitoring_record[0] if monitoring_record else None
            icmp = self._icmp.get(mac)
            loss = host.get("_port_loss")
            valid_loss = False
            if mac in port_selected and isinstance(loss, Mapping):
                measured, event = loss.get("observed_monotonic"), loss.get("loss_monotonic")
                switch = loss.get("switch_mac")
                port_state = loss.get("oper_status")
                settings = configured.get(switch)
                if (isinstance(measured, (int, float)) and isinstance(event, (int, float))
                        and 0 <= now - measured < PORT_LOSS_TTL and 0 <= event <= measured
                        and isinstance(settings, Mapping) and settings.get("enabled", True)
                        and switch in hosts and port_state in {"up", "down"}
                        and str(host.get("interface_type") or "").lower()
                            in {"ethernet", "lan", ""}
                        and host.get("mac") == mac):
                    # Retire older direct replies; a newer direct reply wins
                    # over this same loss event even if the port still reads down.
                    if discovery_response and discovery_response.observed_monotonic <= event:
                        self._snmp.pop(mac, None)
                        discovery_response = None
                    if monitoring_response and monitoring_response.observed_monotonic <= event:
                        self._monitoring_snmp.pop(mac, None)
                        monitoring_response = None
                    if icmp and icmp.observed_monotonic <= event:
                        self._icmp.pop(mac, None)
                        icmp = None
                    identity = (switch, loss["if_index"], event)
                    if (discovery_response is not None or monitoring_response is not None or icmp is not None
                            or (port_state == "up" and previous_tr064.get(mac) is False
                                and tr064 is True)):
                        self._contradicted_port_loss[mac] = identity
                    valid_loss = self._contradicted_port_loss.get(mac) != identity
                    observations["switch_port"] = {
                        "oper_status": port_state,
                        "switch_mac": switch,
                        "if_index": loss["if_index"],
                        "interface_name": loss["interface_name"],
                        "observed_at": loss["observed_at"],
                        "evidence": "opt_in_wired_port_transition",
                        "superseded": not valid_loss,
                        "recovery_pending": port_state == "up" and valid_loss,
                    }
            if icmp:
                observations["icmp"] = self._icmp_observation(icmp)
            from_monitoring = monitoring_response is not None and (
                discovery_response is None
                or monitoring_response.observed_monotonic > discovery_response.observed_monotonic)
            response = monitoring_response if from_monitoring else discovery_response
            if response:
                observations["snmp"] = {
                    "responded": True, "observed_at": response.observed_at,
                    "ip_address": response.ip,
                }
                if from_monitoring:
                    observations["snmp"]["evidence"] = "switch_monitoring"
                active, source, confidence = True, "snmp", "high"
            elif icmp:
                active, source, confidence = True, "icmp", "observed"
            elif valid_loss:
                active, source, confidence = False, "switch_port", "observed"
            elif tr064 is not None:
                active, source, confidence = tr064, "tr064", "reported"
            else:
                active, source, confidence = None, None, None
            host.update(status_active=active, status_source=source,
                        status_confidence=confidence, online_observations=observations)
