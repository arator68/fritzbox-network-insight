"""Resolve endpoint access from explicit, current AVM mesh associations."""
from datetime import datetime, timezone

from .device import normalize_mac
from .mesh_refresh import REGULAR_INTERVAL, EVENT_MIN_INTERVAL

# A failed or delayed refresh must not override TR-064 indefinitely.
MAX_MESH_AGE = REGULAR_INTERVAL + EVENT_MIN_INTERVAL
INFRASTRUCTURE = {"router", "switch", "repeater", "access_point"}
WLAN_TYPES = {"802.11", "wlan", "wifi", "wi-fi"}


def _fresh(observed_at, now):
    if not observed_at:
        return False
    try:
        age = (now - datetime.fromisoformat(observed_at)).total_seconds()
    except (TypeError, ValueError):
        return False
    return 0 <= age <= MAX_MESH_AGE


def resolve_host_interfaces(hosts, mesh, observed_at, *, now=None):
    """Project WLAN access without reinterpreting a wired mesh backhaul as LAN.

    Only a connected client-to-AP link may override the raw host-list type.
    Preserve the original value and fall back to it if evidence disappears.
    No extra network requests, name matching, or inferred physical links.
    """
    now = now or datetime.now(timezone.utc)
    aliases = mesh.get("aliases", {})
    nodes = {node["mac"]: node for node in mesh.get("nodes", [])}
    peers = {}
    conflicts = set()
    if _fresh(observed_at, now):
        for link in mesh.get("links", []):
            if str(link.get("link_state") or "").upper() != "CONNECTED":
                continue
            kind = str(link.get("link_type") or "").upper()
            for local, remote in (("source", "target"), ("target", "source")):
                mac = normalize_mac(link.get(f"{local}_mac"))
                peer = normalize_mac(link.get(f"{remote}_mac"))
                if not mac or not peer or mac == peer:
                    continue
                mac, peer = aliases.get(mac, mac), aliases.get(peer, peer)
                if mac == peer:
                    continue
                if kind in {"LAN", "ETHERNET"}:
                    conflicts.add(mac)
                    continue
                if kind != "WLAN":
                    continue
                local_port = str(link.get(f"{local}_interface") or "").upper()
                peer_port = str(link.get(f"{remote}_interface") or "").upper()
                if local_port.startswith(("AP:", "UPLINK:")):
                    continue
                # A peer AP interface is explicit evidence of endpoint access.
                # A mesh infrastructure role alone is not sufficient.
                if peer_port.startswith("AP:"):
                    peers.setdefault(mac, set()).add(peer)
                else:
                    # An additional opaque WLAN link can make parentage ambiguous.
                    conflicts.add(mac)

    for mac, host in hosts.items():
        raw = host.setdefault("tr064_interface_type", host.get("interface_type"))
        host["interface_type"] = raw
        host.pop("interface_type_observed_at", None)
        host["interface_type_source"] = "tr064" if raw else None
        canonical = aliases.get(mac, mac)
        role = str(nodes.get(canonical, {}).get("mesh_role") or host.get("mesh_role") or "").lower()
        if (host.get("active") is not True
                or canonical != mac
                or role in {"master", "slave"}
                or host.get("device_type") in INFRASTRUCTURE
                or str(raw or "").strip().lower() in WLAN_TYPES
                or canonical in conflicts
                or len(peers.get(canonical, ())) != 1):
            continue
        host["interface_type"] = "802.11"
        host["interface_type_source"] = "avm_mesh"
        host["interface_type_observed_at"] = observed_at
        # A newly refreshed mesh may correct this host after live port
        # monitoring ran. Do not retain wired endpoint or loss diagnostics.
        host.pop("_port_loss", None)
        host.pop("switch_port_observations", None)
