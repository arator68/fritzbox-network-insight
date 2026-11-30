"""Prevent frontend topology inference and exercise the supplied presentation model."""
from pathlib import Path
import subprocess
import unittest

WWW = Path(__file__).resolve().parents[1] / "custom_components" / "fritzbox_network_insight" / "www"


class NetworkCenterFrontendTests(unittest.TestCase):
    def test_no_sensor_or_hostname_fallbacks(self):
        for name in ("fritz-network-insight-map-card.js", "fritz-network-insight-topology-dialog.js"):
            source = (WWW / name).read_text()
            for forbidden in ("_hass?.states", "_hass.states", ".koch.local", "byName",
                              "canonicalParent", "mesh_rx_rcpi_raw", "wifi_signal_strength",
                              "sensor.fritzbox_network_insight_"):
                self.assertNotIn(forbidden, source, name)

    def test_backend_groups_stats_and_cross_links_are_used(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
const a={id:'a',kind:'router',name:'A',online:true},b={id:'b',kind:'switch',name:'B',online:true},
      c={id:'c',kind:'access_point',name:'C',online:true},d={id:'d',kind:'device',name:'A',online:null,peer:{mac:'b'}};
card._hass={get states(){throw Error('sensor states must not be accessed');}};
card._data={network_center:{schema_version:1,nodes:[a,b,c,d],component_ids:['a','b','c'],
 groups:[{component_id:'a',device_ids:['d'],device_count:1,component_neighbor_count:2},
 {component_id:'b',device_ids:[],device_count:0,component_neighbor_count:2},
 {component_id:'c',device_ids:[],device_count:0,component_neighbor_count:2}],
 offline_ids:[],unassigned_ids:[],unassigned_count:0,stats:{total:42,components:3,online:3,offline:0},
 layout_rows:[['a'],['b','c']],component_edges:[{source:'a',target:'b',evidence:'one'},
 {source:'a',target:'c',evidence:'two'},{source:'b',target:'c',evidence:'three'}]}};
assert(card._validData(card._data));
assert(!card._validData({nodes:[],edges:[]}));
const view=card._view();
assert.equal(view.groups.get('a')[0].id,'d');
assert.equal(view.groups.get('b').length,0);
assert.equal(view.stats.total,42);
assert.equal(card._online(d),null);
const html=card._mapHtml(view);
assert.equal((html.match(/<path /g)||[]).length,3);
assert(html.includes('42'));
assert.equal(card._signalIcon({}), '');
const snapshot=card._data;
card.setConfig({});
card._data=snapshot;
card._data.network_center.groups[0].device_ids=[];
card._data.network_center.unassigned_ids=['d'];
card._data.network_center.unassigned_count=1;
card.querySelector=()=>null;
card.querySelectorAll=()=>[];
card.render();
assert(card.innerHTML.includes('fnc-unassigned-container'));
assert(card.innerHTML.includes('data-device="d"'));
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)
