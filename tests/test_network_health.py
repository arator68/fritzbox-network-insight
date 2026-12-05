"""Network Health preserves unknowns and never derives live success rates."""
import importlib.util
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
COMP = ROOT / "custom_components/fritzbox_network_insight"
spec = importlib.util.spec_from_file_location("health_view", COMP / "network_health_view.py")
view = importlib.util.module_from_spec(spec)
spec.loader.exec_module(view)


class NetworkHealthTests(unittest.TestCase):
    def test_partial_observations_and_failed_host_scan(self):
        stamp = "2026-12-05T08:00:00+00:00"
        hosts = {
            "A": {"name": "Router", "active": True},
            "B": {"name": "Switch", "device_type": "switch", "active": True},
            "C": {"name": "Other", "device_type": "switch", "active": False},
            "D": {"name": "Wi-Fi", "interface_type": "802.11", "active": True},
            "E": {"name": "Unmeasured", "interface_type": "WLAN", "active": True},
            "F": {"name": "Sleeping", "interface_type": "WLAN", "active": False},
            "G": {"name": "Unmanaged", "device_type": "switch", "active": None},
        }
        records = {"tr064": {"router": {"result": "success", "last_success": stamp}},
                   "fdb": {"B": {"result": "pending", "last_success": stamp},
                           "Z": {"result": "success", "last_success": stamp}},
                   "icmp": {"D": {"result": "no_response"}}}
        signals = {"D": {"quality": "poor", "derived_grade": True,
                         "observation": {"value": -85, "observed_at": stamp}},
                   "F": {"quality": "poor", "observation": {"value": 20}}}
        def snapshot(ok):
            return view.build_health_view(hosts, records, signals, router="A",
                                          scan_ok=ok, enabled_snmp={"B", "C", "Z"})
        h = snapshot(True)
        self.assertEqual(h["components"]["total"], 4)
        self.assertEqual(h["components"]["online"], 2)
        self.assertEqual(h["components"]["offline"], 1)
        self.assertEqual(h["components"]["unknown"], 1)
        self.assertEqual(h["fdb"]["total"], 2)
        self.assertEqual(h["fdb"]["successful"], 0)
        self.assertEqual([x["result"] for x in h["fdb"]["items"]], ["pending", "unknown"])
        self.assertEqual(h["fdb"]["items"][0]["last_success"], stamp)
        self.assertEqual(h["wlan"]["online"], 2)
        self.assertEqual(h["wlan"]["measured"], 1)
        self.assertEqual(h["wlan"]["items"], [{"mac": "D", "name": "Wi-Fi", "value": -85,
                                               "unit": "dBm", "observed_at": stamp}])
        self.assertEqual(next(x for x in h["sources"] if x["source"] == "icmp")["results"], {"no_response": 1})
        failed = snapshot(False)
        self.assertEqual(failed["components"]["unknown"], 4)
        self.assertIsNone(failed["wlan"]["poor"])
        self.assertEqual(failed["wlan"]["items"], [])
        self.assertFalse(failed["host_scan_ok"])

    def test_empty_and_invalid_values(self):
        h = view.build_health_view({}, {}, {}, router=None, scan_ok=True, enabled_snmp=set())
        self.assertEqual(h["router"]["result"], "unknown")
        self.assertEqual(h["fdb"]["total"], 0)
        self.assertTrue(all(x["count"] == 0 for x in h["sources"]))
        self.assertEqual(view._reading({"result": "secret", "duration_seconds": float("nan"),
                                       "last_success": "bad", "password": "private"}),
                         {"result": "unknown"})

    def test_card_passive_subscription_and_language(self):
        script = r"""
global.HTMLElement=class{attachShadow(){this.shadowRoot={innerHTML:""};}};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {HealthCard}=require(process.argv[1]);
const subs=[];
const connection={subscribeMessage:(receive,msg)=>new Promise(resolve=>{
  const sub={receive,msg,stop:0};sub.resolve=()=>resolve(()=>sub.stop++);subs.push(sub);
})};
const flush=async()=>{for(let i=0;i<8;i++)await Promise.resolve();};
(async()=>{
  const card=new HealthCard();
  card.setConfig({entry_id:"one"});card.hass={connection,language:"de"};card.connectedCallback();
  assert.equal(subs.length,1);
  assert.deepEqual(subs[0].msg,{type:"fritzbox_network_insight/subscribe_network_health",entry_id:"one"});
  const health={schema_version:1,host_scan_ok:true,router:{result:"success"},components:{items:[{name:"<router>",online:true}],total:1,online:1,offline:0,unknown:0},fdb:{items:[],total:0,successful:0},wlan:{items:[],online:1,measured:0,poor:0},sources:[]};
  subs[0].receive({network_health:health});
  assert.match(card.shadowRoot.innerHTML,/Netzwerkkomponenten/);
  assert.match(card.shadowRoot.innerHTML,/&lt;router&gt;/);
  card.hass={connection,language:"en"};
  assert.equal(subs.length,1);assert.match(card.shadowRoot.innerHTML,/Network components/);
  card.setConfig({entry_id:"two"});assert.equal(subs.length,2);
  subs[0].receive({network_health:health});assert.equal(card._data,null);
  subs[0].resolve();subs[1].resolve();await flush();assert.equal(subs[0].stop,1);
  subs[1].receive({error:"entry_multiple"});assert.match(card.shadowRoot.innerHTML,/Select an integration entry/);
  card.disconnectedCallback();await flush();assert.equal(subs[1].stop,1);
  subs[1].receive({network_health:health});assert.equal(card._data,null);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        path = COMP / "www/fritz-network-insight-health-card.js"
        subprocess.run(["node", "-e", script, str(path)], check=True)
        for forbidden in ("callWS", "callService", "callApi", "setTimeout", "setInterval"):
            self.assertNotIn(forbidden, path.read_text())
        self.assertIn(path.name, (COMP / "__init__.py").read_text())
        self.assertIn("www/" + path.name, (ROOT / "scripts/build_development_release.py").read_text())
