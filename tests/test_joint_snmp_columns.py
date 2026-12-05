"""Same-session IF-MIB coalescing; no retained or synthetic samples."""
import asyncio
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight" / "discovery"
spec = importlib.util.spec_from_file_location("joint_snmp_columns_test", ROOT / "snmp_columns.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class JointColumnsTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_column_shared_once_and_other_session_reads_again(self):
        base = sorted(m.JOINT_COLUMNS)[0]
        read = AsyncMock(return_value=([(base + ".1", "1")], "ok"))
        with patch.object(m, "async_read_bulk_column", read):
            for _ in range(2):
                session = m.JointColumns()
                try:
                    first, second = await asyncio.gather(
                        session.read(None, None, None, base, timeout=1.5, max_rows=255),
                        session.read(None, None, None, base, timeout=4, max_rows=256))
                    self.assertEqual(first, second)
                    self.assertEqual(session.reused, {base})
                    self.assertIn(base, session.sample_times)
                    self.assertEqual(session.read_results[base], "ok")
                    self.assertGreaterEqual(session.read_durations[base], 0)
                finally:
                    await session.close()
            self.assertEqual(read.await_count, 2)

    async def test_failure_is_not_positive_evidence(self):
        base = sorted(m.JOINT_COLUMNS)[0]
        with patch.object(m, "async_read_bulk_column",
                          AsyncMock(return_value=([(base + ".1", "1")], "timeout"))):
            session = m.JointColumns()
            try:
                self.assertEqual(await session.read(None, None, None, base, timeout=4, max_rows=256),
                                 ([], "timeout"))
                self.assertNotIn(base, session.sample_times)
            finally:
                await session.close()

    async def test_counter_columns_are_never_shared(self):
        base = "1.3.6.1.2.1.31.1.1.1.6"
        read = AsyncMock(return_value=([(base + ".1", "1")], "ok"))
        with patch.object(m, "async_read_bulk_column", read):
            session = m.JointColumns()
            try:
                await asyncio.gather(*(session.read(None, None, None, base, timeout=4, max_rows=256)
                                       for _ in range(2)))
                self.assertEqual(read.await_count, 2)
                self.assertFalse(session.reused)
            finally:
                await session.close()
