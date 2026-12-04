"""Dependency-free checks for the Switch Monitor card's data projection."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "custom_components/fritzbox_network_insight/www/fritz-network-insight-switch-card.js"


class SwitchCardTests(unittest.TestCase):
    def test_javascript_data_contract(self):
        script = r"""
global.HTMLElement = class {
  attachShadow(){const fields=new Map();this.shadowRoot={innerHTML:"",querySelectorAll(){return [];},getElementById(id){if(!fields.has(id))fields.set(id,{});return fields.get(id);}};}
  dispatchEvent(event){this.lastEvent=event;}
};
global.CustomEvent=class {constructor(type,options){this.type=type;Object.assign(this,options);}};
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
const states={[a.entity_id]:a,[d.entity_id]:d,
  "sensor.renamed_host_status":{attributes:{mac:m,device_type:"switch",display_name:"Office-switch.example.test",name:"old-office"}},
  "sensor.other_host":{attributes:{mac:"00:11:22:33:44:55",device_type:"switch",display_name:"Living-room-switch"}}};
assert.deepEqual(h.switchChoices(states).map(c=>c.label),["Living-room-switch","Office-switch.example.test"]);
const startupStates={"sensor.renamed_host_status":states["sensor.renamed_host_status"]};
assert.equal(h.switchChoices(startupStates).length,0);
assert.equal(h.switchChoices(startupStates,h.collect(startupStates),h.mac(m))[0].label,"Office-switch.example.test");
const editor=new h.SwitchCardEditor();
editor.setConfig({type:"custom:fritz-network-insight-switch-card",columns:8,port_rows:[[99]]});
editor.hass={language:"de",states};
assert.match(editor.shadowRoot.innerHTML,/Office-switch.example.test/);
const select=editor.shadowRoot.getElementById("switch");
select.value=h.mac(m);select.onchange();
assert.equal(editor.lastEvent.type,"config-changed");
const saved=editor.lastEvent.detail.config;
assert.equal(saved.switch_mac,m);
assert.deepEqual(saved.port_rows,[[99]]);
const reloaded=new h.SwitchCard();
reloaded.setConfig(saved);
assert.equal(reloaded.config.switch_mac,h.mac(m));
// Render the whole populated card, not just individual history helpers.
// The RMON controls must not shadow the existing port metric function.
reloaded.hass={language:"en",states};
reloaded._render(true);
assert.match(reloaded.shadowRoot.innerHTML,/Observed physical ports/);
assert.match(reloaded.shadowRoot.innerHTML,/Traffic per port/);
assert.match(reloaded.shadowRoot.innerHTML,/Port details/);
assert.match(reloaded.shadowRoot.innerHTML,/data-history-source="rmon"/);
assert.match(reloaded.shadowRoot.innerHTML,/Load history/);
const secondCard=new h.SwitchCard();
secondCard.setConfig({switch_mac:"00:11:22:33:44:55"});
secondCard.hass={language:"de",states};
secondCard._render(true);
assert.match(secondCard.shadowRoot.innerHTML,/Erkannte physische Ports/);
assert.match(secondCard.shadowRoot.innerHTML,/data-history-source="rmon"/);
assert.match(secondCard.shadowRoot.innerHTML,/Verlauf laden/);
const newEditor=new h.SwitchCardEditor();
newEditor.setConfig(saved);
newEditor.hass={language:"de",states};
assert.match(newEditor.shadowRoot.innerHTML,/value="aabbccddeeff" selected/);
const missingEditor=new h.SwitchCardEditor();
missingEditor.setConfig(saved);
missingEditor.hass={language:"de",states:{}};
assert.match(missingEditor.shadowRoot.innerHTML,/value="aabbccddeeff" selected/);
assert.match(missingEditor.shadowRoot.innerHTML,/derzeit nicht verfügbar/);
states["sensor.other_host"].attributes.display_name="Office-switch.example.test";
assert.equal(new Set(h.switchChoices(states).map(c=>c.label)).size,2);
assert.deepEqual(g.get(h.mac(m)).ports.map(p=>p.entity_id),["sensor.renamed_port","sensor.second"]);
assert.equal(g.get(h.mac(m)).other.length,1);
const uncertain=port("sensor.uncertain",1,"Vlan-interface1","up",
  {if_connector_present:true,interface_scope:"unknown"});
