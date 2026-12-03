"""Schedule fresh AVM observations when hosts return online.

This module changes refresh timing only, never topology evidence.
"""
from __future__ import annotations

REGULAR_INTERVAL = 900
EVENT_MIN_INTERVAL = 60
EVENT_RETRY_WINDOW = 300


def pending_mesh_refresh(previous, current, pending, now):
    """Keep a bounded retry window for new or returning online MACs."""
    result = {
        mac: deadline for mac, deadline in pending.items()
        if deadline > now and current.get(mac, {}).get("active") is True
    }
    # The initial host scan already triggers the regular mesh fetch.
    if previous is not None:
        for mac, host in current.items():
            if host.get("active") is True and previous.get(mac, {}).get("active") is not True:
                result[mac] = now + EVENT_RETRY_WINDOW
    return result


def mesh_refresh_due(last_attempt, now, pending):
    """Throttle all event-driven requests; preserve periodic refresh."""
    return (not last_attempt or now - last_attempt >= REGULAR_INTERVAL
            or (bool(pending) and now - last_attempt >= EVENT_MIN_INTERVAL))


def resolve_mesh_refresh(pending, snapshot):
    """Retire a pending MAC only after AVM actually reports a connected link."""
    aliases = snapshot.get("aliases", {})
    connected = {
        mac for link in snapshot.get("links", [])
        if str(link.get("link_state") or "").upper() == "CONNECTED"
        for mac in (link.get("source_mac"), link.get("target_mac"))
        if mac
    }
    return {mac: deadline for mac, deadline in pending.items()
            if aliases.get(mac, mac) not in connected}
