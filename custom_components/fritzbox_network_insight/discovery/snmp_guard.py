"""Serialize explicit SNMP probes with the existing topology-priority policy."""
from __future__ import annotations

import asyncio

LOCK_WAIT = 15


class SnmpDeferred(Exception):
    """The SNMP slot is reserved or occupied; no request was sent."""


class SnmpTargetChanged(Exception):
    """The host or its configuration changed before the request could run."""


def _current_target(coordinator, mac, host, settings):
    if coordinator is None or not coordinator.last_update_success:
        return False
    current = (coordinator.data or {}).get(mac)
    configured = coordinator.entry.options.get("snmp_devices", {})
    return (current is not None
            and current.get("ip_address") == host.get("ip_address")
            and isinstance(configured, dict)
            and configured.get(mac) == settings)


async def async_guarded_snmp(coordinator, mac, host, settings, operation, *, timeout=None):
    """Run one explicit probe under the shared lock, without preempting readers.

    A cancelled or timed-out await must not release the lock while a thread
    is still using the SNMP transport. Drain the actual worker first.
    """
    if not _current_target(coordinator, mac, host, settings):
        raise SnmpTargetChanged
    if coordinator.snmp_topology_pending():
        raise SnmpDeferred
    lock = coordinator._snmp_scan_lock
    try:
        async with asyncio.timeout(LOCK_WAIT):
            await lock.acquire()
    except TimeoutError as err:
        raise SnmpDeferred from err
    try:
        if not _current_target(coordinator, mac, host, settings):
            raise SnmpTargetChanged
        if coordinator.snmp_topology_pending():
            raise SnmpDeferred
        task = asyncio.create_task(operation())
        try:
            if timeout is None:
                result = await asyncio.shield(task)
            else:
                result = await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
        finally:
            # wait_for/shield cancel only the caller, not the underlying read.
            # Even repeated cancellation cannot hand the slot to another scan.
            cancelled = False
            while not task.done():
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    cancelled = True
                except Exception:
                    break
            if task.done() and not task.cancelled():
                task.exception()
            if cancelled:
                raise asyncio.CancelledError
        if not _current_target(coordinator, mac, host, settings):
            raise SnmpTargetChanged
        return result
    finally:
        lock.release()
