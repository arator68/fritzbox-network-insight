"""Explicit SNMP probes use the same dispatcher as periodic reads."""
from __future__ import annotations

from time import monotonic

from ..snmp_scheduler import CYCLE_SECONDS, Job, Kind, Status

# Allow one full scheduling frame plus contention reserve for explicit reads.
# This is an admission deadline, not a network timeout.
LOCK_WAIT = CYCLE_SECONDS + 15


class SnmpDeferred(Exception):
    """The request could not be admitted before its queue deadline."""


class SnmpTargetChanged(Exception):
    """The host or configuration changed before the result could be used."""


def _current_target(coordinator, mac, host, settings):
    if coordinator is None or not coordinator.last_update_success:
        return False
    hosts = coordinator.data or {}
    current = hosts.get(mac, {})
    configured = coordinator.entry.options.get("snmp_devices", {})
    ip = host.get("ip_address")
    return (bool(ip) and current.get("mac") == mac
            and mac not in getattr(coordinator, "retired_macs", ())
            and current.get("ip_address") == ip
            and sum(row.get("ip_address") == ip for row in hosts.values()) == 1
            and isinstance(configured, dict)
            and configured.get(mac) == settings)


async def async_guarded_snmp(coordinator, mac, host, settings, operation, *,
                             timeout=None, kind=Kind.MANUAL, validate=None):
    """Submit an explicit read with bounded admission and real-worker draining.

    Configuration tests may intentionally test a disabled but saved target.
    Other callers must validate eligibility before submitting. No credentials
    or result payloads are exposed by the scheduler diagnostics.
    """
    host = dict(host)
    settings = dict(settings)

    def current():
        return (_current_target(coordinator, mac, host, settings)
                and (validate is None or validate()))

    if not current():
        raise SnmpTargetChanged
    due = monotonic()
    outcome = await coordinator.snmp_dispatch.submit(Job(
        key=(kind, mac, object()), kind=kind,
        endpoints=(str(host["ip_address"]),), due=due,
        budget=32 if timeout is None else timeout,
        operation=operation, current=current, latest_start=due+LOCK_WAIT))
    if outcome.status == Status.DISCARDED or not current():
        raise SnmpTargetChanged
    if outcome.status in {Status.EXPIRED, Status.QUEUE_FULL, Status.CLOSED, Status.CANCELLED}:
        raise SnmpDeferred
    if outcome.status == Status.TIMEOUT:
        raise TimeoutError
    if outcome.status != Status.SUCCESS:
        raise RuntimeError("SNMP worker failed")
    return outcome.value
