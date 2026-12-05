"""Exercise the actual wake-driven migration dispatcher without HA."""
import asyncio
import importlib
import unittest
from unittest.mock import AsyncMock, call

from test_snmp_scheduler import s, PKG

dispatch = importlib.import_module(PKG + ".snmp_dispatch")


class DispatchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.owners = s.EndpointOwners()
        self.drivers = []

    def driver(self):
        d = dispatch.SnmpDispatch(self.owners)
        self.drivers.append(d)
        return d

    def job(self, key, read, *, endpoint="switch-a", latest=None):
        now = dispatch.monotonic()
        return s.Job(key, s.Kind.MONITORING, (endpoint,), now, 2,
                     read, lambda: True, latest)

    async def asyncTearDown(self):
        for d in self.drivers:
            await d.close()

    async def test_wakes_and_stops_when_queue_empty(self):
        d = self.driver()
        read = AsyncMock(return_value="observed")
        result = await d.submit(self.job("one", read))
        self.assertEqual(result.status, s.Status.SUCCESS)
        self.assertEqual(result.value, "observed")
        read.assert_awaited_once()
        self.assertEqual(d.snapshot()["pending"], 0)
        self.assertTrue(d._pump.done())
        self.assertEqual((await d.submit(self.job("two", read))).status, s.Status.SUCCESS)
        self.assertEqual(read.await_count, 2)

    async def test_pending_endpoint_is_retried_after_release(self):
        a, b = self.driver(), self.driver()
        entered, release = asyncio.Event(), asyncio.Event()
        async def first():
            entered.set()
            await release.wait()
            return "first"
        running = asyncio.create_task(a.submit(self.job("one", first)))
        await asyncio.wait_for(entered.wait(), 1)
        other = AsyncMock(return_value="second")
        waiting = asyncio.create_task(b.submit(self.job("two", other)))
        try:
            await asyncio.sleep(.01)
            self.assertFalse(waiting.done())
            other.assert_not_awaited()
        finally:
            release.set()
            await running
        self.assertEqual((await asyncio.wait_for(waiting, 1)).value, "second")
        other.assert_awaited_once()

    async def test_cancelled_caller_retains_legacy_guard_until_drain(self):
        a, b = self.driver(), self.driver()
        entered, release = asyncio.Event(), asyncio.Event()
        guard = asyncio.Lock()
        async def first():
            entered.set()
            await release.wait()
            return "late"
        async def caller():
            async with guard:
                return await a.submit(self.job("one", first))
        running = asyncio.create_task(caller())
        await asyncio.wait_for(entered.wait(), 1)
        other = AsyncMock(return_value="second")
        waiting = asyncio.create_task(b.submit(self.job("two", other)))
        try:
            running.cancel()
            await asyncio.sleep(0)
            running.cancel()
            await asyncio.sleep(0)
            self.assertTrue(guard.locked())
            self.assertFalse(running.done())
            other.assert_not_awaited()
        finally:
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await running
        self.assertFalse(guard.locked())
        self.assertEqual((await asyncio.wait_for(waiting, 1)).value, "second")

    async def test_close_rejects_pending_and_drains(self):
        d = self.driver()
        entered, release = asyncio.Event(), asyncio.Event()
        async def read():
            entered.set()
            await release.wait()
            return "must not publish"
        active = asyncio.create_task(d.submit(self.job("one", read)))
        await asyncio.wait_for(entered.wait(), 1)
        queued_read = AsyncMock()
        pending = asyncio.create_task(d.submit(self.job("two", queued_read)))
        await asyncio.sleep(0)
        closing = asyncio.create_task(d.close())
        try:
            self.assertEqual((await asyncio.wait_for(pending, 1)).status, s.Status.DISCARDED)
            self.assertFalse(closing.done())
            self.assertEqual((await d.submit(self.job("three", queued_read))).status, s.Status.CLOSED)
            queued_read.assert_not_awaited()
        finally:
            release.set()
            await closing
        self.assertEqual((await active).status, s.Status.DISCARDED)


    async def test_admission_expiry_during_unrelated_worker(self):
        d = self.driver()
        entered, release = asyncio.Event(), asyncio.Event()
        async def first():
            entered.set()
            await release.wait()
            return "first"
        running = asyncio.create_task(d.submit(self.job("one", first)))
        await asyncio.wait_for(entered.wait(), 1)
        read = AsyncMock()
        try:
            expired = await asyncio.wait_for(d.submit(self.job(
                "live", read, latest=dispatch.monotonic()+.03)), 1)
            self.assertEqual(expired.status, s.Status.EXPIRED)
            read.assert_not_awaited()
            self.assertFalse(running.done())
            self.assertEqual(d.snapshot()["counts"]["attempted"], 1)
        finally:
            release.set()
            await running

    async def test_legacy_guard_admission_expiry_and_shutdown(self):
        guard = asyncio.Lock()
        d = dispatch.SnmpDispatch(self.owners, guard=guard)
        self.drivers.append(d)
        read = AsyncMock()
        async with guard:
            expired = await asyncio.wait_for(d.submit(self.job(
                "one", read, latest=dispatch.monotonic()+.03)), 1)
            self.assertEqual(expired.status, s.Status.EXPIRED)
            read.assert_not_awaited()
            await asyncio.wait_for(d.close(), 1)
            self.assertTrue(guard.locked())

    async def test_per_target_timeout_drains_without_accepting_late_response(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def operation():
            entered.set()
            await release.wait()
            return "late"
        task = asyncio.create_task(dispatch.async_drained_read(operation(), .02))
        await asyncio.wait_for(entered.wait(), 1)
        try:
            await asyncio.sleep(.04)
            self.assertFalse(task.done())
        finally:
            release.set()
            with self.assertRaises(TimeoutError):
                await task


    async def test_periodic_sources_share_fixed_anchor_without_overlap(self):
        now = 100.0
        d = dispatch.SnmpDispatch(self.owners, clock=lambda: now)
        self.drivers.append(d)
        entered, release = asyncio.Event(), asyncio.Event()
        async def monitor():
            entered.set()
            await release.wait()
        topology = AsyncMock(return_value=None)
        rmon = AsyncMock(return_value=None)
        d.register_periodic("monitoring", 60, monitor, immediate=True)
        d.register_periodic("topology", 300, topology)
        d.register_periodic("rmon", 60, rmon)
        d.register_periodic("topology", 300, topology, immediate=True)
        d._tick_producers()
        await asyncio.wait_for(entered.wait(), 1)
        try:
            now = 165
            d._tick_producers()
            await asyncio.sleep(0)
            rmon.assert_awaited_once()
            topology.assert_not_awaited()
            metrics = d.snapshot()["periodic_sources"]
            self.assertEqual(metrics["monitoring"]["runs"], 1)
            self.assertEqual(metrics["monitoring"]["missed_ticks"], 1)
            self.assertEqual(metrics["monitoring"]["next_due_in_seconds"], 55)
            self.assertEqual(metrics["topology"]["next_due_in_seconds"], 235)
        finally:
            release.set()
            await d._producers["monitoring"].task
        now = 400
        d._tick_producers()
        await asyncio.gather(*(row.task for row in d._producers.values()))
        metrics = d.snapshot()["periodic_sources"]
        topology.assert_awaited_once()
        self.assertEqual(metrics["monitoring"]["runs"], 2)
        self.assertEqual(metrics["monitoring"]["missed_ticks"], 4)
        self.assertEqual(metrics["monitoring"]["next_due_in_seconds"], 60)
        self.assertEqual(metrics["topology"]["next_due_in_seconds"], 300)

    async def test_startup_delay_returns_to_shared_regular_grid(self):
        now = 100.0
        d = dispatch.SnmpDispatch(self.owners, clock=lambda: now)
        self.drivers.append(d)
        operation = AsyncMock(side_effect=[10, 5, None])
        d.register_periodic("monitoring", 60, operation)
        self.assertEqual(d.snapshot()["periodic_sources"]["monitoring"]["next_due_in_seconds"], 60)
        d.request_periodic("monitoring")
        d._tick_producers()
        await d._producers["monitoring"].task
        self.assertEqual(d.snapshot()["periodic_sources"]["monitoring"]["next_due_in_seconds"], 10)
        now = 110
        d._tick_producers()
        await d._producers["monitoring"].task
        self.assertEqual(d.snapshot()["periodic_sources"]["monitoring"]["next_due_in_seconds"], 5)
        now = 115
        d._tick_producers()
        await d._producers["monitoring"].task
        self.assertEqual(d.snapshot()["periodic_sources"]["monitoring"]["next_due_in_seconds"], 45)
        operation.assert_has_awaits([call(), call(), call()])

    async def test_close_cancels_periodic_producer_but_drains_real_read(self):
        d = self.driver()
        entered, release = asyncio.Event(), asyncio.Event()
        async def read():
            entered.set()
            await release.wait()
            return "late"
        async def producer():
            await d.submit(self.job("periodic", read))
        d.register_periodic("monitoring", 60, producer, immediate=True)
        await asyncio.wait_for(entered.wait(), 1)
        closing = asyncio.create_task(d.close())
        try:
            await asyncio.sleep(0)
            self.assertFalse(closing.done())
            self.assertIsNone(d._producer_timer)
        finally:
            release.set()
            await asyncio.wait_for(closing, 1)
        self.assertFalse(d.snapshot()["periodic_sources"]["monitoring"]["running"])
        self.assertEqual(d.snapshot()["pending"], 0)
