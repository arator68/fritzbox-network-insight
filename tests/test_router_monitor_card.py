"""Verify Router Monitor rendering, configuration, and subscription semantics."""
from pathlib import Path
import subprocess
import unittest

CARD = Path(__file__).resolve().parents[1] / "custom_components/fritzbox_network_insight/www/fritz-network-insight-router-card.js"


class RouterMonitorCardTests(unittest.TestCase):
    def test_frontend(self):
        script = r"""
const assert=require("node:assert/strict");
global.HTMLElement=class {
  attachShadow(){this.shadowRoot={_writes:0,_html:"",set innerHTML(s){this._html=s;this._writes++},get innerHTML(){return this._html},querySelector(){return null}}}
  dispatchEvent(event){this.lastEvent=event}
};
global.customElements={get(){return null},define(){}};
global.window={};
global.CustomEvent=class {constructor(type,options){this.type=type;this.detail=options.detail}};
const {RouterCard,RouterCardEditor,TEXT,language,duration}=require(process.argv[1]);
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const fakeConnection=()=>({calls:[],unsubscribed:0,async subscribeMessage(cb,msg){
  this.calls.push({cb,msg});return ()=>{this.unsubscribed++};
}});
const sample={
  schema_version:1,entry_id:"a",state:"success",model:"FRITZ!Box 7590 AX",observed_at:"2027-01-02T15:00:00+00:00",
  connection:{session:"connected",physical_link:"up",physical_link_redundant:true,access_type:"DSL",firmware:"259.08.55",firmware_display:"8.55",
    external_ipv4:"203.0.113.5",uptime:{days:0,hours:14,minutes:8,seconds:14},
    router_uptime:{days:3,hours:23,minutes:54,seconds:15}},
  download:{current_mbps:3.053656,l2_mbps:107.455,utilization_percent:2.842,bar_percent:2.842,
    sync_mbps:110.001,sync_source:"dsl_sync",capacity_mbps:113.225,capacity_source:"dsl_capacity",gross_mbps:109.985,tariff_mbps:110},
  upload:{current_mbps:0,l2_mbps:45.512,utilization_percent:0,bar_percent:0,
    sync_mbps:46.72,sync_source:"dsl_sync",capacity_mbps:47.01,capacity_source:"dsl_capacity"},
  dsl:{status:"up",snr_download_db:7,snr_upload_db:7,attenuation_download_db:16,attenuation_upload_db:18,
    crc_local:0,crc_remote:14,fec_local:441549,fec_remote:93177,retrains:0,errored_seconds:0,severely_errored_seconds:0},
  traffic:{received_gb:362.72,sent_gb:8.59}
};
(async()=>{
  assert.equal(window.customCards[0].type,"fritz-network-insight-router-card");
  assert.throws(()=>new RouterCard().setConfig({entry_id:""}));
  assert.throws(()=>new RouterCard().setConfig({show_dsl:"false"}));
  assert.throws(()=>new RouterCard().setConfig({show_throughput_history:"false"}));
  const c=new RouterCard(), connection=fakeConnection();
  c.setConfig({entry_id:"a"});
  c.hass={connection,language:"de",locale:{language:"de-DE"},config:{time_zone:"Europe/Berlin"}};
  c.connectedCallback();
  await flush();
  assert.equal(connection.calls.length,1);
  assert.deepEqual(connection.calls[0].msg,{type:"fritzbox_network_insight/subscribe_router_monitor",entry_id:"a"});
  connection.calls[0].cb({router_monitor:sample});
  let html=c.shadowRoot.innerHTML;
  assert.match(html,/FRITZ!Box 7590 AX/);
  assert.match(html,/107,46 Mbit\/s/);
  assert.match(html,/45,51 Mbit\/s/);
  assert.match(html,/3,05/);
  assert.match(html,/2,8 %/);
  assert.match(html,/width:2.842%/);
  assert.match(html,/width:0%/);
  assert.match(html,/DSL-Leitung/);
  assert.match(html,/Fehlerentwicklung/);
  assert.doesNotMatch(html,/<span class="label">Physischer WAN-Link<\/span>/);
  c.setConfig({entry_id:"a",show_physical_link:true});
  assert.match(c.shadowRoot.innerHTML,/<span class="label">Physischer WAN-Link<\/span>/);
  c.setConfig({entry_id:"a",show_dsl:false});
  assert.match(c.shadowRoot.innerHTML,/<span class="label">Physischer WAN-Link<\/span>/);
  c.setConfig({entry_id:"a"});
  connection.calls[0].cb({router_monitor:{...sample,connection:{...sample.connection,physical_link:"down",physical_link_redundant:false}}});
  assert.match(c.shadowRoot.innerHTML,/<span class="label">Physischer WAN-Link<\/span>/);
  connection.calls[0].cb({router_monitor:{...sample,dsl:null}});
  assert.match(c.shadowRoot.innerHTML,/<span class="label">Physischer WAN-Link<\/span>/);
  connection.calls[0].cb({router_monitor:sample});
  assert.match(c.shadowRoot.innerHTML,/Warte auf Durchsatzmessungen/);
  const history={window_minutes:60,time_ticks:["2027-01-02T14:00:00+00:00","2027-01-02T14:30:00+00:00","2027-01-02T15:00:00+00:00"],
    value_ticks:[20,15,10,5,0],segments:{download:[[{x:800,y:750,mbps:5},{x:900,y:500,mbps:10}],[{x:1000,y:0,mbps:20}]],
    upload:[[{x:900,y:1000,mbps:0},{x:1000,y:750,mbps:5}]]}};
  connection.calls[0].cb({router_monitor:{...sample,throughput_history:history}});
  assert.match(c.shadowRoot.innerHTML,/<svg class="history-plot"/);
  assert.match(c.shadowRoot.innerHTML,/Letzte 60 Min\./);
  assert.match(c.shadowRoot.innerHTML,/M800 750 L900 500/);
  assert.match(c.shadowRoot.innerHTML,/M1000 0 h 0.01/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/L1000 0/);
  assert.match(c.shadowRoot.innerHTML,/16:00/);
  c.setConfig({entry_id:"a",show_throughput_history:false});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<svg class="history-plot"/);
  c.setConfig({entry_id:"a",show_details:false});
  assert.match(c.shadowRoot.innerHTML,/<svg class="history-plot"/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<h3>Verbindungsdetails<\/h3>/);
  c.setConfig({entry_id:"a"});
  connection.calls[0].cb({router_monitor:{...sample,throughput_history:{...history,segments:{download:[[{x:'0" onload="bad',y:0}]]}}}});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/onload="bad/);
  connection.calls[0].cb({router_monitor:sample});
  html=c.shadowRoot.innerHTML;
  assert.match(html,/Mehr Messwerte erforderlich/);
  assert.match(html,/DSL-Leitungskapazität/);
  assert.match(html,/<span class="value">8.55<\/span>/);
  assert.doesNotMatch(html,/441\.549/);
  assert.doesNotMatch(html,/Gesamtzähler \(TR-064\)/);
  assert.match(html,/class="matrix-row matrix-head"/);
  assert.match(html,/--rm-bg:#091925/);
  assert.match(html,/\.matrix-row\{[^}]*border-bottom:1px solid var\(--rm-line\)/);
  assert.doesNotMatch(html,/\.matrix>\*\{[^}]*border-bottom/);
  const updated={...sample,dsl:{...sample.dsl,error_activity:{
    crc_local:{per_minute:0,window_count:0,window_minutes:14.5},
    fec_local:{per_minute:3.25,window_count:41,window_minutes:14.5}
  }}};
  connection.calls[0].cb({router_monitor:updated});
  html=c.shadowRoot.innerHTML;
  assert.match(html,/3,25/);
  assert.match(html,/41<span class="small">14,5 min/);
  assert.doesNotMatch(html,/Mehr Messwerte erforderlich/);
  c.setConfig({entry_id:"a",show_error_totals:true});
  assert.match(c.shadowRoot.innerHTML,/441\.549/);
  assert.match(c.shadowRoot.innerHTML,/Gesamtzähler \(TR-064\)/);
  c.setConfig({entry_id:"a"});
  assert.match(html,/14 h 8 min 14 s/);
  assert.doesNotMatch(html,/109,99 Mbit\/s/);
  const writes=c.shadowRoot._writes;
  c.hass={...c._hass,states:{random:{state:"1"}}};
  assert.equal(c.shadowRoot._writes,writes);
  assert.equal(connection.calls.length,1);
  c.setConfig({entry_id:"a",show_dsl:false,show_details:false,show_advanced:true});
  html=c.shadowRoot.innerHTML;
  assert.match(html,/109,99 Mbit\/s/);
  assert.doesNotMatch(html,/<h3>DSL-Leitung<\/h3>/);
  assert.doesNotMatch(html,/<h3>Verbindungsdetails<\/h3>/);
  c.setConfig({entry_id:"a",show_errors:false});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<h3 class="error-heading">Fehlerentwicklung<\/h3>/);
  connection.calls[0].cb({router_monitor:{...sample,download:{...sample.download,l2_mbps:null,utilization_percent:null,bar_percent:null}}});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/width:2.842%/);
  assert.match(c.shadowRoot.innerHTML,/Auslastung \(L2\)<\/span><strong>—/);
  connection.calls[0].cb({router_monitor:{...sample,state:"stale"}});
  assert.match(c.shadowRoot.innerHTML,/Letzte Messung veraltet/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/107,46 Mbit\/s/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<svg class="history-plot"/);
  connection.calls[0].cb({router_monitor:{...sample,model:"<img src=x onerror=alert(1)>",dsl:null,
    download:{...sample.download,bar_percent:"100;display:none"}}});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<img src=/);
  assert.match(c.shadowRoot.innerHTML,/&lt;img/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/width:100;display/);
  c.setConfig({entry_id:"b"});
  await flush();
  assert.equal(connection.unsubscribed,1);
  assert.equal(connection.calls.length,2);
  assert.equal(connection.calls[1].msg.entry_id,"b");
  connection.calls[0].cb({router_monitor:sample});
  assert.doesNotMatch(c.shadowRoot.innerHTML,/107,46 Mbit\/s/);
  connection.calls[1].cb({error:"entry_multiple"});
  assert.match(c.shadowRoot.innerHTML,/Bitte einen Integrationseintrag auswählen/);
  c.disconnectedCallback(); await flush();
  assert.equal(connection.unsubscribed,2);
  c.connectedCallback(); await flush();
  assert.equal(connection.calls.length,3);
  const replacement=fakeConnection();
  c.hass={connection:replacement,language:"en"};
  await flush();
  assert.equal(connection.unsubscribed,3);
  assert.equal(replacement.calls.length,1);
  replacement.calls[0].cb({router_monitor:{...sample,dsl:null}});
  assert.match(c.shadowRoot.innerHTML,/Current throughput/);
  assert.doesNotMatch(c.shadowRoot.innerHTML,/<h3>DSL line<\/h3>/);
  c.disconnectedCallback(); await flush();
  assert.equal(replacement.unsubscribed,1);
  const editor=new RouterCardEditor();
  editor.setConfig({entry_id:"a",show_dsl:true,extra:"preserved"});
  editor._applyValues({entry_id:"__automatic__",show_dsl:false,title:"Router"});
  assert.deepEqual(editor.lastEvent.detail.config,{show_dsl:false,extra:"preserved",title:"Router"});
  assert.equal(duration({days:0,hours:0,minutes:0,seconds:0},{language:"de"},TEXT.de),"0 s");
  for(const lang of ["de","en","nl","it","fr","pl","es"]){
    assert.equal(language({locale:{language:lang+"-XX"}}),lang);
    assert.deepEqual(Object.keys(TEXT[lang]).sort(),Object.keys(TEXT.en).sort());
  }
  console.log("Router Monitor card tests passed.");
})().catch(err=>{console.error(err);process.exit(1)});
"""
        subprocess.run(["node","-e",script,str(CARD)],check=True)


if __name__ == "__main__":
    unittest.main()
