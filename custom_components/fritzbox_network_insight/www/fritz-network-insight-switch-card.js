/* FRITZ!Box Network Insight – standalone read-only switch monitoring card.
 * Consumes current SNMP status entities. Never derives link rates from counters,
 * guesses physical ports from ifIndex, or builds a topology in the browser.
 */
(() => {
  "use strict";
  const TAG = "fritz-network-insight-switch-card";
  const TEXT = {
    en: {title:"Switch Monitor", choose:"Choose a monitored switch", configure:"Choose the switch in the card editor and save the dashboard.", switchLabel:"Switch", titleLabel:"Title", columnsLabel:"Columns", historyLabel:"History period",animateLeds:"Animate port LEDs",ledHint:"Blinking indicates traffic in the last measurement, not live packets.", unavailableSwitch:"Configured switch (not currently available)", empty:"No current physical-port observations. Configure SNMP monitoring and check availability.", waiting:"Waiting for switch measurements…", active:"Active ports", rx:"RX", tx:"TX", activity:"Traffic per port", rate:"Rate", util:"Utilization", details:"Port details", history:"Traffic history", load:"Load history", loading:"Loading history…", noHistory:"No recorded rate observations for this period.", historyError:"History unavailable. Check Recorder and your permissions.", open:"Open entity", unknown:"Unknown", down:"Down", up:"Up", other:"Other / unknown", speed:"Speed", duplex:"Duplex", errors:"Errors RX / TX", discards:"Discards RX / TX", fcs:"FCS errors", observed:"Observed", scope:"Observed physical ports", logical:"Other interfaces", status:"Status", stale:"Deferred / no fresh sample",heldRate:"Monitoring deferred — last measured rates (not current)",heldPorts:"SNMP busy — last valid port observations (not current)",lastPortSample:"Last port measurement",heldUptime:"Last measured uptime (not current)", select:"Select a port", noRate:"No measured rates", hour:"h", source:"SNMP observations · No inferred cabling", uptime:"Uptime", uptimeHint:"SNMP sysUpTime — time since the management subsystem was last initialized", missing:"Not reported",rmonWaiting:"Waiting for centrally collected RMON history…",rmonEntry:"No unique monitored switch found.",rmonConnection:"RMON cache subscription unavailable.",rmonCached:"Last RMON read",rmonCheck:"Check RMON",rmonLoad:"Reload RMON",rmonEmpty:"No readable RMON history for this port.",rmonNoControls:"No readable RMON recording configuration.",rmonNoPort:"No RMON recording configured for this port.",rmonInactive:"No active RMON recording for this port.",rmonRowLimit:"RMON recording exceeds the safe read limit.",rmonReadFailed:"RMON sample read incomplete or failed.",rmonBusy:"SNMP busy. Retrying in 5 seconds.",rmonLast:"Last successful RMON query",rmonRefreshing:"Refreshing RMON…",rmonUtilHint:"Utilization reported by the switch. No RX/TX split.",rmonError:"RMON history could not be read.",rmonMin:"Minimum rate",rmonUtil:"Reported utilization",rmonHint:"32-bit octet counters may wrap; minimum rate only. No RX/TX split.",rmonSamples:"Samples",rmonIndex:"Sample number",rmonControl:"Recording",rmonHA:"Home Assistant",rmonMissing:"No valid values for this metric.",rmonSeconds:"s",histMin:"Min.",histMean:"Mean",histMax:"Max.",histPeriod:"Period",histEstimated:"Estimated interval start (SNMP uptime)",histTime:"Time",histValid:"Valid samples",histUncertain:"Uncertain intervals",histIncomplete:"Completion unconfirmed",histGap:"Interval spacing uncertain"},
    de: {title:"Switch Monitor", choose:"Überwachten Switch auswählen", configure:"Switch im Karteneditor auswählen und Dashboard speichern.", switchLabel:"Switch", titleLabel:"Titel", columnsLabel:"Spalten", historyLabel:"Verlaufszeitraum",animateLeds:"Port-LEDs animieren",ledHint:"Blinken zeigt Datenverkehr der letzten Messung, keine Echtzeitpakete.", unavailableSwitch:"Konfigurierter Switch (derzeit nicht verfügbar)", empty:"Keine aktuellen Beobachtungen physischer Ports. SNMP-Überwachung und Verfügbarkeit prüfen.", waiting:"Switch-Daten werden erwartet …", active:"Aktive Ports", rx:"RX", tx:"TX", activity:"Verkehr pro Port", rate:"Datenrate", util:"Auslastung", details:"Portdetails", history:"Verkehrsverlauf", load:"Verlauf laden", loading:"Verlauf wird geladen …", noHistory:"Keine aufgezeichneten Datenraten in diesem Zeitraum.", historyError:"Verlauf nicht verfügbar. Recorder und Berechtigungen prüfen.", open:"Entität öffnen", unknown:"Unbekannt", down:"Inaktiv", up:"Aktiv", other:"Sonstige / unbekannt", speed:"Geschwindigkeit", duplex:"Duplex", errors:"Fehler RX / TX", discards:"Discards RX / TX", fcs:"FCS-Fehler", observed:"Beobachtet", scope:"Erkannte physische Ports", logical:"Weitere Schnittstellen", status:"Status", stale:"Zurückgestellt / keine frische Messung",heldRate:"Monitoring zurückgestellt – letzte gemessene Datenraten (nicht aktuell)",heldPorts:"SNMP beschäftigt – letzte gültige Portmesswerte (nicht aktuell)",lastPortSample:"Letzte Portmessung",heldUptime:"Letzte gemessene Betriebszeit (nicht aktuell)", select:"Port auswählen", noRate:"Keine gemessenen Datenraten", hour:"Std.", source:"SNMP-Beobachtungen · Keine abgeleitete Verkabelung", uptime:"Betriebszeit", uptimeHint:"SNMP sysUpTime – Zeit seit der letzten Initialisierung des Managementsystems", missing:"Nicht gemeldet",rmonWaiting:"Zentral erfasster RMON-Verlauf wird erwartet …",rmonEntry:"Kein eindeutig überwachter Switch gefunden.",rmonConnection:"Verbindung zum RMON-Speicher nicht verfügbar.",rmonCached:"Letzte RMON-Abfrage",rmonCheck:"RMON prüfen",rmonLoad:"RMON neu laden",rmonEmpty:"Kein lesbarer RMON-Verlauf für diesen Port.",rmonNoControls:"Keine lesbare RMON-Aufzeichnungskonfiguration.",rmonNoPort:"Keine RMON-Aufzeichnung für diesen Port konfiguriert.",rmonInactive:"Keine aktive RMON-Aufzeichnung für diesen Port.",rmonRowLimit:"RMON-Aufzeichnung überschreitet die sichere Lesegrenze.",rmonReadFailed:"RMON-Messwerte unvollständig oder nicht lesbar.",rmonBusy:"SNMP belegt. Neuer Versuch in 5 Sekunden.",rmonLast:"Letzte erfolgreiche RMON-Abfrage",rmonRefreshing:"RMON wird aktualisiert …",rmonUtilHint:"Vom Switch gemeldete Auslastung. Keine RX/TX-Trennung.",rmonError:"RMON-Verlauf konnte nicht gelesen werden.",rmonMin:"Mindestdatenrate",rmonUtil:"Gemeldete Auslastung",rmonHint:"32-Bit-Octet-Zähler können überlaufen; nur Mindestdatenrate. Keine RX/TX-Trennung.",rmonSamples:"Messungen",rmonIndex:"Messungsnummer",rmonControl:"Aufzeichnung",rmonHA:"Home Assistant",rmonMissing:"Keine gültigen Werte für diese Messgröße.",rmonSeconds:"s",histMin:"Min.",histMean:"Mittelwert",histMax:"Max.",histPeriod:"Zeitraum",histEstimated:"Rekonstruierter Intervallbeginn (SNMP-Uptime)",histTime:"Uhrzeit",histValid:"Gültige Messungen",histUncertain:"Unsichere Intervalle",histIncomplete:"Intervallabschluss unbestätigt",histGap:"Intervallabstand unklar"}
  };
  const RESOURCE_TEXT={
    de:{show:"Systemressourcen anzeigen",heading:"Systemressourcen",cpu_1_minute:"CPU (1 Min.)",cpu_5_minutes:"CPU (5 Min.)",memory_utilization:"RAM",empty:"Keine aktuellen Ressourcenmesswerte.",index:"Index"},
    en:{show:"Show system resources",heading:"System resources",cpu_1_minute:"CPU (1 min)",cpu_5_minutes:"CPU (5 min)",memory_utilization:"RAM",empty:"No current resource measurements.",index:"Index"}
  };
  const SECTION_IDS=["resources","ports","stats","traffic","details","history"];
  const SECTION_TEXT={
    de:{heading:"Angezeigte Bereiche",hint:"Mit dem Griff verschieben, mit dem Auge ein- oder ausblenden. Pfeile funktionieren auch per Touch.",resources:"Systemressourcen",ports:"Physische Ports",stats:"Aktive Ports / Betriebszeit",traffic:"Verkehr pro Port",details:"Portdetails",history:"Verkehrsverlauf",up:"Nach oben",down:"Nach unten",show:"Einblenden",hide:"Ausblenden",drag:"Verschieben",reset:"Standard wiederherstellen"},
    en:{heading:"Displayed sections",hint:"Drag the handle to reorder, use the eye to show or hide. Arrows also work on touch screens.",resources:"System resources",ports:"Physical ports",stats:"Active ports / Uptime",traffic:"Traffic per port",details:"Port details",history:"Traffic history",up:"Move up",down:"Move down",show:"Show",hide:"Hide",drag:"Reorder",reset:"Restore defaults"}
  };
  function sectionOrder(config){
    const given=Array.isArray(config?.section_order)?config.section_order:[];
    return [...new Set([...given.filter(id=>SECTION_IDS.includes(id)),...SECTION_IDS])];
  }
  function hiddenSections(config){
    return Array.isArray(config?.hidden_sections)?
      [...new Set(config.hidden_sections.filter(id=>id!=="resources"&&SECTION_IDS.includes(id)))]:[];
  }
  function sectionVisible(config,id){
    return id==="resources"?config?.show_resources===true:!hiddenSections(config).includes(id);
  }
  function moveSection(order,from,to){
    const result=[...order], a=result.indexOf(from), b=result.indexOf(to);
    if(a<0||b<0||a===b)return result;
    result.splice(a,1);result.splice(b,0,from);return result;
  }
  const PORT_DEVICE_TEXT={
    de:{direct:"Zuletzt beobachteter LLDP-Nachbar",neighbors:"Zuletzt beobachtete LLDP-Nachbarn",reachable:"Über Port erreichbare Geräte (FDB)",additional:"Weitere über diesen Port erreichbare Geräte (FDB)",unknown:"Gerät unbekannt",down:"Kein aktiver Link",more:"weitere"},
    en:{direct:"Last observed LLDP neighbor",neighbors:"Last observed LLDP neighbors",reachable:"Devices reachable via port (FDB)",additional:"Additional devices reachable via port (FDB)",unknown:"Device unknown",down:"No active link",more:"more"}
  };
  function portDeviceTooltip(s, language){
    const t=PORT_DEVICE_TEXT[language]||PORT_DEVICE_TEXT.en;
    if(!live(s))return t.unknown;
    if(s.state==="down"||s.attributes.if_admin_status==="down")return t.down;
    if(s.state!=="up")return t.unknown;
    const data=s.attributes.port_devices;
    const parts=[];
    const append=(label,group)=>{
      if(!group||!Number.isInteger(group.count)||group.count<1||!Array.isArray(group.devices))return;
      const names=group.devices.map(d=>d.name||d.mac).filter(Boolean);
      if(!names.length)return;
      const more=group.count-names.length;
      parts.push(label+": "+names.join(", ")+(more>0?" (+"+more+" "+t.more+")":""));
    };
    append(data?.lldp?.count===1?t.direct:t.neighbors,data?.lldp);
    // The backend already separates LLDP neighbors from other FDB devices.
    // With one named neighbor, show only the reported count of additional devices.
    if(data?.lldp?.count===1&&parts.length===1){
      if(Number.isInteger(data?.fdb?.count)&&data.fdb.count>0)
        parts.push(t.additional+": "+data.fdb.count);
    }else{
      append(t.reachable,data?.fdb);
    }
    return parts.join("\n")||t.unknown;
  }
  const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
  const numeric = v => typeof v === "number" && Number.isFinite(v) && v >= 0 ? v : null;
  const mac = v => {
    const s = String(v ?? "").replace(/[:-]/g,"").toLowerCase();
    return /^[0-9a-f]{12}$/.test(s) ? s : null;
  };
  const lang = hass => String(hass?.language || hass?.locale?.language || "en").toLowerCase().split(/[-_]/)[0] === "de" ? "de" : "en";
  const live = s => s && !["unknown","unavailable"].includes(s.state) && s.attributes?.monitoring_refresh_status === "observed";
  // The backend owns expiry and target validity. Only an explicitly retained
  // observation may be displayed as historical, never a failed or missing one.
  const retainedPort = s => ["up","down","testing","dormant","not_present","lower_layer_down"].includes(s?.state) && s.attributes?.monitoring_refresh_status === "deferred_snmp_busy";
  const held = s => retainedPort(s) && s.state === "up";
  function uptimeObservation(s){
    const value=(typeof s?.state==="string"&&s.state.trim()!=="")?numeric(Number(s.state)):null;
    const retained=value!==null&&s.attributes?.monitoring_refresh_status==="deferred_snmp_busy";
    return {value:live(s)||retained?value:null,retained};
  }
  function formatTimestamp(value,hass,full=true){
    const ms=typeof value==="number"?value:typeof value==="string"&&value.trim()?Date.parse(value):NaN;
    if(!Number.isFinite(ms)||!Number.isFinite(new Date(ms).getTime()))return "—";
    const date=new Date(ms),locale=hass?.locale||{};
    const language=locale.language||hass?.language||undefined;
    const timeZone=locale.time_zone==="local"?undefined:hass?.config?.time_zone;
    const formatter=(language,options)=>{
      try{return new Intl.DateTimeFormat(language,{...options,timeZone});}
      catch(e){
        // Invalid locale or timezone: do not prevent rendering the card.
        try{return new Intl.DateTimeFormat(undefined,{...options,timeZone});}
        catch(e){return new Intl.DateTimeFormat(undefined,options);}
      }
    };
    const timeLanguage=locale.time_format==="system"?undefined:language;
    const timeOptions={hour:"2-digit",minute:"2-digit",...(full?{second:"2-digit"}:{})};
    if(locale.time_format==="12")timeOptions.hourCycle="h12";
    if(locale.time_format==="24")timeOptions.hourCycle="h23";
    const time=formatter(timeLanguage,timeOptions).format(date);
    if(!full)return time;
    const dateFormatter=formatter(locale.date_format==="system"?undefined:language,
      {day:"2-digit",month:"2-digit",year:"numeric"});
    let dateText=dateFormatter.format(date);
    if(["DMY","MDY","YMD"].includes(locale.date_format)){
      const parts=dateFormatter.formatToParts(date);
      const values=Object.fromEntries(parts.filter(p=>["day","month","year"].includes(p.type)).map(p=>[p.type,p.value]));
      const separator=parts.find(p=>p.type==="literal")?.value||"/";
      const keys={D:"day",M:"month",Y:"year"};
      if(values.day&&values.month&&values.year)
        dateText=[...locale.date_format].map(k=>values[keys[k]]).join(separator);
    }
    return dateText+", "+time;
  }
  const metric = (s,key) => (live(s) || held(s)) && s.state === "up" ? numeric(s.attributes[key]) : null;
  function formatUptime(seconds, language) {
    if (numeric(seconds)===null) return "—";
    const total=Math.floor(seconds), days=Math.floor(total/86400),
      hours=Math.floor(total%86400/3600), minutes=Math.floor(total%3600/60);
    const units=language==="de"?[days===1?"Tag":"Tage","Std.","Min.","Sek."]:[days===1?"day":"days","h","min","s"];
    const parts=[];
    if(days)parts.push(days+" "+units[0]);
    if(days||hours)parts.push(hours+" "+units[1]);
    if(days||hours||minutes)parts.push(minutes+" "+units[2]);
    else parts.push(total+" "+units[3]);
    return parts.join(", ");
  }
  const cmp = (a,b) => String(a).localeCompare(String(b), "en", {numeric:true, sensitivity:"base"});
  const label = s => s.attributes.switch_port_label || s.attributes.if_name || s.attributes.if_description || String(s.attributes.if_index);
  const known = s => live(s) || retainedPort(s) ? s.state : "unknown";
  const speed = s => live(s) || retainedPort(s) ? numeric(s.attributes.reported_speed_bps) : null;
  const collect = states => {
    const groups = new Map();
    for (const [id,s] of Object.entries(states || {})) {
      if (!id.startsWith("sensor.")) continue;
      const a = s?.attributes || {}, m = mac(a.switch_mac);
      if (!m || !["status","uptime"].includes(a.switch_monitoring_kind)) continue;
      if (!groups.has(m)) groups.set(m,{mac:m,ports:[],other:[],uptime:null});
      const g = groups.get(m);
      if (a.switch_monitoring_kind === "uptime") { g.uptime = s; continue; }
      if (!Number.isInteger(a.if_index) || a.if_index < 1) continue;
      (a.if_connector_present === true && a.interface_scope === "physical_connector" ? g.ports : g.other).push(s);
    }
    for (const g of groups.values()) {
      // Only a unique explicitly reported ifIndex is eligible for a port.
      const counts = new Map();
      for (const s of [...g.ports,...g.other]) counts.set(s.attributes.if_index,(counts.get(s.attributes.if_index)||0)+1);
      g.ports = g.ports.filter(s => counts.get(s.attributes.if_index) === 1);
      g.other = g.other.filter(s => counts.get(s.attributes.if_index) === 1);
      const sort = (a,b) => cmp(label(a),label(b)) || a.attributes.if_index-b.attributes.if_index;
      g.ports.sort(sort); g.other.sort(sort);
    }
    return groups;
  };
  // Resource values are already validated and expired by the backend.
  // Never sum processor indices, derive averages, or identify by entity name.
  function resourceMeasurements(states, chosen){
    if(!chosen)return [];
    const metrics=["cpu_1_minute","cpu_5_minutes","memory_utilization"];
    const found=new Map(),duplicates=new Set();
    for(const [id,s] of Object.entries(states||{})){
      if(!id.startsWith("sensor."))continue;
      const a=s?.attributes||{},kind=a.resource_metric,index=a.resource_index;
      if(mac(a.switch_mac)!==chosen||!metrics.includes(kind)||typeof index!=="string"||
         !/^[1-9][0-9]{0,9}$/.test(index)||typeof a.provider!=="string"||!a.provider||
         a.unit_of_measurement!=="%"||typeof s.state!=="string"||!s.state.trim())continue;
      const value=Number(s.state);
      if(!Number.isFinite(value)||value<0||value>100)continue;
      const key=JSON.stringify([a.provider,kind,index]);
      if(found.has(key)){duplicates.add(key);continue;}
      found.set(key,{kind,index,provider:a.provider,value,observed_at:a.observed_at,source:a.source});
    }
    return [...found.entries()].filter(([key])=>!duplicates.has(key)).map(([,row])=>row)
      .sort((a,b)=>metrics.indexOf(a.kind)-metrics.indexOf(b.kind)||cmp(a.index,b.index)||cmp(a.provider,b.provider));
  }
  function resourceMarkup(rows,hass,format){
    const t=RESOURCE_TEXT[lang(hass)];
    const tiles=rows.map(row=>{
      const same=rows.filter(other=>other.kind===row.kind);
      const label=t[row.kind]+(same.length>1?" · "+t.index+" "+row.index:"")+
        (same.filter(other=>other.index===row.index).length>1?" · "+row.provider:"");
      const title=[label,row.source,formatTimestamp(row.observed_at,hass)].filter(Boolean).join(" · ");
      return '<div class="resource-tile" title="'+esc(title)+'"><small>'+esc(label)+'</small><strong>'+
        esc(format(row.value,"%"))+'</strong><div class="resource-track" aria-hidden="true"><i style="width:'+
        row.value+'%"></i></div></div>';
    }).join("");
    return '<div class="section resource-section"><div class="subheading">'+esc(t.heading)+'</div>'+
      (tiles?'<div class="resource-grid">'+tiles+'</div>':'<small class="muted">'+esc(t.empty)+'</small>')+'</div>';
  }
  const formatMac = m => m.match(/.{2}/g).join(":").toUpperCase();
  function switchChoices(states, groups=collect(states), configuredMac=null) {
    // MAC remains the identity. Labels come from the backend host status,
    // never from a parsed entity ID or inferred topology.
    const labels = new Map();
    for (const [id,s] of Object.entries(states || {})) {
      if (!id.startsWith("sensor.")) continue;
      const a=s?.attributes||{}, m=mac(a.mac);
      if (!m || a.device_type!=="switch") continue;
      const name=[a.display_name,a.dns_name,a.name].find(v=>typeof v==="string"&&v.trim());
      if (!name) continue;
      if (!labels.has(m)) labels.set(m,new Set());
      labels.get(m).add(name.trim());
    }
    const keys=new Set(groups.keys());
    if(configuredMac)keys.add(configuredMac);
    const result=[...keys].map(m=>{
      const names=labels.get(m);
      return {mac:m,name:names?.size===1?[...names][0]:formatMac(m)};
    });
    const counts=new Map();
    for(const choice of result)counts.set(choice.name.toLowerCase(),(counts.get(choice.name.toLowerCase())||0)+1);
    return result.map(c=>({...c,label:counts.get(c.name.toLowerCase())>1?c.name+" ("+formatMac(c.mac)+")":c.name}))
      .sort((a,b)=>cmp(a.label,b.label)||cmp(a.mac,b.mac));
  }
  function orderPorts(ports, rows) {
    if (!rows) return [{ports, explicit:false}];
    const byIndex = new Map(ports.map(s=>[s.attributes.if_index,s]));
    const out = [];
    for (const row of rows) {
      const current = [];
      for (const i of row) if (byIndex.has(i)) { current.push(byIndex.get(i)); byIndex.delete(i); }
      if (current.length) out.push({ports:current,explicit:true});
    }
    const remaining = ports.filter(s=>byIndex.has(s.attributes.if_index));
    if (remaining.length) out.push({ports:remaining,explicit:false});
    return out;
  }
  function historyPoints(rows, start, end) {
    // Recorder stores actual observations. Do not invent a zero for missing
    // rates or extend an old observation to the start/end of the time window.
    const result = new Map();
    for (const row of rows || []) {
      const a = row?.attributes || {};
      const t = Date.parse(a.observed_at || row?.last_updated || row?.last_changed || "");
      if (!Number.isFinite(t) || t < start || t > end) continue;
      const valid = row.state === "up" && a.monitoring_refresh_status === "observed";
      const point = {t,rx:valid?numeric(a.rx_rate_mbps):null,tx:valid?numeric(a.tx_rate_mbps):null};
      // A deferred copy of an earlier observation must not overwrite it.
      if (a.monitoring_refresh_status === "deferred_snmp_busy" && result.has(t)) continue;
      result.set(t,point);
    }
    return [...result.values()].sort((a,b)=>a.t-b.t);
  }
  function segments(points,key,maxGap=180000) {
    const parts = []; let part = [];
    for (const p of points) {
      if (p[key] === null || (part.length && p.t-part[part.length-1].t>maxGap)) {
        if (part.length) parts.push(part);
        part=[];
      }
      if (p[key] !== null) part.push(p);
    }
    if (part.length) parts.push(part);
    return parts;
  }
  function historyScale(points) {
    const peak=points.reduce((max,p)=>Math.max(max,p.rx??0,p.tx??0),0);
    const raw=Math.max(peak,0.001)/4, magnitude=10**Math.floor(Math.log10(raw));
    const step=[1,2,2.5,5,10].map(v=>v*magnitude).find(v=>v>=raw)||10*magnitude;
    return {step,max:step*4,peak};
  }
  class SwitchCard extends HTMLElement {
    constructor(){super(); this.attachShadow({mode:"open"}); this._mode="rate"; this._hours=24; this._token=0; this._history=null; this._signature=""; this._queued=false; this._historySource="ha";this._historyQueued=false;this._historyPending=false;}
    setConfig(config) {
      const m = config.switch_mac == null ? null : mac(config.switch_mac);
      if (config.switch_mac != null && !m) throw Error("switch_mac must be a MAC address");
      const columns = config.columns ?? 24;
      if (!Number.isInteger(columns) || columns<2 || columns>24) throw Error("columns must be an integer from 2 to 24");
      const rows = config.port_rows;
      if (rows != null && (!Array.isArray(rows) || rows.some(r=>!Array.isArray(r)||!r.length||r.some(i=>!Number.isInteger(i)||i<1))||new Set(rows.flat()).size!==rows.flat().length)) throw Error("port_rows must contain unique observed ifIndex values");
      if (config.history_hours != null && ![1,6,24].includes(config.history_hours)) throw Error("history_hours must be 1, 6 or 24");
      if (config.animate_leds != null && typeof config.animate_leds !== "boolean") throw Error("animate_leds must be a boolean");
      if (config.show_resources != null && typeof config.show_resources !== "boolean") throw Error("show_resources must be a boolean");
      this.config={...config,switch_mac:m,columns,port_rows:rows,animate_leds:config.animate_leds??true,show_resources:config.show_resources??false,section_order:sectionOrder(config),hidden_sections:hiddenSections(config)};
      this._selected=null; this._hours=config.history_hours??24; this._resetHistory(); this._signature=""; this._schedule();
    }
    static getStubConfig(){return {columns:24,history_hours:24,animate_leds:true,show_resources:false};}
    static getConfigElement(){return document.createElement(EDITOR_TAG);}
    getCardSize(){return 8;}
    getGridOptions(){return {columns:"full",rows:"auto"};}
    connectedCallback(){
      if(typeof ResizeObserver!=="undefined"&&!this._resize){
        this._resize=new ResizeObserver(()=>this._schedule());this._resize.observe(this);
      }
      this._rmonVisibility=()=>{if(!document.hidden)this._ensureHistory();};
      if(typeof document!=="undefined")document.addEventListener("visibilitychange",this._rmonVisibility);
      this._schedule();
    }
    disconnectedCallback(){
      this._resize?.disconnect();this._resize=null;this._token++;this._loading=false;this._history=null;this._historyError=false;this._signature="";
      if(typeof document!=="undefined"&&this._rmonVisibility)document.removeEventListener("visibilitychange",this._rmonVisibility);
      this._rmonVisibility=null;
      this._stopRmon();
    }
    set hass(value){
      if(this._hass?.connection!==value?.connection)this._resetHistory();
      this._hass=value;this._schedule();
    }
    _t(k){return TEXT[lang(this._hass)][k]||k;}
    _fmt(v,unit=""){return v===null||v===undefined?"—":new Intl.NumberFormat(lang(this._hass),{maximumFractionDigits:2}).format(v)+(unit?" "+unit:"");}
    _resetHistory(){
      this._token++;this._loading=false;this._history=null;this._historyError=false;
      this._stopRmon();
      this._rmonMetric??="minimum_rate_mbps";
    }
    _stopRmon(){
      const token=this._rmonSubscription;
      this._rmonSubscription=null;
      if(token?.unsubscribe)Promise.resolve().then(()=>token.unsubscribe()).catch(()=>{});
      this._rmon=null;this._rmonStatus=null;this._rmonLast=null;this._rmonControl=null;
    }
    _ensureRmon(current,chosen){
      if(!sectionVisible(this.config,"history")){if(this._rmonSubscription)this._stopRmon();return;}
      const connection=this._hass?.connection,index=current?.attributes?.if_index;
      if(!this.isConnected||!chosen||!Number.isInteger(index)||index<1){
        if(this._rmonSubscription)this._stopRmon();
        return;
      }
      const key=JSON.stringify([this.config.entry_id||null,chosen,index]);
      // Keep exactly one passive subscription for the selected port once the
      // RMON tab has been opened. Switching tabs does not discard its data.
      if(this._rmonSubscription?.key===key)return;
      this._stopRmon();
      if(this._historySource!=="rmon")return;
      if(typeof connection?.subscribeMessage!=="function"){
        this._rmonStatus="connection_error";return;
      }
      const token={key,unsubscribe:null};this._rmonSubscription=token;
      this._rmonStatus="waiting_for_history";
      const msg={type:"fritzbox_network_insight/subscribe_rmon_history",mac:formatMac(chosen),if_index:index};
      if(this.config.entry_id)msg.entry_id=this.config.entry_id;
      // This subscription reads the existing backend cache only. It never
      // starts a switch query, and port changes cannot alter the backend schedule.
      void (async()=>{
        try{
          const unsubscribe=await connection.subscribeMessage(data=>{
            if(this._rmonSubscription!==token||!this.isConnected)return;
            this._rmonStatus=data?.result||"connection_error";
            this._rmonLast=data?.observed_at||null;
            this._rmon=data?.result==="history_observed"&&Array.isArray(data.history_controls)?
              data.history_controls.filter(row=>Array.isArray(row.points)&&row.points.length):null;
            if(!this._rmon?.some(row=>row.history_index===this._rmonControl))
              this._rmonControl=this._rmon?.[0]?.history_index??null;
            if(this._historySource==="rmon")this._schedule();
          },msg);
          if(this._rmonSubscription!==token||!this.isConnected){
            await unsubscribe();return;
          }
          token.unsubscribe=unsubscribe;
        }catch(e){
          if(this._rmonSubscription!==token)return;
          this._rmon=null;this._rmonControl=null;this._rmonLast=null;
          this._rmonStatus="connection_error";if(this._historySource==="rmon")this._schedule();
        }
      })();
    }
    _ensureHistory(){
      if(!sectionVisible(this.config,"history")||!this.isConnected||!this._selected||this._historySource==="rmon"||this._loading||this._historyPending||this._history||this._historyError||this._historyQueued||typeof this._hass?.callApi!=="function")return;
      if(typeof document!=="undefined"&&document.hidden)return;
      this._historyQueued=true;
      queueMicrotask(()=>{
        this._historyQueued=false;
        if(sectionVisible(this.config,"history")&&this.isConnected&&this._historySource!=="rmon"&&!this._history&&!this._historyError&&!(typeof document!=="undefined"&&document.hidden))void this._loadHistory();
      });
    }
    _schedule(){
      if(this._queued)return;
      this._queued=true;
      queueMicrotask(()=>{this._queued=false;if(this.isConnected&&this.config&&this._hass)this._render();});
    }
    _groups(){return collect(this._hass?.states);}
    _render(force=false){
      const groups=this._groups(), choices=switchChoices(this._hass?.states,groups,this.config.switch_mac);
      const chosen=this.config.switch_mac||(choices.length===1?choices[0].mac:null);
      const chosenLabel=choices.find(c=>c.mac===chosen)?.label||(chosen?formatMac(chosen):"");
      const group=groups.get(chosen), ports=group?.ports||[], other=group?.other||[];
      const resources=sectionVisible(this.config,"resources")?resourceMeasurements(this._hass.states,chosen):null;
      const selected=ports.find(s=>s.entity_id===this._selected);
      if(!selected){const next=ports.find(s=>known(s)==="up")||ports[0];if(this._selected!==(next?.entity_id||null)){this._selected=next?.entity_id||null;this._resetHistory();}}
      const current=ports.find(s=>s.entity_id===this._selected);
      this._ensureHistory();
      this._ensureRmon(current,chosen);
      const signature=JSON.stringify([Math.round(this.clientWidth||600),lang(this._hass),this._hass?.locale,this._hass?.config?.time_zone,choices,chosen,ports,other,group?.uptime,resources,this.config.section_order,this.config.hidden_sections,this._selected,this._mode,this._hours,this._historySource,this._historySource==="ha"?[this._loading,this._historyError,this._history,this._historyPending]:[this._rmon,this._rmonStatus,this._rmonControl,this._rmonMetric,this._rmonLast]]);
      if(!force&&signature===this._signature)return;
      this._signature=signature;
      const t=k=>esc(this._t(k)), f=(v,u)=>esc(this._fmt(v,u)), isSelected=s=>s.entity_id===this._selected;
      const count=ports.filter(s=>known(s)==="up").length;
      const retainedPorts=ports.filter(retainedPort);
      const retainedStamps=[...new Set(retainedPorts.map(s=>formatTimestamp(s.attributes.observed_at,this._hass)))];
      const retainedNote=retainedPorts.length?'<p class="held-note" role="status">'+t("heldPorts")+' · '+t("lastPortSample")+': '+esc(retainedStamps.join(", "))+'</p>':"";
      const portMarkup=s=>{
        const state=known(s), bps=speed(s), color=state==="up"?(bps===null?"unknown":bps<1e9?"amber":"green"):state==="down"?"down":"unknown";
        // A visual indication of the last observed traffic, never packet timing.
        const animate=this.config.animate_leds&&live(s)&&["green","amber"].includes(color)&&
          ["rx_rate_mbps","tx_rate_mbps"].some(key=>(metric(s,key)??0)>0);
        const title=String(label(s))+" · "+state+" · "+this._fmt(bps===null?null:bps/1e6,"Mbit/s")+"\n"+(retainedPort(s)?this._t("heldPorts")+" · "+this._t("lastPortSample")+": "+formatTimestamp(s.attributes.observed_at,this._hass):portDeviceTooltip(s,lang(this._hass)))+(animate?"\n"+this._t("ledHint"):"");
        return '<button class="port '+color+(isSelected(s)?" selected":"")+(retainedPort(s)?" held-port":"")+(animate?" led-activity":"")+'" data-port="'+esc(s.entity_id)+'" title="'+esc(title)+'" aria-label="'+esc(title)+'" aria-pressed="'+isSelected(s)+'"><span class="portlabel">'+esc(label(s))+'</span><span class="socket"><i></i><span></span></span><small>'+f(bps===null?null:bps/1e6,"M")+'</small></button>';
      };
      const portRows=orderPorts(ports,this.config.port_rows).map(row=>'<div class="ports" style="--columns:'+Math.min(this.config.columns,Math.max(1,row.explicit?row.ports.length:this.config.columns))+'">'+row.ports.map(portMarkup).join("")+'</div>').join("");
      const unit=this._mode==="util"?"%":"Mbit/s", keys=this._mode==="util"?["rx_utilization_percent","tx_utilization_percent"]:["rx_rate_mbps","tx_rate_mbps"];
      let maximum=this._mode==="util"?100:1, haveRate=false;
      const haveHeld=ports.some(s=>held(s)&&keys.some(k=>metric(s,k)!==null));
      for(const s of ports)for(const k of keys){const v=metric(s,k);if(v!==null){maximum=Math.max(maximum,v);haveRate=true;}}
      // Keep subpixel positive measurements visible without changing the scale,
      // zero values, missing data or the actual measurements in the tooltip.
      const bars=ports.map(s=>{
        const values=keys.map(k=>metric(s,k));
        const retained=held(s)&&values.some(v=>v!==null);
        const description=label(s)+" · RX "+this._fmt(values[0],unit)+" / TX "+this._fmt(values[1],unit)+(retained?" · "+this._t("heldRate")+" · "+formatTimestamp(s.attributes.observed_at,this._hass):"");
        return '<button class="bar-item'+(isSelected(s)?" selected":"")+(retained?" held":"")+'" data-port="'+esc(s.entity_id)+'" title="'+esc(description)+'" aria-label="'+esc(description)+'"><span class="bar-pair">'+values.map((v,i)=>v===null?'<i class="missing-bar">—</i>':'<i class="'+(i?"tx":"rx")+'" style="height:'+Math.max(0,Math.min(100,v/maximum*100))+'%'+(v>0?";min-height:2px":"")+'"></i>').join("")+'</span><span class="barlabel">'+esc(label(s))+'</span></button>';
      }).join("");
      const attr=current?.attributes||{}, read=k=>live(current)?attr[k]:null, nums=(a,b)=>f(numeric(read(a)))+" / "+f(numeric(read(b)));
      const details=current?'<div class="port-devices">'+esc(portDeviceTooltip(current,lang(this._hass)))+'</div><div class="detail-grid">'+[
        [t("status"),esc(known(current))],[t("speed"),f(speed(current)===null?null:speed(current)/1e6,"Mbit/s")],[t("duplex"),esc(read("dot3_duplex_status")??"—")],
        ["RX / TX",f(metric(current,"rx_rate_mbps"))+" / "+f(metric(current,"tx_rate_mbps"),"Mbit/s")],
        [t("util"),f(metric(current,"rx_utilization_percent"))+" / "+f(metric(current,"tx_utilization_percent"),"%")],
        [t("errors"),nums("if_in_errors","if_out_errors")],[t("discards"),nums("if_in_discards","if_out_discards")],[t("fcs"),f(numeric(read("dot3_fcs_errors")))]
      ].map(([k,v])=>'<div><small>'+k+'</small><strong>'+v+'</strong></div>').join("")+'</div><div class="muted">'+t("observed")+": "+esc(formatTimestamp(attr.observed_at,this._hass))+(!live(current)?" · "+t("stale"):"")+'</div>':"<p>"+t("select")+"</p>";
      const uptime=group?.uptime, uptimeSample=uptimeObservation(uptime);
      const uptimeNote=uptimeSample.retained?this._t("heldUptime")+" · "+formatTimestamp(uptime.attributes.observed_at,this._hass):"";
      const renderSection={
        resources:()=>resources!==null&&chosen?resourceMarkup(resources,this._hass,(v,u)=>this._fmt(v,u)):"",
        ports:()=>'<div class="section"><div class="subheading"><span>'+t("scope")+'</span><strong>'+t("active")+": "+count+" / "+ports.length+'</strong></div>'+retainedNote+portRows+'<div class="legend"><span class="green-dot">● '+t("up")+' ≥ 1 Gbit/s</span><span class="amber-dot">● '+t("up")+' &lt; 1 Gbit/s</span><span class="gray-dot">● '+t("other")+'</span><span>'+t("down")+' = '+ports.filter(s=>known(s)==="down").length+'</span></div>'+(this.config.animate_leds?'<div class="muted led-note">'+t("ledHint")+'</div>':"")+'</div>',
        stats:()=>'<div class="stats"><div><small>'+t("active")+'</small><strong>'+count+" / "+ports.length+'</strong></div><div title="'+esc(this._t("uptimeHint")+(uptimeNote?"\n"+uptimeNote:""))+'"><small>'+t("uptime")+'</small><strong>'+esc(formatUptime(uptimeSample.value,lang(this._hass)))+'</strong>'+(uptimeNote?'<small class="held-note">'+esc(uptimeNote)+'</small>':"")+'</div><div><small>'+t("logical")+'</small><strong>'+other.length+'</strong></div></div>',
        traffic:()=>'<div class="section"><div class="subheading"><span>'+t("activity")+'</span><div class="controls"><button data-mode="rate" aria-pressed="'+(this._mode==="rate")+'">'+t("rate")+'</button><button data-mode="util" aria-pressed="'+(this._mode==="util")+'">'+t("util")+'</button></div></div><small class="muted">'+f(maximum,unit)+' · '+(haveRate?"":t("noRate"))+'</small>'+(haveHeld?'<p class="held-note" role="status">'+t("heldRate")+'</p>':"")+'<div class="bar-scroll"><div class="bars">'+bars+'</div></div><div class="legend"><span class="rx-text">■ RX</span><span class="tx-text">■ TX</span><span>— '+t("missing")+'</span></div></div>',
        details:()=>'<div class="section"><div class="subheading"><span>'+t("details")+(current?" · "+esc(label(current)):"")+'</span>'+(current?'<button id="more">'+t("open")+'</button>':"")+'</div>'+details+'</div>',
        history:()=>'<div class="section history-section"><div class="subheading"><span>'+t("history")+(current?" · "+esc(label(current)):"")+'</span></div>'+this._historyControls()+ (this._historySource==="rmon"?this._rmonMarkup():this._historyMarkup())+'</div>',
      };
      const content=sectionOrder(this.config).filter(id=>sectionVisible(this.config,id)&&(id==="resources"||ports.length)).map(id=>renderSection[id]()).join("");
      this.shadowRoot.innerHTML='<style>'+STYLE+'</style><ha-card><div class="heading"><div><h2>'+esc(this.config.title||this._t("title"))+'</h2><small>'+esc(chosenLabel)+'</small></div></div>'+
      content+(!ports.length?'<p class="empty">'+t(!chosen&&choices.length>1?"configure":chosen&&!group?"waiting":"empty")+'</p>':"")+
      '<small class="muted footer">'+t("source")+'</small></ha-card>';
      this.shadowRoot.querySelectorAll("[data-port]").forEach(b=>b.onclick=()=>{if(this._selected!==b.dataset.port){this._selected=b.dataset.port;this._resetHistory();this._render(true);}});
      this.shadowRoot.querySelectorAll("[data-mode]").forEach(b=>b.onclick=()=>{this._mode=b.dataset.mode;this._render(true);});
      const hours=this.shadowRoot.getElementById("hours");if(hours)hours.onchange=()=>{this._hours=Number(hours.value);this._token++;this._history=null;this._historyError=false;this._loading=false;this._render(true);};
      const refresh=this.shadowRoot.getElementById("history-refresh");
      if(refresh)refresh.onclick=()=>{if(this._historySource==="ha")this._loadHistory();};
      this.shadowRoot.querySelectorAll("[data-history-source]").forEach(b=>b.onclick=()=>{if(this._historySource!==b.dataset.historySource){
        this._historySource=b.dataset.historySource;
        // A tab change is not a new port or period. Retain the current
        // Recorder result and allow an in-flight request to finish safely.
        this._render(true);
      }});
      const control=this.shadowRoot.getElementById("rmon-control");if(control)control.onchange=()=>{this._rmonControl=Number(control.value);this._render(true);};
      const metricSelect=this.shadowRoot.getElementById("rmon-metric");if(metricSelect)metricSelect.onchange=()=>{this._rmonMetric=metricSelect.value;this._render(true);};
      const more=this.shadowRoot.getElementById("more");if(more)more.onclick=()=>this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:this._selected},bubbles:true,composed:true}));
    }
    _historyControls(){
      const t=k=>esc(this._t(k));
      const available=Array.isArray(this._rmon)&&this._rmon.length>0;
      const rmon=this._historySource==="rmon";
      const tabs='<div class="controls"><button data-history-source="ha" aria-pressed="'+!rmon+'">'+t("rmonHA")+'</button><button data-history-source="rmon" aria-pressed="'+rmon+'">RMON</button></div>';
      const ha=!rmon?'<select id="hours" aria-label="'+t("history")+'">'+[1,6,24].map(h=>'<option value="'+h+'"'+(h===this._hours?" selected":"")+'>'+h+" "+t("hour")+'</option>').join("")+'</select>':"";
      const selectors=rmon&&available?
        (this._rmon.length>1?'<select id="rmon-control" aria-label="'+t("rmonControl")+'">'+this._rmon.map(r=>'<option value="'+r.history_index+'"'+(r.history_index===this._rmonControl?" selected":"")+'>'+t("rmonControl")+' '+r.history_index+'</option>').join("")+'</select>':"")+
        '<select id="rmon-metric" aria-label="'+t("rate")+'"><option value="minimum_rate_mbps"'+(this._rmonMetric==="minimum_rate_mbps"?" selected":"")+'>'+t("rmonMin")+'</option><option value="utilization_percent"'+(this._rmonMetric==="utilization_percent"?" selected":"")+'>'+t("rmonUtil")+'</option></select>':"";
      const refreshLabel=t("load");
      return '<div class="controls">'+tabs+ha+selectors+(!rmon?'<button id="history-refresh" title="'+refreshLabel+'" aria-label="'+refreshLabel+'"'+(this._historyPending?" disabled":"")+'><span aria-hidden="true">↻</span></button>':"")+'</div>'+
        (rmon&&this._rmonLast?'<div class="muted">'+t("rmonCached")+': '+esc(this._historyDate(Date.parse(this._rmonLast),true))+'</div>':"")+
        (rmon&&!available?'<p class="muted">'+t(({no_history_for_port:"rmonNoPort",invalid_entry:"rmonEntry",invalid_target:"rmonEntry",connection_error:"rmonConnection",history_observed:"rmonEmpty"})[this._rmonStatus]||"rmonWaiting")+'</p>':"");
    }
    _historyDate(ms,full=false){
      return formatTimestamp(ms,this._hass,full);
    }
    _historyStats(stats,unit){
      const t=k=>esc(this._t(k)),f=v=>numeric(v)===null?"—":esc(new Intl.NumberFormat(lang(this._hass),{maximumFractionDigits:3}).format(v))+" "+esc(unit);
      return ["min","mean","max"].map((k,i)=>'<span>'+t(["histMin","histMean","histMax"][i])+' '+f(stats?.[k])+'</span>').join("");
    }
    _historyHitZones(points,x,left,right,top,bottom,describe){
      // Native SVG title tooltips cover the nearest actual observation;
      // no interpolated values, including over gaps.
      return points.map((p,i)=>{
        const px=x(p),l=Math.max(left,i?(x(points[i-1])+px)/2:px-5,px-9),r=Math.min(right,i+1<points.length?(x(points[i+1])+px)/2:px+5,px+9);
        return r>l?'<rect x="'+l+'" y="'+top+'" width="'+(r-l)+'" height="'+(bottom-top)+'" fill="transparent"><title>'+esc(describe(p))+'</title></rect>':"";
      }).join("");
    }
    _rmonMarkup(){
      const t=k=>esc(this._t(k)),r=this._rmon?.find(row=>row.history_index===this._rmonControl);
      if(!r)return "";
      const key=this._rmonMetric,util=key==="utilization_percent",unit=util?"%":"Mbit/s";
      const timeAxis=r.time_axis==="estimated_sys_uptime"&&r.points.every(p=>Number.isFinite(p.timestamp_ms));
      const points=r.points.filter(p=>Number.isInteger(p.sample_index)&&p.sample_index>0)
        .map(p=>({t:timeAxis?p.timestamp_ms:p.sample_index,index:p.sample_index,quality:p.time_quality,rx:numeric(p[key]),tx:null})).sort((a,b)=>a.t-b.t);
      if(!points.some(p=>p.rx!==null))return '<p class="muted">'+t("rmonMissing")+'</p>';
      const width=Math.max(280,Math.round((this.clientWidth||600)-60)),height=220,left=65,right=width-12,top=18,bottom=height-38;
      const start=points[0].t,end=Math.max(start+1,points[points.length-1].t),{max,step}=historyScale(points);
      const x=p=>left+(right-left)*(p.t-start)/(end-start),y=v=>bottom-(bottom-top)*v/max;
      const format=v=>new Intl.NumberFormat(lang(this._hass),{maximumFractionDigits:Math.min(6,Math.max(0,Math.ceil(-Math.log10(step))+1))}).format(v);
      const traces=segments(points,"rx",timeAxis?r.interval_seconds*1000+1:1).map(part=>{
        const coords=part.map(p=>x(p).toFixed(2)+","+y(p.rx).toFixed(2)).join(" ");
        return part.length===1?'<circle cx="'+x(part[0])+'" cy="'+y(part[0].rx)+'" r="2" fill="#eab54d"/>':'<polygon points="'+x(part[0])+','+bottom+' '+coords+' '+x(part[part.length-1])+','+bottom+'" fill="#eab54d" opacity=".10"/><polyline fill="none" stroke="#eab54d" stroke-width="1.5" points="'+coords+'"/>';
      }).join("");
      const ticks=Array.from({length:5},(_,i)=>'<line x1="'+left+'" x2="'+right+'" y1="'+y(step*i)+'" y2="'+y(step*i)+'" stroke="#28485b"/><text x="'+(left-8)+'" y="'+(y(step*i)+4)+'" text-anchor="end">'+esc(format(step*i))+'</text>').join("");
      const intervals=Math.max(1,Math.min(end-start,12,Math.floor((right-left)/75)));
      const labels=Array.from({length:intervals+1},(_,i)=>{
        const value=Math.round(start+(end-start)*i/intervals),px=x({t:value});
        return '<line x1="'+px+'" x2="'+px+'" y1="'+top+'" y2="'+bottom+'" stroke="#28485b" opacity=".45"/><text x="'+px+'" y="'+(bottom+16)+'" text-anchor="'+(i===0?"start":i===intervals?"end":"middle")+'">'+esc(timeAxis?this._historyDate(value):value)+'</text>';
      }).join("");
      const stats=r.statistics?.[key],period=timeAxis&&Number.isFinite(r.period_start_ms)&&Number.isFinite(r.period_end_ms)?'<div class="muted">'+t("histPeriod")+': '+esc(this._historyDate(r.period_start_ms,true))+' – '+esc(this._historyDate(r.period_end_ms,true))+' · '+t("histEstimated")+'</div>':"";
      const hit=this._historyHitZones(points,x,left,right,top,bottom,p=>(timeAxis?this._historyDate(p.t,true):this._t("rmonIndex")+" "+p.index)+" · "+(p.quality==="completion_unconfirmed"?this._t("histIncomplete"):p.quality==="interval_spacing_uncertain"?this._t("histGap"):p.rx===null?"—":format(p.rx)+" "+unit));
      const quality=r.time_diagnostics||{},warnings=[["histUncertain",quality.uncertain_interval_count],["histIncomplete",quality.unconfirmed_completion_count]].filter(([,n])=>Number.isInteger(n)&&n>0).map(([k,n])=>t(k)+": "+n).join(" · ");
      return '<div class="history-summary"><span>RMON · '+t("rmonSamples")+': '+esc(r.observed_sample_count)+' · '+esc(r.interval_seconds??"—")+' '+t("rmonSeconds")+'</span><span>'+t(util?"rmonUtil":"rmonMin")+'</span>'+this._historyStats(stats,unit)+(stats?'<span>'+t("histValid")+': '+esc(stats.count)+'</span>':"")+'</div>'+period+(warnings?'<div class="muted">'+warnings+'</div>':"")+'<svg class="history" viewBox="0 0 '+width+' '+height+'" role="img" aria-label="'+t(util?"rmonUtil":"rmonMin")+'"><text x="4" y="12">'+unit+'</text>'+ticks+labels+traces+hit+'<text x="'+((left+right)/2)+'" y="'+(height-4)+'" text-anchor="middle">'+t(timeAxis?"histTime":"rmonIndex")+'</text></svg><p class="muted">'+t(util?"rmonUtilHint":"rmonHint")+'</p>';
    }
    async _loadHistory(){
      if(!sectionVisible(this.config,"history")||!this.isConnected||!this._selected||this._loading||this._historyPending||this._historySource==="rmon"||typeof this._hass?.callApi!=="function")return;
      const id=this._selected, token=++this._token,end=Date.now(),start=end-this._hours*3600000;
      this._historyPending=true;this._loading=true;this._history=null;this._historyError=false;this._render(true);
      try{
        const data=await this._hass.callApi("GET","history/period/"+encodeURIComponent(new Date(start).toISOString())+"?filter_entity_id="+encodeURIComponent(id)+"&end_time="+encodeURIComponent(new Date(end).toISOString())+"&significant_changes_only=0");
        if(token!==this._token||!this.isConnected)return;
        if(!Array.isArray(data)||data.some(r=>!Array.isArray(r)))throw Error("Invalid history");
        this._history={start,end,points:historyPoints(data[0]||[],start,end)};
      }catch(e){if(token===this._token)this._historyError=true;}
      finally{this._historyPending=false;if(token===this._token)this._loading=false;if(this.isConnected&&this._historySource==="ha")this._render();}
    }
    _historyMarkup(){
      const t=k=>esc(this._t(k)), h=this._history;
      if(this._loading)return '<p class="muted">'+t("loading")+'</p>';
      if(this._historyError)return '<p class="muted">'+t("historyError")+'</p>';
      if(!h)return '<p class="muted">'+t("loading")+'</p>';
      if(!h.points.some(p=>p.rx!==null||p.tx!==null))return '<p class="muted">'+t("noHistory")+'</p>';
      const width=Math.max(280,Math.round((this.clientWidth||600)-60)),height=220;
      const left=65,right=width-12,top=18,bottom=height-32;
      const {max,step}=historyScale(h.points);
      const x=p=>left+(right-left)*(p.t-h.start)/(h.end-h.start), y=v=>bottom-(bottom-top)*v/max;
      const precision=Math.min(6,Math.max(0,Math.ceil(-Math.log10(step))+1));
      const format=v=>new Intl.NumberFormat(lang(this._hass),{maximumFractionDigits:precision}).format(v);
      const traces=["rx","tx"].map(key=>segments(h.points,key).map(part=>{
        const color=key==="rx"?"#00c4ef":"#65df86";
        const coords=part.map(p=>x(p).toFixed(2)+","+y(p[key]).toFixed(2)).join(" ");
        return part.length===1?'<circle cx="'+x(part[0])+'" cy="'+y(part[0][key])+'" r="2" fill="'+color+'"/>':
          '<polygon points="'+x(part[0])+','+bottom+' '+coords+' '+x(part[part.length-1])+','+bottom+'" fill="'+color+'" opacity=".10"/><polyline fill="none" stroke="'+color+'" stroke-width="1.5" stroke-linejoin="round" points="'+coords+'"/>';
      }).join("")).join("");
      const ticks=Array.from({length:5},(_,i)=>'<line x1="'+left+'" x2="'+right+'" y1="'+y(step*i)+'" y2="'+y(step*i)+'" stroke="#28485b"/><text x="'+(left-8)+'" y="'+(y(step*i)+4)+'" text-anchor="end">'+esc(format(step*i))+'</text>').join("");
      const intervals=Math.max(2,Math.min(12,Math.floor((right-left)/90)));
      const times=Array.from({length:intervals+1},(_,i)=>{
        const f=i/intervals,px=left+(right-left)*f;
        return '<line x1="'+px+'" x2="'+px+'" y1="'+top+'" y2="'+bottom+'" stroke="#28485b" opacity=".45"/><text x="'+px+'" y="'+(bottom+19)+'" text-anchor="'+(i===0?"start":i===intervals?"end":"middle")+'">'+esc(this._historyDate(h.start+(h.end-h.start)*f))+'</text>';
      }).join("");
      const summary=["rx","tx"].map(key=>{
        const values=h.points.filter(p=>p[key]!==null).map(p=>p[key]);
        const stats=values.length?{min:Math.min(...values),mean:values.reduce((sum,v)=>sum+v,0)/values.length,max:Math.max(...values)}:null;
        return '<div class="history-summary"><strong class="'+key+'-text">'+key.toUpperCase()+'</strong>'+this._historyStats(stats,"Mbit/s")+'</div>';
      }).join("");
      const hit=this._historyHitZones(h.points,x,left,right,top,bottom,p=>this._historyDate(p.t,true)+" · RX "+(p.rx===null?"—":format(p.rx))+" / TX "+(p.tx===null?"—":format(p.tx))+" Mbit/s");
      return summary+'<div class="muted">'+t("histPeriod")+': '+esc(this._historyDate(h.start,true))+' – '+esc(this._historyDate(h.end,true))+'</div><svg class="history" viewBox="0 0 '+width+' '+height+'" role="img" aria-label="'+t("history")+' (Mbit/s)"><text x="4" y="12">Mbit/s</text>'+ticks+times+traces+hit+'</svg><div class="legend"><span class="rx-text">■ RX</span><span class="tx-text">■ TX</span></div>';
    }
  }
  const EDITOR_TAG=TAG+"-editor";
  class SwitchCardEditor extends HTMLElement {
    constructor(){super();this.attachShadow({mode:"open"});this._signature="";}
    setConfig(config){this._config={...config};this._render();}
    set hass(value){this._hass=value;this._render();}
    connectedCallback(){this._render();}
    _change(key,value){
      const config={...this._config};
      if(value===null||value==="")delete config[key];else config[key]=value;
      this._save(config);
    }
    _save(config){
      this._config=config;
      this.dispatchEvent(new CustomEvent("config-changed",{detail:{config},bubbles:true,composed:true}));
      this._render();
    }
    _move(from,to){this._change("section_order",moveSection(sectionOrder(this._config),from,to));}
    _toggle(id){
      if(id==="resources"){this._change("show_resources",!sectionVisible(this._config,id));return;}
      const hidden=new Set(hiddenSections(this._config));
      if(hidden.has(id))hidden.delete(id);else hidden.add(id);
      this._change("hidden_sections",[...hidden]);
    }
    _resetSections(){
      const config={...this._config};
      delete config.section_order;delete config.hidden_sections;delete config.show_resources;
      this._save(config);
    }
    _render(){
      if(!this._config||!this._hass)return;
      const c=this._config, choices=switchChoices(this._hass.states), selected=mac(c.switch_mac);
      const l=lang(this._hass), t=k=>esc(TEXT[l][k]||k);
      const sectionText=SECTION_TEXT[l], order=sectionOrder(c);
      const signature=JSON.stringify([l,c,choices]);
      if(signature===this._signature)return;
      this._signature=signature;
      const options=choices.map(choice=>'<option value="'+choice.mac+'"'+(choice.mac===selected?" selected":"")+'>'+esc(choice.label)+'</option>').join("");
      const missing=selected&&!choices.some(choice=>choice.mac===selected)?'<option value="'+selected+'" selected>'+t("unavailableSwitch")+' · '+esc(formatMac(selected))+'</option>':"";
      const eye=visible=>'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6z"/><circle cx="12" cy="12" r="2.5"/>'+(visible?"":'<path d="M3 3l18 18"/>')+'</svg>';
      const layout='<fieldset class="layout"><legend>'+esc(sectionText.heading)+'</legend><small>'+esc(sectionText.hint)+'</small>'+
        order.map((id,i)=>{
          const visible=sectionVisible(c,id), name=esc(sectionText[id]);
          const button=(action,label,body,disabled=false)=>'<button type="button" class="layout-button" data-section-action="'+action+'" data-id="'+id+'" aria-label="'+esc(label+" · "+sectionText[id])+'" title="'+esc(label)+'"'+(disabled?" disabled":"")+'>'+body+'</button>';
          return '<div class="layout-row" data-section-row="'+id+'"><span class="drag-handle" draggable="true" data-section-drag="'+id+'" title="'+esc(sectionText.drag)+'" aria-hidden="true">⠿</span><span class="layout-name'+(visible?"":" hidden-section")+'">'+name+'</span>'+
            button("up",sectionText.up,"↑",i===0)+button("down",sectionText.down,"↓",i===order.length-1)+
            button("toggle",visible?sectionText.hide:sectionText.show,eye(visible))+'</div>';
        }).join("")+'<button type="button" id="reset-sections" class="layout-reset">'+esc(sectionText.reset)+'</button></fieldset>';
      this.shadowRoot.innerHTML='<style>:host{display:block}label{display:grid;gap:6px;margin:12px 0;font-size:14px}input,select{box-sizing:border-box;width:100%;padding:10px;font:inherit;color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:6px}label.led-option{display:flex;align-items:center;gap:10px}input[type=checkbox]{width:auto;margin:0;padding:0}
.layout{border:1px solid var(--divider-color);border-radius:8px;margin:12px 0;padding:10px;min-width:0}.layout legend{font-weight:600}.layout>small{color:var(--secondary-text-color);display:block;margin:4px 0 8px}.layout-row{display:flex;align-items:center;gap:6px;border-bottom:1px solid var(--divider-color);padding:8px 0;min-height:32px}.layout-name{flex:1;min-width:0;overflow-wrap:anywhere}.hidden-section{color:var(--secondary-text-color);opacity:.7}.drag-handle{cursor:grab;font-size:23px;color:var(--secondary-text-color);padding:4px;user-select:none}.layout-row.drag-over{outline:2px solid var(--primary-color);outline-offset:-2px;border-radius:4px}.layout-button,.layout-reset{font:inherit;cursor:pointer;background:transparent;color:var(--primary-text-color);border:0;border-radius:5px;padding:6px;min-width:28px;display:inline-flex;align-items:center;justify-content:center}.layout-button:disabled{opacity:.3;cursor:default}.layout-button:focus-visible,.layout-reset:focus-visible{outline:2px solid var(--primary-color)}.layout-reset{margin-top:8px;color:var(--primary-color)}
</style>'+
        '<label>'+t("switchLabel")+'<select id="switch"><option value=""'+(!selected?" selected":"")+'>'+t("choose")+'</option>'+options+missing+'</select></label>'+
        '<label>'+t("titleLabel")+'<input id="title" type="text" value="'+esc(c.title||"")+'"></label>'+
        '<label>'+t("columnsLabel")+'<input id="columns" type="number" min="2" max="24" step="1" value="'+esc(c.columns??24)+'"></label>'+
        '<label>'+t("historyLabel")+'<select id="history">'+[1,6,24].map(h=>'<option value="'+h+'"'+((c.history_hours??24)===h?" selected":"")+'>'+h+" "+t("hour")+'</option>').join("")+'</select></label>'+
        '<label class="led-option"><input id="animate-leds" type="checkbox"'+(c.animate_leds!==false?" checked":"")+'>'+t("animateLeds")+'</label>'+
        layout;
      const field=id=>this.shadowRoot.getElementById(id);
      field("switch").onchange=()=>this._change("switch_mac",mac(field("switch").value)?formatMac(mac(field("switch").value)):null);
      field("title").onchange=()=>this._change("title",field("title").value.trim());
      field("columns").onchange=()=>{const v=Number(field("columns").value);if(Number.isInteger(v)&&v>=2&&v<=24)this._change("columns",v);};
      field("history").onchange=()=>this._change("history_hours",Number(field("history").value));
      field("animate-leds").onchange=()=>this._change("animate_leds",field("animate-leds").checked);
      field("reset-sections").onclick=()=>this._resetSections();
      this.shadowRoot.querySelectorAll("[data-section-action]").forEach(button=>button.onclick=()=>{
        const {id,sectionAction:action}=button.dataset, i=order.indexOf(id);
        if(action==="toggle")this._toggle(id);
        else if(action==="up"&&i>0)this._move(id,order[i-1]);
        else if(action==="down"&&i<order.length-1)this._move(id,order[i+1]);
      });
      const clearDrag=()=>{this._dragSection=null;this.shadowRoot.querySelectorAll("[data-section-row]").forEach(row=>row.classList.remove("drag-over"));};
      this.shadowRoot.querySelectorAll("[data-section-drag]").forEach(handle=>{
        handle.ondragstart=event=>{this._dragSection=handle.dataset.sectionDrag;event.dataTransfer.effectAllowed="move";event.dataTransfer.setData("text/plain",this._dragSection);};
        handle.ondragend=clearDrag;
      });
      this.shadowRoot.querySelectorAll("[data-section-row]").forEach(row=>{
        row.ondragover=event=>{if(!this._dragSection)return;event.preventDefault();event.dataTransfer.dropEffect="move";row.classList.add("drag-over");};
        row.ondragleave=()=>row.classList.remove("drag-over");
        row.ondrop=event=>{if(!this._dragSection)return;event.preventDefault();const from=this._dragSection,to=row.dataset.sectionRow;clearDrag();this._move(from,to);};
      });
    }
  }
  const STYLE=String.raw`
:host{display:block;--sm-bg:#091925;--sm-panel:#102838;--sm-line:#245167;--sm-text:#e5f1fb;--sm-muted:#a0bdce;--sm-cyan:#00c4ef}
ha-card{background:var(--sm-bg);color:var(--sm-text);padding:16px;border:1px solid var(--sm-line);border-radius:16px;box-sizing:border-box;font-family:inherit}
h2{font-size:20px;margin:0;color:var(--sm-cyan)}small,.muted{color:var(--sm-muted);font-size:12px}
.heading,.subheading,.controls,.legend{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.heading,.subheading{justify-content:space-between}.subheading{font-weight:600;margin-bottom:10px;color:var(--sm-cyan)}
.section{border:1px solid var(--sm-line);border-radius:12px;padding:12px;margin:12px 0;background:var(--sm-panel);min-width:0}
.history-section{box-sizing:border-box;min-height:360px}
.resource-section{padding:8px 12px}.resource-section .subheading{margin-bottom:6px;font-size:13px}
.resource-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(132px,100%),1fr));gap:8px}
.resource-tile{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:4px 8px;min-width:0}
.resource-tile small{overflow-wrap:anywhere}.resource-tile strong{font-size:15px;color:var(--sm-cyan);white-space:nowrap}
.resource-track{grid-column:1/-1;background:var(--sm-bg);height:5px;border-radius:4px;overflow:hidden}
.resource-track i{display:block;background:var(--sm-cyan);height:100%;border-radius:4px}
.ports{display:grid;grid-template-columns:repeat(auto-fill,minmax(44px,80px));max-width:calc(var(--columns) * 87px - 5px);box-sizing:border-box;justify-content:start;gap:7px;overflow-x:auto;padding:3px 1px 5px}
button,select{font:inherit;color:var(--sm-text);background:#102b3c;border:1px solid var(--sm-line);border-radius:7px;padding:6px 9px;cursor:pointer}
button:focus-visible,select:focus-visible{outline:2px solid var(--sm-cyan);outline-offset:2px}button[aria-pressed=true],button.selected{border-color:var(--sm-cyan);background:#12384b}button:disabled{opacity:.5;cursor:default}
.port{display:flex;flex-direction:column;align-items:center;min-width:0;gap:4px;padding:5px 2px;background:#0b1c28}.portlabel,.barlabel{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:11px}
.socket{position:relative;width:min(34px,95%);height:24px;border:1px solid #67808f;border-radius:4px;background:#030d14;box-sizing:border-box}
.socket:after{content:"";position:absolute;bottom:0;left:34%;width:32%;height:4px;background:#67808f;border-radius:2px 2px 0 0}
.socket i{position:absolute;left:3px;top:3px;width:7px;height:4px;border-radius:2px;background:#536775}.green .socket i{background:#65df86;box-shadow:0 0 5px #65df86}.amber .socket i{background:#e8bc5c;box-shadow:0 0 5px #e8bc5c}
.port.held-port{opacity:.82}.port.led-activity .socket i{animation:port-led-activity 1.8s steps(1,end) infinite}
.port.led-activity:nth-child(3n+1) .socket i{animation-delay:-.4s}
.port.led-activity:nth-child(3n+2) .socket i{animation-delay:-.9s}
@keyframes port-led-activity{0%,55%,100%{opacity:1}30%,75%{opacity:.3}}
@media(prefers-reduced-motion:reduce){.port.led-activity .socket i{animation:none}}
.led-note{text-align:center;margin-top:5px}
.socket span{position:absolute;top:8px;left:20%;width:60%;height:6px;background:repeating-linear-gradient(90deg,#9c8b62 0 1px,transparent 1px 3px)}
.green{border-color:#33835a}.amber{border-color:#a17b36}.down{opacity:.7}.unknown{border-style:dashed}
.legend{justify-content:center;font-size:11px;color:var(--sm-muted);gap:12px;margin-top:8px}
.green-dot,.tx-text{color:#65df86}.amber-dot{color:#e8bc5c}.gray-dot{color:#9aafbe}.rx-text{color:#00c4ef}
.port-devices{border:1px solid var(--sm-line);border-radius:8px;padding:8px;margin-bottom:8px;white-space:pre-line;overflow-wrap:anywhere;font-size:14px;line-height:1.5}
.stats,.detail-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px}.stats>div,.detail-grid>div{border:1px solid var(--sm-line);border-radius:8px;background:var(--sm-panel);padding:8px;display:grid;gap:4px}.stats strong{font-size:20px;color:var(--sm-cyan)}.detail-grid strong{font-size:14px;overflow-wrap:anywhere}
.bar-scroll{overflow:auto}.bars{display:flex;min-width:max-content;gap:4px;padding:6px 1px;border-bottom:1px solid var(--sm-line);background:repeating-linear-gradient(to top,transparent 0 24px,#254457 24px 25px)}
.bar-item{width:30px;display:flex;flex-direction:column;align-items:center;padding:2px 1px;gap:4px;border-color:transparent;background:transparent}.bar-pair{display:flex;justify-content:center;align-items:flex-end;gap:2px;height:80px;width:100%}.bar-pair i{display:block;width:8px;border-radius:2px 2px 0 0}.rx{background:#00c4ef}.tx{background:#65df86}.bar-item.held .rx,.bar-item.held .tx{opacity:.5}.bar-item.held .barlabel{color:#f2b84b}.held-note{font-size:12px;color:#f2b84b;margin:4px 0}.bar-pair .missing-bar{width:auto;color:#8aa2b2;font-size:9px;font-style:normal}.history{width:100%;height:auto;max-height:240px;display:block}.history text{font-size:11px;fill:var(--sm-muted)}.history-summary{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;padding:4px 0 8px}.footer{display:block;text-align:left}.empty{padding:10px;color:var(--sm-muted)}
@media(max-width:600px){ha-card{padding:10px}.section{padding:8px}}
`;
  if(!customElements.get(EDITOR_TAG))customElements.define(EDITOR_TAG,SwitchCardEditor);
  if(!customElements.get(TAG))customElements.define(TAG,SwitchCard);
  window.customCards=window.customCards||[];
  if(!window.customCards.some(c=>c.type===TAG))window.customCards.push({type:TAG,name:"FRITZ!Box Network Insight – Switch Monitor",description:"Read-only SNMP port monitoring",preview:false});
  // Expose pure helpers only to the dependency-free Node regression harness.
  if(typeof module!=="undefined"&&module.exports)module.exports={collect,orderPorts,historyPoints,segments,metric,known,mac,switchChoices,SwitchCard,SwitchCardEditor,formatUptime,historyScale,portDeviceTooltip,formatTimestamp,uptimeObservation,resourceMeasurements,resourceMarkup,sectionOrder,hiddenSections,sectionVisible,moveSection};
})();
