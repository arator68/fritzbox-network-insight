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
from homeassistant.const import EntityCategory, UnitOfDataRate
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .router_device import router_mac

_LOGGER = logging.getLogger(__name__)

# key -> (TR-064 service, action, response key, conversion, unit)
# DSL fields are only read for an explicitly reported DSL WAN access type.
DSL_FIELDS = {
    "dsl_status": ("WANDSLInterfaceConfig", "GetInfo", "NewStatus", "label", None),
    "dsl_download_sync": ("WANDSLInterfaceConfig", "GetInfo", "NewDownstreamCurrRate", "dsl_rate", "bit/s"),
    "dsl_upload_sync": ("WANDSLInterfaceConfig", "GetInfo", "NewUpstreamCurrRate", "dsl_rate", "bit/s"),
    "dsl_download_attainable": ("WANDSLInterfaceConfig", "GetInfo", "NewDownstreamMaxRate", "dsl_rate", "bit/s"),
    "dsl_upload_attainable": ("WANDSLInterfaceConfig", "GetInfo", "NewUpstreamMaxRate", "dsl_rate", "bit/s"),
    "dsl_download_snr_margin": ("WANDSLInterfaceConfig", "GetInfo", "NewDownstreamNoiseMargin", "dsl_db", "dB"),
    "dsl_upload_snr_margin": ("WANDSLInterfaceConfig", "GetInfo", "NewUpstreamNoiseMargin", "dsl_db", "dB"),
    "dsl_download_attenuation": ("WANDSLInterfaceConfig", "GetInfo", "NewDownstreamAttenuation", "dsl_db", "dB"),
    "dsl_upload_attenuation": ("WANDSLInterfaceConfig", "GetInfo", "NewUpstreamAttenuation", "dsl_db", "dB"),
    "dsl_crc_errors": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewCRCErrors", "uint32", None),
    "dsl_remote_crc_errors": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewATUCCRCErrors", "uint32", None),
    "dsl_fec_errors": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewFECErrors", "uint32", None),
    "dsl_remote_fec_errors": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewATUCFECErrors", "uint32", None),
    "dsl_retrains": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewLinkRetrain", "uint32", None),
    "dsl_errored_seconds": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewErroredSecs", "uint32", "s"),
    "dsl_severely_errored_seconds": ("WANDSLInterfaceConfig", "GetStatisticsTotal", "NewSeverelyErroredSecs", "uint32", "s"),
}

# Different bandwidth limits reported by the WAN access, not traffic samples.
# The action is distinct from legacy GetAddonInfos (which may return B/s).
WAN_BANDWIDTH_FIELDS = {
    "wan_sync_download_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_SyncDownstream", "wan_bitrate", "bit/s"),
    "wan_sync_upload_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_SyncUpstream", "wan_bitrate", "bit/s"),
    "wan_gross_download_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_BruttoDownstream", "wan_bitrate", "bit/s"),
    "wan_gross_upload_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_BruttoUpstream", "wan_bitrate", "bit/s"),
    "wan_tariff_download_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_TariffDataRateDownstream", "wan_bitrate", "bit/s"),
    "wan_tariff_upload_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_TariffDataRateUpstream", "wan_bitrate", "bit/s"),
    "wan_l2_download_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_L2Downstream", "wan_bitrate", "bit/s"),
    "wan_l2_upload_rate": ("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos", "NewX_AVM-DE_L2Upstream", "wan_bitrate", "bit/s"),
}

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
    "wan_access_type": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewWANAccessType", "label", None),
    "physical_link_status": ("WANCommonInterfaceConfig", "GetCommonLinkProperties", "NewPhysicalLinkStatus", "label", None),
    "device_uptime": ("DeviceInfo", "GetInfo", "NewUpTime", "uint32", "s"),
    **DSL_FIELDS,
    **WAN_BANDWIDTH_FIELDS,
}

