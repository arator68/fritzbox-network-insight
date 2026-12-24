"""Shared ICMP opt-in policy for configuration and periodic presence checks."""
from __future__ import annotations

ICMP_MODES = ("off", "all", "selected")
PRIORITY_INTERVALS = ("2", "5", "10", "15")
DEFAULT_PRIORITY_INTERVAL = 5
MAX_PRIORITY_DEVICES = 8


def icmp_priority_settings(options):
    """Independent, MAC-keyed opt-in; existing entries have no priority targets."""
    values = options.get("icmp_priority_devices", [])
    devices = frozenset(mac for mac in values if isinstance(mac, str) and mac) if isinstance(values, list) else frozenset()
    interval = str(options.get("icmp_priority_interval", DEFAULT_PRIORITY_INTERVAL))
    return devices, int(interval) if interval in PRIORITY_INTERVALS else DEFAULT_PRIORITY_INTERVAL


def icmp_configured_devices(options):
    """Retain the explicit MAC selection independently of the current mode."""
    values = options.get("icmp_devices", [])
    return {mac for mac in values if isinstance(mac, str) and mac} if isinstance(values, list) else set()


def icmp_mode(options):
    """Preserve legacy opt-in behavior unless a mode is explicitly saved."""
    mode = options.get("icmp_mode")
    if mode in ICMP_MODES:
        return mode
    return "selected" if icmp_configured_devices(options) else "off"


def icmp_selected_devices(options, hosts):
    """Select known MACs only; address validation belongs to the probe scheduler."""
    mode = icmp_mode(options)
    if mode == "all":
        return {mac for mac, host in hosts.items()
                if isinstance(mac, str) and mac and host.get("mac") == mac}
    if mode == "selected":
        return icmp_configured_devices(options)
    return set()
