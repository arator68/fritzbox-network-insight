"""Resource diagnostics preserve raw standard-MIB evidence and scheduler ownership."""
import importlib
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_resource_diagnostics_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package
discovery = types.ModuleType(PKG + ".discovery")
discovery.__path__ = [str(ROOT / "discovery")]
sys.modules[discovery.__name__] = discovery
m = importlib.import_module(PKG + ".discovery.resource_diagnostics")
guard = importlib.import_module(PKG + ".discovery.snmp_guard")


class ResourceTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_and_failed_tables_are_not_zero_measurements(self):
        async def walk(base):
            if base == m.WALKS["physical_sensors"]:
                return [(base + ".4.1", "99")], "timeout"
            return [], "empty"
        result = await m.collect_resource_diagnostics(
            AsyncMock(return_value=(None, "empty")), walk)
        self.assertEqual(result["result"], "no_readable_values")
        self.assertNotIn("value", result["memory_size_kib"])
        self.assertEqual(result["tables"]["physical_sensors"]["status"], "timeout")
        self.assertEqual(result["tables"]["physical_sensors"]["rows"], {})

    async def test_standard_raw_rows_and_zero(self):
        async def walk(base):
            if base == m.WALKS["processor_load"]:
                return [(base + ".2", "0"), (base + ".3", "17"),
                        (base + "1.4", "99")], "ok"
            if base == m.WALKS["physical_sensors"]:
                return [(base + ".1.8", "8"), (base + ".4.8", "42")], "ok"
            return [], "empty"
        result = await m.collect_resource_diagnostics(
            AsyncMock(return_value=(8192, "ok")), walk)
        self.assertEqual(result["result"], "ok")
        self.assertEqual(result["memory_size_kib"]["value"], 8192)
        self.assertEqual(result["tables"]["processor_load"]["rows"], {"2": "0", "3": "17"})
        self.assertEqual(result["tables"]["physical_sensors"]["rows"], {"1.8": "8", "4.8": "42"})

    async def test_duplicate_rows_are_ambiguous(self):
        async def walk(base):
            return [(base + ".1", "0"), (base + ".1", "5")], "ok"
        result = await m.collect_resource_diagnostics(
            AsyncMock(return_value=(-1, "ok")), walk)
        self.assertEqual(result["result"], "no_readable_values")
        self.assertEqual(result["memory_size_kib"]["status"], "invalid_value")
        self.assertTrue(all(t["status"] == "ambiguous" for t in result["tables"].values()))

    async def test_invalid_target_does_not_schedule(self):
        with patch.object(guard, "async_guarded_snmp", new_callable=AsyncMock) as submit:
            self.assertEqual(await m.async_resource_diagnostics({}, None, "invalid"),
                             {"result": "invalid_entry"})
            submit.assert_not_awaited()

    async def test_manual_guard_and_deferred(self):
        mac = "00:11:22:33:44:55"
        ip = "192.168.178.52"
        settings = {"enabled": True}
        host = {"mac": mac, "ip_address": ip}
        coordinator = types.SimpleNamespace(
            data={mac: host}, last_update_success=True,
            entry=types.SimpleNamespace(options={"snmp_devices": {mac: settings}}))
        with patch.object(guard, "async_guarded_snmp", new_callable=AsyncMock) as submit:
            submit.return_value = {"result": "no_readable_values"}
            result = await m.async_resource_diagnostics({"entry": coordinator}, None, mac)
            self.assertEqual(result, {"mac": mac, "ip_address": ip, "result": "no_readable_values"})
            args, kwargs = submit.await_args
            self.assertEqual(args[:4], (coordinator, mac, host, settings))
            self.assertEqual(kwargs["timeout"], m.SCAN_TIMEOUT + 2)
            submit.side_effect = guard.SnmpDeferred
            self.assertEqual(await m.async_resource_diagnostics({"entry": coordinator}, None, mac),
                             {"result": "snmp_busy"})

    async def test_vendor_selection_requires_fresh_matching_oid(self):
        for value, status, expected in (
            (None, "timeout", "identity_unavailable"),
            ("1.3.6.1.4.1.118630.5", "ok", "no_matching_provider"),
            ("1.3.6.1.4.1.9.1", "ok", "no_matching_provider"),
            ("1.3.6.1.4.1.11863.invalid", "ok", "identity_unavailable"),
        ):
            scalar = AsyncMock(return_value=(value, status))
            walk = AsyncMock()
            result = await m.collect_vendor_diagnostics(scalar, walk)
            self.assertEqual(result["result"], expected)
            scalar.assert_awaited_once_with(m.SYS_OBJECT_ID)
            walk.assert_not_awaited()

    async def test_tplink_raw_temperature_and_indexed_percentages(self):
        vendor = m.resource_vendor_tplink

        async def scalar(oid):
            if oid == m.SYS_OBJECT_ID:
                return "1.3.6.1.4.1.11863.5.99999", "ok"
            self.assertEqual(oid, vendor.TEMPERATURE)
            return "unit1: 42", "ok"

        async def walk(base):
            if base == vendor.WALKS["cpu_5_seconds"]:
                return [(base + ".1", "0"), (base + ".2", "100"),
                        (base + ".3", "101"), (base + ".4", "-1"),
                        (base + ".5.2", "44")], "ok"
            return [], "empty"

        result = await m.collect_vendor_diagnostics(scalar, walk)
        self.assertEqual(result["provider"], "tplink")
        self.assertEqual(result["result"], "ok")
        cpu = result["tables"]["cpu_5_seconds"]
        self.assertEqual(cpu["values_percent"], {"1": 0, "2": 100})
        self.assertEqual(cpu["status"], "partial_invalid_values")
        self.assertEqual(result["temperature"]["raw_value"], "unit1: 42")
        self.assertNotIn("value_celsius", result["temperature"])

    async def test_vendor_duplicate_and_failed_rows_not_measurements(self):
        vendor = m.resource_vendor_tplink
        async def walk(base):
            if base == vendor.WALKS["cpu_5_minutes"]:
                return [(base + ".1", "1"), (base + ".1", "2")], "ok"
            return [(base + ".1", "1")], "timeout"
        result = await vendor.collect_resources(
            AsyncMock(return_value=(None, "empty")), walk)
        self.assertEqual(result["result"], "no_readable_values")
        self.assertEqual(result["tables"]["cpu_5_minutes"]["status"], "ambiguous")
        self.assertTrue(all(not t["values_percent"] for t in result["tables"].values()))

    async def test_invalid_profile_not_scheduled(self):
        with patch.object(guard, "async_guarded_snmp", new_callable=AsyncMock) as submit:
            self.assertEqual(await m.async_resource_diagnostics({}, None, "invalid", "unknown"),
                             {"result": "invalid_profile"})
            submit.assert_not_awaited()
