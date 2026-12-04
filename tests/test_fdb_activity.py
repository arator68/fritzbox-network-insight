"""FDB logbook messages are optional, localised and use registered entity IDs."""
import ast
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
core = types.ModuleType("homeassistant.core")
core.Context = type("Context", (), {})
helpers = types.ModuleType("homeassistant.helpers")
registry = types.ModuleType("homeassistant.helpers.entity_registry")
registry.async_get = Mock()
helpers.entity_registry = registry
ha.helpers = helpers
spec = importlib.util.spec_from_file_location(PKG + ".fdb_activity", ROOT / "fdb_activity.py")
module = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {PKG: pkg, PKG + ".const": const,
                              "homeassistant": ha, "homeassistant.core": core, "homeassistant.helpers": helpers,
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

    async def test_success_uses_registry_id_and_measured_worker_duration(self):
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        self.registry.async_get_entity_id.assert_called_once_with("sensor", const.DOMAIN, "entry_refresh_fdb")
        self.services.async_call.assert_awaited_once_with("logbook", "log", {
            "name": "FDB-Aktualisierung",
            "message": "Switch (regelmäßig): erfolgreich | FDB-Einträge: 62 | Quelle: q_bridge_mib_vlan_fdb | SNMP-Gesamtdauer: 3,420 s",
            "entity_id": "sensor.custom_renamed_fdb",
        }, blocking=False, context=self.c._fdb_activity_context)

    async def test_attempts_share_context_until_next_sensor_publication(self):
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        first = self.services.async_call.await_args.kwargs["context"]
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "failed", {}, reason="timeout")
        self.assertIs(self.services.async_call.await_args.kwargs["context"], first)
        self.assertIs(module.take_fdb_activity_context(self.c), first)
        self.assertIsNone(module.take_fdb_activity_context(self.c))
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        self.assertIsNot(self.services.async_call.await_args.kwargs["context"], first)

    async def test_context_is_applied_only_at_normal_fdb_sensor_publication(self):
        tree = ast.parse((ROOT / "sensor.py").read_text())
        cls = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                   and node.name == "FritzBoxRefreshTimestampSensor")
        class Base:
            @classmethod
            def __class_getitem__(cls, item):
                return cls
            def __init__(self, coordinator):
                self.coordinator = coordinator
                self.context = None
                self.written = []
            def async_set_context(self, context):
                self.context = context
            async def async_added_to_hass(self):
                pass
            def _handle_coordinator_update(self):
                self.written.append(self.context)
        namespace = {"CoordinatorEntity": Base, "SensorEntity": type("SensorEntity", (), {}),
                     "FritzBoxDataUpdateCoordinator": object,
                     "EntityCategory": types.SimpleNamespace(DIAGNOSTIC="diagnostic"),
                     "SensorDeviceClass": types.SimpleNamespace(TIMESTAMP="timestamp"),
                     "router_device_info": lambda *args: {},
                     "callback": lambda fn: fn, "Context": core.Context,
                     "take_fdb_activity_context": module.take_fdb_activity_context}
        exec(compile(ast.Module(body=[cls], type_ignores=[]), "<refresh sensor>", "exec"), namespace)
        sensor = namespace[cls.name](self.c, self.c.entry, "fdb")
        other = namespace[cls.name](self.c, self.c.entry, "snmp")
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        context = self.services.async_call.await_args.kwargs["context"]
        other._handle_coordinator_update()
        self.assertIsNone(other.written[-1])
        sensor._handle_coordinator_update()
        self.assertIs(sensor.written[-1], context)
        self.assertIsNone(self.c._fdb_activity_context)
        sensor._handle_coordinator_update()
        self.assertIsNot(sensor.written[-1], context)
        self.assertEqual(len(sensor.written), 2)
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "event", "failed", {}, reason="timeout")
        pending = self.services.async_call.await_args.kwargs["context"]
        await sensor.async_added_to_hass()
        self.assertIs(sensor.context, pending)
        self.assertIsNone(self.c._fdb_activity_context)

    async def test_failed_attempt_does_not_report_old_count_or_duration(self):
        self.c.hass.config.language = "en"
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "event", "failed", DETAILS,
                                            reason="timeout", worker_completed=False)
        self.assertEqual(self.services.async_call.await_args.args[2]["message"],
                         "Switch (event-driven): failed | reason: timeout")

    async def test_optional_service_and_missing_entity_are_no_ops(self):
        self.services.has_service.return_value = False
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        self.registry.async_get_entity_id.assert_not_called()
        self.services.has_service.return_value = True
        self.registry.async_get_entity_id.return_value = None
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "periodic", "success", DETAILS)
        self.services.async_call.assert_not_awaited()

    async def test_logbook_failure_never_breaks_network_refresh(self):
        self.services.async_call.side_effect = RuntimeError("unavailable")
        await module.async_log_fdb_activity(self.c, MAC, HOST, self.adapter, "event", "failed", {},
                                            reason="worker_exception")
        self.services.async_call.assert_awaited_once()

    async def test_missing_measurements_are_not_invented(self):
        _, message = module.activity_message("en", MAC, {}, "periodic", "success", {})
        self.assertEqual(message, f"{MAC} (periodic): successful")
