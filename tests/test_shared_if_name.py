"""A single fresh ifName walk is shared only inside one SNMP scan."""
import asyncio
import importlib.util
import sys
import types
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight" / "discovery"


PKG = "shared_if_name_test"
package = types.ModuleType(PKG)
package.__path__ = [str(ROOT)]
sys.modules[PKG] = package


def load(name):
    spec = importlib.util.spec_from_file_location(PKG + "." + name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ports = load("port_telemetry")
fdb = load("fdb")


class SharedIfNameTests(unittest.IsolatedAsyncioTestCase):
    async def run_scan(self, shared_failure=False):
        calls = []
        suffix = "1.144.9.208.121.5.67"
        columns = {
            ports.IF_NAME: [("49158", "port6")],
            ports.IF_HIGH_SPEED: [("49158", "1000")],
            ports.IF_SPEED: [("49158", "1000000000")],
            ports.IF_OPER_STATUS: [("49158", "1")],
            fdb.Q_FDB_PORT: [(suffix, "6")],
            fdb.Q_FDB_STATUS: [(suffix, "3")],
            fdb.BRIDGE_PORT_IFINDEX: [("6", "49158")],
        }

        async def walk(engine, user, target, context, base, **kwargs):
            calls.append(base)
            if shared_failure and base == ports.IF_NAME and calls.count(base) == 1:
                yield "error", None, None, []
                return
            yield None, None, None, [(base + "." + index, value)
                                     for index, value in columns.get(base, [])]

        api = types.ModuleType("pysnmp.hlapi.v3arch.asyncio")
        api.ContextData = lambda: None
        api.ObjectIdentity = lambda value: value
        api.ObjectType = lambda value: value
        api.walk_cmd = walk
        with patch.dict(sys.modules, {"pysnmp.hlapi.v3arch.asyncio": api}):
            shared = asyncio.create_task(ports.async_read_if_names(None, None, None))
            forwarding, telemetry = await asyncio.gather(
                fdb.async_read_fdb(None, None, None, shared_names=shared),
                ports.async_read_port_telemetry(None, None, None, shared_names=shared))
        return calls, forwarding, telemetry

    async def test_complete_walk_is_shared(self):
        calls, forwarding, telemetry = await self.run_scan()
        self.assertEqual(calls.count(ports.IF_NAME), 1)
        self.assertEqual(forwarding["entries"][0]["interface_name"], "port6")
        self.assertEqual(telemetry["ports"][0]["interface_name"], "port6")
        self.assertEqual(telemetry["ports"][0]["oper_status"], "up")
        self.assertEqual(telemetry["ports"][0]["reported_speed_mbps"], 1000)

    async def test_failed_shared_walk_does_not_invent_fdb_name(self):
        calls, forwarding, telemetry = await self.run_scan(shared_failure=True)
        self.assertEqual(calls.count(ports.IF_NAME), 2)
        self.assertFalse(any(row.get("interface_name") == "port6"
                             for row in forwarding["entries"]))
        self.assertEqual(telemetry["ports"][0]["interface_name"], "port6")

    async def test_separate_scans_never_reuse_previous_names(self):
        for _ in range(2):
            calls, _, _ = await self.run_scan()
            self.assertEqual(calls.count(ports.IF_NAME), 1)
