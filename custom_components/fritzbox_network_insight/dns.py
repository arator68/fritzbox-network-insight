"""Resolve DNS names independently of FRITZ!Box device labels.

Uses the DNS resolver configured for the Home Assistant host. A reverse
(PTR) record is only accepted if a forward lookup resolves back to the IP.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
from time import monotonic

_LOGGER = logging.getLogger(__name__)
CACHE_TTL = 900
LOOKUP_TIMEOUT = 8
HISTORY_LIMIT = 1024


def resolve_dns_name(ip_address: str) -> str | None:
    """Return a forward-confirmed PTR hostname, or None if not resolvable."""
    try:
        address = ipaddress.ip_address(ip_address)
        reverse_name, _, _ = socket.gethostbyaddr(str(address))
        name = reverse_name.rstrip(".").strip()
        if not name:
            return None
        results = socket.getaddrinfo(name, None, family=socket.AF_INET if address.version == 4 else socket.AF_INET6, type=socket.SOCK_STREAM)
        if any(ipaddress.ip_address(item[4][0]) == address for item in results):
            return name
    except (OSError, ValueError, UnicodeError):
        return None
    return None


def _address(value):
    """Normalize real addresses so equivalent IPv6 spellings share one owner."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        address = ipaddress.ip_address(value.strip())
    except ValueError:
        return None
    if address.is_unspecified or address.is_multicast or address.is_loopback:
        return None
    return str(address)


def dns_address_owners(hosts):
    """Select a single active TR-064 owner, never an IP-only identity.

    Explicitly inactive claimants do not prevent an active owner's lookup.
    Another active or unknown claimant blocks it. An inactive or unknown
    device alone is not evidence that the address is currently assigned.
    """
    claims = {}
    for mac, host in hosts.items():
        ip = _address(host.get("ip_address"))
        if ip and host.get("mac") == mac:
            claims.setdefault(ip, []).append((mac, host.get("active")))
    owners = {}
    for ip, candidates in claims.items():
        active = [mac for mac, state in candidates if state is True]
        if len(active) == 1 and all(state is True or state is False
                                    for _, state in candidates):
            owners[ip] = active[0]
    return owners


class DnsIdentityResolver:
    """Optional DNS enrichment scoped to a current MAC/IP binding."""

    def __init__(self):
        # Both successful and negative results belong to a MAC/IP binding.
        self._cache = {}
        # Bounded in-memory history prevents a previously accepted old PTR
        # from immediately being attributed to a different known device.
        self._last_names = {}
        self._semaphore = asyncio.Semaphore(4)
        self._lock = asyncio.Lock()

    def forget(self, macs):
        self._cache = {ip: row for ip, row in self._cache.items() if row[0] not in macs}
        # Retain bounded name/owner history: it protects a future IP owner
        # from a previously observed stale upstream PTR.

    async def async_enrich(self, hass, hosts):
        async with self._lock:
            owners = dns_address_owners(hosts)
            now = monotonic()
            self._cache = {
                ip: record for ip, record in self._cache.items()
                if owners.get(ip) == record[0] and record[1] > now
            }
            # Always clear current DNS metadata for ineligible hosts. Do not
            # change their raw TR-064 name, reported IP, or MAC identity.
            for host in hosts.values():
                host["dns_name"] = None

            async def lookup(ip, mac):
                if ip in self._cache:
                    return
                async with self._semaphore:
                    try:
                        name = await hass.async_add_executor_job(resolve_dns_name, ip)
                    except Exception:
                        _LOGGER.debug("DNS lookup failed for %s", ip, exc_info=True)
                        name = None
                    if name:
                        previous = self._last_names.get(ip)
                        normalized = name.rstrip(".").casefold()
                        if previous and previous[0] != mac and previous[1] == normalized:
                            # Forward-confirmed PTR can still be stale upstream.
                            # Retry next scan rather than cache a disputed name.
                            return
                        self._last_names.pop(ip, None)
                        self._last_names[ip] = (mac, normalized)
                        if len(self._last_names) > HISTORY_LIMIT:
                            del self._last_names[next(iter(self._last_names))]
                    self._cache[ip] = (mac, monotonic() + CACHE_TTL, name)

            try:
                await asyncio.wait_for(
                    asyncio.gather(*(lookup(ip, mac) for ip, mac in owners.items())),
                    timeout=LOOKUP_TIMEOUT,
                )
            except TimeoutError:
                _LOGGER.debug("DNS enrichment timed out; continuing host scan")

            for ip, mac in owners.items():
                record = self._cache.get(ip)
                if record and record[0] == mac:
                    hosts[mac]["dns_name"] = record[2]
