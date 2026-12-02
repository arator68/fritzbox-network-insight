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
        self._icmp: dict[str, IcmpResponse] = {}
        self._last_tr064: dict[str, bool | None] = {}
        self._contradicted_port_loss = {}

    def forget(self, macs):
        for records in (self._snmp, self._icmp, self._last_tr064, self._contradicted_port_loss):
            for mac in macs:
                records.pop(mac, None)

    def record_snmp(self, mac: str, response: SnmpResponse) -> None:
        previous = self._snmp.get(mac)
        if previous is None or response.observed_monotonic > previous.observed_monotonic:
            self._snmp[mac] = response

    def record_icmp(self, mac: str, response: IcmpResponse) -> None:
        previous = self._icmp.get(mac)
        if previous is None or response.observed_monotonic > previous.observed_monotonic:
            self._icmp[mac] = response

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
            response = self._snmp.get(mac)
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
                    if response and response.observed_monotonic <= event:
                        self._snmp.pop(mac, None)
                        response = None
                    if icmp and icmp.observed_monotonic <= event:
                        self._icmp.pop(mac, None)
                        icmp = None
                    identity = (switch, loss["if_index"], event)
                    if (response is not None or icmp is not None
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
                observations["icmp"] = {
                    "responded": True, "observed_at": icmp.observed_at,
                    "ip_address": icmp.ip, "neighbour_mac_verified": True,
                }
            if response:
                observations["snmp"] = {
                    "responded": True, "observed_at": response.observed_at,
                    "ip_address": response.ip,
                }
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
