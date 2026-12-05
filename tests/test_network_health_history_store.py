"""Entry history storage writes only on transitions and flushes on unload."""
import importlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"


class HistoryStoreTests(unittest.IsolatedAsyncioTestCase):
    async def test_store_restart_and_transition_writes(self):
        package = types.ModuleType("_health_store_test")
        package.__path__ = [str(ROOT)]
        storage = types.ModuleType("homeassistant.helpers.storage")
        store = Mock()
        store.async_load = AsyncMock(return_value=None)
        store.async_save = AsyncMock()
        storage.Store = Mock(return_value=store)
        with patch.dict(sys.modules, {package.__name__: package,
                                      "homeassistant.helpers.storage": storage}):
            module = importlib.import_module(package.__name__ + ".network_health_history_store")
            history = importlib.import_module(package.__name__ + ".network_health_history")
            h = module.HealthHistoryStore(None, "entry")
            storage.Store.assert_called_once_with(None, 1, "fritzbox_network_insight.health_history.entry", atomic_writes=True)
            await h.async_load()
            now = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
            warning = history.collect_observations({"router": {"result": "failed"}}, {})
            normal = history.collect_observations({"router": {"result": "success"}}, {})
            self.assertEqual(h.observe(normal, now)["total"], 0)
            store.async_delay_save.assert_not_called()
            self.assertEqual(h.observe(warning, now)["active"], 1)
            store.async_delay_save.assert_called_once()
            h.observe(warning, now + timedelta(seconds=60))
            store.async_delay_save.assert_called_once()
            await h.async_flush()
            store.async_save.assert_awaited_once()
            saved = store.async_save.call_args.args[0]
            store.async_load.return_value = saved
            restored = module.HealthHistoryStore(None, "entry")
            await restored.async_load()
            self.assertEqual(restored.history.snapshot()["unconfirmed"], 1)
            result = restored.observe(normal, now + timedelta(seconds=120))
            self.assertEqual(result["resolved"], 1)
            self.assertTrue(result["items"][0]["gap"])
            self.assertNotIn("duration_seconds", result["items"][0])
            store.async_load.side_effect = OSError("unreadable")
            failed = module.HealthHistoryStore(None, "entry")
            with self.assertLogs(module._LOGGER, level="ERROR"):
                await failed.async_load()
            writes = store.async_delay_save.call_count
            self.assertFalse(failed.observe(warning, now)["persistent"])
            self.assertEqual(store.async_delay_save.call_count, writes)


    async def test_clear_persists_only_resolved_episodes_and_survives_restart(self):
        package = types.ModuleType("_health_clear_store_test")
        package.__path__ = [str(ROOT)]
        storage = types.ModuleType("homeassistant.helpers.storage")
        store = Mock()
        store.async_load = AsyncMock(return_value=None)
        store.async_save = AsyncMock()
        storage.Store = Mock(return_value=store)
        with patch.dict(sys.modules, {package.__name__: package,
                                      "homeassistant.helpers.storage": storage}):
            module = importlib.import_module(package.__name__ + ".network_health_history_store")
            history = importlib.import_module(package.__name__ + ".network_health_history")
            h = module.HealthHistoryStore(None, "entry")
            now = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
            warning = history.collect_observations({"router": {"result": "failed"}}, {})
            normal = history.collect_observations({"router": {"result": "success"}}, {})
            h.observe(warning, now)
            h.observe(normal, now + timedelta(seconds=60))
            warning2 = history.collect_observations({
                "host_scan_ok": True, "components": {"items": [{"mac": "A", "online": False}]}}, {})
            h.observe(warning2, now + timedelta(seconds=120))
            h.observe({}, now + timedelta(seconds=180))
            h.observe(warning, now + timedelta(seconds=240))
            self.assertEqual(h.snapshot()["total"], 3)
            self.assertEqual(h.snapshot()["active"], 1)
            self.assertEqual(h.snapshot()["unconfirmed"], 1)
            # Failure must retain history so the admin can retry.
            store.async_save.side_effect = OSError("disk unavailable")
            with self.assertRaises(OSError):
                await h.async_clear_resolved()
            self.assertEqual(h.snapshot()["resolved"], 1)
            # HA Store can swallow a write error; read-back must still fail.
            store.async_save.side_effect = None
            with self.assertRaises(OSError):
                await h.async_clear_resolved()
            self.assertEqual(h.snapshot()["resolved"], 1)
            store.async_load.side_effect = lambda: store.async_save.call_args.args[0]
            self.assertEqual(await h.async_clear_resolved(), 1)
            self.assertEqual(h.snapshot()["total"], 2)
            self.assertEqual(h.snapshot()["resolved"], 0)
            saved = store.async_save.call_args.args[0]
            store.async_load.side_effect = None
            store.async_load.return_value = saved
            restored = module.HealthHistoryStore(None, "entry")
            await restored.async_load()
            self.assertEqual(restored.snapshot()["total"], 2)
            self.assertEqual(restored.snapshot()["resolved"], 0)
            restored.persistent = False
            with self.assertRaises(RuntimeError):
                await restored.async_clear_resolved()
            self.assertEqual(restored.snapshot()["total"], 2)
