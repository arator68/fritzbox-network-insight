"""Switch port tooltip uses observed interface identity and central evidence."""
import importlib.util
from pathlib import Path
import subprocess
import unittest

COMP = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("port_devices", COMP / "switch_port_devices.py")
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


class PortDeviceTests(unittest.TestCase):
    def test_exact_fdb_and_unique_lldp_mapping(self):
        interfaces = {
            49153: {"if_name": "gigabitEthernet 1/0/1", "interface_scope": "physical_connector",
                    "bridge_port_numbers": [100]},
            49154: {"if_name": "gigabitEthernet 1/0/2", "interface_scope": "physical_connector"},
            2: {"if_name": "vlan2", "interface_scope": "no_physical_connector"},
        }
        labels = {49153: ("switch_physical_port", "1"), 49154: ("switch_physical_port", "2")}
        def lldp(peer, port, name=None):
            return {"source_mac": "S", "target_mac": peer, "source_port_number": port,
                    "source_port_id": name, "connection": "direct_confirmed"}
        def fdb(peer, name, bridge="100"):
            return {"source_mac": "S", "target_mac": peer, "interface_name": name,
                    "bridge_port": bridge, "connection": "reachable_via_port"}
        name = interfaces[49153]["if_name"]
        snapshot = {"nodes": [{"mac": "A", "name": "Switch A"}, {"mac": "B", "name": "NAS"}],
                    "direct_links": [lldp("A", "1"), lldp("A", "1"),
                                     lldp("X", "1", interfaces[49154]["if_name"])],
                    "reachable_via_port": [fdb("A", name), fdb("B", name), fdb("B", name),
                        fdb("C", name, "999"), fdb("D", None, "49154"), fdb("E", "vlan2")]}
        result = model.build_port_devices(snapshot, "S", interfaces, labels, lldp_ok=True, fdb_ok=True)
        self.assertEqual(set(result), {49153})
        self.assertEqual(result[49153]["lldp"], {"count": 1, "devices": [{"mac": "A", "name": "Switch A"}]})
        self.assertEqual(result[49153]["fdb"], {"count": 1, "devices": [{"mac": "B", "name": "NAS"}]})
        self.assertEqual(model.build_port_devices(snapshot, "S", interfaces, labels,
                         lldp_ok=False, fdb_ok=False), {})
        result = model.build_port_devices(snapshot, "S", interfaces, labels, lldp_ok=False, fdb_ok=True)
        self.assertEqual(result[49153]["fdb"]["count"], 2)
        interfaces[49155] = {"if_name": name, "interface_scope": "physical_connector"}
        self.assertEqual(model.build_port_devices(snapshot, "S", interfaces, {}, lldp_ok=False, fdb_ok=True), {})

    def test_bounded_names_and_cached_projection(self):
        interfaces = {100: {"if_name": "eth1", "interface_scope": "physical_connector"}}
        snapshot = {"reachable_via_port": [
            {"source_mac": "S", "target_mac": str(i), "interface_name": "eth1",
             "connection": "reachable_via_port"} for i in range(20)]}
        cache = model.PortDeviceProjection()
        result = cache.get(snapshot, "S", interfaces, {}, lldp_ok=False, fdb_ok=True)
        self.assertEqual(result[100]["fdb"]["count"], 20)
        self.assertEqual(len(result[100]["fdb"]["devices"]), 8)
        self.assertIs(cache.get(snapshot, "S", interfaces, {}, lldp_ok=False, fdb_ok=True), result)
        self.assertEqual(cache.get(snapshot, "S", interfaces, {}, lldp_ok=False, fdb_ok=False), {})
        cache.forget("S")

    def test_tooltip_only_formats_backend_evidence(self):
        script = r"""
global.HTMLElement=class {};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {portDeviceTooltip}=require(process.argv[1]);
const s={state:"up",attributes:{monitoring_refresh_status:"observed",port_devices:{
    lldp:{count:1,devices:[{mac:"A",name:"Switch A"}]},
    fdb:{count:3,devices:[{mac:"B",name:"NAS"}]}
}}};
assert.equal(portDeviceTooltip(s,"de"),"Zuletzt beobachteter LLDP-Nachbar: Switch A\nWeitere über diesen Port erreichbare Geräte (FDB): 3");
assert.equal(portDeviceTooltip(s,"en"),"Last observed LLDP neighbor: Switch A\nAdditional devices reachable via port (FDB): 3");
const fdbOnly={...s,attributes:{...s.attributes,port_devices:{fdb:s.attributes.port_devices.fdb}}};
assert.equal(portDeviceTooltip(fdbOnly,"de"),"Über Port erreichbare Geräte (FDB): NAS (+2 weitere)");
assert.equal(portDeviceTooltip(fdbOnly,"en"),"Devices reachable via port (FDB): NAS (+2 more)");
const directOnly={...s,attributes:{...s.attributes,port_devices:{lldp:s.attributes.port_devices.lldp,fdb:{count:0,devices:[]}}}};
assert.equal(portDeviceTooltip(directOnly,"de"),"Zuletzt beobachteter LLDP-Nachbar: Switch A");
const multiple={...s,attributes:{...s.attributes,port_devices:{...s.attributes.port_devices,lldp:{count:2,devices:[{name:"Switch A"},{name:"Switch B"}]}}}};
assert.equal(portDeviceTooltip(multiple,"de"),"Zuletzt beobachtete LLDP-Nachbarn: Switch A, Switch B\nÜber Port erreichbare Geräte (FDB): NAS (+2 weitere)");
const invalidNeighbor={...s,attributes:{...s.attributes,port_devices:{...s.attributes.port_devices,lldp:{count:1,devices:[]}}}};
assert.equal(portDeviceTooltip(invalidNeighbor,"de"),"Über Port erreichbare Geräte (FDB): NAS (+2 weitere)");
assert.equal(portDeviceTooltip({...s,state:"down"},"de"),"Kein aktiver Link");
assert.equal(portDeviceTooltip({...s,attributes:{...s.attributes,monitoring_refresh_status:"deferred_snmp_busy"}},"de"),"Gerät unbekannt");
assert.equal(portDeviceTooltip({...s,attributes:{monitoring_refresh_status:"observed"}},"en"),"Device unknown");
"""
        subprocess.run(["node", "-e", script, str(COMP / "www/fritz-network-insight-switch-card.js")], check=True)
