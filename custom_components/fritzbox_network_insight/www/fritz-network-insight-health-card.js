/* Read-only Network Health card. All assessment and counts come from backend. */
(() => {
  "use strict";
  const TAG="fritz-network-insight-health-card";
  const TEXT={
    de:{title:"Network Health",router:"FRITZ!Box · TR-064",components:"Netzwerkkomponenten",fdb:"FDB-Ergebnisse",wlan:"Schwaches WLAN",online:"Online",offline:"Offline",unknown:"Unbekannt",success:"Erfolgreich",pending:"Ausstehend",failed:"Fehlgeschlagen",no_response:"Keine Antwort",no_observations:"Keine Beobachtungen",discarded:"Verworfen",incomplete:"Unvollständig",not_accepted:"Nicht übernommen",mac_not_verified:"MAC nicht bestätigt",last:"Letzter Erfolg",observed:"Beobachtet",measured:"Mit Messwert",scope:"Letzte gemeldete Werte · keine Echtzeitmessung",sources:"Abfragediagnose",tr064:"TR-064",mesh:"Mesh",snmp:"SNMP",live_port:"Live-Port",icmp:"ICMP",tplink:"TP-Link",wlan_source:"WLAN",none:"Keine Daten",waiting:"Warte auf Gesundheitsdaten …",entry_multiple:"Bitte Integrationseintrag über entry_id auswählen.",missing_data:"Keine Gesundheitsdaten verfügbar.",connection_error:"Verbindung nicht verfügbar.",host_failed:"Hostabfrage nicht erfolgreich; Erreichbarkeit und WLAN derzeit unbekannt.",poor_hint:"Schwach gemäß bestehender WLAN-Qualitätsbewertung",no_weak:"Keine schwachen Signale unter den gemessenen Geräten.",no_fdb:"Keine bekannten SNMP-überwachten Switches.",last_results:"Letzte Ergebnisse je Ziel, keine historische Erfolgsquote"},
    en:{title:"Network Health",router:"FRITZ!Box · TR-064",components:"Network components",fdb:"FDB results",wlan:"Weak Wi-Fi",online:"Online",offline:"Offline",unknown:"Unknown",success:"Successful",pending:"Pending",failed:"Failed",no_response:"No response",no_observations:"No observations",discarded:"Discarded",incomplete:"Incomplete",not_accepted:"Not accepted",mac_not_verified:"MAC not verified",last:"Last success",observed:"Observed",measured:"Measured",scope:"Last reported values · not real-time",sources:"Refresh diagnostics",tr064:"TR-064",mesh:"Mesh",snmp:"SNMP",live_port:"Live port",icmp:"ICMP",tplink:"TP-Link",wlan_source:"Wi-Fi",none:"No data",waiting:"Waiting for health data…",entry_multiple:"Select an integration entry using entry_id.",missing_data:"No health data available.",connection_error:"Connection unavailable.",host_failed:"Host scan unsuccessful; reachability and Wi-Fi currently unknown.",poor_hint:"Weak according to existing Wi-Fi quality classification",no_weak:"No weak signals among measured devices.",no_fdb:"No known SNMP-monitored switches.",last_results:"Latest results per target, not a historical success rate"}
  };
  const esc=v=>String(v??"—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
  const language=h=>String(h?.language||h?.locale?.language||"en").toLowerCase().split(/[-_]/)[0]==="de"?"de":"en";
  class HealthCard extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});this._signature="";this._active=false;}
    setConfig(config){
      if(config.entry_id!=null&&(typeof config.entry_id!=="string"||!config.entry_id.trim()))throw Error("entry_id must be a non-empty string");
      if(this.config?.entry_id!==config.entry_id){this._stop();this._data=null;this._error=null;}
      this.config={...config};this._render();this._subscribe();
    }
    static getStubConfig(){return {};}
    getCardSize(){return 6;}
    getGridOptions(){return {columns:"full",rows:"auto"};}
    connectedCallback(){this._active=true;this._render();this._subscribe();}
    disconnectedCallback(){this._active=false;this._stop();this._data=null;this._error=null;this._signature="";}
    set hass(value){
      if(this._hass?.connection!==value?.connection){this._stop();this._data=null;this._error=null;}
      this._hass=value;this._render();this._subscribe();
    }
    _stop(){
      const token=this._subscription;this._subscription=null;
      if(token?.unsubscribe)Promise.resolve().then(()=>token.unsubscribe()).catch(()=>{});
    }
    _subscribe(){
      const connection=this._hass?.connection;
      if(!this._active||!this.config||this._subscription||!connection)return;
      if(typeof connection.subscribeMessage!=="function"){this._error="connection_error";this._render();return;}
      const token={};this._subscription=token;
      const msg={type:"fritzbox_network_insight/subscribe_network_health"};
      if(this.config.entry_id)msg.entry_id=this.config.entry_id;
      void(async()=>{
        try{
          const unsubscribe=await connection.subscribeMessage(data=>{
            if(!this._active||this._subscription!==token)return;
            this._data=data?.network_health?.schema_version===1?data.network_health:null;
            this._error=this._data?null:data?.error||"missing_data";this._render();
          },msg);
          if(!this._active||this._subscription!==token){await unsubscribe();return;}
          token.unsubscribe=unsubscribe;
        }catch(e){if(this._subscription===token){this._data=null;this._error="connection_error";this._render();}}
      })();
    }
    _date(value){
      if(!value)return "—";
      const d=new Date(value);if(!Number.isFinite(d.getTime()))return "—";
      const opts={day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"};
      if(this._hass?.config?.time_zone)opts.timeZone=this._hass.config.time_zone;
      try{return d.toLocaleString(language(this._hass),opts);}catch(e){return value;}
    }
    _render(){
      if(!this.config)return;
      const l=language(this._hass),d=this._data,t=k=>esc(TEXT[l][k]||TEXT[l].unknown);
      const signature=JSON.stringify([l,this._hass?.config?.time_zone,this.config.title,d,this._error]);
      if(this._signature===signature)return;this._signature=signature;
      const status=k=>'<span class="result '+(k==="success"?"ok":["failed","incomplete","not_accepted"].includes(k)?"warn":"neutral")+'">'+t(k)+'</span>';
      const tile=(key,value,note)=>'<div class="tile"><small>'+t(key)+'</small><strong>'+value+'</strong><small>'+note+'</small></div>';
      const row=(name,value,note="")=>'<div class="item"><div>'+name+(note?'<small>'+note+'</small>':"")+'</div><div>'+value+'</div></div>';
      let body='<p class="muted">'+t(this._error||"waiting")+'</p>';
      if(d){
        const c=d.components,f=d.fdb,w=d.wlan,r=d.router;
        const ratio=(n,total)=>total==null||total===0?"—":esc(n)+" / "+esc(total);
        body=(!d.host_scan_ok?'<p class="notice">'+t("host_failed")+'</p>':"")+
          '<div class="tiles">'+tile("router",status(r.result),t("last")+": "+esc(this._date(r.last_success)))+
          tile("components",ratio(c.online,c.total),t("offline")+": "+esc(c.offline)+" · "+t("unknown")+": "+esc(c.unknown))+
          tile("fdb",ratio(f.successful,f.total),t("last_results"))+
          tile("wlan",ratio(w.poor,w.measured),t("measured")+": "+ratio(w.measured,w.online))+'</div>'+
          '<section><h3>'+t("components")+'</h3>'+ (c.items.map(x=>row(esc(x.name),'<span class="result '+(x.online===true?"ok":x.online===false?"warn":"neutral")+'">'+t(x.online===true?"online":x.online===false?"offline":"unknown")+'</span>')).join("")||t("none"))+'</section>'+
          '<section><h3>'+t("fdb")+'</h3>'+ (f.items.map(x=>row(esc(x.name),status(x.result),t("last")+": "+esc(this._date(x.last_success)))).join("")||t("no_fdb"))+'</section>'+
          '<section><h3>'+t("wlan")+'</h3><small>'+t("poor_hint")+'</small>'+
          (w.items.map(x=>row(esc(x.name),esc(x.value)+" "+esc(x.unit),t("observed")+": "+esc(this._date(x.observed_at)))).join("")||(w.measured>0?t("no_weak"):t("none")))+'</section>'+
          '<section><h3>'+t("sources")+'</h3><small>'+t("last_results")+'</small>'+
          d.sources.map(x=>row(t(x.source==="wlan"?"wlan_source":x.source==="fdb"?"fdb":x.source),
            Object.entries(x.results).map(([k,n])=>esc(n)+" × "+t(k)).join(" · ")||t("none"),t("last")+": "+esc(this._date(x.last_success)))).join("")+'</section>'+
          '<small>'+t("scope")+'</small>';
      }
      this.shadowRoot.innerHTML='<style>'+STYLE+'</style><ha-card><h2>'+esc(this.config.title||TEXT[l].title)+'</h2>'+body+'</ha-card>';
    }
  }
  const STYLE=`:host{display:block}ha-card{padding:16px;background:#091925;color:#e5f1fb;border:1px solid #245167;border-radius:16px;box-sizing:border-box}h2,h3{color:#00c4ef;margin:0 0 10px}h2{font-size:20px}h3{font-size:15px}small,.muted{color:#a0bdce;font-size:12px}small{display:block}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:8px}.tile,section{background:#102838;border:1px solid #245167;border-radius:10px;padding:12px;min-width:0}.tile strong{display:block;font-size:22px;margin:6px 0;overflow-wrap:anywhere}section{margin:12px 0}.item{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid #245167;overflow-wrap:anywhere}.item:last-child{border-bottom:0}.item>div:last-child{text-align:right}.result{font-weight:600}.ok{color:#65df86}.warn,.notice{color:#e8bc5c}.neutral{color:#a0bdce}@media(max-width:600px){ha-card{padding:10px}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}.tile{padding:8px}.tile strong{font-size:18px}}`;
  if(!customElements.get(TAG))customElements.define(TAG,HealthCard);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(c=>c.type===TAG))window.customCards.push({type:TAG,name:"FRITZ!Box Network Insight – Network Health",description:"Read-only health observations",preview:false});
  if(typeof module!=="undefined"&&module.exports)module.exports={HealthCard};
})();
