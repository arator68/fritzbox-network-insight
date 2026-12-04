"""FDB logbook messages are optional, localised and use registered entity IDs."""
import importlib.util
import sys
import types
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
PKG = "_fdb_activity_test"
pkg = types.ModuleType(PKG)
pkg.__path__ = [str(ROOT)]
const = types.ModuleType(PKG + ".const")
const.DOMAIN = "fritzbox_network_insight"
ha = types.ModuleType("homeassistant")
helpers = types.ModuleType("homeassistant.helpers")
registry = types.ModuleType("homeassistant.helpers.entity_registry")
registry.async_get = Mock()
helpers.entity_registry = registry
ha.helpers = helpers
spec = importlib.util.spec_from_file_location(PKG + ".fdb_activity", ROOT / "fdb_activity.py")
module = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {PKG: pkg, PKG + ".const": const,
                              "homeassistant": ha, "homeassistant.helpers": helpers,
                              "homeassistant.helpers.entity_registry": registry}):
    spec.loader.exec_module(module)

MAC = "00:11:22:33:44:55"
HOST = {"name": "Switch"}
DETAILS = {"fdb_entry_count": "62", "fdb_source": "q_bridge_mib_vlan_fdb"}


class FdbActivityTests(IsolatedAsyncioTestCase):
    def setUp(self):
        self.registry = Mock()
        self.registry.async_get_entity_id.return_value = "sensor.custom_renamed_fdb"
        self.registry_get = patch.object(module.er, "async_get", return_value=self.registry)
        self.registry_get.start()
        self.addCleanup(self.registry_get.stop)
        self.services = types.SimpleNamespace(has_service=Mock(return_value=True), async_call=AsyncMock())
        self.c = types.SimpleNamespace(
            hass=types.SimpleNamespace(services=self.services, config=types.SimpleNamespace(language="de")),
            entry=types.SimpleNamespace(entry_id="entry"))
        self.adapter = types.SimpleNamespace(scan_diagnostics={MAC: {"worker_seconds": 3.42}})

    def collect(self, rows, result="success", *, mode="periodic", reason=None, worker_completed=True,
                mac=MAC, host=HOST, details=DETAILS):
        module.collect_fdb_activity(rows, mac, host, self.adapter, mode, result, details,
                                    reason=reason, worker_completed=worker_completed)

    async def test_success_uses_registry_id_and_measured_worker_duration(self):
        rows = []
        self.collect(rows)
        await module.async_log_fdb_cycle(self.c, rows)
        self.registry.async_get_entity_id.assert_called_once_with("sensor", const.DOMAIN, "entry_refresh_fdb")
        self.services.async_call.assert_awaited_once_with("logbook", "log", {
            "name": "FDB-Aktualisierung",
            "message": "1/1 erfolgreich — Switch (regelmäßig): erfolgreich | FDB-Einträge: 62 | Quelle: q_bridge_mib_vlan_fdb | SNMP-Gesamtdauer: 3,420 s",
            "entity_id": "sensor.custom_renamed_fdb",
        }, blocking=False)

    async def test_mixed_cycle_logs_once_and_next_cycle_is_independent(self):
        rows = []
        self.collect(rows)
        self.collect(rows, "failed", reason="timeout", worker_completed=False,
                     mac="AA:BB:CC:DD:EE:FF", host={"name": "Other switch"})
        self.services.async_call.assert_not_awaited()
        await module.async_log_fdb_cycle(self.c, rows)
        self.services.async_call.assert_awaited_once()
        message = self.services.async_call.await_args.args[2]["message"]
        self.assertIn("1/2 erfolgreich", message)
        self.assertIn("Switch (regelmäßig): erfolgreich", message)
        self.assertIn("Other switch (regelmäßig): fehlgeschlagen | Grund: Zeitüberschreitung", message)
        self.assertEqual(message.count("FDB-Einträge:"), 1)
        self.assertEqual(message.count("SNMP-Gesamtdauer:"), 1)
        next_rows = []
        self.collect(next_rows, "failed", mode="event", reason="timeout", worker_completed=False)
        await module.async_log_fdb_cycle(self.c, next_rows)
        self.assertEqual(self.services.async_call.await_count, 2)
        self.assertEqual(self.services.async_call.await_args.args[2]["message"],
                         "0/1 erfolgreich — Switch (ereignisgesteuert): fehlgeschlagen | Grund: Zeitüberschreitung")

    async def test_failed_attempt_does_not_report_old_count_or_duration(self):
        self.c.hass.config.language = "en"
        rows = []
        self.collect(rows, "failed", mode="event", reason="timeout", worker_completed=False)
        await module.async_log_fdb_cycle(self.c, rows)
        self.assertEqual(self.services.async_call.await_args.args[2]["message"],
                         "0/1 successful — Switch (event-driven): failed | reason: timeout")

    async def test_collect_copies_fields_and_no_queue_for_empty_cycle(self):
        rows = []
        details = dict(DETAILS)
        host = dict(HOST)
        self.collect(rows, host=host, details=details)
        details["fdb_entry_count"] = "999"
        host["name"] = "Changed"
        await module.async_log_fdb_cycle(self.c, [])
        self.services.async_call.assert_not_awaited()
        await module.async_log_fdb_cycle(self.c, rows)
        message = self.services.async_call.await_args.args[2]["message"]
        self.assertIn("FDB-Einträge: 62", message)
        self.assertNotIn("Changed", message)

    async def test_optional_service_and_missing_entity_are_no_ops(self):
        rows = []
        self.collect(rows)
        self.services.has_service.return_value = False
        await module.async_log_fdb_cycle(self.c, rows)
        self.registry.async_get_entity_id.assert_not_called()
        self.services.has_service.return_value = True
        self.registry.async_get_entity_id.return_value = None
        await module.async_log_fdb_cycle(self.c, rows)
        self.services.async_call.assert_not_awaited()

    async def test_logbook_failure_never_breaks_network_refresh(self):
        self.services.async_call.side_effect = RuntimeError("unavailable")
        rows = []
        self.collect(rows, "failed", mode="event", reason="worker_exception")
        await module.async_log_fdb_cycle(self.c, rows)
        self.services.async_call.assert_awaited_once()

    async def test_session_mode_is_observed_not_inferred(self):
        rows = []
        self.adapter.scan_diagnostics[MAC]["mode"] = "joint"
        self.collect(rows)
        self.adapter.scan_diagnostics[MAC]["mode"] = "topology"
        self.collect(rows)
        await module.async_log_fdb_cycle(self.c, rows)
        message = self.services.async_call.await_args.args[2]["message"]
        self.assertIn("SNMP-Sitzung: mit Monitoring", message)
        self.assertIn("SNMP-Sitzung: ohne Monitoring", message)
        rows = []
        self.collect(rows, "failed", worker_completed=False)
        await module.async_log_fdb_cycle(self.c, rows)
        self.assertNotIn("SNMP-Sitzung:", self.services.async_call.await_args.args[2]["message"])

    async def test_missing_measurements_are_not_invented(self):
        _, message = module.activity_message("en", MAC, {}, "periodic", "success", {})
        self.assertEqual(message, f"{MAC} (periodic): successful")
