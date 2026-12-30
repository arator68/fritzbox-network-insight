"""Standard SNMP monitoring is evidence-based and independent of topology."""
import asyncio
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_switch_monitoring_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
discovery = types.ModuleType(PKG + ".discovery")
discovery.__path__ = [str(ROOT / "discovery")]
sys.modules[discovery.__name__] = discovery
m = importlib.import_module(PKG + ".discovery.switch_monitoring")
scheduler = importlib.import_module(PKG + ".snmp_scheduler")
dispatch = importlib.import_module(PKG + ".snmp_dispatch")
guard = importlib.import_module(PKG + ".discovery.snmp_guard")
NS = types.SimpleNamespace
MAC = "00:11:22:33:44:55"
OTHER = "00:11:22:33:44:66"
IP = "192.168.178.84"


class ParsingTests(unittest.TestCase):
    def test_counter64_exact_zero_and_bounds(self):
        for value in (0, 2 ** 64 - 1):
            self.assertEqual(m.parse_value(str(value), "counter64"), str(value))
        for value in (-1, 2 ** 64, True, 1.5, "invalid", "1.2"):
            self.assertIsNone(m.parse_value(value, "counter64"))
        self.assertIsNone(m.parse_value(2 ** 32, "counter32"))

    def test_exception_values_and_unknown_enum(self):
        error = type("NoSuchInstance", (), {})()
        self.assertIsNone(m.parse_value(error, "text"))
        self.assertIsNone(m.parse_value(error, "counter64"))
        self.assertEqual(m.parse_value("3", "duplex"), "full")
        self.assertEqual(m.parse_value("1", "duplex"), "unknown")
        self.assertIsNone(m.parse_value("4", "duplex"))

    def test_exact_column_and_index(self):
        base, kind = m.COLUMNS["if_hc_in_octets"]
        self.assertEqual(m.parse_column(base, kind, [
            (base + ".4", "123"), (base + ".5.2", "999"), (base + "1.4", "222"),
            (base + ".0", "444"), (base + ".9", "0")]), ({4: "123", 9: "0"}, "ok"))

    def test_duplicate_index_rejected(self):
        base, kind = m.COLUMNS["if_in_errors"]
        self.assertEqual(m.parse_column(base, kind, [(base + ".1", "4"),
                                                    (base + ".1", "5")]), ({}, "ambiguous"))

    def test_join_by_index_no_unknown_or_missing_values(self):
        rows, status = m.assemble_interfaces({
            "if_name": {7: "port 7"},
            "if_description": {12: "logical interface"},
            "if_hc_in_octets": {12: "123", 99: "999"},
            "if_in_errors": {7: "0"},
        })
        self.assertEqual(status, "ok")
        self.assertEqual(rows, [{"if_index": 7, "if_name": "port 7", "if_in_errors": "0"},
                                {"if_index": 12, "if_description": "logical interface",
                                 "if_hc_in_octets": "123"}])

    def test_interface_limit_and_no_identity(self):
        self.assertEqual(m.assemble_interfaces({"if_name": {i: str(i) for i in range(129)}}),
                         ([], "interface_limit"))
        self.assertEqual(m.assemble_interfaces({"if_in_errors": {1: "0"}}),
                         ([], "no_interface_identity"))


class CollectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_optional_columns_and_uptime(self):
        async def column(base):
            if base == m.COLUMNS["if_name"][0]:
                return [(base + ".13", "gigabitEthernet 1/0/13")], "ok"
            if base == m.COLUMNS["if_hc_in_octets"][0]:
                return [(base + ".13", "9007199254740993")], "ok"
            if base == m.COLUMNS["dot3_fcs_errors"][0]:
                return [(base + ".13", "0")], "ok"
            return [], "timeout"
        result = await m.collect_standard_monitoring(AsyncMock(return_value=(12345, "ok")), column)
        self.assertEqual(result["result"], "ok")
        self.assertEqual(result["snmp_agent_uptime_seconds"], 123.45)
        self.assertEqual(result["interfaces"], [{"if_index": 13, "if_name": "gigabitEthernet 1/0/13",
            "if_hc_in_octets": "9007199254740993", "dot3_fcs_errors": "0"}])
        self.assertEqual(result["columns"]["if_hc_out_octets"], "timeout")
        self.assertIn("completed_at", result)

    async def test_bridge_port_mapping_joined_by_reported_ifindex(self):
        async def column(base):
            if base == m.COLUMNS["if_name"][0]:
                return [(base + ".1", "logical"), (base + ".49158", "port6")], "ok"
            if base == m.BRIDGE_PORT_IF_INDEX:
                return [(base + ".6", "49158")], "ok"
            return [], "empty"
        result = await m.collect_standard_monitoring(AsyncMock(return_value=(12345, "ok")), column)
        self.assertEqual(result["columns"]["bridge_port_if_index"], "ok")
        self.assertNotIn("bridge_port_numbers", result["interfaces"][0])
        self.assertEqual(result["interfaces"][1]["bridge_port_numbers"], [6])

    async def test_self_indexed_bridge_mapping_matches_fdb_projection(self):
        from importlib import import_module
        reader = import_module(PKG + ".discovery.fdb")
        projection = import_module(PKG + ".switch_port_devices")
        for name in ("gigabitEthernet 1/0/4", "Tw1/0/4",
                     "gigabitEthernet 1/0/4 : copper"):
            with self.subTest(name=name):
                index = 12713988
                async def column(base):
                    if base == m.COLUMNS["if_name"][0]:
                        return [(f"{base}.{index}", name)], "ok"
                    if base == m.BRIDGE_PORT_IF_INDEX:
                        return [(f"{base}.{index}", str(index))], "ok"
                    return [], "empty"
                result = await m.collect_standard_monitoring(AsyncMock(return_value=(12345, "ok")), column)
                row = result["interfaces"][0]
                self.assertEqual(row["bridge_port_numbers"], [4])
                self.assertEqual(row["bridge_port_raw_indices"], [index])
                interfaces = {index: {**row, "interface_scope": "physical_connector"}}
                suffix = "1.2.0.0.0.0.1"
                links = reader.correlate_q_fdb(
                    [(suffix, "4")], [(suffix, "3")], [(str(index), str(index))], [(str(index), name)])
                link = {"source_mac": MAC, "target_mac": links[0]["mac"], **links[0]}
                snapshot = {"reachable_via_port": [link]}
                self.assertEqual(projection.build_port_devices(
                    snapshot, MAC, interfaces, {}, lldp_ok=False, fdb_ok=True)[index]["fdb"]["count"], 1)
                snapshot = {"reachable_via_port": [{**link, "bridge_port": "5"}]}
                self.assertEqual(projection.build_port_devices(
                    snapshot, MAC, interfaces, {}, lldp_ok=False, fdb_ok=True), {})

    async def test_no_valid_data_is_not_zero(self):
        result = await m.collect_standard_monitoring(AsyncMock(return_value=(None, "snmp_error")),
                                                      AsyncMock(return_value=([], "empty")))
        self.assertEqual(result["result"], "unavailable")
        self.assertEqual(result["interfaces"], [])
        self.assertNotIn("snmp_agent_uptime_seconds", result)

    async def test_uptime_only_is_partial(self):
        result = await m.collect_standard_monitoring(AsyncMock(return_value=(0, "ok")),
                                                      AsyncMock(return_value=([], "empty")))
        self.assertEqual(result["result"], "partial")
        self.assertEqual(result["snmp_agent_uptime_seconds"], 0)


