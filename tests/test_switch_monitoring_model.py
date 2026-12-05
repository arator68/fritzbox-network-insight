"""Counter discontinuity, timing and interface isolation regressions."""
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/switch_monitoring_model.py"
spec = importlib.util.spec_from_file_location("switch_monitoring_model_test", PATH)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def sample(t, rx, tx, **changes):
    row = {
        "if_index": 49153, "if_name": "port 1", "if_description": "port 1",
        "if_type": 6, "if_connector_present": True, "if_admin_status": "up",
        "if_oper_status": "up", "if_high_speed_mbps": 1000,
        "if_counter_discontinuity_ticks": 0, "if_last_change_ticks": 20,
        "dot3_duplex_status": "full", "if_hc_in_octets": str(rx),
        "if_hc_out_octets": str(tx), "if_in_errors": "0",
    }
    row.update(changes)
    return {"result": "ok", "source": "snmp_v3_standard_mibs",
            "interfaces": [row], "snmp_agent_uptime_ticks": int((t+10000)*100),
            "_uptime_sample": t, "_uptime_end_sample": t+4,
            "_uptime_end_ticks": int((t+10004)*100),
            "_sample_times": {"if_hc_in_octets": t+1, "if_hc_out_octets": t+2}}


class CounterTests(unittest.TestCase):
    def row(self, a, b):
        return m.derive_snapshot(a, b)["interfaces"][49153]

    def test_exact_counter64_and_elapsed_not_configured_interval(self):
        a = sample(10, 2**53+1, 100)
        b = sample(75, 2**53+1+65*12500000, 100+65*125000)
        row = self.row(a, b)
        self.assertEqual(row["rx_rate_mbps"], 100)
        self.assertEqual(row["tx_rate_mbps"], 1)
        self.assertEqual(row["rx_utilization_percent"], 10)
        self.assertEqual(row["tx_utilization_percent"], .1)
        self.assertEqual(row["rx_sample_seconds"], 65)
        self.assertEqual(row["if_in_errors"], "0")
        self.assertEqual(row["interface_scope"], "physical_connector")

    def test_zero_delta_is_valid_zero(self):
        row = self.row(sample(10, 42, 42), sample(70, 42, 42))
        self.assertEqual(row["rx_rate_mbps"], 0)
        self.assertEqual(row["tx_utilization_percent"], 0)

    def test_no_first_rate_and_no_private_timestamps(self):
        result = m.derive_snapshot(None, sample(10, 42, 42))
        self.assertNotIn("rx_rate_mbps", result["interfaces"][49153])
        self.assertFalse(any(key.startswith("_") for key in result))

    def test_counter_reset_only_invalidates_affected_direction(self):
        row = self.row(sample(10, 100, 100), sample(70, 99, 200))
        self.assertNotIn("rx_rate_mbps", row)
        self.assertIn("tx_rate_mbps", row)

    def test_restart_wrap_and_reboot_during_snapshot(self):
        a, b = sample(10, 1, 1), sample(70, 10, 10)
        for key, val in (("snmp_agent_uptime_ticks", 100), ("_uptime_end_ticks", 100)):
            changed = {**b, key: val}
            self.assertNotIn("rx_rate_mbps", self.row(a, changed))

    def test_changed_link_identity_or_missing_evidence(self):
        for changes in ({"if_oper_status": "down"}, {"if_high_speed_mbps": 100},
                        {"if_last_change_ticks": 90}, {"if_counter_discontinuity_ticks": 3},
                        {"if_last_change_ticks": None}, {"if_counter_discontinuity_ticks": None},
                        {"if_name": "different"}, {"if_admin_status": "down"},
                        {"if_connector_present": None}, {"dot3_duplex_status": "half"}):
            self.assertNotIn("rx_rate_mbps", self.row(sample(10, 1, 1), sample(70, 10, 10, **changes)), changes)

    def test_no_32bit_rate_fallback_or_impossible_speed(self):
        a = sample(10, 10, 10)
        b = sample(70, 10**15, 20, if_hc_out_octets=None, if_out_octets="123")
        row = self.row(a, b)
        self.assertNotIn("rx_rate_mbps", row)
        self.assertNotIn("tx_rate_mbps", row)

    def test_timing_gap_and_missing_column_timestamp(self):
        a = sample(10, 10, 10)
        b = sample(250, 20, 20)
        self.assertNotIn("rx_rate_mbps", self.row(a, b))
        b = sample(70, 20, 20)
        b["_sample_times"].pop("if_hc_in_octets")
        self.assertNotIn("rx_rate_mbps", self.row(a, b))

    def test_vlan_not_classified_by_if_type_or_name(self):
        for connector, expected in ((False, "no_physical_connector"), (None, "unknown")):
            row = self.row(None, sample(10, 1, 1, if_name="Vlan-interface1",
                                       if_connector_present=connector))
            self.assertEqual(row["interface_scope"], expected)

    def test_conflicting_connector_without_corroboration_is_not_physical(self):
        # Observed on a logical Ethernet interface: both type and connector
        # report physical, but speed values contradict one another.
        row = self.row(None, sample(10, 1, 1, if_name="Vlan-interface1",
            if_description="Vlan-interface1", if_high_speed_mbps=0,
            if_speed_bps=1_000_000_000, dot3_duplex_status=None))
        self.assertEqual(row["interface_scope"], "unknown")
        self.assertEqual(row["interface_scope_source"], "conflicting_speed_without_corroboration")
        self.assertTrue(row["if_connector_present"])
        self.assertEqual(row["reported_speed_bps"], 1_000_000_000)
        # Renaming the interface cannot change the result.
        row["if_name"] = "arbitrary-label"
        self.assertEqual(m.interface_classification(row)[0], "unknown")
        self.assertEqual(m.interface_labels({1: row})[1][0], "switch_if_status")

    def test_explicit_logical_if_type_overrides_connector(self):
        for kind in (24, 53, 131, 135, 136, 161):
            row = self.row(None, sample(10, 1, 1, if_type=kind))
            self.assertEqual(row["interface_scope"], "no_physical_connector")
            self.assertEqual(row["interface_scope_source"], "if_type_logical")

    def test_bridge_mapping_retains_idle_physical_port_with_speed_conflict(self):
        row = self.row(None, sample(10, 1, 1, if_high_speed_mbps=0,
            if_speed_bps=1_000_000_000, dot3_duplex_status=None,
            if_oper_status="down", bridge_port_numbers=[6]))
        self.assertEqual(row["interface_scope"], "physical_connector")
        self.assertEqual(row["interface_scope_source"], "connector_and_bridge_port")

    def test_etherlike_corroboration_and_zero_speed_when_down(self):
        for changes in ({"dot3_fcs_errors": "0"}, {"dot3_duplex_status": "full"}):
            row = self.row(None, sample(10, 1, 1, if_high_speed_mbps=0,
                if_speed_bps=1_000_000_000, **({"dot3_duplex_status": None} | changes)))
            self.assertEqual(row["interface_scope_source"], "connector_and_etherlike")
        row = self.row(None, sample(10, 1, 1, if_high_speed_mbps=0,
            if_speed_bps=0, if_oper_status="down", dot3_duplex_status=None))
        self.assertEqual(row["interface_scope"], "physical_connector")

    def test_history_isolated_by_mac_and_generation(self):
        h = m.CounterHistory()
        h.observe("A", "ip1", sample(10, 10, 10))
        self.assertNotIn("rx_rate_mbps", h.observe("B", "ip1", sample(70, 20, 20))["interfaces"][49153])
        self.assertNotIn("rx_rate_mbps", h.observe("A", "ip2", sample(70, 20, 20))["interfaces"][49153])
        self.assertIn("rx_rate_mbps", h.observe("A", "ip2", sample(130, 30, 30))["interfaces"][49153])
        h.observe("A", "ip2", {"result": "timeout"})
        self.assertNotIn("rx_rate_mbps", h.observe("A", "ip2", sample(190, 40, 40))["interfaces"][49153])
        h.retain(())
        self.assertNotIn("rx_rate_mbps", h.observe("A", "ip2", sample(250, 50, 50))["interfaces"][49153])

    def test_duplicate_index_not_joined(self):
        a = sample(10, 1, 1)
        a["interfaces"].append(dict(a["interfaces"][0]))
        self.assertEqual(m.derive_snapshot(None, a)["interfaces"], {})


if __name__ == "__main__":
    unittest.main()
