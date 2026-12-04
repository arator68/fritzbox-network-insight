"""WLAN entity lifetime must not depend on transient scan observations."""
import ast
import re
from collections.abc import Mapping
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
TREE = ast.parse((ROOT / "sensor.py").read_text())
spec = importlib.util.spec_from_file_location("wlan_lifecycle_metrics", ROOT / "wlan_metric_sensors.py")
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)
discovery_tree = ast.parse((ROOT / "discovery_result.py").read_text())
discovery_plan_node = next(node for node in discovery_tree.body
                           if getattr(node, "name", "") == "discovery_registry_plan")
discovery_ns = {"re": re, "Mapping": Mapping}
exec(compile(ast.Module(body=[discovery_plan_node], type_ignores=[]),
             "discovery_result.py", "exec"), discovery_ns)
DOMAIN = "fritzbox_network_insight"
MAC = "AA:BB:CC:DD:EE:FF"
VISIBLE = ("channel", "channel_width", "signal_strength", "mesh_channel_width",
           "rx_rate", "tx_rate", "mesh_signal_tx_raw")


def record(key, platform=DOMAIN, domain="sensor"):
    return SimpleNamespace(domain=domain, platform=platform, config_entry_id="entry",
                           unique_id="host_aabbccddeeff_wlan_" + key)


class Base:
    @classmethod
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return self.coordinator.last_update_success


class Sensor:
    pass


def is_wlan(host):
    return bool(host and host.get("interface_type") == "802.11")


def setup_fixture(records, host, rows, metadata=None):
    """Execute the actual platform setup and refresh callback with HA doubles."""
    coordinator = SimpleNamespace(
        data={MAC: host}, device_details={MAC: rows} if rows is not None else {},
        client=SimpleNamespace(router_metrics={}), mesh_topology={}, retired_macs=set(),
        refresh_diagnostics=SimpleNamespace(snapshot=lambda source: None),
        last_update_success=True,
    )
    # Simulate the coordinator publication, not recalculation by sensor getters.
    published = {}
    def publish():
        published.clear()
        for mac, row in coordinator.data.items():
            observations = coordinator.device_details.get(mac) or []
            selected = {key: value for key in metrics.WLAN_METRICS
                        if is_wlan(row) and row.get("active") is True
                        and (value := metrics.metric_observation(observations, key)) is not None}
            published[mac] = {"rows": observations, "metrics": selected,
                              "metadata": metadata or {}}
    coordinator.get_device_wlan_view = lambda mac: published.get(mac, {})
    publish()
    coordinator.async_add_listener = Mock(return_value=lambda: None)
    entry = SimpleNamespace(entry_id="entry", async_on_unload=Mock())
    registry = SimpleNamespace(async_remove=Mock())
    added = []
    def add(entities):
        added.extend(entities)
    def dummy(*args):
        return SimpleNamespace()
    ns = dict(
        DOMAIN=DOMAIN, er=SimpleNamespace(async_get=lambda hass: registry,
            async_entries_for_config_entry=lambda reg, eid: records),
        router_mac=lambda *args: None, prune_router_host_discovery=lambda *args: None,
        SOURCES=(), FIELDS={}, CONNECTION_FIELDS=("role", "type", "peer", "switch_port", "port_speed", "evidence"),
        VISIBLE_WLAN_METRICS=VISIBLE, WLAN_METRICS=metrics.WLAN_METRICS,
        existing_wlan_entities=metrics.existing_wlan_entities, metric_observation=metrics.metric_observation,
        discovery_registry_plan=discovery_ns["discovery_registry_plan"],
        wlan_details_attribute=lambda rows, interface: rows,
        connection_metadata=lambda *args: metadata or {},
        _is_wlan=is_wlan, _host_ip=lambda host: None, callback=lambda fn: fn,
        CoordinatorEntity=Base, SensorEntity=Sensor, DeviceInfo=dict, FritzBoxDataUpdateCoordinator=object,
        migrate_legacy_status_entity_id=lambda *args, **kwargs: None,
        migrate_legacy_device_entity_id=lambda *args, **kwargs: None,
        async_setup_switch_monitoring=lambda *args: None,
        async_start_router_monitoring=lambda *args: None,
    )
    for name in ("FritzBoxDeviceCountSensor", "FritzBoxTopologySensor", "FritzBoxFdbTopologySensor",
                 "FritzBoxCombinedTopologySensor", "ManualDiscoveryResultSensor", "DiscoveryTimestampSensor",
                 "FritzBoxHostStatusSensor", "FritzBoxDeviceConnectionSensor", "FritzBoxHostUpdateTimestampSensor"):
        ns[name] = dummy
    # Keep host discovery entities observable in the test while central sensors
    # retain the existing dummy behavior.
    def discovery_sensor(kind):
        def create(coordinator, entry, mac=None):
            if mac is None:
                return dummy()
            return SimpleNamespace(_attr_unique_id=f"host_{mac.replace(':', '').lower()}_{kind}")
        return create
    ns["ManualDiscoveryResultSensor"] = discovery_sensor("manual_discovery_result")
    ns["DiscoveryTimestampSensor"] = discovery_sensor("discovery_timestamp")
    names = {"async_setup_entry", "FritzBoxWlanMetricSensor", "FritzBoxWlanConnectionSensor"}
    nodes = [ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)]
    nodes.extend(node for node in TREE.body if getattr(node, "name", "") in names)
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), "sensor.py", "exec"), ns)
    import asyncio
    asyncio.run(ns["async_setup_entry"](SimpleNamespace(data={DOMAIN: {"entry": coordinator}}), entry, add))
    def refresh():
        publish()
        coordinator.async_add_listener.call_args.args[0]()
    def sensors():
        return {entity._attr_unique_id: entity for entity in added if hasattr(entity, "_attr_unique_id")}
    return coordinator, registry, added, refresh, sensors


