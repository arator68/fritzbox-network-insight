"""Regression tests for vendor-neutral, evidence-based SNMP switch roles."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight"


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


module = load("snmp_device_classifier")
classify_device = load("device_classifier").classify_device


def observation(description="Omada Access 8-Port Gigabit Switch with 2 SFP Slots",
                oid="1.3.6.1.4.1.11863.5.338", name="SG3210",
                source="bridge_mib_fdb"):
    # Reduced, anonymized shape of the live SG3210 result. The bridge
    # mapping is data, never a fixed port or model table in production.
    evidence = "bridge_mib_dynamic_fdb" if source == "bridge_mib_fdb" else "q_bridge_mib_vlan_fdb"
    rows = [
        {"mac": "02:00:00:00:00:01", "bridge_port": "3", "if_index": "49155",
         "interface_name": "gigabitEthernet 1/0/3", "evidence": evidence,
         "connection": "reachable_via_port"},
        {"mac": "02:00:00:00:00:02", "bridge_port": "8", "if_index": "49160",
         "interface_name": "gigabitEthernet 1/0/8", "evidence": evidence,
         "connection": "reachable_via_port"},
    ]
    ports = [
        {"if_index": 1, "interface_name": "Vlan-interface1", "oper_status": "up"},
        {"if_index": 49155, "interface_name": "gigabitEthernet 1/0/3", "oper_status": "up"},
        {"if_index": 49160, "interface_name": "gigabitEthernet 1/0/8", "oper_status": "up"},
    ]
    return {
        "sys_descr": description, "sys_object_id": oid, "sys_name": name,
        "fdb_status": "ok", "fdb_source": source, "fdb_truncated": "false",
        "fdb_entry_count": str(len(rows)),
        "fdb_status_summary": json.dumps({"status_missing": 0, "status_learned": 2, "status_other": 0}),
        "fdb_entries": json.dumps(rows),
        "port_telemetry_status": "ok", "port_telemetry": json.dumps(ports),
    }


def lldp_observation(description="GS1900-8"):
    # Issue #131 supplied LLDP/FDB summary data, but not the complete
    # FDB/IF-MIB join. Use synthetic learned rows with the same counts.
    values = observation(description, "1.3.6.1.4.1.890.1.15",
                         "GS1900", "q_bridge_mib_vlan_fdb")
    rows = json.loads(values["fdb_entries"])
    rows = [{**rows[i % 2], "mac": f"02:00:00:00:00:{i+1:02X}"}
            for i in range(19)]
    values.update(
        entity_mib_status="no_unique_identity",
        lldp_status="ok", lldp_neighbor_count="1",
        lldp_diagnostics=json.dumps({
            "status": "ok", "local_ports_status": "ok", "remote_status": "ok",
            "local_ports_count": 8, "remote_rows_count": 1,
        }),
        lldp_neighbors=json.dumps([{
            "local_port_number": "8", "local_port_id": "8", "remote_index": "1",
            "system_name": "FRITZ!Box",
        }]),
        fdb_entries=json.dumps(rows),
        fdb_entry_count="19",
        fdb_status_summary=json.dumps({
            "status_missing": 0, "status_learned": 19, "status_other": 1,
        }),
    )
    return values


class TestSnmpDeviceClassifier(unittest.TestCase):
    def assert_switch(self, values):
        self.assertEqual(module.classify_snmp_system(values), {
            "detected_device_type": "switch",
            "detected_device_type_source": "snmp_switch_evidence",
            "device_type_confidence": "high",
        })

    def test_sg3210_live_shape(self):
        self.assert_switch(observation())

    def test_other_vendor_and_unknown_oid_without_model_guess(self):
        self.assert_switch(observation("Managed Ethernet Switch", "1.3.6.1.4.1.99999.1",
                                       "arbitrary-label", "q_bridge_mib_vlan_fdb"))

    def test_sg3428_and_renamed_interfaces(self):
        values = observation("Omada Access 24-Port Gigabit Switch with 4 SFP Slots",
                             "1.3.6.1.4.1.11863.5.364", "arbitrary-label", "q_bridge_mib_vlan_fdb")
        rows = json.loads(values["fdb_entries"])
        ports = json.loads(values["port_telemetry"])
        for i, row in enumerate(rows):
            row["interface_name"] = "arbitrary-" + str(i)
            ports[i + 1]["interface_name"] = row["interface_name"]
        values.update(fdb_entries=json.dumps(rows), port_telemetry=json.dumps(ports))
        self.assert_switch(values)

    def test_oid_and_description_alone_do_not_establish_role(self):
        self.assertEqual(module.classify_snmp_system({
            "sys_object_id": "1.3.6.1.4.1.11863.5.364", "sys_descr": "Gigabit Switch",
        }), {})
        self.assertEqual(module.classify_snmp_system({"sys_name": "SG3210"}), {})

    def test_bridge_and_if_mib_alone_do_not_establish_role(self):
        for description in ("Network appliance", "", "Ethernet bridge"):
            self.assertEqual(module.classify_snmp_system(observation(description)), {})

    def test_conflicting_roles_are_not_switches(self):
        for description in ("Router with integrated switch", "Wireless Access Point with Switch",
                            "Firewall / switch", "Virtual switch", "KVM switch", "Wi-Fi repeater switch"):
            with self.subTest(description=description):
                self.assertEqual(module.classify_snmp_system(observation(description)), {})

    def test_failed_or_unverified_tables_are_not_classification(self):
        for changes in ({"fdb_status": "timeout"}, {"fdb_truncated": "true"},
                        {"fdb_status_summary": "{}"}, {"fdb_status_summary": '{"status_missing": 1, "status_learned": 2}'},
                        {"port_telemetry_status": "incomplete"}, {"port_telemetry": "invalid"},
                        {"fdb_entry_count": "99"}):
            with self.subTest(changes=changes):
                self.assertEqual(module.classify_snmp_system({**observation(), **changes}), {})

    def test_two_macs_on_same_bridge_port_are_not_two_ports(self):
        values = observation()
        rows = json.loads(values["fdb_entries"])
        rows[1] = {**rows[0], "mac": rows[1]["mac"]}
        values["fdb_entries"] = json.dumps(rows)
        self.assertEqual(module.classify_snmp_system(values), {})

    def test_mismatching_or_down_interfaces_are_not_confirmed(self):
        for change in ({"interface_name": "wrong"}, {"oper_status": "down"}, {"if_index": 49155}):
            values = observation()
            ports = json.loads(values["port_telemetry"])
            ports[-1].update(change)
            values["port_telemetry"] = json.dumps(ports)
            self.assertEqual(module.classify_snmp_system(values), {})

    def test_inferred_role_never_overrides_avm_mesh_or_manual(self):
        identity = module.classify_snmp_system(observation())
        self.assertEqual(classify_device(identity)["device_type_confidence"], "high")
        self.assertEqual(classify_device({**identity, "mesh_role": "master"})["device_type"], "router")
        self.assertEqual(classify_device({**identity, "mesh_role": "slave"})["device_type"], "repeater")
        mac = "02:00:00:00:00:05"
        self.assertEqual(classify_device({**identity, "mac": mac},
                                        {mac: {"device_type": "access_point"}})["device_type"], "access_point")


    def test_issue_131_unknown_model_and_vendor(self):
        for description in ("GS1900-8", "unlisted product"):
            with self.subTest(description=description):
                values = lldp_observation(description)
                identity = module.classify_snmp_system(values)
                self.assertEqual(identity, {
                    "detected_device_type": "switch",
                    "detected_device_type_source": "snmp_switch_evidence",
                    "device_type_confidence": "detected",
                })
                self.assertEqual(classify_device(identity)["device_type"], "switch")
                self.assertEqual(classify_device(identity)["device_type_confidence"], "detected")

    def test_fallback_requires_complete_lldp(self):
        for changes in (
            {"lldp_status": "empty"}, {"lldp_neighbor_count": "0"},
            {"lldp_neighbors": "[]"}, {"lldp_neighbors": "invalid"},
            {"lldp_neighbors": '[{"local_port_number":"8","local_port_id":""}]'},
            {"lldp_diagnostics": "{}"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(module.classify_snmp_system({**lldp_observation(), **changes}), {})
        for changes in ({"local_ports_count": 1}, {"status": "incomplete"},
                        {"local_ports_status": "timeout"}, {"remote_status": "empty"},
                        {"remote_rows_count": 2}):
            values = lldp_observation()
            diagnostics = json.loads(values["lldp_diagnostics"])
            diagnostics.update(changes)
            values["lldp_diagnostics"] = json.dumps(diagnostics)
            with self.subTest(changes=changes):
                self.assertEqual(module.classify_snmp_system(values), {})

    def test_fallback_requires_verified_distinct_active_bridge_ports(self):
        for changes in ({"fdb_status": "timeout"}, {"fdb_truncated": True},
                        {"port_telemetry_status": "incomplete"},
                        {"fdb_status_summary": '{"status_missing": 1, "status_learned": 19}'},
                        {"fdb_entry_count": "20"}):
            with self.subTest(changes=changes):
                self.assertEqual(module.classify_snmp_system({**lldp_observation(), **changes}), {})
        for mode in ("one_port", "same_mac", "down"):
            values = lldp_observation()
            rows = json.loads(values["fdb_entries"])
            if mode == "one_port":
                rows = [{**rows[0], "mac": row["mac"]} for row in rows]
            elif mode == "same_mac":
                rows[1]["mac"] = rows[0]["mac"]
            else:
                ports = json.loads(values["port_telemetry"])
                ports[-1]["oper_status"] = "down"
                values["port_telemetry"] = json.dumps(ports)
            values["fdb_entries"] = json.dumps(rows)
            with self.subTest(mode=mode):
                self.assertEqual(module.classify_snmp_system(values), {})

    def test_fallback_never_overrides_known_conflicting_role(self):
        for role in ("router", "access_point", "repeater", "computer", "printer", "nas"):
            with self.subTest(role=role):
                self.assertEqual(module.classify_snmp_system(
                    lldp_observation(), known_device_types=(None, role)), {})
                self.assertEqual(module.classify_snmp_system(
                    {**lldp_observation(), "detected_device_type": role}), {})
        for changes in ({"sys_descr": "Router"}, {"sys_descr": "Wireless Access Point"},
                        {"sys_descr": "Virtual bridge"}, {"device_model": "Firewall"},
                        {"printer_mib_status": "ok"}, {"mesh_role": "master"},
                        {"mesh_role": "slave"}):
            with self.subTest(changes=changes):
                self.assertEqual(module.classify_snmp_system({**lldp_observation(), **changes}), {})

    def test_explicit_switch_path_is_unchanged(self):
        values = {**observation(), "lldp_status": "timeout"}
        self.assert_switch(values)
        self.assertEqual(module.classify_snmp_system(values, known_device_types=("other",)),
                         module.classify_snmp_system(values))
        # Existing AVM/manual priority also applies to the inferred fallback.
        identity = module.classify_snmp_system(lldp_observation())
        self.assertEqual(classify_device({**identity, "mesh_role": "master"})["device_type"], "router")
        self.assertEqual(classify_device({**identity, "mesh_role": "slave"})["device_type"], "repeater")


if __name__ == "__main__":
    unittest.main()
