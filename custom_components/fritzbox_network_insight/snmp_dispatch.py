"""Wake-driven adapter for the standalone SNMP scheduler.

During migration callers still hold their existing transport guard. The
driver does not acquire it, and jobs must not acquire it again. The guard
can move into the driver only after the remaining readers are migrated.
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
                 create_task: Callable | None = None):
        self.core = SnmpScheduler(owners, clock=clock)
        self._create_task = create_task or asyncio.create_task
        self._wake = asyncio.Event()
        self._pump: asyncio.Task | None = None
        self._closed = False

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
                outcome = await self.core.run_one()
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