const scope=h.collect({[a.entity_id]:a,[uncertain.entity_id]:uncertain}).get(h.mac(m));
assert.equal(scope.ports.length,1);
assert.equal(scope.other.length,1);
assert.equal(h.formatUptime(3150691.32,"de"),"36 Tage, 11 Std., 11 Min.");
assert.equal(h.formatUptime(3150691.32,"en"),"36 days, 11 h, 11 min");
assert.equal(h.formatUptime(0,"de"),"0 Sek.");
assert.equal(h.formatUptime(null,"de"),"—");
assert.deepEqual(h.historyScale([{rx:268.88,tx:0}]),{step:100,max:400,peak:268.88});
assert.equal(h.historyScale([{rx:.005,tx:null}]).max,.008);
assert.ok(h.historyScale([{rx:0,tx:0}]).max>0);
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
assert.match(reloaded._historyControls(),/Load history/);
assert.match(reloaded._historyControls(),/data-history-source="rmon"/);
reloaded._rmon=[{history_index:1,observed_sample_count:2,interval_seconds:60,points:[{sample_index:803,minimum_rate_mbps:7.28,utilization_percent:.73},{sample_index:804,minimum_rate_mbps:5.26,utilization_percent:.53}]}];
reloaded._rmonControl=1;reloaded._historySource="rmon";
assert.match(reloaded._historyControls(),/data-history-source="rmon"/);
assert.match(reloaded._rmonMarkup(),/Minimum rate/);
assert.match(reloaded._rmonMarkup(),/32-bit octet counters/);
assert.doesNotMatch(reloaded._rmonMarkup(),/■ RX/);
assert.match(reloaded._rmonMarkup(),/Sample number/);
assert.match(reloaded._rmonMarkup(),/<title>Sample number 803/);
const recording=reloaded._rmon[0];
recording.statistics={minimum_rate_mbps:{min:5.260001,mean:6.270123,max:7.281234,count:2}};
recording.time_axis="estimated_sys_uptime";
recording.points[0].timestamp_ms=Date.parse("2026-12-04T10:00:00Z");
recording.points[1].timestamp_ms=Date.parse("2026-12-04T10:01:00Z");
recording.period_start_ms=recording.points[0].timestamp_ms;
recording.period_end_ms=recording.points[1].timestamp_ms+60000;
reloaded._render(true);
assert.match(reloaded.shadowRoot.innerHTML,/Estimated interval start/);
assert.match(reloaded.shadowRoot.innerHTML,/Mean 6.27 Mbit\/s/);
assert.doesNotMatch(reloaded.shadowRoot.innerHTML,/Sample number/);
assert.match(reloaded.shadowRoot.innerHTML,/7.281 Mbit/);
assert.doesNotMatch(reloaded.shadowRoot.innerHTML,/6.270123/);
recording.time_diagnostics={uncertain_interval_count:1,unconfirmed_completion_count:1};
recording.points[1].time_quality="completion_unconfirmed";
recording.points[1].minimum_rate_mbps=null;
reloaded._render(true);
assert.match(reloaded.shadowRoot.innerHTML,/Uncertain intervals: 1/);
assert.match(reloaded.shadowRoot.innerHTML,/Completion unconfirmed: 1/);
assert.match(reloaded.shadowRoot.innerHTML,/<title>[^<]+Completion unconfirmed/);
reloaded._resetHistory();
assert.match(reloaded._historyControls(),/data-history-source="rmon"/);
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_rmon_automatic_refresh_lifecycle(self):
        script = r"""
global.HTMLElement=class {
  attachShadow(){this.shadowRoot={innerHTML:"",querySelectorAll(){return [];},getElementById(){return null;}};}
};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {SwitchCard}=require(process.argv[1]);
const timers=new Map();let sequence=0,now=100000;
Date.now=()=>now;
global.setTimeout=(fn,delay)=>{const id=++sequence;timers.set(id,{fn,delay});return id;};
global.clearTimeout=id=>timers.delete(id);
const listeners=new Map();
global.document={hidden:false,addEventListener:(name,fn)=>listeners.set(name,fn),removeEventListener:(name,fn)=>{if(listeners.get(name)===fn)listeners.delete(name);}};
const mac="AA:BB:CC:DD:EE:FF";
const port=(id,i)=>({entity_id:id,state:"up",attributes:{switch_mac:mac,switch_monitoring_kind:"status",if_index:i,if_connector_present:true,interface_scope:"physical_connector",switch_port_label:String(i),monitoring_refresh_status:"observed"}});
const a=port("sensor.a",1),b=port("sensor.b",2);
const states={[a.entity_id]:a,[b.entity_id]:b};
const requests=[];
const card=new SwitchCard();
const flush=async()=>{await Promise.resolve();await Promise.resolve();};
const tick=async(expectedDelay)=>{
  assert.equal(timers.size,1);
  const [id,timer]=[...timers][0];
  assert.equal(timer.delay,expectedDelay);
  timers.delete(id);now+=timer.delay;timer.fn();await flush();
};
const reply=(request,kind="history_observed")=>request.resolve({response:{result:kind,mac,if_index:request.msg.service_data.if_index,history_controls:[{if_index:request.msg.service_data.if_index,status:1,history_index:1,observed_sample_count:2,interval_seconds:60,points:[{sample_index:1,minimum_rate_mbps:1,utilization_percent:.1},{sample_index:2,minimum_rate_mbps:2,utilization_percent:.2}]}]}});
(async()=>{
  card.setConfig({switch_mac:mac});
  card.hass={language:"en",states,callWS:msg=>new Promise(resolve=>requests.push({msg,resolve}))};
  card.isConnected=true;card.connectedCallback();await flush();
  await tick(0);assert.equal(requests.length,1);assert.equal(requests[0].msg.service_data.if_index,1);
  await card._loadRmon();assert.equal(requests.length,1);assert.equal(timers.size,0);
  reply(requests[0]);await flush();
  assert.equal(card._historySource,"ha");
  assert.doesNotMatch(card.shadowRoot.innerHTML,/Last successful RMON query/);
  card._historySource="rmon";card._render(true);
  assert.match(card.shadowRoot.innerHTML,/Last successful RMON query/);
  card._rmonMetric="utilization_percent";card._render(true);
  assert.match(card._rmonMarkup(),/Utilization reported by the switch/);
  assert.doesNotMatch(card._rmonMarkup(),/32-bit octet counters/);
  await tick(60000);assert.equal(requests.length,2);
  assert.match(card._rmonMarkup(),/Reported utilization/);
  reply(requests[1]);await flush();
  assert.equal(card._rmonMetric,"utilization_percent");
  card._historySource="ha";
  await tick(60000);reply(requests[2],"snmp_busy");await flush();
  assert.equal(card._rmonStatus,"rmonBusy");assert.ok(card._rmon);
  assert.doesNotMatch(card.shadowRoot.innerHTML,/SNMP busy/);
  await tick(5000);reply(requests[3]);await flush();
  assert.equal(card._historySource,"ha");
  assert.equal([...timers.values()][0].delay,60000);
  const pending=card._loadRmon();assert.equal(requests.length,5);
  card._selected=b.entity_id;card._resetHistory();card._render(true);
  assert.equal(timers.size,0);
  reply(requests[4]);await pending;await flush();
  assert.equal(card._rmon,null);
  await tick(0);assert.equal(requests[5].msg.service_data.if_index,2);
  reply(requests[5]);await flush();assert.equal(card._rmonMetric,"utilization_percent");
  document.hidden=true;await tick(60000);assert.equal(requests.length,6);
  document.hidden=false;listeners.get("visibilitychange")();await tick(0);
  assert.equal(requests.length,7);
  card._historySource="rmon";
  reply(requests[6],"no_history_for_port");await flush();
  assert.equal(card._historySource,"rmon");
  assert.equal(card._rmonStatus,"rmonNoPort");
  assert.match(card.shadowRoot.innerHTML,/No RMON recording configured for this port/);
  await tick(60000);assert.equal(requests.length,8);
  requests[7].resolve({response:{result:"no_readable_history_samples",columns:{interval_start_ticks:"row_limit"}}});await flush();
  assert.equal(card._rmonStatus,"rmonRowLimit");
  assert.match(card.shadowRoot.innerHTML,/exceeds the safe read limit/);
  await tick(60000);assert.equal(requests.length,9);
  card.isConnected=false;card.disconnectedCallback();reply(requests[8]);await flush();
  assert.equal(timers.size,0);assert.equal(listeners.size,0);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_home_assistant_history_loads_automatically(self):
        script = r"""
