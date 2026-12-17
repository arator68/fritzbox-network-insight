"""Read already loaded VeSync identity for map symbols only.

Home Assistant's VeSync registry records do not publish MAC connections.
The upstream VeSync manager exposes the device MAC, model and product type
in its in-memory device container. Isolate that optional runtime dependency
here; never call the manager's refresh, login or discovery methods.
"""
from __future__ import annotations

import logging
import re

_LOGGER = logging.getLogger(__name__)
_PRODUCT_ICONS = {
    "purifier": "air_purifier",
    "humidifier": "humidifier",
    "air fryer": "air_fryer",
}
_MAC_PATTERN = re.compile(
    r"(?:[0-9a-f]{12}|[0-9a-f]{2}(?::[0-9a-f]{2}){5}|"
    r"[0-9a-f]{2}(?:-[0-9a-f]{2}){5})",
    re.IGNORECASE | re.ASCII,
)


def _mac(value):
    """Require a complete, unicast MAC field, never extract one from an ID."""
    if not isinstance(value, str) or not _MAC_PATTERN.fullmatch(value.strip()):
        return None
    compact = value.strip().replace(":", "").replace("-", "").upper()
    if compact == "000000000000" or int(compact[:2], 16) & 1:
        return None
    return ":".join(compact[i:i + 2] for i in range(0, 12, 2))


def read_vesync_map_identity(hass):
    """Return unique MAC-keyed presentation evidence, without I/O or mutation."""
    candidates = {}
    try:
        # async_entries is a synchronous HA event-loop lookup of config entries.
        for entry in hass.config_entries.async_entries("vesync"):
            state = getattr(entry, "state", None)
            if (getattr(entry, "domain", None) != "vesync"
                    or getattr(state, "value", state) != "loaded"):
                continue
            for device in entry.runtime_data.manager.devices:
                mac = _mac(getattr(device, "mac_id", None))
                if mac is None:
                    continue
                # Even an unsupported or sub-device sharing the MAC makes the
                # observation ambiguous. Never identify a bridge's child as
                # a separate IP-network device.
                if mac in candidates:
                    candidates[mac] = None
                    continue
                candidates[mac] = None
                if getattr(device, "sub_device_no", None) is not None:
                    continue
                model = getattr(device, "device_type", None)
                if (not isinstance(model, str) or not 0 < len(model.strip()) <= 256
                        or model.strip().casefold() in
                        {"unknown", "unbekannt", "unavailable", "n/a", "none"}):
                    continue
                product = getattr(device, "product_type", None)
                icon = _PRODUCT_ICONS.get(product) if isinstance(product, str) else None
                # product_type is the explicit library category selected from
                # its own device model mapping, not a user-defined name.
                if icon:
                    candidates[mac] = {"icon": icon, "model": model.strip()}
    except Exception:
        # Optional foreign runtime contracts can change. Return no evidence
        # rather than break publication or retain a partial/ambiguous result.
        _LOGGER.debug("VeSync map identity unavailable")
        return {}
    return {mac: evidence for mac, evidence in candidates.items() if evidence is not None}
