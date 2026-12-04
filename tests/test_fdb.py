"""Pure unit tests for standard BRIDGE-MIB FDB correlation."""
from __future__ import annotations

import importlib.util
import sys
import types
from unittest.mock import patch
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery"
PACKAGE = "fdb_test_package"
package = types.ModuleType(PACKAGE)
package.__path__ = [str(ROOT)]
sys.modules[PACKAGE] = package
spec = importlib.util.spec_from_file_location(PACKAGE + ".fdb", ROOT / "fdb.py")
assert spec and spec.loader
fdb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fdb)


class TestFdb(unittest.TestCase):
    def test_mac_suffix(self) -> None:
        self.assertEqual(fdb.mac_from_oid_suffix("4.180.254.24.121.101"), "04:B4:FE:18:79:65")
        self.assertIsNone(fdb.mac_from_oid_suffix("4.180.256.24.121.101"))

    def test_vlan_fdb_from_legacy_sg3428(self) -> None:
        suffix = "1.144.9.208.121.5.67"
        rows = fdb.correlate_q_fdb(
            [(suffix, "49155")], [],
            [("49155", "49155")],
            [("49155", "gigabitEthernet 1/0/3")],
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mac"], "90:09:D0:79:05:43")
        self.assertEqual(rows[0]["vlan_id"], "1")
        self.assertEqual(rows[0]["interface_name"], "gigabitEthernet 1/0/3")

    def test_enumerated_learned_status_and_summary(self) -> None:
        suffix = "1.144.9.208.121.5.67"
        rows = fdb.correlate_q_fdb(
            [(suffix, "3")],
            [(suffix, "learned(3)")],
            [("3", "49155")],
            [("49155", "gigabitEthernet 1/0/3")],
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["if_index"], "49155")
        self.assertEqual(
            fdb.status_summary([(suffix, "3")], [(suffix, "learned(3)")]),
            {"status_missing": 0, "status_learned": 1, "status_other": 0},
        )

    def test_status_other_and_missing_are_not_treated_as_learned(self) -> None:
        suffix = "1.144.9.208.121.5.67"
        rows = [(suffix, "3")]
        self.assertEqual(fdb.correlate_q_fdb(rows, [(suffix, "self(4)")], [], []), [])
        self.assertEqual(fdb.correlate_q_fdb(rows, [("other", "3")], [], []), [])
        self.assertEqual(
            fdb.status_summary(rows, [("other", "3")])["status_missing"], 1
        )

    def test_learned_only_and_bridge_mapping(self) -> None:
        suffix = "4.180.254.24.121.101"
        rows = fdb.correlate_fdb(
            [(suffix, "2"), ("1.2.3.4.5.6", "3")],
            [(suffix, "3"), ("1.2.3.4.5.6", "4")],
            [("2", "101")], [("101", "gigabitEthernet 1/0/2")],
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["bridge_port"], "2")
        self.assertEqual(rows[0]["interface_name"], "gigabitEthernet 1/0/2")
        self.assertEqual(rows[0]["connection"], "reachable_via_port")


class TestFdbTransport(unittest.IsolatedAsyncioTestCase):
    async def read(self, responses, fallback=None):
        calls = []
        fallback_calls = []
        api = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        api.ContextData = lambda: None
        api.ObjectIdentity = lambda base: base
        api.ObjectType = lambda base: base

        async def walk(engine, user, target, context, base, **kwargs):
            fallback_calls.append(base)
            for row in (fallback or {}).get(base, []):
                yield None, None, None, [row]

        api.walk_cmd = walk

        async def bulk(engine, user, target, base, *, timeout, max_rows):
            calls.append(base)
            return responses.get(base, ([], "empty"))

        with patch.dict(sys.modules, {"pysnmp.hlapi.v3arch.asyncio": api}):
            result = await fdb.async_read_fdb(None, None, None, bulk_reader=bulk)
        return result, calls, fallback_calls

    async def test_complete_vlan_bulk_walk_avoids_getnext(self):
        suffix = "1.144.9.208.121.5.67"
        responses = {
            fdb.Q_FDB_PORT: ([(fdb.Q_FDB_PORT + "." + suffix, "3")], "ok"),
            fdb.Q_FDB_STATUS: ([(fdb.Q_FDB_STATUS + "." + suffix, "3")], "ok"),
            fdb.BRIDGE_PORT_IFINDEX: ([(fdb.BRIDGE_PORT_IFINDEX + ".3", "49155")], "ok"),
            fdb.IF_NAME: ([(fdb.IF_NAME + ".49155", "gigabitEthernet 1/0/3")], "ok"),
        }
        result, calls, fallback = await self.read(responses)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["entries"][0]["if_index"], "49155")
        self.assertEqual(fallback, [])
        self.assertNotIn(fdb.FDB_PORT, calls)
        self.assertEqual(result["diagnostics"]["columns"]["q_fdb_port"]["bulk"], "ok")

    async def test_bulk_failure_uses_bounded_legacy_walk(self):
        suffix = "1.144.9.208.121.5.67"
        result, _, fallback = await self.read(
            {fdb.Q_FDB_PORT: ([], "timeout")},
            {fdb.Q_FDB_PORT: [(fdb.Q_FDB_PORT + "." + suffix, "3")]})
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["count"], 1)
        self.assertIn(fdb.Q_FDB_PORT, fallback)
        self.assertEqual(result["diagnostics"]["columns"]["q_fdb_port"]["getnext"], "ok")

    async def test_vlan_row_limit_is_not_downgraded_to_legacy_table(self):
        result, calls, fallback = await self.read({fdb.Q_FDB_PORT: ([], "row_limit")})
        self.assertEqual(result["status"], "incomplete")
        self.assertTrue(result["truncated"])
        self.assertEqual(result["entries"], [])
        self.assertNotIn(fdb.FDB_PORT, calls)
        self.assertNotIn(fdb.Q_FDB_PORT, fallback)

    async def test_failed_columns_are_not_reported_as_empty_success(self):
        # Explicit transport errors on both FDB variants.
        async def failing_walk(*args, **kwargs):
            yield "error", None, None, []
        api = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        api.ContextData = lambda: None
        api.ObjectIdentity = lambda base: base
        api.ObjectType = lambda base: base
        api.walk_cmd = failing_walk
        async def bulk(*args, **kwargs):
            return [], "timeout"
        with patch.dict(sys.modules, {"pysnmp.hlapi.v3arch.asyncio": api}):
            result = await fdb.async_read_fdb(None, None, None, bulk_reader=bulk)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["diagnostics"]["columns"]["fdb_port"]["getnext"], "snmp_error")


if __name__ == "__main__":
    unittest.main()
