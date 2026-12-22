"""Read-only monitoring of explicitly configured HA DNS resolver endpoints.

This is a service observation, not a discovery adapter or a device classifier.
No DNS result changes a host's identity, presence, topology, or registry entry.
"""
from __future__ import annotations

import ipaddress
import secrets
import socket
import struct
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from .dns import dns_address_owners

DNS_INTERVAL = timedelta(minutes=5)
DNS_TIMEOUT = 3.0
MAX_TARGETS = 32
_PTR_QUESTION = b"\x00\x0c\x00\x01"
# A direct PTR query for the configured resolver's own address needs no public
# test hostname or recursive lookup. A valid negative response is also evidence.
_DNS_REPLIES = frozenset({"success", "no_answer", "dns_error", "nxdomain",
                          "servfail", "refused", "truncated"})


def probe_name(address):
    """Derive a reverse name without performing a lookup or disclosing LAN names."""
    return ipaddress.ip_address(address.split("%", 1)[0]).reverse_pointer


def _question(name):
    labels = name.encode("ascii").lower().split(b".")
    return b"".join(bytes([len(label)]) + label for label in labels) + b"\x00" + _PTR_QUESTION


def configured_targets(info):
    """Only Supervisor's explicit upstream lists, not detected DNS services.

    TLS endpoints are retained as configured but are not tested using plaintext.
    No lookups of hostnames, internal Docker proxy, or inferred router addresses.
    """
    if not isinstance(info, Mapping):
        raise ValueError("Invalid DNS configuration")
    if not all(isinstance(info.get(key), list) for key in ("locals", "servers")):
        raise ValueError("Incomplete DNS configuration")
    targets = {}
    for key in ("locals", "servers"):
        for value in info[key]:
            if not isinstance(value, str) or len(value) > 256:
                continue
            try:
                # The Supervisor reports DNS URI strings. Accept numeric raw
                # IPv6 too, including the unbracketed form from older releases.
                scheme, sep, address = value.strip().partition("://")
                if not sep or scheme not in {"dns", "tls"}:
                    continue
                try:
                    ip = ipaddress.ip_address(address)
                    port = 53 if scheme == "dns" else 853
                except ValueError:
                    url = urlsplit(value.strip())
                    if url.username or url.password or url.path or url.query or url.fragment:
                        continue
                    ip = ipaddress.ip_address(url.hostname or "")
                    port = url.port if url.port is not None else (53 if scheme == "dns" else 853)
                if ip.is_unspecified or ip.is_multicast or ip.is_loopback or not 1 <= port <= 65535:
                    continue
            except ValueError:
                continue
            host = str(ip)
            endpoint = f"[{host}]" if ip.version == 6 else host
            identity = f"{scheme}://{endpoint}:{port}"
            row = targets.setdefault(identity, {
                "id": identity, "address": host, "port": port, "protocol": scheme,
                "sources": [], "probe_name": probe_name(host),
                "can_probe": scheme == "dns" and not (ip.version == 6 and ip.is_link_local
                                                       and not ip.scope_id),
            })
            if key not in row["sources"]:
                row["sources"].append(key)
    if len(targets) > MAX_TARGETS:
        raise ValueError("Too many configured DNS endpoints")
    return list(targets.values())


def resolv_conf_targets(content):
    """Read effective nameserver addresses in HA's own network namespace.

    Loopback entries are local resolver endpoints, not evidence of an upstream
    server. Do not query host files, Docker APIs or guess behind a local stub.
    """
    targets = {}
    for line in content.splitlines():
        # Both '#' and ';' are comments in resolver configuration.
        parts = line.split("#", 1)[0].split(";", 1)[0].split()
        if len(parts) != 2 or parts[0] != "nameserver":
            continue
        try:
            ip = ipaddress.ip_address(parts[1])
        except ValueError:
            continue
        mapped = ip.ipv4_mapped if ip.version == 6 else None
        if ip.is_unspecified or ip.is_multicast or (mapped and (mapped.is_unspecified or mapped.is_multicast)):
            continue
        address = str(ip)
        endpoint = f"[{address}]" if ip.version == 6 else address
        identity = f"dns://{endpoint}:53"
        targets[identity] = {
            "id": identity, "address": address, "port": 53, "protocol": "dns",
            "sources": ["resolv_conf"], "probe_name": probe_name(address),
            "local_resolver": ip.is_loopback or bool(mapped and mapped.is_loopback),
            "can_probe": not (ip.version == 6 and ip.is_link_local and not ip.scope_id),
        }
        if len(targets) > MAX_TARGETS:
            raise ValueError("Too many configured DNS endpoints")
    return list(targets.values())


