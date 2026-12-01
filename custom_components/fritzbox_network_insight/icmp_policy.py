"""Shared ICMP opt-in policy for configuration and periodic presence checks."""
from __future__ import annotations

ICMP_MODES = ("off", "all", "selected")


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