class TargetTests(unittest.IsolatedAsyncioTestCase):
    def coordinator(self):
        c = NS(last_update_success=True, data={MAC: {"mac": MAC, "ip_address": IP}},
                  entry=NS(options={"snmp_devices": {MAC: {"enabled": True, "username": "u",
                      "auth_password": "secret", "priv_password": "secret2"}}}),
                  _snmp_scan_lock=asyncio.Lock(), snmp_topology_pending=Mock(return_value=False))
        c.snmp_dispatch = dispatch.SnmpDispatch(scheduler.EndpointOwners(), guard=c._snmp_scan_lock)
        self.addAsyncCleanup(c.snmp_dispatch.close)
        return c

    async def test_only_configured_current_mac_and_no_secrets_in_response(self):
        c = self.coordinator()
        with patch.object(m, "_read_monitoring", AsyncMock(return_value={"result": "ok"})) as reader:
            response = await m.async_switch_monitoring_diagnostics({"entry": c}, None, MAC)
            self.assertEqual(response, {"result": "ok", "mac": MAC, "ip_address": IP})
            reader.assert_awaited_once()
            self.assertFalse(c._snmp_scan_lock.locked())

    async def test_unknown_disabled_failed_scan_and_ambiguous_ip_no_probe(self):
        c = self.coordinator()
        entries = {"entry": c}
        with patch.object(m, "_read_monitoring", AsyncMock()) as reader:
            self.assertEqual((await m.async_switch_monitoring_diagnostics(entries, None, OTHER))["result"], "unknown_mac")
            c.last_update_success = False
            self.assertEqual((await m.async_switch_monitoring_diagnostics(entries, None, MAC))["result"], "host_scan_failed")
            c.last_update_success = True
            c.entry.options["snmp_devices"][MAC]["enabled"] = False
            self.assertEqual((await m.async_switch_monitoring_diagnostics(entries, None, MAC))["result"], "snmp_not_enabled")
            c.entry.options["snmp_devices"][MAC]["enabled"] = True
            c.data[OTHER] = {"mac": OTHER, "ip_address": IP}
            self.assertEqual((await m.async_switch_monitoring_diagnostics(entries, None, MAC))["result"], "ambiguous_address")
            reader.assert_not_awaited()

    async def test_due_topology_does_not_skip_manual_monitoring(self):
        c = self.coordinator()
        with patch.object(m, "_read_monitoring", AsyncMock(return_value={"result": "ok"})) as reader:
            c.snmp_topology_pending.return_value = True
            response = await m.async_switch_monitoring_diagnostics({"entry": c}, None, MAC)
            self.assertEqual(response["result"], "ok")
            reader.assert_awaited_once()
            c.snmp_topology_pending.assert_not_called()
            self.assertFalse(c._snmp_scan_lock.locked())

    async def test_changed_target_during_manual_monitoring_is_rejected(self):
        c = self.coordinator()
        async def read(*args):
            c.data[MAC]["ip_address"] = "192.168.178.85"
            return {"result": "ok"}
        with patch.object(m, "_read_monitoring", read):
            response = await m.async_switch_monitoring_diagnostics({"entry": c}, None, MAC)
        self.assertEqual(response, {"result": "target_changed"})

    async def test_busy_and_multiple_entries_no_probe(self):
        c = self.coordinator()
        with patch.object(m, "_read_monitoring", AsyncMock()) as reader:
            async with c._snmp_scan_lock:
                with patch.object(guard, "LOCK_WAIT", .02):
                    self.assertEqual((await m.async_switch_monitoring_diagnostics({"entry": c}, None, MAC))["result"], "snmp_busy")
            self.assertEqual((await m.async_switch_monitoring_diagnostics({"entry": c, "other": c}, None, MAC))["result"], "invalid_entry")
            reader.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