# Keep the original measurements and entity IDs. Additional bandwidth
# readings should not crowd out the main sensors when the DSL-specific or
# established maximum-rate sensor already covers the corresponding direction.
_OPTIONAL_WAN_RATES = {
    "wan_gross_download_rate", "wan_gross_upload_rate",
    "wan_tariff_download_rate", "wan_tariff_upload_rate",
}
_DSL_RATE_ALTERNATIVES = {
    "wan_sync_download_rate": "dsl_download_sync",
    "wan_sync_upload_rate": "dsl_upload_sync",
    "dsl_download_attainable": "max_download_rate",
    "dsl_upload_attainable": "max_upload_rate",
}


def _is_optional_bandwidth_metric(metric: str, observations: dict[str, Any]) -> bool:
    """Choose initial registry defaults, never rewrite an existing entry.

    The sources are kept separate even if their values differ. On DSL, prefer
    the DSL sync readings and the established WAN maximum-rate sensors in the
    main entity list when those counterparts actually report a positive rate.
    A missing or zero counterpart must not hide the only usable measurement.
    """
    if metric in _OPTIONAL_WAN_RATES:
        return True
    counterpart = _DSL_RATE_ALTERNATIVES.get(metric)
    if counterpart is None or str(observations.get("wan_access_type", "")).lower() != "dsl":
        return False
    value = observations.get(counterpart)
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _valid(value: Any, kind: str) -> Any | None:
    if value is None or isinstance(value, bool):
        return None
    if kind == "label":
        if not isinstance(value, str):
            return None
        label = value.strip()
        return label if label and len(label) <= 64 and label.lower() not in {
            "unknown", "unavailable",
        } else None
    if kind in ("uint32", "dsl_rate", "dsl_db"):
        # SOAP ui4 is an unsigned integer, not a fractional counter.
        # Reject the maximum value as a possible sentinel for line metrics.
        if isinstance(value, str):
            if not (value.strip().isascii() and value.strip().isdecimal()):
                return None
            try:
                value = int(value.strip())
            except ValueError:
                return None
        if not isinstance(value, int) or not 0 <= value <= 0xFFFFFFFF:
            return None
        if kind == "dsl_rate":
            # TR-098 DSL payload bandwidth is reported in kbit/s.
            return value * 1000 if 0 < value < 0xFFFFFFFF else None
        if kind == "dsl_db":
            # TR-098 margin/attenuation values are in tenths of a decibel.
            # Do not publish unsigned representations of negative/sentinel values.
            return value / 10 if value <= 0x7FFFFFFF else None
        return value
    if kind == "wan_bitrate":
        # The AVM extension reports decimal bit/s; no DSL kbit/s conversion.
        # It uses strings, so retain values beyond the 32-bit integer range.
        # A zero rate is not evidence that a specific bandwidth limit exists.
        if isinstance(value, str):
            digits = value.strip()
            if not (digits.isascii() and digits.isdecimal()):
                return None
            try:
                value = int(digits)
            except ValueError:
                return None
        if not isinstance(value, int):
            return None
        return value if 0 < value < 0xFFFFFFFFFFFFFFFF else None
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

def _read_dsl_metrics(connection: Any) -> dict[str, Any]:
    """Collect line values from at most two read-only requests.

    An unsupported or unauthorized optional DSL action must not invalidate
    the existing WAN metrics. Never publish line measurements while DSL is
    not synchronized, because routers may return placeholder values then.
    """
    service = "WANDSLInterfaceConfig"
    result: dict[str, Any] = {}
    try:
        info = connection.call_action(service, "GetInfo")
    except Exception as err:
        _LOGGER.debug("Optional DSL information unavailable (%s)", type(err).__name__)
        return result
    if not isinstance(info, dict):
        return result
    status = _valid(info.get("NewStatus"), "label")
    if status is not None:
        result["dsl_status"] = status
    if (status is None or status.lower() != "up"
            or info.get("NewEnable") in (False, 0, "0", "false", "False")):
        return result
    try:
        statistics = connection.call_action(service, "GetStatisticsTotal")
    except Exception as err:
        _LOGGER.debug("Optional DSL statistics unavailable (%s)", type(err).__name__)
        statistics = None
    for key, (_service, action, field, kind, _unit) in DSL_FIELDS.items():
        if key == "dsl_status":
            continue
        response = info if action == "GetInfo" else statistics
        if isinstance(response, dict):
            value = _valid(response.get(field), kind)
            if value is not None:
                result[key] = value
    return result


