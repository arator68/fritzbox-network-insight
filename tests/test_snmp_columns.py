"""Shared bulk reader: successful tables, compatibility fallback and bounds."""
import importlib.util
import sys
import types
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight" / "discovery"
spec = importlib.util.spec_from_file_location("snmp_columns_test", ROOT / "snmp_columns.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
BASE = "1.3.6.1.2.1.31.1.1.1.1"


def api_for(bindings, error=None):
    api = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
    api.ContextData = lambda: None
    api.ObjectIdentity = lambda value: value
    api.ObjectType = lambda value: value

    async def walk(*args, **kwargs):
        if args[4:6] != (0, 12) or kwargs.get("lookupMib") is not False:
            raise AssertionError("unexpected bulk request")
        yield error, None, None, bindings

    api.bulk_walk_cmd = walk
    return patch.dict(sys.modules, {"pysnmp.hlapi.v3arch.asyncio": api})


class BulkColumnTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_table_is_used_without_fallback(self):
        fallback = AsyncMock()
        with api_for([(BASE + ".1", "port1"), (BASE + ".2", "port2")]):
            rows, status = await m.async_read_prefer_bulk(
                None, None, None, BASE, timeout=3, max_rows=255, fallback=fallback)
        self.assertEqual((rows, status), ([("1", "port1"), ("2", "port2")], "ok"))
        fallback.assert_not_awaited()

    async def test_error_or_overflow_never_returns_partial_rows(self):
        for bindings, error in (([(BASE + ".1", "bad")], "error"),
                                ([(BASE + ".1", "bad"), (BASE + ".2", "bad")], None)):
            fallback = AsyncMock(return_value=([("3", "legacy")], "ok"))
            with api_for(bindings, error):
                result = await m.async_read_prefer_bulk(
                    None, None, None, BASE, timeout=3, max_rows=1, fallback=fallback)
            self.assertEqual(result, ([("3", "legacy")], "ok"))
            fallback.assert_awaited_once()
            self.assertGreater(fallback.await_args.args[0], 0)
            self.assertLessEqual(fallback.await_args.args[0], 3)

    async def test_raw_values_and_exact_subtree_preserved(self):
        value = object()
        with api_for([(BASE + ".1", value), (BASE + "0.2", "outside")]):
            rows, status = await m.async_read_bulk_column(
                None, None, None, BASE, timeout=3, max_rows=1)
        self.assertEqual(status, "ok")
        self.assertEqual(rows, [(BASE + ".1", value)])
