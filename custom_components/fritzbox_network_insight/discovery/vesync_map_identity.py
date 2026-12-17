"""Read already loaded VeSync identity for map symbols only.

Home Assistant's VeSync registry records do not publish MAC connections.
The upstream VeSync manager exposes the device MAC, model and product type
in its in-memory device container. Isolate that optional runtime dependency
here; never call the manager's refresh, login or discovery methods.
"""
from __future__ import annotations

import logging
import re
from collections import Counter

_LOGGER = logging.getLogger(__name__)
_MAC_LOGGER = logging.getLogger(f"{__name__}.mac_comparison")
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
    counts = Counter()
    try:
        # async_entries is a synchronous HA event-loop lookup of config entries.
        for entry in hass.config_entries.async_entries("vesync"):
            counts["entries"] += 1
            state = getattr(entry, "state", None)
            if (getattr(entry, "domain", None) != "vesync"
                    or getattr(state, "value", state) != "loaded"):
                counts["not_loaded"] += 1
                continue
            counts["loaded_entries"] += 1
            for device in entry.runtime_data.manager.devices:
                counts["devices"] += 1
                product = getattr(device, "product_type", None)
                icon = _PRODUCT_ICONS.get(product) if isinstance(product, str) else None
                if icon:
                    counts[f"seen_{icon}"] += 1
                else:
                    counts["unsupported_category"] += 1
                raw_mac = getattr(device, "mac_id", None)
                mac = _mac(raw_mac)
                if mac is None:
                    if icon:
                        reason = "missing_mac" if raw_mac is None or (
                            isinstance(raw_mac, str) and not raw_mac.strip()) else "invalid_mac"
                        counts[f"{icon}_{reason}"] += 1
                    continue
                # Even an unsupported or sub-device sharing the MAC makes the
                # observation ambiguous. Never identify a bridge's child as
                # a separate IP-network device.
                if mac in candidates:
                    counts["duplicate_mac"] += 1
                    candidates[mac] = None
                    continue
                candidates[mac] = None
                if getattr(device, "sub_device_no", None) is not None:
                    if icon:
                        counts[f"{icon}_sub_device"] += 1
                    continue
                model = getattr(device, "device_type", None)
                if (not isinstance(model, str) or not 0 < len(model.strip()) <= 256
                        or model.strip().casefold() in
                        {"unknown", "unbekannt", "unavailable", "n/a", "none"}):
                    if icon:
                        counts[f"{icon}_invalid_model"] += 1
                    continue
                # product_type is the explicit library category selected from
                # its own device model mapping, not a user-defined name.
                if icon:
                    candidates[mac] = {"icon": icon, "model": model.strip()}
    except Exception as err:
        # Never log external object representations or exception messages
        # that could contain account data or identifiers.
        _LOGGER.debug("VeSync map identity unavailable: %s", type(err).__name__)
        return {}
    result = {mac: evidence for mac, evidence in candidates.items() if evidence is not None}
    if _LOGGER.isEnabledFor(logging.DEBUG):
        counts["accepted"] = len(result)
        for evidence in result.values():
            counts[f"accepted_{evidence['icon']}"] += 1
        # Only fixed category and reason names with aggregate counts.
        _LOGGER.debug("VeSync map identity counters: %s", dict(sorted(counts.items())))
    # MACs are local identifiers. Only the dedicated logger's explicit DEBUG
    # level opts in; enabling DEBUG on the integration or root is not enough.
    if _MAC_LOGGER.level == logging.DEBUG and _MAC_LOGGER.isEnabledFor(logging.DEBUG):
        for mac, evidence in sorted(result.items()):
            _MAC_LOGGER.debug("VeSync MAC comparison: category=%s model=%r mac=%s",
                              evidence["icon"], evidence["model"], mac)
    return result
