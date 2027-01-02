"""Pure read-only projection of already observed router measurements."""
from datetime import datetime
from math import isfinite
import re


_SESSION_STATES = {
    "connected": "connected", "disconnected": "disconnected",
    "connecting": "pending", "disconnecting": "pending",
    "pendingdisconnect": "pending", "authenticating": "pending",
    "unconfigured": "not_configured",
}
_LINK_STATES = {
    "up": "up", "down": "down", "initializing": "initializing",
    "unavailable": "unavailable",
}


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _state(value, states):
    return states.get((_text(value) or "").lower(), "unknown")


def _number(value, *, positive=False):
    """Keep actual zero observations, but reject absent/non-finite values."""
    if type(value) not in (int, float):
        return None
    try:
        if not isfinite(value):
            return None
    except OverflowError:
        return None
    if (positive and value <= 0) or (not positive and value < 0):
        return None
    return value


def _rate(value, *, bytes_per_second=False, positive=False):
    number = _number(value, positive=positive)
    if number is None:
        return None
    rate = number / 1_000_000 * (8 if bytes_per_second else 1)
    return rate if isfinite(rate) else None


def throughput_mbps(value):
    """Convert the observed current byte-per-second rate for every router view."""
    return _rate(value, bytes_per_second=True)


def _firmware_display(value):
    """Format the AVM hardware-prefixed firmware version without losing raw data."""
    value = _text(value)
    match = re.fullmatch(r"[0-9]{3}\.([0-9]{2})\.([0-9]{2})(-[A-Za-z0-9.]+)?", value or "")
    if match:
        major, minor, suffix = match.groups()
        return f"{int(major)}.{minor}{suffix or ''}"
    return value


def _duration(value):
    if type(value) is not int or value < 0:
        return None
    days, remainder = divmod(value, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    return {"days": days, "hours": hours, "minutes": minutes, "seconds": seconds}


def _gigabytes(value):
    number = _number(value)
    return number / 1_000_000_000 if number is not None else None


def _direction(metrics, direction, is_dsl):
    """Choose one explicit sync and one capacity reading for display.

    Never substitute line capacity or sync rate for a nonexistent L2 rate.
    All values in this projection are already in decimal Mbit/s.
    """
    current = throughput_mbps(metrics.get(f"{direction}_rate"))
    l2 = _rate(metrics.get(f"wan_l2_{direction}_rate"), positive=True)
    sync = _rate(metrics.get(f"dsl_{direction}_sync"), positive=True) if is_dsl else None
    sync_source = "dsl_sync" if sync is not None else None
    if sync is None:
        sync = _rate(metrics.get(f"wan_sync_{direction}_rate"), positive=True)
        if sync is not None:
            sync_source = "wan_sync"
    capacity = _rate(metrics.get(f"dsl_{direction}_attainable"), positive=True) if is_dsl else None
    capacity_source = "dsl_capacity" if capacity is not None else None
    if capacity is None:
        capacity = _rate(metrics.get(f"max_{direction}_rate"), positive=True)
        if capacity is not None:
            capacity_source = "max_rate"
    utilization = None
    if current is not None and l2 is not None:
        calculated = current / l2 * 100
        if isfinite(calculated):
            utilization = calculated
    return {
        "current_mbps": current, "l2_mbps": l2,
        "utilization_percent": utilization,
        "bar_percent": min(utilization, 100) if utilization is not None else None,
        "sync_mbps": sync, "sync_source": sync_source,
        "capacity_mbps": capacity, "capacity_source": capacity_source,
        "gross_mbps": _rate(metrics.get(f"wan_gross_{direction}_rate"), positive=True),
        "tariff_mbps": _rate(metrics.get(f"wan_tariff_{direction}_rate"), positive=True),
    }


def build_router_monitor(metrics, *, entry_id, model, observed_at, now,
                         available, max_age_seconds, error_activity=None, throughput_history=None):
    """Build a fresh, entry-scoped view; no network, registry or time polling.

    A stale/failed observation is not a disconnected WAN session. Expose no
    stale numeric fields and do not infer Internet reachability from TR-064.
    """
    state = "unavailable"
    timestamp = None
    if available and metrics is None:
        state = "waiting"
    elif available and metrics and isinstance(observed_at, datetime) and observed_at.utcoffset() is not None:
        age = (now - observed_at).total_seconds()
        if age >= 0:
            timestamp = observed_at.isoformat()
            state = "stale" if age > max_age_seconds else "success"
    identity = {"schema_version": 1, "entry_id": entry_id,
                "model": _text(model), "state": state, "observed_at": timestamp}
    if state != "success":
        return identity
    access_type = _text(metrics.get("wan_access_type"))
    is_dsl = (access_type or "").lower() == "dsl"
    dsl_synchronized = is_dsl and _state(metrics.get("dsl_status"), _LINK_STATES) == "up"
    dsl = None
    if is_dsl:
        dsl = {
            "status": _state(metrics.get("dsl_status"), _LINK_STATES),
            "snr_download_db": _number(metrics.get("dsl_download_snr_margin")),
            "snr_upload_db": _number(metrics.get("dsl_upload_snr_margin")),
            "attenuation_download_db": _number(metrics.get("dsl_download_attenuation")),
            "attenuation_upload_db": _number(metrics.get("dsl_upload_attenuation")),
            "crc_local": _number(metrics.get("dsl_crc_errors")),
            "crc_remote": _number(metrics.get("dsl_remote_crc_errors")),
            "fec_local": _number(metrics.get("dsl_fec_errors")),
            "fec_remote": _number(metrics.get("dsl_remote_fec_errors")),
            "retrains": _number(metrics.get("dsl_retrains")),
            "errored_seconds": _number(metrics.get("dsl_errored_seconds")),
            "severely_errored_seconds": _number(metrics.get("dsl_severely_errored_seconds")),
            "error_activity": error_activity or {},
        }
        # A non-synchronized line may still have its explicit status, but
        # never display retained line data on a failed or down link.
        if dsl["status"] != "up":
            dsl = {key: value if key == "status" else None for key, value in dsl.items()}
    physical_link = _state(metrics.get("physical_link_status"), _LINK_STATES)
    # Only suppress a known, equivalent physical state. A mismatch or an
    # unavailable/unknown state must remain visible for diagnostics.
    physical_link_redundant = (dsl is not None and physical_link in {"up", "down", "initializing"}
                               and physical_link == dsl["status"])
    return {
        **identity,
        "connection": {
            "session": _state(metrics.get("wan_connection_status"), _SESSION_STATES),
            "access_type": access_type,
            "physical_link": physical_link,
            "physical_link_redundant": physical_link_redundant,
            "firmware": _text(metrics.get("fritz_os")),
            "firmware_display": _firmware_display(metrics.get("fritz_os")),
            "external_ipv4": _text(metrics.get("external_ipv4")),
            "uptime": _duration(metrics.get("uptime")),
            "router_uptime": _duration(metrics.get("device_uptime")),
        },
        "download": _direction(metrics, "download", dsl_synchronized),
        "upload": _direction(metrics, "upload", dsl_synchronized),
        "traffic": {
            "received_gb": _gigabytes(metrics.get("bytes_received")),
            "sent_gb": _gigabytes(metrics.get("bytes_sent")),
        },
        "dsl": dsl,
        "throughput_history": throughput_history or {},
    }
