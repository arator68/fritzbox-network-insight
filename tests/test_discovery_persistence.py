import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"

def method(file, cls, name):
    tree = ast.parse((ROOT / file).read_text())
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    fn = next(n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    fn.decorator_list = []
    ns = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), "<method>", "exec"), ns)
    return ns[name]

class DiscoveryPersistenceTests(unittest.IsolatedAsyncioTestCase):
    async def test_round_trip(self):
        save = method("coordinator.py", "FritzBoxDataUpdateCoordinator", "async_save_discovery_summary")
        load = method("coordinator.py", "FritzBoxDataUpdateCoordinator", "async_load_discovery_summaries")
        store = SimpleNamespace(async_save=AsyncMock(), async_load=AsyncMock())
        c = SimpleNamespace(discovery_summary_store=store, discovery_summaries={}, _discovery_summary_lock=asyncio.Lock())
        mac = "00:11:22:33:44:55"
        record = {"status":"responded", "last_run":"2026-11-29T08:00:00+00:00", "protocols":["snmp"], "password":"secret"}
        await save(c, mac, record, "automatic")
        await save(c, None, record, "manual")
        saved = store.async_save.await_args.args[0]
        self.assertNotIn("password", saved[mac])
        store.async_load.return_value = saved
        c.discovery_summaries = {}
        await load(c)
        self.assertEqual(c.discovery_summaries[mac]["discovery_mode"], "automatic")
        self.assertEqual(c.discovery_summaries[None]["discovery_mode"], "manual")
        result = method("discovery_result.py", "ManualDiscoveryResultSensor", "_result")
        c.discovery_results = {}
        sensor = SimpleNamespace(coordinator=c, _mac=mac)
        self.assertEqual(result(sensor)["status"], "responded")
        self.assertEqual(result(sensor)["last_run"], record["last_run"])
