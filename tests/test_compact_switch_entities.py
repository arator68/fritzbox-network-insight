"""Compact interface names and unchanged evidence-based status attributes."""
import ast
import importlib.util
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("compact_switch_model", ROOT / "switch_monitoring_model.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class LabelsTests(unittest.TestCase):
    def test_real_switch_and_vlan(self):
        rows = {index: {"if_name": f"gigabitEthernet 1/0/{port}",
                        "if_connector_present": True}
                for port, index in enumerate(range(49153, 49181), 1)}
        rows[1] = {"if_name": "Vlan-interface1", "if_type": 6,
                   "if_connector_present": False}
        labels = m.interface_labels(rows)
        self.assertEqual(labels[49153], ("switch_physical_port", "1"))
        self.assertEqual(labels[49180], ("switch_physical_port", "28"))
        self.assertEqual(labels[1], ("switch_if_status", "Vlan-interface1"))

    def test_reported_tp_link_names_keep_physical_evidence_requirement(self):
        for names in (
            [f"Tw1/0/{p}" for p in range(1, 25)]
            + [f"Te1/0/{p}" for p in range(25, 29)],
            [f"gigabitEthernet 1/0/{p} : copper" for p in range(1, 9)],
        ):
            rows = {12000 + port * 37: {"if_name": name, "if_connector_present": True}
                    for port, name in enumerate(names, 1)}
            self.assertEqual(m.interface_labels(rows), {
                index: ("switch_physical_port", str(port))
                for port, index in enumerate(rows, 1)})
            for row in rows.values():
                row.pop("if_connector_present")
            self.assertEqual(m.interface_labels(rows), {
                index: ("switch_if_status", row["if_name"]) for index, row in rows.items()})

    def test_new_names_preserve_ambiguity_and_reject_unverified_suffixes(self):
        rows = {11: {"if_name": "Tw1/0/4", "if_connector_present": True},
                22: {"if_name": "gigabitEthernet 2/0/4 : copper", "if_connector_present": True},
                33: {"if_name": "Tw1/0/6", "if_description": "Tw1/0/7",
                     "if_connector_present": True},
                44: {"if_name": "gigabitEthernet 1/0/8 : fiber", "if_connector_present": True},
                55: {"if_name": "Vlan1/0/9 : copper", "if_connector_present": True},
                66: {"if_name": "1/0/10 : copper", "if_connector_present": True},
                77: {"if_name": "Tw1/0/11 : arbitrary", "if_connector_present": True}}
        labels = m.interface_labels(rows)
        self.assertEqual(labels[11], ("switch_physical_port", "1/0/4"))
        self.assertEqual(labels[22], ("switch_physical_port", "2/0/4"))
        for index in (33, 44, 55, 66, 77):
            self.assertEqual(labels[index], ("switch_if_status", rows[index]["if_name"]))

    def test_no_physical_evidence_or_unrecognized_name(self):
        rows = {10: {"if_name": "Ethernet 1/0/1", "if_type": 6},
                20: {"if_name": "Vlan-interface1", "if_connector_present": True},
                30: {"if_name": "Custom uplink", "if_connector_present": True}}
        self.assertEqual(m.interface_labels(rows), {
            10: ("switch_if_status", "Ethernet 1/0/1"),
            20: ("switch_if_status", "Vlan-interface1"),
            30: ("switch_if_status", "Custom uplink")})

    def test_stacked_switches_keep_full_paths_and_conflicts(self):
        rows = {11: {"if_name": "GigabitEthernet1/0/1", "if_connector_present": True},
                22: {"if_name": "Ethernet2/0/1", "if_connector_present": True},
                33: {"if_name": "eth3", "if_description": "Ethernet4",
                     "if_connector_present": True},
                44: {"if_name": "eth5", "if_connector_present": True},
                55: {"if_name": "ge5", "if_connector_present": True}}
        self.assertEqual(m.interface_labels(rows), {
            11: ("switch_physical_port", "1/0/1"),
            22: ("switch_physical_port", "2/0/1"),
            33: ("switch_if_status", "eth3"),
            44: ("switch_if_status", "eth5"),
            55: ("switch_if_status", "ge5")})

    def test_observed_number_not_ifindex(self):
        self.assertEqual(m.interface_labels({9876: {"if_description": "Ethernet 42",
                         "if_connector_present": True}}),
                         {9876: ("switch_physical_port", "42")})


class RegistrationTests(unittest.TestCase):
    def test_setup_only_status_and_uptime_without_legacy_metrics(self):
        tree = ast.parse((ROOT / "switch_monitoring_sensors.py").read_text())
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                  and node.name == "async_setup_switch_monitoring")
        mac = "00:11:22:33:44:55"
        row = {"if_index": 1, "if_name": "Ethernet1",
               "if_connector_present": True, "if_oper_status": "up",
               "rx_rate_mbps": 1.0, "tx_rate_mbps": 2.0,
               "rx_utilization_percent": .1, "tx_utilization_percent": .2,
               "if_hc_in_octets": "123"}
        coordinator = SimpleNamespace(data={mac: {"snmp_agent_uptime_seconds": 100,
                    "interfaces": {1: row}}},
                    async_add_listener=Mock(), invalidate=Mock())
        registry = SimpleNamespace(async_remove=Mock())
        entry = SimpleNamespace(entry_id="entry", async_on_unload=Mock())
        parent = SimpleNamespace(retired_macs=set(), async_add_listener=Mock(), snmp_dispatch=Mock())
        added = Mock()
        factory = Mock(side_effect=lambda *a, **k: (a, k))
        metrics = {"status": ("if_oper_status", None, None, True),
                   "rx_rate": ("rx_rate_mbps", None, None, True),
                   "tx_rate": ("tx_rate_mbps", None, None, True),
                   "rx_utilization": ("rx_utilization_percent", None, None, True),
                   "tx_utilization": ("tx_utilization_percent", None, None, True),
                   "rx_bytes": ("if_hc_in_octets", None, None, False)}
        schedule_initial = Mock()
        cache = Mock()
        ns = {"SwitchMonitoringCoordinator": lambda *a: coordinator,
              "RmonCache": lambda parent: cache,
              "schedule_initial_monitoring": schedule_initial,
              "callback": lambda fn: fn, "er": SimpleNamespace(
                  async_get=lambda hass: registry,
                  async_entries_for_config_entry=lambda *a: []),
              "METRICS": metrics, "optional_registry_plan": m.optional_registry_plan,
              "DOMAIN": "test", "REDUNDANT_RATE_METRICS": m.REDUNDANT_RATE_METRICS,
              "interface_labels": m.interface_labels, "_LOGGER": Mock(),
              "metric_value": lambda row, key: row.get(metrics[key][0]),
              "SwitchMonitoringSensor": factory}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "<setup>", "exec"), ns)
        ns[fn.name](None, entry, parent, added)
        schedule_initial.assert_called_once_with(None, entry, coordinator)
        parent.async_add_listener.call_args.args[0]()
        coordinator.invalidate.assert_called_once()
        cache.invalidate.assert_called_once()
        self.assertIs(parent.rmon_cache, cache)
        self.assertEqual(schedule_initial.call_count, 2)
        listener = coordinator.async_add_listener.call_args.args[0]
        listener()
        self.assertEqual(factory.call_count, 2)
        self.assertEqual(factory.call_args_list[0].args[3], "uptime")
        self.assertEqual(factory.call_args_list[1].args[3], "status")
        self.assertEqual(factory.call_args_list[1].kwargs["status_label"],
                         ("switch_physical_port", "1"))
        listener()
        self.assertEqual(factory.call_count, 2)
        self.assertEqual(cache.notify.call_count, 3)
        cache.schedule.assert_not_called()
        self.assertEqual([call.args[:2] for call in parent.snmp_dispatch.register_periodic.call_args_list],
                         [("monitoring", 60), ("rmon", 60)])


if __name__ == "__main__":
    unittest.main()
