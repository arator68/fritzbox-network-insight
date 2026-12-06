"""Deterministic tests of the unconnected SNMP scheduler."""
import asyncio
import importlib
from pathlib import Path
import sys
import threading
import types
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
PKG = "_snmp_scheduler_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
s = importlib.import_module(PKG + ".snmp_scheduler")


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class CadenceTests(unittest.TestCase):
    def test_fixed_rate_skips_missed_ticks(self):
        cadence = s.PeriodicDue(0, 60)
        self.assertEqual(cadence.take_due(0), 0)
        self.assertIsNone(cadence.take_due(5))
        self.assertEqual(cadence.take_due(185), 60)
        self.assertEqual(cadence.next_due, 240)
        self.assertIsNone(cadence.take_due(185))
        self.assertEqual(cadence.take_due(240), 240)
        self.assertEqual(cadence.next_due, 300)

    def test_invalid_cadence(self):
        for interval in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                s.PeriodicDue(0, interval)


class SchedulerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = Clock()
        self.owners = s.EndpointOwners()
        self.core = s.SnmpScheduler(self.owners, clock=self.clock)

    def job(self, key, kind=s.Kind.TOPOLOGY, *, due=0, budget=10,
            endpoints=("switch-a",), operation=None, current=lambda: True, latest=None):
        return s.Job(key, kind, endpoints, due, budget,
                     operation or AsyncMock(return_value=key), current, latest)

    async def test_future_due_and_distinct_receipts(self):
        job = self.job("a", due=10)
        one = self.core.offer(job)
        two = self.core.offer(job)
        self.assertIsNot(one, two)
        one.cancel()
        self.assertIsNone(await self.core.run_one())
        self.clock.now = 10
        self.assertEqual((await self.core.run_one()).status, s.Status.SUCCESS)
        self.assertEqual((await two).value, "a")
        job.operation.assert_awaited_once()
        self.assertEqual(self.core.snapshot()["pending"], 0)

    async def test_monitoring_first_and_aging(self):
        old = self.core.offer(self.job("rmon", s.Kind.RMON_HISTORY, due=0))
        self.clock.now = 120
        regular = self.core.offer(self.job("topology", due=120))
        monitoring = self.core.offer(self.job("monitoring", s.Kind.MONITORING, due=120))
        self.assertEqual((await self.core.run_one()).value, "monitoring")
        self.assertEqual((await monitoring).status, s.Status.SUCCESS)
        self.assertEqual((await self.core.run_one()).value, "rmon")
        self.assertEqual((await old).status, s.Status.SUCCESS)
        self.assertEqual((await self.core.run_one()).value, "topology")
        self.assertEqual((await regular).status, s.Status.SUCCESS)

    async def test_work_window_keeps_pending_until_feasible(self):
        self.clock.now = 40
        job = self.job("topology", due=30, budget=15)
        result = self.core.offer(job)
        self.assertIsNone(await self.core.run_one())
        self.assertFalse(result.done())
        self.assertEqual(self.core.snapshot()["pending"], 1)
        self.assertNotIn("attempted", self.core.snapshot()["counts"])
        self.clock.now = 60
        await self.core.run_one()
        self.assertEqual((await result).status, s.Status.SUCCESS)

    async def test_urgent_can_use_reserve(self):
        self.clock.now = 50
        receipt = self.core.offer(self.job("monitor", s.Kind.MONITORING, budget=30))
        await self.core.run_one()
        self.assertEqual((await receipt).status, s.Status.SUCCESS)

    async def test_queue_capacity_and_deadline(self):
        core = s.SnmpScheduler(self.owners, clock=self.clock, max_pending=1)
        job = self.job("first", due=5, latest=10)
        one = core.offer(job)
        duplicate = core.offer(job)
        rejected = core.offer(self.job("second"))
        self.assertEqual((await rejected).status, s.Status.QUEUE_FULL)
        self.clock.now = 11
        self.assertIsNone(await core.run_one())
        self.assertEqual((await one).status, s.Status.EXPIRED)
        self.assertEqual((await duplicate).status, s.Status.EXPIRED)
        job.operation.assert_not_awaited()
        self.assertEqual(core.snapshot()["pending"], 0)

    async def test_target_changed_before_dispatch(self):
        valid = True
        job = self.job("old-generation", current=lambda: valid)
        receipt = self.core.offer(job)
        valid = False
        self.assertIsNone(await self.core.run_one())
        self.assertEqual((await receipt).status, s.Status.DISCARDED)
        job.operation.assert_not_awaited()

    async def test_target_changed_during_worker(self):
        valid = True
        async def operation():
            nonlocal valid
            valid = False
            return {"must_not_publish": True}
        receipt = self.core.offer(self.job("old", operation=operation, current=lambda: valid))
        await self.core.run_one()
        result = await receipt
        self.assertEqual(result.status, s.Status.DISCARDED)
        self.assertIsNone(result.value)

    async def test_active_dedup_and_no_overlapping_group(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def read():
            started.set()
            await release.wait()
            return "first"
        job = self.job("first", operation=read)
        first = self.core.offer(job)
        running = asyncio.create_task(self.core.run_one())
        await started.wait()
        duplicate = self.core.offer(job)
        second = self.core.offer(self.job("second", endpoints=("switch-b",)))
        self.assertIsNone(await self.core.run_one())
        self.assertFalse(second.done())
        release.set()
        await running
        self.assertEqual((await first).value, "first")
        self.assertEqual((await duplicate).value, "first")
        await self.core.run_one()
        self.assertEqual((await second).value, "second")

    async def test_cross_entry_endpoint_exclusion_without_global_block(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def read():
            started.set()
            await release.wait()
            return "one"
        first = self.core.offer(self.job("one", operation=read, endpoints=("a", "b")))
        running = asyncio.create_task(self.core.run_one())
        await started.wait()
        other = s.SnmpScheduler(self.owners, clock=self.clock)
        overlap = other.offer(self.job("overlap", endpoints=("b", "c")))
        independent = other.offer(self.job("independent", endpoints=("c",)))
        self.assertEqual((await other.run_one()).value, "independent")
        self.assertEqual((await independent).status, s.Status.SUCCESS)
        self.assertIsNone(await other.run_one())
        self.assertFalse(overlap.done())
        release.set()
        await running
        self.assertEqual((await first).status, s.Status.SUCCESS)
        await other.run_one()
        self.assertEqual((await overlap).status, s.Status.SUCCESS)

    async def test_timeout_keeps_endpoint_until_actual_thread_exits(self):
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        def worker():
            loop.call_soon_threadsafe(entered.set)
            if not release.wait(5):
                raise RuntimeError("test worker was not released")
            return "too late"
        async def operation():
            return await asyncio.to_thread(worker)
        receipt = self.core.offer(self.job("timed", budget=.02, operation=operation))
        running = asyncio.create_task(self.core.run_one())
        try:
            await asyncio.wait_for(entered.wait(), 2)
            async def wait_for_drain():
                while not self.core.snapshot()["draining_worker"]:
                    await asyncio.sleep(.001)
            await asyncio.wait_for(wait_for_drain(), 2)
            self.clock.now = 1
            self.assertTrue(self.core.snapshot()["stalled_worker"])
            other = s.SnmpScheduler(self.owners, clock=self.clock)
            waiting = other.offer(self.job("other"))
            self.assertIsNone(await other.run_one())
            self.assertFalse(receipt.done())
        finally:
            release.set()
            await running
        result = await receipt
        self.assertEqual(result.status, s.Status.TIMEOUT)
        self.assertIsNone(result.value)
        self.assertEqual(self.core.snapshot()["counts"]["budget_overruns"], 1)
        await other.run_one()
        self.assertEqual((await waiting).status, s.Status.SUCCESS)

    async def test_repeated_dispatch_cancellation_drains(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def operation():
            started.set()
            await release.wait()
            return "invalid"
        receipt = self.core.offer(self.job("one", operation=operation))
        running = asyncio.create_task(self.core.run_one())
        await started.wait()
        try:
            for _ in range(3):
                running.cancel()
                await asyncio.sleep(0)
            self.assertFalse(running.done())
            self.assertFalse(receipt.done())
            other = s.SnmpScheduler(self.owners, clock=self.clock)
            pending = other.offer(self.job("two"))
            self.assertIsNone(await other.run_one())
        finally:
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await running
        self.assertEqual((await receipt).status, s.Status.CANCELLED)
        await other.run_one()
        self.assertEqual((await pending).status, s.Status.SUCCESS)

    async def test_close_rejects_pending_and_drains_running(self):
        started, release = asyncio.Event(), asyncio.Event()
        async def operation():
            started.set()
            await release.wait()
            return "must not publish"
        one = self.core.offer(self.job("one", operation=operation))
        running = asyncio.create_task(self.core.run_one())
        await started.wait()
        two = self.core.offer(self.job("two"))
        closing = asyncio.create_task(self.core.close())
        await asyncio.sleep(0)
        self.assertEqual((await two).status, s.Status.DISCARDED)
        self.assertEqual((await self.core.offer(self.job("three"))).status, s.Status.CLOSED)
        self.assertFalse(closing.done())
        release.set()
        await running
        await closing
        self.assertEqual((await one).status, s.Status.DISCARDED)
        self.assertIsNone((await one).value)
        self.assertTrue(self.core.snapshot()["closed"])

    async def test_failure_does_not_retry_or_leak_owner(self):
        read = AsyncMock(side_effect=RuntimeError("secret"))
        receipt = self.core.offer(self.job("fail", operation=read))
        await self.core.run_one()
        self.assertEqual((await receipt).status, s.Status.FAILED)
        self.assertIsNone(await self.core.run_one())
        read.assert_awaited_once()
        self.assertNotIn("secret", str(self.core.snapshot()))
        again = self.core.offer(self.job("retry", due=60))
        self.assertIsNone(await self.core.run_one())
        self.clock.now = 60
        await self.core.run_one()
        self.assertEqual((await again).status, s.Status.SUCCESS)

    async def test_overrun_coalesces_due_and_reports_actual_busy_time(self):
        async def operation():
            self.clock.now = 75
            return "late"
        receipt = self.core.offer(self.job("monitor", s.Kind.MONITORING, budget=30, operation=operation))
        await self.core.run_one()
        self.assertEqual((await receipt).status, s.Status.TIMEOUT)
        self.clock.now = 100
        metrics = self.core.snapshot()
        self.assertEqual(metrics["busy_seconds"], 75)
        self.assertEqual(metrics["observation_seconds"], 100)
        self.assertEqual(metrics["occupancy_percent"], 75)
        self.assertEqual(metrics["counts"]["budget_overruns"], 1)
        # Current frame has 5 seconds left of the work window.
        next_job = self.core.offer(self.job("rmon", s.Kind.RMON_HISTORY))
        self.assertIsNone(await self.core.run_one())
        self.clock.now = 120
        await self.core.run_one()
        self.assertEqual((await next_job).status, s.Status.SUCCESS)

    async def test_explicit_invalidation_and_overdue_diagnostics(self):
        one = self.core.offer(self.job(("secret", 1)))
        self.clock.now = 125
        self.assertEqual(self.core.snapshot()["overdue"], 1)
        self.assertEqual(self.core.snapshot()["oldest_due_wait_seconds"], 125)
        self.assertNotIn("secret", str(self.core.snapshot()))
        self.core.invalidate(("secret", 1))
        self.assertEqual((await one).status, s.Status.DISCARDED)
        self.assertEqual(self.core.snapshot()["overdue"], 0)

    async def test_invalid_groups_and_budgets(self):
        for endpoints in ((), ("a", "a"), ("a", "b", "c")):
            with self.assertRaises(ValueError):
                self.job("a", endpoints=endpoints)
        for budget in (0, 46, float("nan")):
            with self.assertRaises(ValueError):
                self.job("a", budget=budget)


    async def test_cycle_diagnostics_count_busy_time_across_frame_boundary(self):
        async def operation():
            self.clock.now = 75
            return "late"
        receipt = self.core.offer(self.job("monitor", s.Kind.MONITORING, budget=30, operation=operation))
        await self.core.run_one()
        self.assertEqual((await receipt).status, s.Status.TIMEOUT)
        metrics = self.core.snapshot()
        self.assertEqual(metrics["cycle_index"], 1)
        self.assertEqual(metrics["current_cycle_busy_seconds"], 15)
        self.assertEqual(metrics["last_completed_cycle_busy_seconds"], 60)
        self.assertEqual(metrics["max_completed_cycle_busy_seconds"], 60)
        self.clock.now = 120
        self.assertEqual(self.core.snapshot()["last_completed_cycle_busy_seconds"], 15)
        self.clock.now = 180
        self.assertEqual(self.core.snapshot()["last_completed_cycle_busy_seconds"], 0)
        self.assertEqual(self.core.snapshot()["max_completed_cycle_busy_seconds"], 60)

    async def test_idle_time_is_not_counted_as_snmp_work(self):
        self.clock.now = 20
        async def operation():
            self.clock.now += 3
            return "observed"
        for key in ("one", "two"):
            receipt = self.core.offer(self.job(key, s.Kind.MONITORING, operation=operation))
            await self.core.run_one()
            self.assertEqual((await receipt).status, s.Status.SUCCESS)
        self.clock.now = 60
        metrics = self.core.snapshot()
        self.assertEqual(metrics["last_completed_cycle_busy_seconds"], 6)
        self.assertEqual(metrics["max_completed_cycle_busy_seconds"], 6)
        self.assertEqual(metrics["current_cycle_busy_seconds"], 0)
        self.clock.now = 300
        self.assertEqual(self.core.snapshot()["last_completed_cycle_busy_seconds"], 0)
        self.assertEqual(self.core.snapshot()["max_completed_cycle_busy_seconds"], 6)

    async def test_long_manual_read_waits_for_next_complete_window(self):
        self.clock.now = 14
        receipt = self.core.offer(self.job("manual", s.Kind.MANUAL, due=14, budget=32, latest=89))
        self.assertIsNone(await self.core.run_one())
        self.clock.now = 60
        self.assertEqual((await self.core.run_one()).status, s.Status.SUCCESS)
        self.assertEqual((await receipt).value, "manual")
        self.assertEqual(self.core.snapshot()["last_by_kind"]["manual"]["queue_seconds"], 46)


    async def test_metrics_by_kind_count_unique_receipts_and_expiry_paths(self):
        monitor = self.job("monitor", s.Kind.MONITORING)
        one = self.core.offer(monitor)
        duplicate = self.core.offer(monitor)
        self.clock.now = 3
        await self.core.run_one()
        self.assertEqual((await one).status, s.Status.SUCCESS)
        self.assertEqual((await duplicate).status, s.Status.SUCCESS)
        expiry = self.core.offer(self.job("live", s.Kind.LIVE_PORT, due=3, latest=8))
        direct = self.core.offer(self.job("event", s.Kind.EVENT_TOPOLOGY, due=3, latest=8))
        self.clock.now = 9
        self.assertTrue(self.core.expire_pending("event"))
        self.assertFalse(self.core.expire_pending("event"))
        self.assertIsNone(await self.core.run_one())
        self.assertEqual((await expiry).status, s.Status.EXPIRED)
        self.assertEqual((await direct).status, s.Status.EXPIRED)
        metrics = self.core.snapshot()
        rows = metrics["metrics_by_kind"]
        self.assertEqual(rows["monitoring"]["counts"], {"attempted": 1, "success": 1})
        self.assertEqual(rows["monitoring"]["max_queue_seconds"], 3)
        self.assertIsNone(rows["monitoring"]["max_unstarted_wait_seconds"])
        self.assertIsNone(rows["monitoring"]["last_non_success"])
        for kind in ("live_port", "event_topology"):
            self.assertEqual(rows[kind]["counts"], {"expired": 1})
            self.assertIsNone(rows[kind]["max_queue_seconds"])
            self.assertEqual(rows[kind]["max_unstarted_wait_seconds"], 6)
            self.assertEqual(rows[kind]["last_non_success"], {
                "status": "expired", "attempted": False, "wait_seconds": 6,
                "cycle_index": 0})
        self.assertEqual(metrics["counts"], {"attempted": 1, "success": 1, "expired": 2})

    async def test_metrics_by_kind_preserve_maximum_and_distinguish_discard(self):
        first = self.core.offer(self.job("old", s.Kind.RMON_HISTORY, due=0))
        self.clock.now = 7
        self.core.invalidate("old")
        self.assertEqual((await first).status, s.Status.DISCARDED)
        valid = True
        async def change():
            nonlocal valid
            valid = False
        active = self.core.offer(self.job("secret", s.Kind.RMON_HISTORY, due=7,
                                         current=lambda: valid, operation=change))
        self.clock.now = 12
        await self.core.run_one()
        self.assertEqual((await active).status, s.Status.DISCARDED)
        successful = self.core.offer(self.job("ok", s.Kind.RMON_HISTORY, due=12))
        self.clock.now = 13
        await self.core.run_one()
        self.assertEqual((await successful).status, s.Status.SUCCESS)
        metrics = self.core.snapshot()
        row = metrics["metrics_by_kind"]["rmon_history"]
        self.assertEqual(row["counts"], {"attempted": 2, "discarded": 2, "success": 1})
        self.assertEqual(row["max_queue_seconds"], 5)
        self.assertEqual(row["max_unstarted_wait_seconds"], 7)
        self.assertEqual(row["last_non_success"], {"status": "discarded", "attempted": True,
                                                  "wait_seconds": 5, "cycle_index": 0})
        self.assertNotIn("secret", str(metrics))
        row["counts"]["discarded"] = 99
        row["last_non_success"]["status"] = "modified"
        actual = self.core.snapshot()["metrics_by_kind"]["rmon_history"]
        self.assertEqual(actual["counts"]["discarded"], 2)
        self.assertEqual(actual["last_non_success"]["status"], "discarded")

    async def test_metrics_by_kind_cover_timeout_failure_and_rejection(self):
        core = s.SnmpScheduler(self.owners, clock=self.clock, max_pending=1)
        async def slow():
            self.clock.now = 20
        first = core.offer(self.job("timeout", s.Kind.MONITORING, budget=10, operation=slow))
        rejected = core.offer(self.job("full", s.Kind.MANUAL))
        self.assertEqual((await rejected).status, s.Status.QUEUE_FULL)
        await core.run_one()
        self.assertEqual((await first).status, s.Status.TIMEOUT)
        failure = core.offer(self.job("fail", s.Kind.TOPOLOGY, due=20,
                                     operation=AsyncMock(side_effect=RuntimeError("secret"))))
        await core.run_one()
        self.assertEqual((await failure).status, s.Status.FAILED)
        await core.close()
        self.assertEqual((await core.offer(self.job("closed", s.Kind.CONFIG_TEST))).status, s.Status.CLOSED)
        snapshot = core.snapshot()
        rows = snapshot["metrics_by_kind"]
        self.assertEqual(rows["monitoring"]["counts"],
                         {"attempted": 1, "timeout": 1, "budget_overruns": 1})
        self.assertEqual(rows["topology"]["counts"], {"attempted": 1, "failed": 1})
        self.assertEqual(rows["manual"]["counts"], {"queue_full": 1})
        self.assertEqual(rows["config_test"]["counts"], {"closed": 1})
        for key, count in snapshot["counts"].items():
            self.assertEqual(count, sum(row["counts"].get(key, 0) for row in rows.values()))
        self.assertNotIn("secret", str(snapshot))
