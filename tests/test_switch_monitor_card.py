"""Dependency-free checks for the Switch Monitor card's data projection."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "custom_components/fritzbox_network_insight/www/fritz-network-insight-switch-card.js"


class SwitchCardTests(unittest.TestCase):
    def test_javascript_data_contract(self):
        script = r"""
global.HTMLElement = class {};
global.customElements = {get:()=>undefined,define:()=>{}};
global.window = {};
const assert = require("node:assert/strict");
const h = require(process.argv[1]);
const m = "AA:BB:CC:DD:EE:FF";
const port = (id,i,label,state="up",extra={}) => ({
  entity_id:id,state,attributes:{switch_mac:m,switch_monitoring_kind:"status",
  if_index:i,if_connector_present:true,interface_scope:"physical_connector",
  switch_port_label:label,monitoring_refresh_status:"observed",rx_rate_mbps:0,
  tx_rate_mbps:4, ...extra}
});
const a=port("sensor.renamed_port",49154,"2"),b=port("sensor.second",99,"10"),
c=port("sensor.logical",2,"VLAN","up",{if_connector_present:false,interface_scope:"no_physical_connector"}),
d=port("sensor.other_switch",3,"3","up",{switch_mac:"00:11:22:33:44:55"});
const g=h.collect({[a.entity_id]:a,[b.entity_id]:b,[c.entity_id]:c,[d.entity_id]:d});
assert.equal(g.size,2);
assert.deepEqual(g.get(h.mac(m)).ports.map(p=>p.entity_id),["sensor.renamed_port","sensor.second"]);
assert.equal(g.get(h.mac(m)).other.length,1);
assert.deepEqual(h.orderPorts([a,b],[[99,777]]).map(r=>r.ports.map(p=>p.attributes.if_index)),[[99],[49154]]);
assert.equal(h.metric(a,"rx_rate_mbps"),0);
assert.equal(h.metric(a,"missing"),null);
assert.equal(h.metric({...a,state:"down"},"rx_rate_mbps"),null);
assert.equal(h.metric({...a,attributes:{...a.attributes,monitoring_refresh_status:"deferred_snmp_busy"}},"rx_rate_mbps"),null);
assert.equal(h.known({...a,state:"unavailable"}),"unknown");
const dup=port("sensor.duplicate",49154,"2");
assert.equal(h.collect({[a.entity_id]:a,[dup.entity_id]:dup}).get(h.mac(m)).ports.length,0);
const rows=[{state:"up",attributes:{...a.attributes,observed_at:"2026-01-01T00:01:00Z"}},
{state:"unavailable",last_updated:"2026-01-01T00:02:00Z",attributes:{}},
{state:"up",attributes:{...a.attributes,observed_at:"2026-01-01T00:03:00Z",rx_rate_mbps:3}}];
const p=h.historyPoints(rows,Date.parse("2026-01-01T00:00:00Z"),Date.parse("2026-01-01T00:04:00Z"));
assert.deepEqual(p.map(x=>x.rx),[0,null,3]);
assert.equal(h.segments(p,"rx").length,2);
assert.equal(h.segments([{t:0,rx:1},{t:200000,rx:2}],"rx").length,2);
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_card_registered_and_packaged(self):
        component = CARD.parent.parent
        self.assertIn(CARD.name, (component / "__init__.py").read_text())
        self.assertIn("www/" + CARD.name, (ROOT / "scripts/build_development_release.py").read_text())
