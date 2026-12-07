"""Standalone SNMP dispatch core; no Home Assistant or transport dependencies.

The dispatch driver supplies due jobs, calls run_one, and wakes at the next
due time/window or queue change.
All methods are owned by one asyncio event loop. Operations must own and await
the actual transport worker (including any executor thread), not a detached task.
"""
from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Hashable
from dataclasses import dataclass
from enum import StrEnum
from math import floor, isfinite
from time import monotonic
from typing import Any

CYCLE_SECONDS = 60.0
WORK_SECONDS = 45.0
FAIR_WAIT_SECONDS = 120.0
MAX_PENDING = 256


class Kind(StrEnum):
    MONITORING = "monitoring"
    LIVE_PORT = "live_port"
    EVENT_TOPOLOGY = "event_topology"
    TOPOLOGY = "topology"
    MANUAL = "manual"
    RMON_CONTROL = "rmon_control"
    RMON_HISTORY = "rmon_history"
    CONFIG_TEST = "config_test"
    RESOURCE = "resource"


_PRIORITY = {kind: index for index, kind in enumerate(Kind)}
_URGENT = {Kind.MONITORING, Kind.LIVE_PORT}


class Status(StrEnum):
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    DISCARDED = "discarded"
    CANCELLED = "cancelled"
    QUEUE_FULL = "queue_full"
    EXPIRED = "expired"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class Outcome:
    status: Status
    value: Any = None
    elapsed: float | None = None


@dataclass(frozen=True, slots=True)
class Job:
    # Key includes kind, stable MAC(s), interface (if relevant), generation.
    # Endpoints are canonical transport identities, not MACs or credentials;
    # all entries must use the same canonicalization and shared registry.
    key: Hashable
    kind: Kind
    endpoints: tuple[Hashable, ...]
    due: float
    budget: float
    operation: Callable[[], Awaitable[Any]]
    current: Callable[[], bool]
    latest_start: float | None = None

    def __post_init__(self):
        if not isinstance(self.kind, Kind):
            raise ValueError("invalid job kind")
        hash(self.key)
        if not 1 <= len(self.endpoints) <= 2 or len(set(self.endpoints)) != len(self.endpoints):
            raise ValueError("one or two distinct endpoints required")
        if not isfinite(self.due) or not isfinite(self.budget) or not 0 < self.budget <= WORK_SECONDS:
            raise ValueError("invalid due time or budget")
        if self.latest_start is not None and (
            not isfinite(self.latest_start) or self.latest_start < self.due
        ):
            raise ValueError("invalid admission deadline")


class PeriodicDue:
    """Fixed-rate monotonic cadence; coalesce missed ticks without replay."""

    def __init__(self, first_due: float, interval: float):
        if not isfinite(first_due) or not isfinite(interval) or interval <= 0:
            raise ValueError("invalid periodic cadence")
        self.next_due = first_due
        self.interval = interval

    def take_due(self, now: float) -> float | None:
        if now < self.next_due:
            return None
        due = self.next_due
        self.next_due += (floor((now - due) / self.interval) + 1) * self.interval
        return due


class EndpointOwners:
    """Atomic, loop-local ownership shared by independent dispatchers."""

    def __init__(self):
        self._owners: dict[Hashable, object] = {}

    def claim(self, endpoints: tuple[Hashable, ...], owner: object) -> bool:
        if any(endpoint in self._owners for endpoint in endpoints):
            return False
        for endpoint in endpoints:
            self._owners[endpoint] = owner
        return True

    def release(self, endpoints: tuple[Hashable, ...], owner: object):
        for endpoint in endpoints:
            if self._owners.get(endpoint) is owner:
                del self._owners[endpoint]


@dataclass(slots=True)
class _Ticket:
    job: Job
    future: asyncio.Future[Outcome]
    sequence: int
    invalidated: bool = False


