"""Pure unit tests for standard BRIDGE-MIB FDB correlation."""
from __future__ import annotations

import asyncio
import importlib.util
import json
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

    def test_self_indexed_bridge_uses_explicit_name_not_offset(self):
        suffix = "1.144.9.208.121.5.67"
        # Deliberately non-consecutive and unordered ifIndices.
        bridge = [("12714010", "12714010"), ("12713988", "12713988")]
        names = [("12714010", "gigabitEthernet 1/0/7"),
                 ("12713988", "gigabitEthernet 1/0/4")]
        rows = fdb.correlate_q_fdb([(suffix, "4")], [(suffix, "3")], bridge, names)
        self.assertEqual(rows[0]["bridge_port"], "4")
        self.assertEqual(rows[0]["if_index"], "12713988")
        self.assertEqual(rows[0]["interface_name"], names[1][1])
        self.assertEqual(rows[0]["bridge_port_mapping_source"], "self_indexed_if_name")
        self.assertEqual(rows[0]["connection"], "reachable_via_port")
        legacy = fdb.correlate_fdb([(suffix[2:], "4")], [], bridge, names)
        self.assertEqual(legacy[0]["if_index"], "12713988")

    def test_reported_tp_link_port_name_formats(self):
        # Synthetic, non-consecutive indices; no model-specific offset.
        for names in (
            [f"Tw1/0/{p}" for p in range(1, 25)]
            + [f"Te1/0/{p}" for p in range(25, 29)],
            [f"gigabitEthernet 1/0/{p} : copper" for p in range(1, 9)],
        ):
            with self.subTest(names=names):
                interfaces = [(str(12000 + p * 37), name)
                              for p, name in enumerate(names, 1)]
                bridge = [(index, index) for index, _ in reversed(interfaces)]
                for port, (index, name) in enumerate(interfaces, 1):
                    suffix = f"1.2.0.0.0.0.{port}"
                    for rows in (
                        fdb.correlate_q_fdb([(suffix, str(port))], [], bridge, interfaces),
                        fdb.correlate_fdb([(suffix[2:], str(port))], [], bridge, interfaces),
                    ):
                        self.assertEqual(len(rows), 1)
                        self.assertEqual(rows[0]["bridge_port"], str(port))
                        self.assertEqual(rows[0]["if_index"], index)
                        self.assertEqual(rows[0]["interface_name"], name)
                        self.assertEqual(rows[0]["bridge_port_mapping_source"],
                                         "self_indexed_if_name")

    def test_new_formats_do_not_bypass_alias_safeguards(self):
        exact = [("12037", "12037"), ("12074", "12074")]
        suffix = "1.2.0.0.0.0.4"
        for names in (
            [("12037", "Tw1/0/4"), ("12074", "Tw2/0/4")],
            [("12037", "gigabitEthernet 1/0/4 : copper"),
             ("12074", "gigabitEthernet 2/0/4 : copper")],
            [("12037", "Tw1/0/4 : arbitrary")],
            [("12037", "gigabitEthernet 1/0/4 : fiber")],
            [("12037", "Vlan1/0/4 : copper")],
            [("12037", "1/0/4 : copper")],
            [("12037", "LAG1/0/4 : copper")],
            [("12037", "Tw1/0/4"), ("12037", "Tw1/0/5")],
            [("12099", "Tw1/0/4")],
        ):
            with self.subTest(names=names):
                row = fdb.correlate_q_fdb([(suffix, "4")], [], exact, names)[0]
                self.assertEqual(row["if_index"], "")
                self.assertNotIn("bridge_port_mapping_source", row)
        names = [("12037", "Tw1/0/4"), ("12074", "Te1/0/8")]
        row = fdb.correlate_q_fdb([(suffix, "4")], [],
                                  exact + [("4", "12074")], names)[0]
        self.assertEqual(row["if_index"], "12074")
        self.assertNotIn("bridge_port_mapping_source", row)

    def test_no_alias_for_ambiguous_names_or_unobserved_indices(self):
        suffix = "1.144.9.208.121.5.67"
        bridge = [("12713988", "12713988"), ("12714000", "12714000")]
        for names in (
            [("12713988", "gigabitEthernet 1/0/4"),
             ("12714000", "gigabitEthernet 2/0/4")],
            [("12713988", "Vlan4"), ("12714000", "port7")],
            [("12713988", "4"), ("12714000", "port7")],
            [("100", "port4"), ("12714000", "port7")],
        ):
            with self.subTest(names=names):
                rows = fdb.correlate_q_fdb([(suffix, "4")], [], bridge, names)
                self.assertEqual(rows[0]["if_index"], "")
                self.assertNotIn("bridge_port_mapping_source", rows[0])

    def test_standard_mapping_wins_and_conflicting_rows_do_not_alias(self):
        suffix = "1.144.9.208.121.5.67"
        names = [("12713988", "gigabitEthernet 1/0/4"), ("200", "port9")]
        rows = fdb.correlate_q_fdb([(suffix, "4")], [], [
            ("12713988", "12713988"), ("4", "200")], names)
        self.assertEqual(rows[0]["if_index"], "200")
        self.assertNotIn("bridge_port_mapping_source", rows[0])
        for bridge in (
            [("12713988", "12713988"), ("9", "12713988")],
            [("12713988", "12713988"), ("4", "200"), ("4", "12713988")],
        ):
            rows = fdb.correlate_q_fdb([(suffix, "4")], [], bridge, names)
            self.assertEqual(rows[0]["if_index"], "")

    def test_self_indexed_observations_restore_switch_classification(self):
        spec = importlib.util.spec_from_file_location(
            "issue161_classifier", ROOT.parent / "snmp_device_classifier.py")
        classifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(classifier)
        ports = [("1.2.0.0.0.0.1", "4"), ("1.2.0.0.0.0.2", "7")]
        statuses = [(suffix, "3") for suffix, _ in ports]
        bridge = [("12714010", "12714010"), ("12713988", "12713988")]
        names = [("12714010", "gigabitEthernet 1/0/7"),
                 ("12713988", "gigabitEthernet 1/0/4")]
        rows = fdb.correlate_q_fdb(ports, statuses, bridge, names)
        values = {
            "sys_descr": "Managed Ethernet Switch",
            "fdb_status": "ok",
            "fdb_source": "q_bridge_mib_vlan_fdb",
            "fdb_truncated": "false",
            "fdb_entry_count": str(len(rows)),
            "fdb_status_summary": json.dumps(fdb.status_summary(ports, statuses)),
            "fdb_entries": json.dumps(rows),
            "port_telemetry_status": "ok",
            "port_telemetry": json.dumps([
                {"if_index": int(index), "interface_name": name, "oper_status": "up"}
                for index, name in names]),
        }
        self.assertEqual(classifier.classify_snmp_system(values)["detected_device_type"], "switch")
        # A conflicting identity remains ineligible for automatic detection.
        values["sys_descr"] = "Router with integrated switch"
        self.assertEqual(classifier.classify_snmp_system(values), {})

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
    async def read(self, responses, stall=(), *, bulk_success=False):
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
            if base == fdb.BRIDGE_PORT_IFINDEX:
                return [(base + ".3", "49155")], "ok"
            if bulk_success and base not in stall and responses.get(base):
                return responses[base], "ok"
            return [], "snmp_error"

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
        self.assertEqual(cols["q_fdb_port"]["timeout_ms"], 38)
        self.assertEqual(cols["q_fdb_port"]["method"], "bulk_with_fallback")
        self.assertGreaterEqual(cols["q_fdb_port"]["duration_ms"], 0)
        self.assertNotIn("fdb_port", cols)
        self.assertEqual(cols["bridge_port_ifindex"]["status"], "ok")

    async def test_72_entries_use_bulk_without_getnext(self):
        suffixes = [f"1.2.0.0.0.0.{i}" for i in range(1, 73)]
        result = await self.read({
            fdb.Q_FDB_PORT: [(fdb.Q_FDB_PORT + "." + s, "3") for s in suffixes],
            fdb.Q_FDB_STATUS: [(fdb.Q_FDB_STATUS + "." + s, "3") for s in suffixes],
        }, bulk_success=True)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["count"], 72)
        self.assertFalse(result["truncated"])
        self.assertEqual(result["status_summary"]["status_learned"], 72)
        for column in ("q_fdb_port", "q_fdb_status"):
            self.assertEqual(result["diagnostics"]["columns"][column]["method"], "bulk")

    async def test_legacy_table_survives_unsupported_q_bridge(self):
        suffix = "2.0.0.0.0.1"
        result = await self.read({
            fdb.FDB_PORT: [(fdb.FDB_PORT + "." + suffix, "3")],
            fdb.FDB_STATUS: [(fdb.FDB_STATUS + "." + suffix, "3")],
        }, bulk_success=True)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["source"], "bridge_mib_fdb")
        self.assertEqual(result["count"], 1)

    async def test_incomplete_status_is_not_treated_as_learned(self):
        suffix = "1.2.0.0.0.0.1"
        result = await self.read({
            fdb.Q_FDB_PORT: [(fdb.Q_FDB_PORT + "." + suffix, "3")],
            fdb.Q_FDB_STATUS: [(fdb.Q_FDB_STATUS + "." + suffix, "3")],
        }, stall=(fdb.Q_FDB_STATUS,), bulk_success=True)
        self.assertEqual(result["status"], "unavailable")
        self.assertEqual(result["entries"], [])
        self.assertEqual(result["diagnostics"]["columns"]["q_fdb_status"]["status"], "timeout")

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
