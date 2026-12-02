"""Status-triggered refresh scheduling; never infer or modify topology."""
from __future__ import annotations

from dataclasses import dataclass

RETRY_WINDOW = 300
MIN_INTERVAL = 60
MAX_SWITCHES = 2


def resolved(host):
    return host.get("status_active", host.get("active"))


def transitions(previous, current):
    """Only actual resolved online/offline changes, not initial or unknown states."""
    if previous is None:
        return {}
    return {mac: resolved(host) for mac, host in current.items()
            if mac in previous and isinstance(resolved(host), bool)
            and isinstance(resolved(previous[mac]), bool)
            and resolved(host) != resolved(previous[mac])}


@dataclass(frozen=True)
class RefreshEvent:
    online: bool
    deadline: float


class TopologyRefresh:
    def __init__(self):
        self.mesh = {}
        self.switches = {}
        self.last_attempt = {}

    def forget(self, macs):
        for mac in macs:
            self.mesh.pop(mac, None)
            self.last_attempt.pop(mac, None)
        self.switches = {key: event for key, event in self.switches.items()
                         if not macs.intersection(key)}

    def record(self, previous, current, fdb, configured, now):
        changes = transitions(previous, current)
        enabled = {mac for mac, host in current.items()
                   if host.get("device_type") == "switch"
                   and isinstance(configured.get(mac), dict)
                   and configured[mac].get("enabled", True)}
        self.mesh = {mac: event for mac, event in self.mesh.items()
                     if event.deadline > now and resolved(current.get(mac, {})) is event.online}
        self.switches = {key: event for key, event in self.switches.items()
                         if key[0] in enabled and event.deadline > now
                         and resolved(current.get(key[1], {})) is event.online}
        self.last_attempt = {mac: stamp for mac, stamp in self.last_attempt.items() if mac in enabled}
        for mac, online in changes.items():
            event = RefreshEvent(online, now + RETRY_WINDOW)
            self.mesh[mac] = event
            host = current[mac]
            old = previous[mac]
            interface = str(host.get("interface_type") or old.get("interface_type") or "").lower()
            if interface in {"802.11", "wlan", "wifi", "wi-fi"}:
                continue
            known = {switch for switch, rows in fdb.items()
                     if any(row.get("target_mac") == mac for row in rows)}
            for record in (*old.get("switch_port_observations", ()),
                           *host.get("switch_port_observations", ())):
                if record.get("switch_mac"):
                    known.add(record["switch_mac"])
            # Returning LAN/unknown devices may no longer be in the FDB.
            # Search only configured managed switches, not arbitrary hosts.
            targets = (known & enabled) or (enabled if online else set())
            for switch in targets:
                if switch != mac:
                    self.switches[(switch, mac)] = event
        return changes

    def due_switches(self, now, regular_attempted=()):
        candidates = {switch for (switch, _), event in self.switches.items()
                      if event.deadline > now and switch not in regular_attempted
                      and now - self.last_attempt.get(switch, float("-inf")) >= MIN_INTERVAL}
        return sorted(candidates, key=lambda mac: (self.last_attempt.get(mac, float("-inf")), mac))[:MAX_SWITCHES]

    def note_attempt(self, switch, now):
        self.last_attempt[switch] = now

    def resolve_switch(self, switch, rows):
        """Only a successful fresh FDB result can settle an event."""
        present = {row.get("target_mac") for row in rows}
        self.switches = {key: event for key, event in self.switches.items()
                         if key[0] != switch or (key[1] in present) != event.online}

    def resolve_mesh(self, snapshot):
        aliases = snapshot.get("aliases", {})
        connected = {mac for link in snapshot.get("links", ())
                     if str(link.get("link_state") or "").upper() == "CONNECTED"
                     for mac in (link.get("source_mac"), link.get("target_mac")) if mac}
        self.mesh = {mac: event for mac, event in self.mesh.items()
                     if (aliases.get(mac, mac) in connected) != event.online}