class SnmpScheduler:
    """Bounded queue and one in-flight operation group per entry.

    run_one never waits for a slot: the driver retries on a later wake. A
    deferred job stays queued. Only the admitted operation counts as an
    attempt. Futures are receipts; cancelling a receipt does not cancel
    shared work. Explicit invalidation is the cancellation API.
    """

    def __init__(
        self,
        owners: EndpointOwners,
        *,
        clock: Callable[[], float] = monotonic,
        anchor: float | None = None,
        max_pending: int = MAX_PENDING,
    ):
        if type(max_pending) is not int or max_pending <= 0:
            raise ValueError("invalid queue capacity")
        self._owners = owners
        self._clock = clock
        self.anchor = clock() if anchor is None else anchor
        if not isfinite(self.anchor):
            raise ValueError("invalid cycle anchor")
        self._capacity = max_pending
        self._pending: dict[Hashable, _Ticket] = {}
        self._active: _Ticket | None = None
        self._sequence = 0
        self._closed = False
        self._drained = asyncio.Event()
        self._drained.set()
        self._active_since: float | None = None
        self._draining = False
        self._counts: Counter[str] = Counter()
        self._counts_by_kind: dict[Kind, Counter[str]] = {}
        self._max_queue_by_kind: dict[Kind, float] = {}
        self._max_unstarted_by_kind: dict[Kind, float] = {}
        self._last_non_success_by_kind: dict[Kind, dict[str, Any]] = {}
        self._last: dict[str, dict[str, Any]] = {}
        self._busy_seconds = 0.0
        self._created_at = clock()
        self._cycle_buckets: dict[int, float] = {}
        self._cycle_peak = 0.0

    def offer(self, job: Job) -> asyncio.Future[Outcome]:
        """Coalesce equal keys including the currently running generation."""
        existing = self._pending.get(job.key)
        if existing is None and self._active and self._active.job.key == job.key:
            existing = self._active
        if existing is not None and not existing.invalidated:
            # Each caller has its own shielded receipt, never the shared future.
            return asyncio.shield(existing.future)
        future = asyncio.get_running_loop().create_future()
        if self._closed:
            self._finish_receipt(future, Outcome(Status.CLOSED), job)
        elif len(self._pending) >= self._capacity:
            self._finish_receipt(future, Outcome(Status.QUEUE_FULL), job)
        elif existing is not None:
            self._finish_receipt(future, Outcome(Status.DISCARDED), job)
        else:
            self._sequence += 1
            self._pending[job.key] = _Ticket(job, future, self._sequence)
        return asyncio.shield(future)

    def _count(self, job: Job, name: str):
        self._counts[name] += 1
        self._counts_by_kind.setdefault(job.kind, Counter())[name] += 1

    def _finish_receipt(self, future, outcome, job: Job, *, started=None):
        self._count(job, outcome.status.value)
        now = self._clock()
        # Same due-time basis as last_by_kind.queue_seconds. An unstarted
        # ticket has no transport admission time; record its wait separately.
        wait = max(0.0, (now if started is None else started) - job.due)
        maxima = (self._max_unstarted_by_kind if started is None
                  else self._max_queue_by_kind)
        maxima[job.kind] = max(maxima.get(job.kind, 0.0), wait)
        if outcome.status != Status.SUCCESS:
            self._last_non_success_by_kind[job.kind] = {
                "status": outcome.status.value,
                "attempted": started is not None,
                "wait_seconds": wait,
                "cycle_index": max(0, floor((now-self.anchor)/CYCLE_SECONDS)),
            }
        if not future.done():
            future.set_result(outcome)

    def expire_pending(self, key: Hashable) -> bool:
        """Expire only queued admission, never an active network worker."""
        ticket = self._pending.pop(key, None)
        if ticket is None:
            return False
        self._finish_receipt(ticket.future, Outcome(Status.EXPIRED), ticket.job)
        return True

    def invalidate(self, key: Hashable):
        ticket = self._pending.pop(key, None)
        if ticket is not None:
            self._finish_receipt(ticket.future, Outcome(Status.DISCARDED), ticket.job)
        if self._active is not None and self._active.job.key == key:
            self._active.invalidated = True

    def _valid(self, ticket):
        if self._closed or ticket.invalidated:
            return False
        try:
            return bool(ticket.job.current())
        except Exception:
            return False

    def _prune(self, now):
        for key, ticket in list(self._pending.items()):
            if not self._valid(ticket):
                self.invalidate(key)
            elif ticket.job.latest_start is not None and now > ticket.job.latest_start:
                self._pending.pop(key)
                self._finish_receipt(ticket.future, Outcome(Status.EXPIRED), ticket.job)

    def _rank(self, ticket, now):
        job = ticket.job
        # A due monitoring slot is protected. Live-port has a bounded urgent
        # path; other jobs age into a shared oldest-due fairness class.
        if job.kind == Kind.MONITORING:
            priority = 0
        elif job.kind == Kind.LIVE_PORT:
            priority = 1
        elif now - job.due >= FAIR_WAIT_SECONDS:
            priority = 2
        else:
            priority = 3 + _PRIORITY[job.kind]
        return priority, job.due, ticket.sequence

    def _fits(self, job, now):
        if job.kind in _URGENT:
            return True
        elapsed = (now - self.anchor) % CYCLE_SECONDS
        return elapsed + job.budget <= WORK_SECONDS

    async def run_one(self) -> Outcome | None:
        """Run one feasible due group, or return None without dropping work."""
        if self._closed or self._active is not None:
            return None
        now = self._clock()
        self._prune(now)
        candidates = sorted(
            (ticket for ticket in self._pending.values() if ticket.job.due <= now),
            key=lambda ticket: self._rank(ticket, now),
        )
        for ticket in candidates:
            job = ticket.job
            if not self._fits(job, now):
                continue
            if not self._owners.claim(job.endpoints, ticket):
                continue
            self._pending.pop(job.key)
            self._active = ticket
            self._active_since = self._clock()
            self._drained.clear()
            return await self._execute(ticket)
        return None

    async def _execute(self, ticket):
        job = ticket.job
        started = self._active_since
        outcome = Outcome(Status.FAILED)
        cancelled = False
        task = None
        try:
            # Recheck at the dispatch boundary before actual I/O.
            if not self._valid(ticket):
                outcome = Outcome(Status.DISCARDED)
            else:
                self._count(job, "attempted")

                async def invoke():
                    return await job.operation()

                task = asyncio.create_task(invoke())
                try:
                    value = await asyncio.wait_for(asyncio.shield(task), timeout=job.budget)
                    if self._clock() - started > job.budget:
                        outcome = Outcome(Status.TIMEOUT)
                    else:
                        outcome = Outcome(Status.SUCCESS, value)
                except TimeoutError:
                    outcome = Outcome(Status.TIMEOUT)
                except asyncio.CancelledError:
                    # An internally cancelled worker is a failed attempt;
                    # cancellation of the dispatcher must propagate after drain.
                    cancelled = not task.cancelled() or asyncio.current_task().cancelling() > 0
                    outcome = Outcome(Status.CANCELLED)
                except Exception:
                    outcome = Outcome(Status.FAILED)
        finally:
            # No next reader, even another entry, until the owned worker ends.
            if task is not None:
                self._draining = not task.done()
                while not task.done():
                    try:
                        await asyncio.shield(task)
                    except asyncio.CancelledError:
                        if asyncio.current_task().cancelling():
                            cancelled = True
                    except Exception:
                        break
                if task.done() and not task.cancelled():
                    task.exception()
            elapsed = max(0.0, self._clock() - started)
            if cancelled:
                outcome = Outcome(Status.CANCELLED)
            elif not self._valid(ticket):
                outcome = Outcome(Status.DISCARDED)
            outcome = Outcome(outcome.status, outcome.value, elapsed)
            self._busy_seconds += elapsed
            self._cycle_buckets, self._cycle_peak, _ = self._cycle_accounting(self._clock(), started)
            self._last[job.kind.value] = {
                "status": outcome.status.value,
                "due": job.due,
                "started": started,
                "elapsed_seconds": elapsed,
                "queue_seconds": max(0.0, started - job.due),
            }
            if elapsed > job.budget:
                self._count(job, "budget_overruns")
            self._owners.release(job.endpoints, ticket)
            self._active = None
            self._active_since = None
            self._draining = False
            self._finish_receipt(ticket.future, outcome, job,
                                 started=started if task is not None else None)
            self._drained.set()
        if cancelled:
            raise asyncio.CancelledError
        return outcome

    async def close(self):
        """Stop admission, invalidate pending/running results, await ownership drain."""
        self._closed = True
        for key in list(self._pending):
            self.invalidate(key)
        if self._active is not None:
            self._active.invalidated = True
        await self._drained.wait()

    def _cycle_accounting(self, now, started=None):
        """Split actual occupied time across fixed frames, in bounded space.

        At most the current and preceding frame are retained. Even a worker
        stalled for many frames requires constant work; full intermediate
        frames are entirely occupied. Idle frames have zero busy seconds.
        """
        frame = max(0, floor((now-self.anchor)/CYCLE_SECONDS))
        buckets = dict(self._cycle_buckets)
        peak = self._cycle_peak
        if started is not None and now > started:
            first = max(0, floor((started-self.anchor)/CYCLE_SECONDS))
            if first == frame:
                buckets[frame] = buckets.get(frame, 0.0) + now-started
            else:
                boundary = self.anchor + (first+1)*CYCLE_SECONDS
                buckets[first] = buckets.get(first, 0.0) + max(0.0, boundary-started)
                if frame-first > 1:
                    peak = CYCLE_SECONDS
                    buckets[frame-1] = CYCLE_SECONDS
                buckets[frame] = buckets.get(frame, 0.0) + max(
                    0.0, now-(self.anchor+frame*CYCLE_SECONDS))
        peak = max(peak, *(value for key, value in buckets.items() if key < frame), 0.0)
        return {key: value for key, value in buckets.items() if key >= frame-1}, peak, frame

    def snapshot(self):
        """Bounded scheduler-only metrics; no keys, endpoints, secrets or values."""
        now = self._clock()
        active = self._active
        active_elapsed = max(0.0, now - self._active_since) if active else 0.0
        overdue = [max(0.0, now - ticket.job.due) for ticket in self._pending.values()
                   if ticket.job.due <= now]
        window = max(0.0, now - self._created_at)
        busy = self._busy_seconds + active_elapsed
        buckets, peak, frame = self._cycle_accounting(now, self._active_since)
        return {
            "closed": self._closed,
            "cycle_index": frame,
            "cycle_seconds": CYCLE_SECONDS,
            "work_window_seconds": WORK_SECONDS,
            "cycle_elapsed_seconds": max(0.0, (now-self.anchor) % CYCLE_SECONDS),
            "current_cycle_busy_seconds": buckets.get(frame, 0.0),
            "last_completed_cycle_busy_seconds": buckets.get(frame-1, 0.0) if frame else None,
            "max_completed_cycle_busy_seconds": peak if frame else None,
            "pending": len(self._pending),
            "oldest_due_wait_seconds": max(overdue, default=0.0),
            "overdue": sum(wait >= CYCLE_SECONDS for wait in overdue),
            "active_kind": active.job.kind.value if active else None,
            "active_elapsed_seconds": active_elapsed,
            "draining_worker": self._draining,
            "stalled_worker": bool(active and active_elapsed > active.job.budget),
            "counts": dict(self._counts),
            "metrics_by_kind": {
                kind.value: {
                    "counts": dict(counts),
                    "max_queue_seconds": self._max_queue_by_kind.get(kind),
                    "max_unstarted_wait_seconds": self._max_unstarted_by_kind.get(kind),
                    "last_non_success": (dict(self._last_non_success_by_kind[kind])
                                         if kind in self._last_non_success_by_kind else None),
                }
                for kind, counts in self._counts_by_kind.items()
            },
            "last_by_kind": {kind: dict(row) for kind, row in self._last.items()},
            "observation_seconds": window,
            "busy_seconds": busy,
            "occupancy_percent": min(100.0, busy / window * 100) if window else None,
        }
