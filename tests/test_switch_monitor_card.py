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
assert.equal(reloaded.config.columns,8);
assert.match(reloaded.shadowRoot.innerHTML,/class="ports" style="--columns:8"/);
assert.match(reloaded.shadowRoot.innerHTML,/grid-template-columns:repeat\(auto-fill,minmax\(44px,80px\)\)/);
assert.match(reloaded.shadowRoot.innerHTML,/max-width:calc\(var\(--columns\) \* 87px - 5px\)/);
assert.match(reloaded.shadowRoot.innerHTML,/justify-content:start;gap:7px/);
assert.equal(h.SwitchCard.getStubConfig().columns,24);
const compactDefault=new h.SwitchCard();
compactDefault.setConfig({switch_mac:m});
assert.equal(compactDefault.config.columns,24);

// Optional resource tiles consume validated backend states by MAC and explicit metadata.
const res=(id,kind,index,state,extra={})=>({entity_id:id,state,attributes:{
  switch_mac:m,resource_metric:kind,resource_index:index,provider:"tplink",
  unit_of_measurement:"%",source:"TPLINK-SYSMONITOR-MIB",
  observed_at:"2026-12-07T11:38:31Z",...extra}});
const cpu=res("sensor.renamed_cpu","cpu_5_minutes","1","30");
const ram=res("sensor.renamed_ram","memory_utilization","1","38");
const remote=res("sensor.remote_cpu","cpu_5_minutes","1","99",{switch_mac:"00:11:22:33:44:55"});
const short=res("sensor.old_cpu","cpu_5_seconds","1","96");
const resources={...states,[cpu.entity_id]:cpu,[ram.entity_id]:ram,[remote.entity_id]:remote,[short.entity_id]:short};
assert.deepEqual(h.resourceMeasurements(resources,h.mac(m)).map(x=>[x.kind,x.value]),
  [["cpu_5_minutes",30],["memory_utilization",38]]);
const missing=res("sensor.missing","memory_utilization","2","unavailable");
const invalid=res("sensor.invalid","cpu_5_minutes","2","101");
const zero=res("sensor.zero","cpu_1_minute","3","0",{provider:"standard",source:"HOST-RESOURCES-MIB"});
assert.deepEqual(h.resourceMeasurements({...resources,[missing.entity_id]:missing,[invalid.entity_id]:invalid,[zero.entity_id]:zero},h.mac(m)).map(x=>x.value),[0,30,38]);
const duplicate=res("sensor.duplicate_cpu","cpu_5_minutes","1","50");
assert.deepEqual(h.resourceMeasurements({...resources,[duplicate.entity_id]:duplicate},h.mac(m)).map(x=>x.kind),["memory_utilization"]);
const resourceCard=new h.SwitchCard();
resourceCard.setConfig({switch_mac:m});
resourceCard.hass={language:"de",states:resources};
resourceCard._render(true);
assert.doesNotMatch(resourceCard.shadowRoot.innerHTML,/class="section resource-section"/);
resourceCard.setConfig({switch_mac:m,show_resources:true});
resourceCard._render(true);
let markup=resourceCard.shadowRoot.innerHTML;
assert.match(markup,/Systemressourcen/);
assert.match(markup,/CPU \(5 Min\.\)/);
assert.match(markup,/30 %/);
assert.match(markup,/38 %/);
assert.ok(markup.indexOf('class="section resource-section"')<markup.indexOf('class="ports"'));
assert.doesNotMatch(markup,/99 %|96 %/);
resourceCard.hass={language:"en",states:{...resources,[cpu.entity_id]:{...cpu,state:"31"}}};
resourceCard._render();
assert.match(resourceCard.shadowRoot.innerHTML,/System resources/);
assert.match(resourceCard.shadowRoot.innerHTML,/31 %/);
resourceCard.hass={language:"en",states};
resourceCard._render();
assert.match(resourceCard.shadowRoot.innerHTML,/No current resource measurements/);
assert.doesNotMatch(resourceCard.shadowRoot.innerHTML,/31 %/);
assert.throws(()=>resourceCard.setConfig({show_resources:"true"}));
assert.equal(h.SwitchCard.getStubConfig().show_resources,false);
assert.match(editor.shadowRoot.innerHTML,/Angezeigte Bereiche/);
assert.match(editor.shadowRoot.innerHTML,/Systemressourcen/);
const resourceToggle={dataset:{id:"resources",sectionAction:"toggle"}};
const moveDown={dataset:{id:"resources",sectionAction:"down"}};
const hideHistory={dataset:{id:"history",sectionAction:"toggle"}};
const grip={dataset:{sectionDrag:"history"}};
const dropRow={dataset:{sectionRow:"ports"},classList:{add(){},remove(){}}};
editor.shadowRoot.querySelectorAll=selector=>selector==="[data-section-action]"?
  [resourceToggle,moveDown,hideHistory]:selector==="[data-section-drag]"?[grip]:selector==="[data-section-row]"?[dropRow]:[];