def read_resolv_conf_targets():
    """Read only HA's own resolver file; call from the executor."""
    with Path("/etc/resolv.conf").open(encoding="utf-8", errors="replace") as file:
        content = file.read(65537)
    if len(content) > 65536:
        raise ValueError("Resolver configuration too large")
    return resolv_conf_targets(content)


def _name(packet, offset):
    """Read a possibly compressed DNS name, rejecting invalid pointers."""
    labels = []
    end = None
    visited = set()
    length = 0
    while True:
        if offset >= len(packet) or offset in visited:
            raise ValueError("Invalid DNS name")
        visited.add(offset)
        size = packet[offset]
        offset += 1
        if size == 0:
            return tuple(labels), end if end is not None else offset
        if size & 0xC0 == 0xC0:
            if offset >= len(packet):
                raise ValueError("Invalid DNS pointer")
            if end is None:
                end = offset + 1
            pointer = ((size & 0x3F) << 8) | packet[offset]
            if pointer >= offset - 1:
                raise ValueError("Invalid DNS pointer")
            offset = pointer
            continue
        if size > 63 or offset + size > len(packet):
            raise ValueError("Invalid DNS label")
        length += size + 1
        if length > 254:
            raise ValueError("Invalid DNS name length")
        labels.append(packet[offset:offset+size].lower())
        offset += size


def _response_result(packet, transaction, name):
    """Validate a matching DNS response, distinguishing PTR resolution from reachability."""
    if len(packet) < 12:
        raise ValueError("Short DNS response")
    ident, flags, questions, answers, authority, additional = struct.unpack_from("!6H", packet)
    if ident != transaction or not flags & 0x8000 or flags & 0x7800 or questions != 1:
        raise ValueError("Unmatched DNS response")
    qname, pos = _name(packet, 12)
    if qname != tuple(name.encode("ascii").lower().split(b".")) or packet[pos:pos+4] != _PTR_QUESTION:
        raise ValueError("Unmatched DNS question")
    rcode = flags & 15
    if flags & 0x0200:
        return "truncated", rcode
    pos += 4
    pointers, aliases = set(), {}
    for index in range(answers + authority + additional):
        owner, pos = _name(packet, pos)
        if pos + 10 > len(packet):
            raise ValueError("Short DNS record")
        kind, cls, _, size = struct.unpack_from("!HHIH", packet, pos)
        pos += 10
        end = pos + size
        if end > len(packet):
            raise ValueError("Short DNS data")
        if index < answers and cls == 1 and kind in (5, 12):
            value, next_pos = _name(packet, pos)
            if next_pos != end:
                raise ValueError("Invalid DNS name record")
            if kind == 12 and value:
                pointers.add(owner)
            elif kind == 5:
                aliases[owner] = value
        pos = end
    if rcode:
        return {2: "servfail", 3: "nxdomain", 5: "refused"}.get(rcode, "dns_error"), rcode
    seen = set()
    while qname not in seen:
        if qname in pointers:
            return "success", rcode
        seen.add(qname)
        if qname not in aliases:
            break
        qname = aliases[qname]
    return "no_answer", rcode


def _read_exact(sock, size, deadline):
    parts = bytearray()
    while len(parts) < size:
        sock.settimeout(max(0.001, deadline - monotonic()))
        chunk = sock.recv(size - len(parts))
        if not chunk:
            raise OSError("Incomplete TCP DNS response")
        parts.extend(chunk)
        if monotonic() >= deadline:
            raise TimeoutError
    return bytes(parts)


