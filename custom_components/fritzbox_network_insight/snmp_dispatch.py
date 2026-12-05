"""Wake-driven adapter for the standalone SNMP scheduler.

The dispatcher acquires the legacy transport guard for migrated operations.
Callers must not hold that guard while submitting. Operations must not wait
for the device lifecycle lock: callers apply results after receiving them.
The guard remains for unmigrated readers.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from time import monotonic

from .snmp_scheduler import EndpointOwners, Job, Outcome, SnmpScheduler

# Only pending work needs a fallback wake (e.g. another entry releases an
# endpoint). No periodic network activity is initiated by this driver.
PENDING_RECHECK_SECONDS = 0.25


class SnmpDispatch:
    def __init__(self, owners: EndpointOwners, *, clock=monotonic,
                 create_task: Callable | None = None, guard: asyncio.Lock | None = None):
        self.core = SnmpScheduler(owners, clock=clock)
        self._create_task = create_task or asyncio.create_task
        self._wake = asyncio.Event()
        self._pump: asyncio.Task | None = None
        self._closed = False
        self._guard = guard
        self._clock = clock

    async def submit(self, job: Job) -> Outcome:
        """Wait for a receipt; drain invalidated work before releasing caller guard.

        This API owns a single request key. Callers must use unique keys for
        independent request lifetimes; duplicate periodic offers are coalesced.
        A cancelled caller invalidates that key, never the underlying worker.
        """
        receipt = self.core.offer(job)
        if not self._closed:
            self._wake.set()
            if self._pump is None or self._pump.done():
                self._pump = self._create_task(self._run())
        try:
            if job.latest_start is not None:
                try:
                    return await asyncio.wait_for(asyncio.shield(receipt),
                        timeout=max(0.0, job.latest_start-self._clock()))
                except TimeoutError:
                    # Bound queue wait even while an unrelated worker drains.
                    # If already active, the receipt owns the worker lifetime.
                    self.core.expire_pending(job.key)
                    self._wake.set()
            return await asyncio.shield(receipt)
        except asyncio.CancelledError:
            self.core.invalidate(job.key)
            self._wake.set()
            # The old caller may hold the legacy SNMP lock. Keep it until
            # the dispatched worker has actually stopped, even on repeated
            # cancellation of the caller.
            while not receipt.done():
                try:
                    await asyncio.shield(receipt)
                except asyncio.CancelledError:
                    continue
            raise

    async def _run(self):
        try:
            while not self._closed:
                self._wake.clear()
                if self._guard is None:
                    outcome = await self.core.run_one()
                else:
                    try:
                        async with asyncio.timeout(PENDING_RECHECK_SECONDS):
                            await self._guard.acquire()
                    except TimeoutError:
                        outcome = None
                    else:
                        try:
                            outcome = await self.core.run_one()
                        finally:
                            self._guard.release()
                if not self.core.snapshot()["pending"]:
                    return
                if outcome is not None:
                    continue
                try:
                    await asyncio.wait_for(self._wake.wait(),
                                           timeout=PENDING_RECHECK_SECONDS)
                except TimeoutError:
                    pass
        except asyncio.CancelledError:
            # run_one drains its real worker before propagating cancellation.
            self._closed = True
            await self.core.close()
            raise

    async def close(self):
        """Close admission and await real completion before entry removal."""
        self._closed = True
        self._wake.set()
        await self.core.close()
        if self._pump is not None:
            # A config-entry task may already have been cancelled by HA.
            # gather consumes its terminal cancellation without suppressing
            # cancellation of this close caller.
            await asyncio.shield(asyncio.gather(self._pump, return_exceptions=True))

    def snapshot(self):
        return self.core.snapshot()


async def async_drained_read(awaitable, timeout):
    """Apply a per-target deadline without abandoning a transport thread.

    The scheduler owns the group lifetime; this additionally preserves the
    individual legacy deadline and lets healthy peers complete independently.
    """
    task = asyncio.create_task(awaitable)
    cancelled = False
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=timeout)
    finally:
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
