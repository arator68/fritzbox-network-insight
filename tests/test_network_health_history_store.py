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
            storage.Store.assert_called_once_with(None, 1, "fritzbox_network_insight.health_history.entry")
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
