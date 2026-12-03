"""LLDP success, empty, failed and bounded walks have distinct outcomes."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/discovery/lldp.py"
spec = importlib.util.spec_from_file_location("lldp_status_under_test", PATH)
lldp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lldp)


class LldpStatusTests(unittest.IsolatedAsyncioTestCase):
    async def read(self, case):
        module = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        module.ContextData = lambda: None
        module.ObjectIdentity = lambda value: value
        module.ObjectType = lambda value: value

        async def walk_cmd(engine, user, target, context, obj, **kwargs):
            if obj == lldp.LOCAL_PORT_ID:
                if case == "local_error":
                    yield ("error", None, None, [])
                    return
                yield (None, None, None, [(obj + ".16", "gigabitEthernet 1/0/16")])
                return
            if case == "remote_error":
                yield ("error", None, None, [])
                return
            if case == "timeout":
                await asyncio.sleep(1)
                return
            if case == "empty":
                return
            if case == "row_limit":
                yield (None, None, None, [(obj + ".9.1.16." + str(i), "name")
                                           for i in range(lldp.MAX_ROWS)])
                return
            if case == "neighbor_limit":
                yield (None, None, None, [(obj + "." + str(column) + ".1.16." + str(i), value)
                                           for i in range(lldp.MAX_NEIGHBORS + 1)
                                           for column, value in ((4, "4"), (5, "02:00:00:00:00:02"))])
                return
            rows = [(obj + ".4.1.16.1", "4"),
                    (obj + ".5.1.16.1", "02:00:00:00:00:02"),
                    (obj + ".7.1.16.1", "eth0")]
            if case == "missing_chassis":
                rows = rows[:1]
            yield (None, None, None, rows)

        module.walk_cmd = walk_cmd
        diagnostics = {}
        with patch.dict(sys.modules, {"pysnmp": types.ModuleType("pysnmp"),
                                      "pysnmp.hlapi": types.ModuleType("pysnmp.hlapi"),
                                      "pysnmp.hlapi.v3arch": types.ModuleType("pysnmp.hlapi.v3arch"),
                                      "pysnmp.hlapi.v3arch.asyncio": module}), patch.object(lldp, "WALK_TIMEOUT", 0.05):
            neighbors = await lldp.async_read_lldp(None, None, None, diagnostics)
        return neighbors, diagnostics

    async def test_successful_empty_table(self):
        neighbors, diagnostics = await self.read("empty")
        self.assertEqual(neighbors, [])
        self.assertEqual(diagnostics["status"], "empty")

    async def test_port_16_is_preserved(self):
        neighbors, diagnostics = await self.read("neighbor")
        self.assertEqual(diagnostics["status"], "ok")
        self.assertEqual(neighbors[0]["local_port_number"], "16")
        self.assertEqual(neighbors[0]["local_port_id"], "gigabitEthernet 1/0/16")

    async def test_failed_walks_never_look_like_empty_success(self):
        for case, phase, status in (("local_error", "local_ports", "snmp_error"),
                                    ("remote_error", "remote", "snmp_error"),
                                    ("timeout", "remote", "timeout"),
                                    ("row_limit", "remote", "incomplete"),
                                    ("neighbor_limit", "remote", "incomplete"),
                                    ("missing_chassis", "remote", "incomplete")):
            with self.subTest(case=case):
                neighbors, diagnostics = await self.read(case)
                self.assertEqual(neighbors, [])
                self.assertEqual(diagnostics["status"], status)
                self.assertEqual(diagnostics["failed_phase"], phase)


if __name__ == "__main__":
    unittest.main()