editor._signature="";editor._render();
resourceToggle.onclick();
assert.equal(editor.lastEvent.detail.config.show_resources,true);
assert.deepEqual(editor.lastEvent.detail.config.port_rows,[[99]]);
assert.equal(editor.lastEvent.detail.config.switch_mac,m);
assert.deepEqual(h.sectionOrder({section_order:["history","history","bogus","ports"]}),["history","ports","resources","stats","traffic","details"]);
assert.deepEqual(h.hiddenSections({hidden_sections:["history","history","resources","bad"]}),["history"]);
assert.deepEqual(h.moveSection(["a","b","c"],"a","c"),["b","c","a"]);
moveDown.onclick();
assert.deepEqual(editor.lastEvent.detail.config.section_order.slice(0,2),["ports","resources"]);
hideHistory.onclick();
assert.deepEqual(editor.lastEvent.detail.config.hidden_sections,["history"]);
const transfer={setData(){},effectAllowed:"",dropEffect:""};
grip.ondragstart({dataTransfer:transfer});
dropRow.ondragover({preventDefault(){},dataTransfer:transfer});
dropRow.ondrop({preventDefault(){}});
assert.equal(editor.lastEvent.detail.config.section_order[0],"history");
const layoutCard=new h.SwitchCard();
layoutCard.setConfig({...editor.lastEvent.detail.config,section_order:["stats","traffic","resources","ports"],hidden_sections:["history","details"]});
layoutCard.hass={language:"en",states:resources};
layoutCard._render(true);
const layoutMarkup=layoutCard.shadowRoot.innerHTML;
assert.ok(layoutMarkup.indexOf('class="stats"')<layoutMarkup.indexOf('class="section resource-section"'));
assert.ok(layoutMarkup.indexOf('class="section resource-section"')<layoutMarkup.indexOf('class="ports"'));
assert.doesNotMatch(layoutMarkup,/class="section history-section"|Port details/);
layoutCard.isConnected=true;
layoutCard._hass.callApi=()=>{throw Error("hidden history must not request Recorder");};
layoutCard._ensureHistory();
layoutCard._ensureRmon({attributes:{if_index:1}},h.mac(m));
assert.equal(layoutCard._historyQueued,false);
assert.equal(layoutCard._rmonSubscription,null);
editor.shadowRoot.getElementById("reset-sections").onclick();
assert.equal(editor.lastEvent.detail.config.section_order,undefined);
assert.equal(editor.lastEvent.detail.config.hidden_sections,undefined);
assert.equal(editor.lastEvent.detail.config.show_resources,undefined);
assert.deepEqual(editor.lastEvent.detail.config.port_rows,[[99]]);



