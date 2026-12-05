"""Resolve DNS names independently of FRITZ!Box device labels.

Uses the DNS resolver configured for the Home Assistant host. A reverse
(PTR) record is only accepted if a forward lookup resolves back to the IP.
"""
from __future__ import annotations

import asyncio
import ipaddress
import logging
import re
import socket
from time import monotonic

_LOGGER = logging.getLogger(__name__)
CACHE_TTL = 900
LOOKUP_TIMEOUT = 8
HISTORY_LIMIT = 1024
_MAC = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}")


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


def _valid_name(value):
    """Validate persisted names without constructing or inferring a DNS label."""
    if not isinstance(value, str):
        return None
    name = value.strip().rstrip(".")
    if not name or len(name) > 253 or any(c.isspace() or ord(c) < 32 for c in name):
        return None
    return name if _address(name) is None else None


def _valid_mac(value):
    return isinstance(value, str) and _MAC.fullmatch(value) is not None


def _restore_history(data):
    """Treat saved names solely as history, never as current DNS observations."""
    names, guards = {}, {}
    if not isinstance(data, dict):
        return names, guards
    raw_names = data.get("by_mac")
    if isinstance(raw_names, dict):
        for mac, value in raw_names.items():
            if _valid_mac(mac) and (name := _valid_name(value)):
                names[mac] = name
    raw_guards = data.get("by_ip")
    if isinstance(raw_guards, dict):
        for ip, row in raw_guards.items():
            if (_address(ip) == ip and isinstance(row, (tuple, list)) and len(row) == 2
                    and _valid_mac(row[0]) and (name := _valid_name(row[1]))):
                guards[ip] = (row[0], name.casefold())
                if len(guards) > HISTORY_LIMIT:
                    del guards[next(iter(guards))]
    return names, guards


def _publish_names(hosts, names):
    for mac, host in hosts.items():
        historical = names.get(mac) if host.get("mac") == mac else None
        current = host.get("dns_name")
        host["last_verified_dns_name"] = historical
        if current:
            host["display_name"], host["display_name_source"] = current, "dns_current"
        elif historical:
            host["display_name"], host["display_name_source"] = historical, "dns_last_verified"
        elif host.get("name"):
            host["display_name"], host["display_name_source"] = host["name"], "tr064_name"
        else:
            host["display_name"], host["display_name_source"] = mac, "mac"


class DnsIdentityResolver:
    """Optional DNS enrichment scoped to a current MAC/IP binding."""

    def __init__(self, store=None):
        self._store = store
        self._loaded = store is None
        self._dirty = False
        self._verified_names = {}
        # Both successful and negative results belong to a MAC/IP binding.
        self._cache = {}
        # Bounded persistent IP history prevents a previously accepted old PTR
        # from immediately being attributed to a different known device,
        # including after a Home Assistant restart.
        self._last_names = {}
        self._semaphore = asyncio.Semaphore(4)
        self._lock = asyncio.Lock()

    async def _load(self):
        if not self._loaded:
            data = await self._store.async_load()
            self._verified_names, self._last_names = _restore_history(data)
            self._loaded = True

    async def _save(self):
        if self._store is not None and self._dirty:
            await self._store.async_save({
                "by_mac": dict(self._verified_names),
                "by_ip": {ip: list(row) for ip, row in self._last_names.items()},
            })
            self._dirty = False

    async def async_forget(self, macs):
        """Remove retired devices' display history before registry cleanup."""
        async with self._lock:
            await self._load()
            names = {mac: name for mac, name in self._verified_names.items() if mac not in macs}
            if names != self._verified_names:
                self._verified_names = names
                self._dirty = True
            # Retain bounded IP/owner guards, not current names, to block stale
            # PTR reassignment even after a confirmed device removal.
            await self._save()
            self._cache = {ip: row for ip, row in self._cache.items() if row[0] not in macs}

    async def async_enrich(self, hass, hosts):
        async with self._lock:
            for host in hosts.values():
                host["dns_name"] = None
            try:
                await self._load()
            except Exception:
                # Do not overwrite or bypass persisted ownership guards if
                # loading failed. Fall back to the original host names.
                _LOGGER.exception("Could not load DNS identity history")
                _publish_names(hosts, {})
                return
            owners = dns_address_owners(hosts)
            now = monotonic()
            self._cache = {
                ip: record for ip, record in self._cache.items()
                if owners.get(ip) == record[0] and record[1] > now
            }
            async def lookup(ip, mac):
                if ip in self._cache:
                    return
                async with self._semaphore:
                    try:
                        name = await hass.async_add_executor_job(resolve_dns_name, ip)
                    except Exception:
                        _LOGGER.debug("DNS lookup failed for %s", ip, exc_info=True)
                        name = None
                    name = _valid_name(name)
                    if name:
                        previous = self._last_names.get(ip)
                        normalized = name.casefold()
                        if previous and previous[0] != mac and previous[1] == normalized:
                            # Forward-confirmed PTR can still be stale upstream.
                            # Retry next scan rather than cache a disputed name.
                            return
                        if _valid_mac(mac):
                            if previous != (mac, normalized):
                                self._last_names.pop(ip, None)
                                self._last_names[ip] = (mac, normalized)
                                if len(self._last_names) > HISTORY_LIMIT:
                                    del self._last_names[next(iter(self._last_names))]
                                self._dirty = True
                            if self._verified_names.get(mac) != name:
                                self._verified_names[mac] = name
                                self._dirty = True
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
            _publish_names(hosts, self._verified_names)
            try:
                await self._save()
            except Exception:
                # Keep the dirty flag and retry on the next scan.
                _LOGGER.exception("Could not save DNS identity history")
