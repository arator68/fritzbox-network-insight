"""Pure unit tests for standard BRIDGE-MIB FDB correlation."""
from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from unittest.mock import patch
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery"
PACKAGE = "_fdb_transport_test"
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


class TestFdbReadDiagnostics(unittest.IsolatedAsyncioTestCase):
    async def read(self, responses, stall=()):
        api = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        api.ContextData = lambda: None
        api.ObjectIdentity = lambda base: base
        api.ObjectType = lambda base: base

        async def walk(engine, user, target, context, base, **kwargs):
            for row in responses.get(base, []):
                yield None, None, None, [row]
            if base in stall:
                await asyncio.sleep(10)

        api.walk_cmd = walk

        async def bulk(engine, user, target, base, *, timeout, max_rows):
            return [(base + ".3", "49155")], "ok"

        async def names():
            return [("49155", "port 3")], "ok"

        with patch.dict(sys.modules, {"pysnmp.hlapi.v3arch.asyncio": api}), patch.object(fdb, "READ_TIMEOUT", .05):
            return await fdb.async_read_fdb(None, None, None,
                shared_names=asyncio.create_task(names()), bulk_reader=bulk)

    async def test_complete_read_reports_counts_without_changing_result(self):
        suffix = "1.144.9.208.121.5.67"
        result = await self.read({
            fdb.Q_FDB_PORT: [(fdb.Q_FDB_PORT + "." + suffix, "3")],
            fdb.Q_FDB_STATUS: [(fdb.Q_FDB_STATUS + "." + suffix, "3")],
        })
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["entries"][0]["if_index"], "49155")
        cols = result["diagnostics"]["columns"]
        self.assertEqual(cols["q_fdb_port"]["status"], "ok")
        self.assertEqual(cols["q_fdb_port"]["rows_received"], 1)
        self.assertEqual(cols["q_fdb_port"]["timeout_ms"], 50)
        self.assertGreaterEqual(cols["q_fdb_port"]["duration_ms"], 0)
        self.assertNotIn("fdb_port", cols)
        self.assertEqual(cols["bridge_port_ifindex"]["status"], "ok")

    async def test_timeout_preserves_received_count_for_diagnostics_only(self):
        suffix = "1.144.9.208.121.5.67"
        result = await self.read({
            fdb.Q_FDB_PORT: [(fdb.Q_FDB_PORT + "." + suffix, "3")],
        }, stall=(fdb.Q_FDB_PORT, fdb.FDB_PORT))
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["entries"], [])
        self.assertEqual(result["raw_port_count"], 0)
        cols = result["diagnostics"]["columns"]
        self.assertEqual(cols["q_fdb_port"]["status"], "timeout")
        self.assertEqual(cols["q_fdb_port"]["rows_received"], 1)
        self.assertEqual(cols["fdb_port"]["status"], "timeout")
        self.assertEqual(cols["fdb_port"]["rows_received"], 0)
        self.assertEqual(cols["q_fdb_status"]["status"], "empty")


if __name__ == "__main__":
    unittest.main()