def probe_dns(target):
    """Measure direct DNS service reachability; never request recursion."""
    started = monotonic()
    deadline = started + DNS_TIMEOUT
    transaction = secrets.randbits(16)
    name = probe_name(target["address"])
    query = struct.pack("!6H", transaction, 0, 1, 0, 0, 0) + _question(name)
    response_ms = None
    rcode = None
    try:
        # AI_NUMERICHOST prevents inadvertently resolving the test target
        # through some other DNS server. Connected UDP checks the source.
        addresses = socket.getaddrinfo(target["address"], target["port"],
            type=socket.SOCK_DGRAM, flags=socket.AI_NUMERICHOST)
        family, _, _, _, address = addresses[0]
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.settimeout(max(0.001, deadline - monotonic()))
            sock.connect(address)
            sock.send(query)
            result, rcode = _response_result(sock.recv(65535), transaction, name)
        response_ms = round((monotonic() - started) * 1000, 1)
        if result == "truncated":
            # A matching truncated UDP reply already proves service reachability.
            # TCP may complete the lookup; failure cannot undo the UDP evidence.
            try:
                with socket.socket(family, socket.SOCK_STREAM) as sock:
                    sock.settimeout(max(0.001, deadline - monotonic()))
                    sock.connect(address)
                    sock.settimeout(max(0.001, deadline - monotonic()))
                    sock.sendall(struct.pack("!H", len(query)) + query)
                    length = struct.unpack("!H", _read_exact(sock, 2, deadline))[0]
                    result, rcode = _response_result(_read_exact(sock, length, deadline), transaction, name)
                    response_ms = round((monotonic() - started) * 1000, 1)
            except (OSError, ValueError, struct.error):
                pass
    except TimeoutError:
        result = "no_response"
    except OSError:
        result = "transport_error"
    except (ValueError, struct.error):
        result = "invalid_response"
    return {
        "status": "success" if result in _DNS_REPLIES else "failed",
        "result": result,
        "rcode": rcode,
        "probe_name": name,
        "response_ms": response_ms,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }


def unknown_observation(target, reason):
    return {**target, "status": "unknown", "result": reason,
            "rcode": None, "response_ms": None, "observed_at": None}


def build_dns_view(data, hosts, now, scan_ok):
    """Project fresh service evidence and unambiguous current host identity."""
    data = data if isinstance(data, dict) else {}
    owners = dns_address_owners(hosts) if scan_ok else {}
    rows = []
    for observation in data.get("items", ()):
        row = dict(observation)
        stamp = row.get("observed_at")
        try:
            age = now - datetime.fromisoformat(stamp)
            fresh = timedelta(0) <= age <= 2 * DNS_INTERVAL
        except (ValueError, TypeError):
            fresh = False
        if row["status"] != "unknown" and not fresh:
            row.update(status="unknown", result="stale", rcode=None, response_ms=None)
        mac = None if row.get("local_resolver") else owners.get(row["address"])
        host = hosts.get(mac, {})
        row["mac"] = mac
        row["name"] = host.get("display_name") or host.get("name") or row["address"]
        # These are service IDs; never insert them into the topology graph.
        row.pop("can_probe", None)
        rows.append(row)
    successful = sum(row["status"] == "success" for row in rows)
    failed = sum(row["status"] == "failed" for row in rows)
    return {"configuration": data.get("configuration", "unknown"), "items": rows,
            "total": len(rows), "successful": successful, "failed": failed,
            "unknown": len(rows) - successful - failed}


def read_dns_view(coordinator):
    monitor = getattr(coordinator, "dns_monitoring", None)
    if monitor is None:
        return None
    data = monitor.data
    if monitor.last_update_success is False:
        data = {"configuration": "unknown", "items": [
            unknown_observation(row, "unknown") for row in (data or {}).get("items", ())
        ]}
    return build_dns_view(data, coordinator.data or {}, datetime.now(timezone.utc),
                          coordinator.last_update_success is True)
