"""Optional read-only TR-064 router monitoring.

Only publish values actually returned by the configured FRITZ!Box.
No topology, host classification, or device connections are modified.
"""
from __future__ import annotations

import logging
from ipaddress import ip_address
from typing import Any
from fritzconnection.core.exceptions import FritzAuthorizationError, FritzSecurityError

from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .router_device import router_mac

_LOGGER = logging.getLogger(__name__)

# key -> (TR-064 service, action, response key, conversion, unit)
FIELDS = {
    "download_rate": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewX_AVM-DE_DownstreamCurrentUtilization", "mean_rate", "B/s"),
    "upload_rate": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewX_AVM-DE_UpstreamCurrentUtilization", "mean_rate", "B/s"),
    "bytes_received": ("WANCommonInterfaceConfig", "GetTotalBytesReceived", "NewTotalBytesReceived", "counter", "B"),
    "bytes_sent": ("WANCommonInterfaceConfig", "GetTotalBytesSent", "NewTotalBytesSent", "counter", "B"),
    "max_download_rate": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewLayer1DownstreamMaxBitRate", "counter", "bit/s"),
    "max_upload_rate": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewLayer1UpstreamMaxBitRate", "counter", "bit/s"),
    "external_ipv4": ("WANIPConnection", "GetExternalIPAddress", "NewExternalIPAddress", "ipv4", None),
    "uptime": ("WANIPConnection", "GetStatusInfo", "NewUptime", "counter", "s"),
    "fritz_os": ("DeviceInfo", "GetInfo", "NewSoftwareVersion", "text", None),
}

def _valid(value: Any, kind: str) -> Any | None:
    if value is None or isinstance(value, bool):
        return None
    if kind == "mean_rate":
        if not isinstance(value, str):
            return None
        samples = value.split(",")
        if not all(sample.strip().isascii() and sample.strip().isdecimal()
                   for sample in samples):
            return None
        try:
            values = [int(sample) for sample in samples]
            return (sum(values) + len(values) // 2) // len(values)
        except (ValueError, OverflowError):
            return None
    if kind in ("counter", "rate"):
        try:
            number = int(value)
        except (TypeError, ValueError, OverflowError):
            return None
        return number if number >= 0 else None
    if kind == "ipv4":
        try:
            address = ip_address(str(value).strip())
            return str(address) if address.version == 4 and not address.is_unspecified else None
        except ValueError:
            return None
    value = str(value).strip()
    return value or None

def read_router_metrics(connection: Any) -> dict[str, Any]:
    """Query supported actions individually; missing services never create values."""
    result: dict[str, Any] = {}
    responses: dict[tuple[str, str], dict[str, Any] | None] = {}
    for key, (service, action, field, kind, _unit) in FIELDS.items():
        pair = (service, action)
        if pair not in responses:
            try:
                response = connection.call_action(service, action)
                responses[pair] = response if isinstance(response, dict) else None
            except (FritzAuthorizationError, FritzSecurityError):
                raise
            except Exception:
                responses[pair] = None
        response = responses[pair]
        if response is not None:
            parsed = _valid(response.get(field), kind)
            if parsed is not None:
                result[key] = parsed
    # Retain the former source for devices that actually support it, but
    # never request it when both documented utilization series are valid.
    missing_rates = [(key, field) for key, field in (
        ("download_rate", "NewByteReceiveRate"),
        ("upload_rate", "NewByteSendRate"),
    ) if key not in result]
    if missing_rates:
        try:
            legacy = connection.call_action("WANCommonInterfaceConfig", "GetAddonInfos")
        except (FritzAuthorizationError, FritzSecurityError):
            raise
        except Exception:
            legacy = None
        if isinstance(legacy, dict):
            for key, field in missing_rates:
                parsed = _valid(legacy.get(field), "rate")
                if parsed is not None:
                    result[key] = parsed
    device_info = responses.get(("DeviceInfo", "GetInfo"))
    if device_info is not None:
        hardware = _valid(device_info.get("NewHardwareVersion"), "text")
        if hardware is not None:
            result["hardware_version"] = hardware
    # WAN PPP is an alternative, never a second source of duplicate sensors.
    if "external_ipv4" not in result or "uptime" not in result:
        for key, action, field, kind in (
            ("external_ipv4", "GetExternalIPAddress", "NewExternalIPAddress", "ipv4"),
            ("uptime", "GetStatusInfo", "NewUptime", "counter"),
        ):
            if key in result:
                continue
            try:
                response = connection.call_action("WANPPPConnection", action)
                responses[("WANPPPConnection", action)] = response if isinstance(response, dict) else None
                parsed = _valid(response.get(field), kind) if isinstance(response, dict) else None
                if parsed is not None:
                    result[key] = parsed
            except (FritzAuthorizationError, FritzSecurityError):
                raise
            except Exception as err:
                _LOGGER.debug("Optional WANPPPConnection/%s unavailable (%s)",
                              action, type(err).__name__)
    # Reuse only GetStatusInfo responses already queried for uptime.
    # Do not add a FIELDS entry: this is map metadata, not a sensor.
    statuses = set()
    for service in ("WANIPConnection", "WANPPPConnection"):
        response = responses.get((service, "GetStatusInfo"))
        if response is not None:
            value = response.get("NewConnectionStatus")
            if isinstance(value, str) and value.strip().lower() in {
                "connected", "disconnected", "connecting", "disconnecting",
                "pendingdisconnect", "authenticating", "unconfigured",
            }:
                statuses.add(value.strip().lower())
    if len(statuses) == 1:
        result["wan_connection_status"] = statuses.pop()
    return result

class FritzBoxRouterMetricSensor(CoordinatorEntity, SensorEntity):
    """One observed metric of the configured router, identified by MAC."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: Any, entry: Any, mac: str, metric: str) -> None:
        super().__init__(coordinator.router_monitoring)
        self._metric = metric
        self._mac = mac
        compact = mac.replace(":", "").lower()
        self._attr_unique_id = f"host_{compact}_router_{metric}"
        self.entity_id = f"sensor.{DOMAIN}_{compact}_{metric}"
        self._attr_translation_key = f"router_{metric}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, mac)}, connections={("mac", mac)},
        )
        unit = FIELDS[metric][4]
        if unit:
            self._attr_native_unit_of_measurement = unit
        if metric in ("bytes_received", "bytes_sent"):
            self._attr_device_class = SensorDeviceClass.DATA_SIZE
            # Expose decimal gigabytes directly for a consistent device view.
            self._attr_native_unit_of_measurement = "GB"
            self._attr_suggested_display_precision = 2
            self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        elif metric in ("download_rate", "upload_rate"):
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif metric in ("max_download_rate", "max_upload_rate"):
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif metric == "uptime":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def available(self) -> bool:
        return super().available and self._metric in (self.coordinator.data or {})

    @property
    def native_value(self) -> Any:
        value = (self.coordinator.data or {}).get(self._metric)
        if self._metric in ("bytes_received", "bytes_sent") and value is not None:
            return round(value / 1_000_000_000, 2)
        return value
