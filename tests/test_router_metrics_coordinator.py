"""Router metric reads and publication must not wait on host presence."""
import ast
import asyncio
import importlib.util
from time import monotonic
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
SPEC = importlib.util.spec_from_file_location("router_error_history", ROOT / "router_error_history.py")
HISTORY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HISTORY)
def load_module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


THROUGHPUT = load_module("router_throughput_history")
VIEWS = load_module("router_monitor_view")
TREE = ast.parse((ROOT / "router_metrics_coordinator.py").read_text())


FritzAuthorizationError = type("FritzAuthorizationError", (Exception,), {})
FritzSecurityError = type("FritzSecurityError", (Exception,), {})
ConfigEntryAuthFailed = type("ConfigEntryAuthFailed", (Exception,), {})


class RouterMetricCoordinatorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        cls = next(n for n in TREE.body if isinstance(n, ast.ClassDef))
        fn = next(n for n in cls.body if isinstance(n, ast.AsyncFunctionDef)
                  and n.name == "_async_update_data")
        ns = {"asyncio": asyncio, "_LOGGER": Mock(), "datetime": datetime, "timezone": timezone,
              "FritzAuthorizationError": FritzAuthorizationError,
              "FritzSecurityError": FritzSecurityError,
              "ConfigEntryAuthFailed": ConfigEntryAuthFailed, "monotonic": monotonic,
              "throughput_mbps": VIEWS.throughput_mbps}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<metrics>", "exec"), ns)
        self.update = ns[fn.name]
        self.client = SimpleNamespace(get_router_metrics=Mock(), router_metrics={"uptime": 1})
        self.diagnostics = Mock()
        self.parent = SimpleNamespace(client=self.client, _optional_slots=asyncio.Semaphore(2),
                                      refresh_diagnostics=self.diagnostics)
        self.coordinator = SimpleNamespace(parent=self.parent,
            _dsl_error_history=HISTORY.RouterErrorHistory(max_gap_seconds=150), dsl_error_activity={},
            _throughput_history=THROUGHPUT.RouterThroughputHistory(max_gap_seconds=150), throughput_history={},
            hass=SimpleNamespace(async_add_executor_job=AsyncMock(return_value={"uptime": 2})))

    async def test_rejected_credentials_request_reauth(self):
        for error_type in (FritzAuthorizationError, FritzSecurityError):
            with self.subTest(error=error_type):
                error = error_type("rejected")
                self.client.router_metrics = {"uptime": 1}
                self.coordinator.wan_status_observed_at = datetime.now(timezone.utc)
                self.coordinator.wan_rates_observed_at = datetime.now(timezone.utc)
                self.coordinator.hass.async_add_executor_job.side_effect = error
                with self.assertRaises(ConfigEntryAuthFailed) as ctx:
                    await self.update(self.coordinator)
                self.assertIs(ctx.exception.__cause__, error)
                self.assertEqual(self.client.router_metrics, {})
                self.assertIsNone(self.coordinator.observed_at)
                self.assertIsNone(self.coordinator.wan_status_observed_at)
                self.assertIsNone(self.coordinator.wan_rates_observed_at)
                self.diagnostics.optional_finish.assert_called_with("router_metrics", "failed")

    async def test_publish_only_current_observations(self):
        self.assertEqual(await self.update(self.coordinator), {"uptime": 2})
        self.assertEqual(self.client.router_metrics, {"uptime": 2})
        self.assertIsNotNone(self.coordinator.observed_at)
        self.coordinator.hass.async_add_executor_job.assert_awaited_once_with(self.client.get_router_metrics)
        self.diagnostics.optional_finish.assert_called_once_with("router_metrics", "completed")

    async def test_failed_or_empty_reads_clear_old_measurements(self):
        self.coordinator.hass.async_add_executor_job.side_effect = OSError("timeout")
        self.assertEqual(await self.update(self.coordinator), {})
        self.assertEqual(self.client.router_metrics, {})
        self.assertIsNone(self.coordinator.observed_at)
        self.diagnostics.optional_finish.assert_called_with("router_metrics", "failed")
        self.coordinator.hass.async_add_executor_job.side_effect = None
        self.coordinator.hass.async_add_executor_job.return_value = {}
        self.assertEqual(await self.update(self.coordinator), {})
        self.assertIsNone(self.coordinator.observed_at)
        self.diagnostics.optional_finish.assert_called_with("router_metrics", "no_observations")

    async def test_wan_observation_time_cleared_on_missing_status(self):
        self.coordinator.hass.async_add_executor_job.return_value = {"wan_connection_status": "connected"}
        await self.update(self.coordinator)
        self.assertIsNotNone(self.coordinator.wan_status_observed_at)
        self.coordinator.hass.async_add_executor_job.return_value = {"uptime": 2}
        await self.update(self.coordinator)
        self.assertIsNone(self.coordinator.wan_status_observed_at)

    async def test_wan_rate_observation_clears_on_missing_or_failed_read(self):
        self.coordinator.hass.async_add_executor_job.return_value = {"download_rate": 0}
        await self.update(self.coordinator)
        self.assertIsNotNone(self.coordinator.wan_rates_observed_at)
        self.coordinator.hass.async_add_executor_job.return_value = {"uptime": 2}
        await self.update(self.coordinator)
        self.assertIsNone(self.coordinator.wan_rates_observed_at)
        self.coordinator.hass.async_add_executor_job.return_value = {"upload_rate": 1000}
        await self.update(self.coordinator)
        self.assertIsNotNone(self.coordinator.wan_rates_observed_at)
        self.coordinator.hass.async_add_executor_job.side_effect = OSError("timeout")
        await self.update(self.coordinator)
        self.assertIsNone(self.coordinator.wan_rates_observed_at)

    async def test_error_activity_follows_observations_and_failed_reads(self):
        history = self.coordinator._dsl_error_history
        history.observe({"wan_access_type": "DSL", "dsl_status": "Up",
                         "dsl_crc_errors": 5}, monotonic() - 60)
        self.coordinator.hass.async_add_executor_job.return_value = {
            "wan_access_type": "DSL", "dsl_status": "Up", "dsl_crc_errors": 8}
        await self.update(self.coordinator)
        self.assertEqual(self.coordinator.dsl_error_activity["crc_local"]["window_count"], 3)
        self.assertNotIn("dsl_error_activity", self.client.router_metrics)
        self.coordinator.hass.async_add_executor_job.side_effect = OSError("timeout")
        await self.update(self.coordinator)
        self.assertEqual(self.coordinator.dsl_error_activity, {})

    async def test_throughput_history_uses_existing_reads_and_breaks_failed_sample(self):
        reader = self.coordinator.hass.async_add_executor_job
        reader.return_value = {"download_rate": 1250000, "upload_rate": 0}
        await self.update(self.coordinator)
        history = self.coordinator.throughput_history
        self.assertEqual(history["segments"]["download"][0][0]["mbps"], 10)
        self.assertEqual(history["segments"]["upload"][0][0]["mbps"], 0)
        self.assertNotIn("throughput_history", self.client.router_metrics)
        reader.side_effect = OSError("timeout")
        await self.update(self.coordinator)
        self.assertEqual(self.coordinator.throughput_history, {})
        reader.side_effect = None
        reader.return_value = {"download_rate": 250000}
        await self.update(self.coordinator)
        segments = self.coordinator.throughput_history["segments"]
        self.assertEqual(len(segments["download"]), 2)
        self.assertEqual(segments["download"][1][0]["mbps"], 2)
        self.assertEqual(len(segments["upload"]), 1)
        self.assertEqual(reader.await_count, 3)

    async def test_cancellation_does_not_publish(self):
        self.coordinator.hass.async_add_executor_job.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await self.update(self.coordinator)
        self.assertEqual(self.client.router_metrics, {"uptime": 1})
        self.diagnostics.optional_finish.assert_called_once_with("router_metrics", "cancelled")

    def test_initial_refresh_is_entry_owned_and_nonblocking(self):
        fn = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                  and n.name == "async_start_router_monitoring")
        ns = {"DOMAIN": "test"}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<setup>", "exec"), ns)
        entry = SimpleNamespace(async_on_unload=Mock(), async_create_background_task=Mock())
        c = SimpleNamespace(async_add_listener=Mock(return_value="remove"),
                            async_request_refresh=Mock(return_value="refresh"))
        listener = Mock()
        ns[fn.name](None, entry, SimpleNamespace(router_monitoring=c), listener)
        c.async_add_listener.assert_called_once_with(listener)
        entry.async_on_unload.assert_called_once_with("remove")
        entry.async_create_background_task.assert_called_once_with(
            None, "refresh", "test_router_metrics_initial", eager_start=False)