class WlanLifecycleTests(unittest.TestCase):
    def test_discovery_migration_does_not_remove_wlan_or_recreate_retired_sensor(self):
        default_id = f"sensor.{DOMAIN}_aabbccddeeff_discovery_result"
        default = SimpleNamespace(domain="sensor", platform=DOMAIN, config_entry_id="entry",
                                  unique_id="host_aabbccddeeff_manual_discovery_result",
                                  entity_id=default_id, disabled_by=None)
        custom = SimpleNamespace(domain="sensor", platform=DOMAIN, config_entry_id="entry",
                                 unique_id="host_aabbccddeeff_discovery_timestamp",
                                 entity_id="sensor.custom_discovery_timestamp", disabled_by=None)
        c, registry, added, refresh, sensors = setup_fixture(
            [default, custom, record("channel_width")],
            {"active": True, "interface_type": "802.11"}, [])
        registry.async_remove.assert_called_once_with(default_id)
        self.assertEqual(set(sensors()), {"host_aabbccddeeff_discovery_timestamp",
                                          "host_aabbccddeeff_wlan_channel_width"})
        c.data["00:11:22:33:44:55"] = {"active": True, "interface_type": "802.11"}
        refresh()
        self.assertEqual(set(sensors()), {"host_aabbccddeeff_discovery_timestamp",
                                          "host_aabbccddeeff_wlan_channel_width"})
        registry.async_remove.assert_called_once_with(default_id)

    def test_existing_registry_ids_only_supported_own_sensors(self):
        records = [record("channel_width"), record("connection_band"), record("mesh_channel"),
                   record("tx_rate", platform="other"), record("rx_rate", domain="button")]
        self.assertEqual(metrics.existing_wlan_entities(records, DOMAIN, VISIBLE),
                         ({(MAC, "channel_width")}, {(MAC, "band")}))

    def test_reload_without_measurement_then_recovery_no_duplicate(self):
        records = [record("channel_width"), record("mesh_channel_width")]
        c, registry, added, refresh, sensors = setup_fixture(
            records, {"active": True, "interface_type": "802.11"}, [])
        width = sensors()["host_aabbccddeeff_wlan_channel_width"]
        mesh = sensors()["host_aabbccddeeff_wlan_mesh_channel_width"]
        self.assertTrue(width.available)
        self.assertIsNone(width.native_value)
        self.assertEqual(width.extra_state_attributes, {})
        registry.async_remove.assert_not_called()
        c.device_details[MAC] = [
            {"field": "wifi_channel_width", "value": 80, "measurement_scope": "tr064_wlan_device"},
            {"field": "mesh_radio_channel_width", "value": 160, "measurement_scope": "mesh_radio_channel"},
        ]
        refresh()
        self.assertEqual(width.native_value, 80)
        self.assertEqual(mesh.native_value, 160)
        self.assertEqual(sum(getattr(e, "_attr_unique_id", None) == width._attr_unique_id for e in added), 1)
        c.device_details[MAC] = []
        refresh()
        self.assertIsNone(width.native_value)
        self.assertTrue(width.available)
        c.last_update_success = False
        self.assertFalse(width.available)
        registry.async_remove.assert_not_called()

    def test_offline_or_unknown_interface_restore_existing_only(self):
        for host in ({"active": False, "interface_type": "802.11"},
                     {"active": True, "interface_type": None}):
            with self.subTest(host=host):
                c, registry, added, refresh, sensors = setup_fixture(
                    [record("rx_rate"), record("connection_peer")], host, None)
                self.assertEqual(set(sensors()), {"host_aabbccddeeff_wlan_rx_rate",
                                                  "host_aabbccddeeff_wlan_connection_peer"})
                for sensor in sensors().values():
                    self.assertTrue(sensor.available)
                    self.assertIsNone(sensor.native_value)
                registry.async_remove.assert_not_called()

    def test_new_sensor_requires_first_real_observation(self):
        c, registry, added, refresh, sensors = setup_fixture(
            [], {"active": True, "interface_type": "802.11"}, [])
        self.assertEqual(sensors(), {})
        c.device_details[MAC] = [{"field": "wifi_channel_width", "value": 80,
                                  "measurement_scope": "tr064_wlan_device"}]
        refresh()
        self.assertEqual(set(sensors()), {"host_aabbccddeeff_wlan_channel_width"})
        c.device_details[MAC] = []
        refresh()
        self.assertIsNone(sensors()["host_aabbccddeeff_wlan_channel_width"].native_value)
        registry.async_remove.assert_not_called()

    def test_retired_identity_not_restored_on_reappearance_without_observation(self):
        c, registry, added, refresh, sensors = setup_fixture(
            [record("channel_width")], {"active": True, "interface_type": "802.11"}, [])
        c.retired_macs.add(MAC)
        c.data.clear()
        refresh()
        c.retired_macs.clear()
        added.clear()  # Home Assistant removes the retired device's entities.
        c.data[MAC] = {"active": True, "interface_type": "802.11"}
        refresh()
        self.assertEqual(sensors(), {})