assert.match(reloaded.shadowRoot.innerHTML,/data-history-source="rmon"/);
assert.match(reloaded.shadowRoot.innerHTML,/Load history/);
const secondCard=new h.SwitchCard();
secondCard.setConfig({switch_mac:"00:11:22:33:44:55"});
secondCard.hass={language:"de",states};
secondCard._render(true);
assert.match(secondCard.shadowRoot.innerHTML,/Erkannte physische Ports/);
assert.match(secondCard.shadowRoot.innerHTML,/data-history-source="rmon"/);
assert.match(secondCard.shadowRoot.innerHTML,/Verlauf laden/);
// Port device information is visible in the selected details without hovering.
const touchCard=new h.SwitchCard();
touchCard.setConfig({switch_mac:m});
const printer=port("sensor.printer",7,"7","up",{port_devices:{
  fdb:{count:1,devices:[{mac:"A",name:"Printer <test> & Co"}]}
}});
const uplink=port("sensor.uplink",8,"8","up",{port_devices:{
  lldp:{count:1,devices:[{mac:"B",name:"Switch B"}]},
  fdb:{count:3,devices:[{mac:"C",name:"NAS"}]}
}});
const touchStates={[printer.entity_id]:printer,[uplink.entity_id]:uplink};
touchCard.hass={language:"de",states:touchStates};
const touchButtons=[{dataset:{port:printer.entity_id}},{dataset:{port:uplink.entity_id}}];
touchCard.shadowRoot.querySelectorAll=selector=>selector==="[data-port]"?touchButtons:[];
touchCard._render(true);
const deviceDetails=()=>touchCard.shadowRoot.innerHTML.match(/<div class="port-devices">([^]*?)<\/div>/)[1];
assert.equal(deviceDetails(),"Über Port erreichbare Geräte (FDB): Printer &lt;test&gt; &amp; Co");
assert.match(touchCard.shadowRoot.innerHTML,/title="[^"]*Printer &lt;test&gt; &amp; Co/);
touchButtons[1].onclick();
assert.equal(deviceDetails(),"Zuletzt beobachteter LLDP-Nachbar: Switch B\nWeitere über diesen Port erreichbare Geräte (FDB): 3");
touchCard.hass={language:"en",states:touchStates};touchCard._render();
assert.equal(deviceDetails(),"Last observed LLDP neighbor: Switch B\nAdditional devices reachable via port (FDB): 3");
touchCard.hass={language:"en",states:{...touchStates,[uplink.entity_id]:{
  ...uplink,attributes:{...uplink.attributes,monitoring_refresh_status:"deferred_snmp_busy"}
}}};touchCard._render();
assert.equal(deviceDetails(),"Device unknown");
touchCard.hass={language:"en",states:{...touchStates,[uplink.entity_id]:{...uplink,state:"down"}}};touchCard._render();
assert.equal(deviceDetails(),"No active link");
touchButtons[0].onclick();
assert.equal(deviceDetails(),"Devices reachable via port (FDB): Printer &lt;test&gt; &amp; Co");
// LEDs only animate on fresh, measured positive traffic and reported link speed.
const ledCard=new h.SwitchCard();
const ledStates={};
for(const [id,index,state,extra] of [
  ["active",1,"up",{reported_speed_bps:1000000000}],
  ["idle",2,"up",{reported_speed_bps:1000000000,tx_rate_mbps:0}],
  ["amber",3,"up",{reported_speed_bps:100000000}],
  ["down",4,"down",{reported_speed_bps:1000000000}],
  ["stale",5,"up",{reported_speed_bps:1000000000,monitoring_refresh_status:"deferred_snmp_busy"}],
  ["missing",6,"up",{reported_speed_bps:1000000000,tx_rate_mbps:null}],
  ["unknown_speed",7,"up",{}]
]){const e=port("sensor."+id,index,String(index),state,extra);ledStates[e.entity_id]=e;}
ledCard.setConfig({switch_mac:m});
ledCard.hass={language:"en",states:ledStates};ledCard._render(true);
const animated=()=>[...ledCard.shadowRoot.innerHTML.matchAll(/<button class="port [^"]*led-activity" data-port="([^"]+)"/g)].map(x=>x[1]);
assert.deepEqual(animated(),["sensor.active","sensor.amber"]);
assert.match(ledCard.shadowRoot.innerHTML,/<button class="port green[^"]* held-port" data-port="sensor.stale"/);
assert.match(ledCard.shadowRoot.innerHTML,/SNMP busy — last valid port observations \(not current\)/);
assert.match(ledCard.shadowRoot.innerHTML,/Active ports: 6 \/ 7/);
assert.match(ledCard.shadowRoot.innerHTML,/not live packets/);
assert.match(ledCard.shadowRoot.innerHTML,/prefers-reduced-motion:reduce/);
ledCard.setConfig({switch_mac:m,animate_leds:false});ledCard._render(true);
assert.deepEqual(animated(),[]);
assert.doesNotMatch(ledCard.shadowRoot.innerHTML,/not live packets/);
assert.throws(()=>ledCard.setConfig({animate_leds:"false"}));
assert.match(editor.shadowRoot.innerHTML,/id="animate-leds" type="checkbox" checked/);
const ledOption=editor.shadowRoot.getElementById("animate-leds");
ledOption.checked=false;ledOption.onchange();
assert.equal(editor.lastEvent.detail.config.animate_leds,false);
assert.doesNotMatch(editor.shadowRoot.innerHTML,/id="animate-leds" type="checkbox" checked/);
assert.equal(editor.lastEvent.detail.config.switch_mac,m);
assert.deepEqual(editor.lastEvent.detail.config.port_rows,[[99]]);
// A small positive value remains visible on the common linear scale.
const barCard=new h.SwitchCard();
const slow=port("sensor.slow",1,"1","up",{rx_rate_mbps:0.02,tx_rate_mbps:0.03,rx_utilization_percent:0.002,tx_utilization_percent:0.003});
const fast=port("sensor.fast",2,"2","up",{rx_rate_mbps:51.24,tx_rate_mbps:0,rx_utilization_percent:5.124,tx_utilization_percent:0});
const missingBar=port("sensor.missing_bar",3,"3","up",{rx_rate_mbps:null,tx_rate_mbps:0,rx_utilization_percent:null,tx_utilization_percent:0});
barCard.setConfig({switch_mac:m});
barCard.hass={language:"en",states:Object.fromEntries([slow,fast,missingBar].map(s=>[s.entity_id,s]))};
const barPair=id=>barCard.shadowRoot.innerHTML.match(new RegExp('<button class="bar-item[^"]*" data-port="'+id+'"[^>]*><span class="bar-pair">([^]*?)</span>'))[1];
for(const mode of ["rate","util"]){
  barCard._mode=mode;barCard._render(true);
  assert.equal((barPair("sensor.slow").match(/min-height:2px/g)||[]).length,2);
  assert.match(barPair("sensor.fast"),/<i class="tx" style="height:0%"><\/i>/);
  assert.match(barPair("sensor.missing_bar"),/<i class="missing-bar">—<\/i>/);
  assert.doesNotMatch(barPair("sensor.missing_bar"),/min-height/);
  if(mode==="rate")assert.match(barPair("sensor.fast"),/height:100%;min-height:2px/);
}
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
const held={...a,attributes:{...a.attributes,monitoring_refresh_status:"deferred_snmp_busy",observed_at:"2026-01-01T00:01:00Z"}};
assert.equal(h.metric(held,"rx_rate_mbps"),0);
assert.equal(h.metric(held,"tx_rate_mbps"),4);
assert.equal(h.metric({...held,state:"down"},"tx_rate_mbps"),null);
assert.equal(h.metric({...held,state:"unavailable"},"tx_rate_mbps"),null);
assert.equal(h.metric({...held,attributes:{...held.attributes,monitoring_refresh_status:"failed"}},"tx_rate_mbps"),null);
assert.equal(h.known(held),"up");
assert.equal(h.known({...held,state:"down"}),"down");
assert.equal(h.known({...held,state:"unavailable"}),"unknown");
assert.equal(h.known({...held,state:"unknown"}),"unknown");
assert.equal(h.known({...held,attributes:{...held.attributes,monitoring_refresh_status:"failed"}}),"unknown");
assert.equal(h.known({...held,attributes:{...held.attributes,monitoring_refresh_status:undefined}}),"unknown");
reloaded.hass={language:"en",states:{...states,[a.entity_id]:held}};
reloaded._render(true);
assert.match(reloaded.shadowRoot.innerHTML,/class="bar-item[^"]* held"/);
assert.match(reloaded.shadowRoot.innerHTML,/Monitoring deferred — last measured rates \(not current\)/);
assert.ok(reloaded.shadowRoot.innerHTML.includes(h.formatTimestamp(held.attributes.observed_at,reloaded._hass)));
assert.doesNotMatch(reloaded.shadowRoot.innerHTML,/2026-01-01T00:01:00Z/);
const deferredCard=new h.SwitchCard();
deferredCard.setConfig({switch_mac:m});
const retainedUp=port("sensor.retained_up",1,"1","up",{reported_speed_bps:1000000000,monitoring_refresh_status:"deferred_snmp_busy",observed_at:"2026-01-01T00:01:00Z"});
const retainedDown=port("sensor.retained_down",2,"2","down",{reported_speed_bps:0,monitoring_refresh_status:"deferred_snmp_busy",observed_at:"2026-01-01T00:01:00Z"});
const retainedStates=Object.fromEntries([retainedUp,retainedDown].map(s=>[s.entity_id,s]));
deferredCard.hass={language:"de",states:retainedStates};deferredCard._render(true);
assert.match(deferredCard.shadowRoot.innerHTML,/Aktive Ports: 1 \/ 2/);
assert.match(deferredCard.shadowRoot.innerHTML,/Inaktiv = 1/);
assert.match(deferredCard.shadowRoot.innerHTML,/SNMP beschäftigt – letzte gültige Portmesswerte \(nicht aktuell\)/);
assert.ok(deferredCard.shadowRoot.innerHTML.includes("Letzte Portmessung: "+h.formatTimestamp(retainedUp.attributes.observed_at,deferredCard._hass)));
assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/2026-01-01T00:01:00Z/);
assert.match(deferredCard.shadowRoot.innerHTML,/<button class="port green[^"]* held-port" data-port="sensor.retained_up"/);
assert.match(deferredCard.shadowRoot.innerHTML,/<button class="port down[^"]* held-port" data-port="sensor.retained_down"/);
assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/<button class="port [^"]*led-activity"/);
for(const status of ["failed",undefined]){
  deferredCard.hass={language:"de",states:Object.fromEntries([retainedUp,retainedDown].map(s=>[s.entity_id,{...s,attributes:{...s.attributes,monitoring_refresh_status:status}}]))};
  deferredCard._render(true);
  assert.match(deferredCard.shadowRoot.innerHTML,/Aktive Ports: 0 \/ 2/);
  assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/<button class="port [^"]*held-port"/);
  assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/SNMP beschäftigt – letzte gültige Portmesswerte/);
}
deferredCard.hass={language:"de",states:{}};deferredCard._render(true);
assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/<button class="port /);
deferredCard.hass={language:"de",states:Object.fromEntries([retainedUp,retainedDown].map(s=>[s.entity_id,{...s,attributes:{...s.attributes,monitoring_refresh_status:"observed"}}]))};
deferredCard._render(true);
assert.match(deferredCard.shadowRoot.innerHTML,/Aktive Ports: 1 \/ 2/);
assert.match(deferredCard.shadowRoot.innerHTML,/<button class="port green[^"]*led-activity"/);
assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/SNMP beschäftigt – letzte gültige Portmesswerte/);
reloaded.hass={language:"en",states};
reloaded._render(true);
assert.doesNotMatch(reloaded.shadowRoot.innerHTML,/class="bar-item[^"]* held"/);
assert.doesNotMatch(reloaded.shadowRoot.innerHTML,/role="status">Monitoring deferred/);
assert.equal(h.known({...a,state:"unavailable"}),"unknown");
// Preserve the full locale, preferred date order, time format and selected zone.
const stamp="2026-12-05T12:27:07.840514+00:00";
const prefs=(language,zone,time_format="language",date_format="language")=>({
  language,locale:{language,time_zone:"server",time_format,date_format},config:{time_zone:zone}
});
assert.equal(h.formatTimestamp(stamp,prefs("de-DE","Europe/Berlin","24")),"05.12.2026, 13:27:07");
assert.equal(h.formatTimestamp(stamp,prefs("en-US","America/New_York","12")),"12/05/2026, 07:27:07 AM");
assert.equal(h.formatTimestamp(stamp,prefs("en-GB","Europe/London","24")),"05/12/2026, 12:27:07");
assert.equal(h.formatTimestamp(stamp,prefs("en-US","UTC","24","YMD")),"2026/12/05, 12:27:07");
assert.equal(h.formatTimestamp("2026-07-05T12:27:07Z",prefs("de-DE","Europe/Berlin","24")),"05.07.2026, 14:27:07");
assert.equal(h.formatTimestamp(stamp,prefs("de-DE","Europe/Berlin","24"),false),"13:27");
const localPrefs=prefs("de-DE","Pacific/Honolulu","24");localPrefs.locale.time_zone="local";
assert.equal(h.formatTimestamp(stamp,localPrefs),h.formatTimestamp(stamp,prefs("de-DE",Intl.DateTimeFormat().resolvedOptions().timeZone,"24")));
for(const invalid of [null,undefined,"","invalid",NaN,Infinity])assert.equal(h.formatTimestamp(invalid,prefs("de-DE","Europe/Berlin")),"—");
assert.notEqual(h.formatTimestamp(stamp,prefs("bad_locale!","invalid-zone")),"—");
const uptime={entity_id:"sensor.uptime",state:"3600",attributes:{switch_mac:m,switch_monitoring_kind:"uptime",monitoring_refresh_status:"deferred_snmp_busy",observed_at:stamp}};
assert.deepEqual(h.uptimeObservation(uptime),{value:3600,retained:true});
const withUptime=(status,state="3600")=>({...retainedStates,[uptime.entity_id]:{...uptime,state,attributes:{...uptime.attributes,monitoring_refresh_status:status}}});
deferredCard.hass={...prefs("de-DE","Europe/Berlin","24"),states:withUptime("deferred_snmp_busy")};
deferredCard._render(true);
assert.match(deferredCard.shadowRoot.innerHTML,/1 Std., 0 Min./);
assert.match(deferredCard.shadowRoot.innerHTML,/Letzte gemessene Betriebszeit \(nicht aktuell\)/);
assert.match(deferredCard.shadowRoot.innerHTML,/05\.12\.2026, 13:27:07/);
for(const [status,state] of [["failed","3600"],[undefined,"3600"],["deferred_snmp_busy","unknown"],["deferred_snmp_busy","unavailable"],["deferred_snmp_busy",""],["observed","-1"]]){
  const states=withUptime(status,state);
  assert.deepEqual(h.uptimeObservation(states[uptime.entity_id]),{value:null,retained:false});
  deferredCard.hass={...prefs("de-DE","Europe/Berlin"),states};deferredCard._render(true);
  assert.match(deferredCard.shadowRoot.innerHTML,/<small>Betriebszeit<\/small><strong>—<\/strong>/);
  assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/Letzte gemessene Betriebszeit/);
}
deferredCard.hass={...prefs("de-DE","Europe/Berlin"),states:withUptime("observed","3660")};deferredCard._render(true);
assert.match(deferredCard.shadowRoot.innerHTML,/1 Std., 1 Min./);
assert.doesNotMatch(deferredCard.shadowRoot.innerHTML,/Letzte gemessene Betriebszeit/);
// Profile-only changes invalidate the card signature without a new measurement.
deferredCard.hass={...prefs("en-US","America/New_York","12"),states:withUptime("deferred_snmp_busy")};deferredCard._render();
assert.match(deferredCard.shadowRoot.innerHTML,/12\/05\/2026, 07:27:07 AM/);
deferredCard.hass={...prefs("en-GB","Europe/London","24"),states:withUptime("deferred_snmp_busy")};deferredCard._render();
assert.match(deferredCard.shadowRoot.innerHTML,/05\/12\/2026, 12:27:07/);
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

    def test_card_never_starts_network_requests(self):
        source = CARD.read_text()
        for forbidden in ("callWS", "callService", "rmon_diagnostics", "setTimeout", "setInterval"):
            self.assertNotIn(forbidden, source)
        self.assertIn("subscribe_rmon_history", source)
        self.assertIn("rmonWaiting", source)
        self.assertIn("callApi", source)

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
  const firstHistory=card._history;
  card.shadowRoot.tabs[0].onclick();await flush();assert.equal(requests.length,1);
  assert.equal(card._history,firstHistory);
  assert.match(card.shadowRoot.innerHTML,/history-section/);
  card.shadowRoot.getElementById("history-refresh").onclick();await flush();check(2,a.entity_id,24);
  // A request already in flight can finish while the other tab is visible.
  card.shadowRoot.tabs[1].onclick();await flush();
  requests[1].resolve([[]]);await flush();assert.ok(card._history);
  card.shadowRoot.tabs[0].onclick();await flush();assert.equal(requests.length,2);
  const hours=card.shadowRoot.getElementById("hours");hours.value="6";hours.onchange();
  await flush();check(3,a.entity_id,6);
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
  assert.equal((html.match(/id="history-refresh"/g)||[]).length,source==="ha"?1:0);
  assert.match(html,new RegExp('data-history-source="'+source+'" aria-pressed="true"'));
  return html;
};
let html=check("ha");
assert.doesNotMatch(html,/temporarily paused/);
let haCalls=0;
card._loadHistory=()=>{haCalls++;};
card.shadowRoot.getElementById("history-refresh").onclick();
assert.equal(haCalls,1);
card.shadowRoot.tabs[1].onclick();
html=check("rmon");assert.match(html,/Waiting for centrally collected/);
assert.equal(card._rmonMarkup(),"");
card.shadowRoot.getElementById("history-refresh").onclick();
assert.equal(haCalls,1);
card._resetHistory();assert.equal(card._historySource,"rmon");check("rmon");
card.shadowRoot.tabs[0].onclick();check("ha");
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)

    def test_card_registered_and_packaged(self):
        component = CARD.parent.parent
        self.assertIn(CARD.name, (component / "__init__.py").read_text())
        self.assertIn("www/" + CARD.name, (ROOT / "scripts/build_development_release.py").read_text())

    def test_passive_rmon_subscription_lifecycle(self):
        script = r"""
global.HTMLElement=class {
  attachShadow(){
    const tabs=["ha","rmon"].map(historySource=>({dataset:{historySource}}));
    this.shadowRoot={innerHTML:"",tabs,querySelectorAll(selector){return selector==="[data-history-source]"?tabs:[];},getElementById(){return null;}};
  }
};
global.customElements={get:()=>undefined,define:()=>{}};
global.window={};
const assert=require("node:assert/strict");
const {SwitchCard}=require(process.argv[1]);
const m="AA:BB:CC:DD:EE:FF";
const port=(id,i)=>({entity_id:id,state:"up",attributes:{switch_mac:m,switch_monitoring_kind:"status",if_index:i,if_connector_present:true,interface_scope:"physical_connector",switch_port_label:String(i),monitoring_refresh_status:"observed"}});
const a=port("sensor.a",1),b=port("sensor.b",2);
const states={[a.entity_id]:a,[b.entity_id]:b};
const subscriptions=[];
const connection={subscribeMessage:(receive,msg)=>new Promise(resolve=>{
  const sub={receive,msg,stop:0};sub.resolve=()=>resolve(()=>{sub.stop++;});
  subscriptions.push(sub);
})};
const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve();};
const data=(index,value)=>({result:"history_observed",if_index:index,observed_at:"2026-12-04T20:00:00Z",history_controls:[{history_index:index,interval_seconds:60,observed_sample_count:1,points:[{sample_index:1,minimum_rate_mbps:value}]}]});
(async()=>{
  const card=new SwitchCard();
  card.setConfig({switch_mac:m});card.hass={language:"en",states,connection};
  card.isConnected=true;card.connectedCallback();await flush();
  assert.equal(subscriptions.length,0);
  card.shadowRoot.tabs[1].onclick();await flush();
  assert.equal(subscriptions.length,1);
  assert.deepEqual(subscriptions[0].msg,{type:"fritzbox_network_insight/subscribe_rmon_history",mac:m,if_index:1});
  subscriptions[0].receive(data(1,5));await flush();
  assert.equal(card._rmon[0].points[0].minimum_rate_mbps,5);
  assert.match(card.shadowRoot.innerHTML,/Last RMON read/);
  card._render(true);await flush();assert.equal(subscriptions.length,1);
  card._selected=b.entity_id;card._resetHistory();card._render(true);await flush();
  assert.equal(subscriptions.length,2);
  assert.equal(subscriptions[1].msg.if_index,2);
  subscriptions[0].receive(data(1,99));subscriptions[0].resolve();await flush();
  assert.equal(subscriptions[0].stop,1);assert.equal(card._rmon,null);
  subscriptions[1].receive(data(2,7));subscriptions[1].resolve();await flush();
  assert.equal(card._rmon[0].points[0].minimum_rate_mbps,7);
  subscriptions[1].receive(data(2,8));await flush();
  assert.equal(card._rmon[0].points[0].minimum_rate_mbps,8);
  subscriptions[1].receive({result:"waiting_for_history"});await flush();
  assert.equal(card._rmon,null);
  assert.match(card.shadowRoot.innerHTML,/Waiting for centrally collected/);
  subscriptions[1].receive(data(2,9));await flush();
  card.shadowRoot.tabs[0].onclick();await flush();assert.equal(subscriptions[1].stop,0);
  const hiddenMarkup=card.shadowRoot.innerHTML;
  subscriptions[1].receive(data(2,10));await flush();
  assert.equal(card.shadowRoot.innerHTML,hiddenMarkup);
  card.shadowRoot.tabs[1].onclick();await flush();assert.equal(subscriptions.length,2);
  assert.equal(card._rmon[0].points[0].minimum_rate_mbps,10);
  card.shadowRoot.tabs[0].onclick();await flush();
  card._selected=a.entity_id;card._resetHistory();card._render(true);await flush();
  assert.equal(subscriptions[1].stop,1);assert.equal(subscriptions.length,2);
  subscriptions[1].receive(data(2,99));await flush();assert.equal(card._rmon,null);
  card.shadowRoot.tabs[1].onclick();await flush();assert.equal(subscriptions.length,3);
  subscriptions[2].resolve();await flush();
  card.isConnected=false;card.disconnectedCallback();await flush();
  assert.equal(subscriptions[2].stop,1);
  subscriptions[2].receive(data(1,99));await flush();assert.equal(card._rmon,null);
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script, str(CARD)], check=True)
