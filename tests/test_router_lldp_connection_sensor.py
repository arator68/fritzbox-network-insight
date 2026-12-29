"""Regression checks for router LAN sensors with missing TR-064 interface type."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"
PKG = "_router_lldp_test"


def module(name, **attributes):
    value = types.ModuleType(name)
    for key, item in attributes.items():
        setattr(value, key, item)
    sys.modules[name] = value
    return value


class RouterLldpSensorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.previous = {key: value for key, value in sys.modules.items()
                        if key.startswith("homeassistant") or key.startswith(PKG)}
        module("homeassistant")
        module("homeassistant.components")
        module("homeassistant.components.sensor", SensorEntity=object,
               SensorDeviceClass=SimpleNamespace(ENUM="enum"))
        module("homeassistant.helpers")
        module("homeassistant.helpers.device_registry", DeviceInfo=dict)
        class CoordinatorEntity:
            def __class_getitem__(cls, item):
                return cls

            def __init__(self, coordinator):
                self.coordinator = coordinator
        module("homeassistant.helpers.update_coordinator", CoordinatorEntity=CoordinatorEntity)
        package = module(PKG)
        package.__path__ = [str(ROOT)]
        module(f"{PKG}.const", DOMAIN="fritzbox_network_insight")
        module(f"{PKG}.coordinator", FritzBoxDataUpdateCoordinator=object)
        spec = importlib.util.spec_from_file_location(f"{PKG}.device_connection_sensors", ROOT / "device_connection_sensors.py")
        cls.loaded = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = cls.loaded
        spec.loader.exec_module(cls.loaded)

    @classmethod
    def tearDownClass(cls):
        for key in list(sys.modules):
            if key.startswith(PKG) or (key.startswith("homeassistant") and key not in cls.previous):
                sys.modules.pop(key, None)
        sys.modules.update(cls.previous)

    def reading(self, field, kind="unknown", evidence="lldp_last_observed", peer_type="switch", links=1, telemetry=None, reachable=None):
        mac = "04:B4:FE:18:79:65"
        peer = "D4:D6:DF:0E:1B:54"
        link = {"connected_to_mac": peer, "connected_to": "SG3428",
                "peer_port": "gigabitEthernet 1/0/1", "evidence": evidence}
        snapshot = {"nodes": [{"mac": peer, "device_type": peer_type}],
                    "resolved": {"connection_type": kind, "connections": [link] * links,
                                 "selected_connection": link if links == 1 else None,
                                 "connected_to": "SG3428", "connected_to_mac": peer,
                                 "connection_evidence": evidence,
                                 "reachable_via_switch_ports": reachable or []}}
        switch_details = SimpleNamespace(values=lambda key: [SimpleNamespace(value=item) for item in (telemetry or [])] if key == "snmp_port_telemetry" else [])
        coordinator = SimpleNamespace(data={mac: {"interface_type": None}},
                                      device_details={peer: switch_details},
                                      get_device_connection_view=lambda _mac: (snapshot, snapshot["resolved"]))
        sensor = self.loaded.FritzBoxDeviceConnectionSensor(coordinator, mac, field)
        return sensor._reading

    def test_role_uses_stable_enum_and_preserves_legacy_state(self):
        mac = "04:B4:FE:18:79:65"
        for kind, role, legacy in (
            ("router", "router", "Router"),
            ("switch", "switch", "Switch"),
            ("repeater", "repeater", "Repeater"),
            ("access_point", "access_point", "Access Point"),
            ("Access Point", "access_point", "Access Point"),
            ("computer", "end_device", "Endgerät"),
            (None, "end_device", "Endgerät"),
        ):
            with self.subTest(kind=kind):
                coordinator = SimpleNamespace(data={mac: {
                    "device_type": kind, "device_type_source": "test",
                }})
                sensor = self.loaded.FritzBoxDeviceConnectionSensor(
                    coordinator, mac, "role"
                )
                self.assertEqual(sensor.entity_id,
                                 "sensor.fritzbox_network_insight_04b4fe187965_connection_role")
                self.assertEqual(sensor._attr_unique_id,
                                 "host_04b4fe187965_connection_role")
                self.assertEqual(sensor._attr_device_class, "enum")
                self.assertEqual(set(sensor._attr_options), {
                    "router", "switch", "repeater", "access_point", "end_device",
                })
                self.assertEqual(sensor.native_value, role)
                self.assertEqual(sensor.extra_state_attributes, {
                    "device_type_source": "test", "legacy_state": legacy,
                })

    def test_missing_role_host_has_no_reading(self):
        sensor = self.loaded.FritzBoxDeviceConnectionSensor(
            SimpleNamespace(data={}), "04:B4:FE:18:79:65", "role"
        )
        self.assertIsNone(sensor.native_value)
        self.assertEqual(sensor.extra_state_attributes, {})

    def test_evidence_keeps_raw_values(self):
        for evidence in ("lldp_last_observed", "fdb_reachable_via_port", "avm_mesh"):
            with self.subTest(evidence=evidence):
                self.assertEqual(self.reading("evidence", kind="lan",
                                              evidence=evidence)[0], evidence)
        self.assertIsNone(self.reading("evidence", kind="wlan")[0])

    def test_unique_lldp_establishes_router_lan(self):
        self.assertEqual(self.reading("type")[0], "LAN")
        self.assertEqual(self.reading("peer")[0], "SG3428")
        self.assertEqual(self.reading("evidence")[0], "lldp_last_observed")

    def test_switch_peer_port_from_lldp(self):
        value, attrs = self.reading("switch_port")
        self.assertEqual(value, "1")
        self.assertEqual(attrs["direct_connection"], "confirmed")

    def test_lldp_does_not_invent_speed(self):
        self.assertIsNone(self.reading("port_speed")[0])

    def test_exact_lldp_switch_port_speed(self):
        value, attrs = self.reading("port_speed", telemetry=[{"interface_name": "gigabitEthernet 1/0/1", "reported_speed_mbps": 1000, "speed_source": "ifHighSpeed"}])
        self.assertEqual(value, 1000)
        self.assertEqual(attrs["speed_source"], "ifHighSpeed")

    def test_no_speed_for_other_or_ambiguous_ports(self):
        wrong = {"interface_name": "gigabitEthernet 1/0/2", "reported_speed_mbps": 1000}
        self.assertIsNone(self.reading("port_speed", telemetry=[wrong])[0])
        same = {"interface_name": "gigabitEthernet 1/0/1", "reported_speed_mbps": 1000}
        self.assertIsNone(self.reading("port_speed", telemetry=[same, same])[0])

    def test_no_inference_from_unconfirmed_or_ambiguous_links(self):
        self.assertIsNone(self.reading("type", evidence="user_confirmed")[0])
        self.assertIsNone(self.reading("type", links=2)[0])

    def test_no_switch_port_for_non_switch_peer(self):
        self.assertIsNone(self.reading("switch_port", peer_type="router")[0])

    def test_avm_router_peer_without_switch_telemetry(self):
        self.assertEqual(self.reading("peer", kind="lan", evidence="avm_mesh", peer_type="router")[0], "SG3428")
        self.assertIsNone(self.reading("port_speed", kind="lan", evidence="avm_mesh", peer_type="router")[0])

    def test_wlan_is_not_overridden(self):
        self.assertEqual(self.reading("type", kind="wlan")[0], "WLAN")
        self.assertIsNone(self.reading("switch_port", kind="wlan")[0])


    def test_fdb_without_selected_parent_has_no_endpoint_telemetry(self):
        reachable = [{"switch_mac": "D4:D6:DF:0E:1B:54", "interface_name": "port1"}]
        for field in ("switch_port", "port_speed"):
            self.assertIsNone(self.reading(field, kind="lan", links=0, reachable=reachable)[0])

if __name__ == "__main__":
    unittest.main()