def _read_wan_bandwidth(connection: Any) -> dict[str, Any]:
    """Read the reported bandwidth limits once; do not infer missing limits."""
    try:
        response = connection.call_action("WANCommonInterfaceConfig", "X_AVM-DE_GetAddonInfos")
    except Exception as err:
        # Some firmware or accounts do not expose this optional action.
        # Do not let that erase the already valid router/DSL observations.
        _LOGGER.debug("Optional WAN bandwidth information unavailable (%s)", type(err).__name__)
        return {}
    if not isinstance(response, dict):
        return {}
    result = {}
    for key, (_service, _action, field, kind, _unit) in WAN_BANDWIDTH_FIELDS.items():
        value = _valid(response.get(field), kind)
        if value is not None:
            result[key] = value
    return result


def read_router_metrics(connection: Any) -> dict[str, Any]:
    """Query supported actions individually; missing services never create values."""
    result: dict[str, Any] = {}
    responses: dict[tuple[str, str], dict[str, Any] | None] = {}
    for key, (service, action, field, kind, _unit) in FIELDS.items():
        if key in DSL_FIELDS or key in WAN_BANDWIDTH_FIELDS:
            continue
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
    # Do not probe a DSL modem merely because it is advertised or because
    # the model has an integrated modem: it may be using Ethernet/WAN.
    if result.get("wan_access_type", "").lower() == "dsl":
        result.update(_read_dsl_metrics(connection))
    # Do not probe a router with no successful observations during this cycle,
    # or report possibly stale bandwidth limits on an explicitly inactive link.
    common = responses.get(("WANCommonInterfaceConfig", "GetCommonLinkProperties")) or {}
    physical_status = common.get("NewPhysicalLinkStatus")
    inactive = isinstance(physical_status, str) and physical_status.strip().lower() in {
        "down", "initializing", "unavailable",
    }
    if result and not inactive:
        result.update(_read_wan_bandwidth(connection))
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
        elif metric in ("max_download_rate", "max_upload_rate") or metric in WAN_BANDWIDTH_FIELDS:
            self._attr_device_class = SensorDeviceClass.DATA_RATE
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif metric in ("uptime", "device_uptime"):
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_state_class = SensorStateClass.MEASUREMENT
        elif metric in DSL_FIELDS:
            kind = DSL_FIELDS[metric][3]
            if kind == "dsl_rate":
                self._attr_device_class = SensorDeviceClass.DATA_RATE
                self._attr_state_class = SensorStateClass.MEASUREMENT
            elif kind == "dsl_db":
                self._attr_state_class = SensorStateClass.MEASUREMENT
            elif kind == "uint32":
                if unit == "s":
                    self._attr_device_class = SensorDeviceClass.DURATION
                self._attr_state_class = SensorStateClass.TOTAL_INCREASING
        if unit in ("bit/s", "B/s"):
            # Keep raw values in their native units for correct statistics
            # and consumers. HA owns display-unit conversion and preferences.
            self._attr_suggested_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
            self._attr_suggested_display_precision = 3
        if _is_optional_bandwidth_metric(metric, self.coordinator.data or {}):
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
            self._attr_entity_registry_enabled_default = False

    @property
    def available(self) -> bool:
        return super().available and self._metric in (self.coordinator.data or {})

    @property
    def native_value(self) -> Any:
        value = (self.coordinator.data or {}).get(self._metric)
        if self._metric in ("bytes_received", "bytes_sent") and value is not None:
            return round(value / 1_000_000_000, 2)
        return value
