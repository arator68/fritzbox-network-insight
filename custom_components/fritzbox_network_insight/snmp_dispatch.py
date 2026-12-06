"""Wake-driven adapter for the standalone SNMP scheduler.

The dispatcher owns transport execution and periodic producer scheduling.
Producers submit raw reads and apply results outside the dispatch pump.
The optional guard is retained for isolated compatibility tests.
"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from math import floor, isfinite
from time import monotonic

from .snmp_scheduler import EndpointOwners, Job, Outcome, PeriodicDue, SnmpScheduler

# Only pending work needs a fallback wake (e.g. another entry releases an
# endpoint). No periodic network activity is initiated by this driver.
PENDING_RECHECK_SECONDS = 0.25


@dataclass
class _Producer:
    cadence: PeriodicDue
    operation: Callable
    task: asyncio.Task | None = None
    missed: int = 0
    runs: int = 0
    errors: int = 0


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
        self._producers: dict[str, _Producer] = {}
        self._producer_timer = None

    def register_periodic(self, name, interval, operation, *, immediate=False):
        """One fixed-rate producer per source, anchored to the shared frame.

        The operation may return a positive startup-only delay. Running
        producers are never replayed or overlapped at missed ticks.
        """
        if self._closed or name in self._producers:
            return
        if not isfinite(interval) or interval <= 0:
            raise ValueError("invalid producer interval")
        now = self._clock()
        next_due = self.core.anchor + (floor((now-self.core.anchor)/interval)+1)*interval
        self._producers[name] = _Producer(PeriodicDue(
            now if immediate else next_due, interval), operation)
        self._arm_producers()

    def request_periodic(self, name):
        """Bring a source forward once (e.g. configuration or first targets)."""
        producer = self._producers.get(name)
        if self._closed or producer is None:
            return
        if producer.task is None or producer.task.done():
            producer.cadence.next_due = min(producer.cadence.next_due, self._clock())
            self._arm_producers()

    def _arm_producers(self):
        if self._producer_timer is not None:
            self._producer_timer.cancel()
            self._producer_timer = None
        if self._closed or not self._producers:
            return
        due = min(row.cadence.next_due for row in self._producers.values())
        self._producer_timer = asyncio.get_running_loop().call_later(
            max(0, due-self._clock()), self._tick_producers)

    def _tick_producers(self):
        if self._closed:
            return
        now = self._clock()
        for name, row in self._producers.items():
            first = row.cadence.take_due(now)
            if first is None:
                continue
            ticks = floor((now-first)/row.cadence.interval)+1
            # Re-anchor even after a startup or explicit early request.
            interval = row.cadence.interval
            row.cadence.next_due = self.core.anchor + (
                floor((now-self.core.anchor)/interval)+1)*interval
            if row.task is not None and not row.task.done():
                row.missed += ticks
                continue
            row.missed += ticks-1
            row.runs += 1
            row.task = self._create_task(self._run_producer(row))
        self._arm_producers()

    async def _run_producer(self, row):
        try:
            delay = await row.operation()
        except asyncio.CancelledError:
            raise
        except Exception:
            row.errors += 1
        else:
            if (not self._closed and isinstance(delay, (int, float))
                    and isfinite(delay) and delay > 0):
                row.cadence.next_due = self._clock()+delay
                self._arm_producers()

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
        if self._producer_timer is not None:
            self._producer_timer.cancel()
            self._producer_timer = None
        tasks = [row.task for row in self._producers.values()
                 if row.task is not None and not row.task.done()]
        for task in tasks:
            task.cancel()
        await self.core.close()
        if tasks:
            await asyncio.shield(asyncio.gather(*tasks, return_exceptions=True))
        if self._pump is not None:
            # A config-entry task may already have been cancelled by HA.
            # gather consumes its terminal cancellation without suppressing
            # cancellation of this close caller.
            await asyncio.shield(asyncio.gather(self._pump, return_exceptions=True))

    def snapshot(self):
        result = self.core.snapshot()
        now = self._clock()
        result["periodic_sources"] = {name: {
            "interval_seconds": row.cadence.interval,
            "next_due_in_seconds": max(0, row.cadence.next_due-now),
            "running": row.task is not None and not row.task.done(),
            "runs": row.runs, "missed_ticks": row.missed, "errors": row.errors,
        } for name, row in self._producers.items()}
        return result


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
