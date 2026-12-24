"""Positive IPv4 reachability evidence for explicitly selected known hosts."""
from __future__ import annotations

import asyncio
import ipaddress
import logging
from pathlib import Path
from time import monotonic

from ..device_status import IcmpResponse

_LOGGER = logging.getLogger(__name__)
MAX_TARGETS = 8
# The fair scheduler already bounds the entire batch. Probe that single batch
# concurrently rather than waiting for two sequential timeout waves.
CONCURRENCY = MAX_TARGETS
PROBE_INTERVAL = 60


def local_networks(adapters):
    """Use enabled HA network adapters, never scan arbitrary addresses."""
    result = []
    for adapter in adapters:
        if not adapter.get("enabled"):
            continue
        for item in adapter.get("ipv4", []):
            try:
                interface = ipaddress.IPv4Interface(
                    f"{item['address']}/{item['network_prefix']}")
            except (KeyError, ValueError, TypeError):
                continue
            if interface.ip.is_loopback or interface.ip.is_link_local:
                continue
            result.append((adapter.get("name"), interface))
    return result


def select_targets(hosts, selected, networks, attempts, now, *, priority=False):
    """Fairly schedule unambiguous local IPv4 targets; priority also probes online hosts."""
    addresses = {}
    for mac, host in hosts.items():
        ip = host.get("ip_address")
        if ip:
            addresses.setdefault(ip, set()).add(mac)
    candidates = []
    for mac in set(selected):
        host = hosts.get(mac, {})
        if host.get("mac") != mac:
            continue
        if not priority and (host.get("status_source") == "snmp"
                or (host.get("active") is True and host.get("status_source") != "switch_port")):
            continue
        try:
            ip = ipaddress.IPv4Address(host.get("ip_address"))
        except (ValueError, TypeError):
            continue
        if (not ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_multicast or ip.is_unspecified or addresses.get(str(ip)) != {mac}):
            continue
        interfaces = {name for name, local in networks
                      if name and ip in local.network
                      and ip not in (local.ip, local.network.network_address,
                                     local.network.broadcast_address)}
        if len(interfaces) != 1 or (not priority and
                now - attempts.get(mac, float("-inf")) < PROBE_INTERVAL):
            continue
        candidates.append((mac, str(ip), next(iter(interfaces))))
    return sorted(candidates, key=lambda item: (attempts.get(item[0], float("-inf")), item[0]))[:MAX_TARGETS]


def neighbour_matches(table, ip, mac, interface):
    """Require a complete, unique kernel IPv4 neighbour entry on that interface."""
    matches = set()
    for line in table.splitlines()[1:]:
        fields = line.split()
        if len(fields) != 6 or fields[0] != ip or fields[5] != interface:
            continue
        try:
            complete = int(fields[2], 16) & 2
        except ValueError:
            continue
        if complete:
            matches.add(fields[3].upper())
    return matches == {mac.upper()}


def read_neighbours():
    try:
        return Path("/proc/net/arp").read_text()
    except OSError:
        return ""


class IcmpDiscovery:
    def __init__(self, diagnostics=None):
        self.diagnostics = diagnostics
        self.attempts = {}
        self._permission_warning = False

    async def async_discover(self, hass, hosts, selected, *, priority=False, on_response=None):
        """Probe selected known hosts; failures are not negative evidence."""
        from homeassistant.components import network
        from icmplib import async_ping, SocketPermissionError

        self.attempts = {mac: value for mac, value in self.attempts.items() if mac in selected}
        if not selected:
            return {}
        adapters = await network.async_get_adapters(hass)
        now = monotonic()
        targets = select_targets(hosts, selected, local_networks(adapters), self.attempts, now,
                                 priority=priority)
        semaphore = asyncio.Semaphore(CONCURRENCY)

        async def probe(mac, ip, interface):
            async with semaphore:
                self.attempts[mac] = monotonic()
                if self.diagnostics:
                    self.diagnostics.attempt("icmp", mac)
                try:
                    result = await asyncio.wait_for(
                        async_ping(ip, count=1, timeout=1, privileged=False), timeout=3)
                    if not result.is_alive:
                        if self.diagnostics:
                            self.diagnostics.finish("icmp", mac, result="no_response")
                        return None
                    response = IcmpResponse.observed(ip)
                    table = await hass.async_add_executor_job(read_neighbours)
                    if neighbour_matches(table, ip, mac, interface):
                        if self.diagnostics:
                            self.diagnostics.finish("icmp", mac)
                        if on_response is not None:
                            on_response(mac, response)
                        return mac, response
                    if self.diagnostics:
                        self.diagnostics.finish("icmp", mac, result="mac_not_verified")
                except SocketPermissionError:
                    if self.diagnostics:
                        self.diagnostics.finish("icmp", mac, result="failed")
                    if not self._permission_warning:
                        self._permission_warning = True
                        _LOGGER.warning("ICMP sockets unavailable; retaining other status sources")
                except Exception:
                    if self.diagnostics:
                        self.diagnostics.finish("icmp", mac, result="failed")
                    _LOGGER.debug("Optional ICMP probe failed for %s", mac)
                return None

        results = await asyncio.gather(*(probe(*target) for target in targets))
        return dict(item for item in results if item is not None)