global.HTMLElement=class {
  attachShadow(){
    const fields=new Map();
    const tabs=["ha","rmon"].map(historySource=>({dataset:{historySource}}));
    this.shadowRoot={innerHTML:"",tabs,querySelectorAll(selector){return selector==="[data-history-source]"?tabs:[];},
      getElementById(id){if(!fields.has(id))fields.set(id,{});return fields.get(id);}};
  }
};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {SwitchCard}=require(process.argv[1]);
const m="AA:BB:CC:DD:EE:FF";
const port=(id,i)=>({entity_id:id,state:"up",attributes:{switch_mac:m,switch_monitoring_kind:"status",if_index:i,if_connector_present:true,interface_scope:"physical_connector",switch_port_label:String(i),monitoring_refresh_status:"observed",rx_rate_mbps:1,tx_rate_mbps:2}});
const a=port("sensor.a",1),b=port("sensor.b",2);
const states={[a.entity_id]:a,[b.entity_id]:b};
const requests=[];
const card=new SwitchCard();
const flush=async()=>{for(let i=0;i<8;i++)await Promise.resolve();};
const check=(n,id,hours)=>{
  assert.equal(requests.length,n);
  const r=requests[n-1];assert.equal(r.method,"GET");
  const url=new URL(r.path,"http://ha.test/");
  assert.equal(url.searchParams.get("filter_entity_id"),id);
  assert.equal(Date.parse(url.searchParams.get("end_time"))-Date.parse(decodeURIComponent(url.pathname.split("/").pop())),hours*3600000);
};
(async()=>{
  card.setConfig({switch_mac:m});
  card.hass={language:"en",states,callApi:(method,path)=>new Promise((resolve,reject)=>requests.push({method,path,resolve,reject}))};
  card.isConnected=true;card.connectedCallback();await flush();
  check(1,a.entity_id,24);
  card._render(true);await flush();assert.equal(requests.length,1);
  requests[0].resolve([[]]);await flush();assert.ok(card._history);
  card._rmon=[{history_index:1,points:[{sample_index:1,minimum_rate_mbps:1}]}];
  card._rmonControl=1;card._render(true);
  card.shadowRoot.tabs[1].onclick();await flush();assert.equal(requests.length,1);
  card.shadowRoot.tabs[0].onclick();await flush();check(2,a.entity_id,24);
  const hours=card.shadowRoot.getElementById("hours");hours.value="6";hours.onchange();
  await flush();assert.equal(requests.length,2);
  requests[1].resolve([[]]);await flush();check(3,a.entity_id,6);
  requests[2].resolve([[]]);await flush();assert.ok(card._history);
  card._selected=b.entity_id;card._resetHistory();card._render(true);
  await flush();check(4,b.entity_id,6);
  requests[3].reject(Error("Recorder unavailable"));await flush();
  assert.equal(card._historyError,true);
  card._render(true);await flush();assert.equal(requests.length,4);
  card.shadowRoot.getElementById("history-refresh").onclick();await flush();check(5,b.entity_id,6);
  card.isConnected=false;card.disconnectedCallback();requests[4].resolve([[]]);await flush();
  assert.equal(card._history,null);assert.equal(requests.length,5);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_history_source_controls_are_stable(self):
        script = r"""
global.HTMLElement=class {
  attachShadow(){
    const fields=new Map();
    const tabs=["ha","rmon"].map(historySource=>({dataset:{historySource}}));
    this.shadowRoot={innerHTML:"",tabs,querySelectorAll(selector){return selector==="[data-history-source]"?tabs:[];},
      getElementById(id){if(!fields.has(id))fields.set(id,{});return fields.get(id);}};
  }
};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {SwitchCard}=require(process.argv[1]);
const card=new SwitchCard();
const m="AA:BB:CC:DD:EE:FF";
const a={entity_id:"sensor.a",state:"up",attributes:{switch_mac:m,switch_monitoring_kind:"status",if_index:1,if_connector_present:true,interface_scope:"physical_connector",switch_port_label:"1",monitoring_refresh_status:"observed"}};
card.setConfig({switch_mac:m});card.hass={language:"en",states:{[a.entity_id]:a}};card._render(true);
const check=(source)=>{
  const html=card._historyControls();
  assert.match(html,/data-history-source="ha"/);
  assert.match(html,/data-history-source="rmon"/);
  assert.equal((html.match(/id="history-refresh"/g)||[]).length,1);
  assert.doesNotMatch(html,/id="(?:load|rmon-load)"/);
  assert.match(html,new RegExp('data-history-source="'+source+'" aria-pressed="true"'));
  return html;
};
card._rmonStatus="rmonBusy";card._rmonLast=1000;
let html=check("ha");
assert.doesNotMatch(html,/SNMP busy|Last successful RMON query/);
let haCalls=0,rmonCalls=0;
card._loadHistory=()=>{haCalls++;};
card._loadRmon=()=>{rmonCalls++;};
card.shadowRoot.getElementById("history-refresh").onclick();
assert.equal(haCalls,1);assert.equal(rmonCalls,0);
card.shadowRoot.tabs[1].onclick();
html=check("rmon");assert.match(html,/SNMP busy/);assert.match(html,/Last successful RMON query/);
assert.doesNotMatch(card._rmonMarkup(),/No readable RMON history/);
card.shadowRoot.getElementById("history-refresh").onclick();
assert.equal(haCalls,1);assert.equal(rmonCalls,1);
card._resetHistory();assert.equal(card._historySource,"rmon");check("rmon");
card.shadowRoot.tabs[0].onclick();check("ha");
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_card_registered_and_packaged(self):
        component = CARD.parent.parent
        self.assertIn(CARD.name, (component / "__init__.py").read_text())
        self.assertIn("www/" + CARD.name, (ROOT / "scripts/build_development_release.py").read_text())
