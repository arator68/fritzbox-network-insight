"""Read-only device labels for observed switch ports.

LLDP direct neighbors and FDB reachability remain separate. This projection
does not select a device's upstream connection or alter topology.
"""
from collections import defaultdict

MAX_NAMES = 8


def build_port_devices(snapshot, mac, interfaces, labels, *, lldp_ok, fdb_ok):
    names = {node["mac"]: node.get("name") or node["mac"]
             for node in snapshot.get("nodes", ()) if node.get("mac")}
    exact = defaultdict(set)
    numbers = defaultdict(set)
    physical = {index for index, row in interfaces.items()
                if row.get("interface_scope") == "physical_connector"}
    # Include other interfaces in the exact-name ambiguity check.
    for index, row in interfaces.items():
        for field in ("if_name", "if_description"):
            value = row.get(field)
            if isinstance(value, str) and value.strip():
                exact[value.strip()].add(index)
        key, value = labels.get(index, (None, None))
        if key == "switch_physical_port" and isinstance(value, str) and value.isdecimal():
            numbers[value].add(index)

    def match(value, *, number=False):
        if not isinstance(value, str) or not value.strip():
            return None
        value = value.strip()
        candidates = set(exact.get(value, ()))
        if number and value.isdecimal():
            candidates.update(numbers.get(value, ()))
        if len(candidates) != 1:
            return None
        index = next(iter(candidates))
        return index if index in physical else None

    neighbors, reachable = defaultdict(set), defaultdict(set)
    if lldp_ok:
        for link in snapshot.get("direct_links", ()):
            if link.get("source_mac") != mac or link.get("connection") != "direct_confirmed":
                continue
            peer = link.get("target_mac")
            if not peer or peer == mac:
                continue
            # A local LLDP port ID may be a MAC or an opaque value. Use only
            # an exact interface name or an unambiguous reported port number.
            matches = {index for value, number in
                       ((link.get("source_port_id"), False),
                        (link.get("source_port_number"), True))
                       if (index := match(value, number=number)) is not None}
            if len(matches) == 1:
                neighbors[matches.pop()].add(peer)
    if fdb_ok:
        for link in snapshot.get("reachable_via_port", ()):
            if link.get("source_mac") != mac or link.get("connection") != "reachable_via_port":
                continue
            peer = link.get("target_mac")
            index = match(link.get("interface_name"))
            if not peer or peer == mac or index is None:
                continue
            # An independently reported bridge mapping, when available,
            # must not contradict the exact interface name.
            bridge_ports = ((interfaces[index].get("bridge_port_numbers") or [])
                            + (interfaces[index].get("bridge_port_raw_indices") or []))
            if bridge_ports and str(link.get("bridge_port")) not in {str(p) for p in bridge_ports}:
                continue
            reachable[index].add(peer)

    def display(macs):
        ordered = sorted(macs, key=lambda peer: (peer not in names, str(names.get(peer, peer)).casefold(), peer))
        return {"count": len(ordered), "devices": [
            {"mac": peer, "name": str(names.get(peer, peer))[:128]}
            for peer in ordered[:MAX_NAMES]]}

    return {index: {"lldp": display(neighbors[index]),
                    "fdb": display(reachable[index] - neighbors[index])}
            for index in physical if neighbors[index] or reachable[index]}


class PortDeviceProjection:
    """Cache one projection per unchanged switch/interface and topology snapshot."""
    def __init__(self):
        self._switches = {}

    def get(self, snapshot, mac, interfaces, labels, *, lldp_ok, fdb_ok):
        previous = self._switches.get(mac)
        flags = (lldp_ok, fdb_ok)
        if previous is not None and previous[0] is snapshot and previous[1] is interfaces and previous[2] == flags:
            return previous[3]
        result = build_port_devices(snapshot, mac, interfaces, labels,
                                    lldp_ok=lldp_ok, fdb_ok=fdb_ok)
        self._switches[mac] = (snapshot, interfaces, flags, result)
        return result

    def forget(self, mac):
        self._switches.pop(mac, None)
