/* Network Insight – Network Center view. Read-only; no topology inference. */
class FritzNetworkInsightMapCard extends HTMLElement {
  static getConfigElement(){return document.createElement("fritz-network-insight-map-card-editor");}
  static getStubConfig(){return {design:"modern-dark",height:620,refresh_seconds:60,animate_connections:true};}
  setConfig(config){const previousEntry=this.config?.entry_id;this.config={title:"Network Center",theme:"auto",design:"modern-dark",heading_color:"",background_color:"",height:620,refresh_seconds:60,animate_connections:true,...config};if(!this._stateInitialized){this._data=null;this._error="";this._search="";this._filter="all";this._expanded=new Set();this._selectedComponent=null;this._stateInitialized=true;}else if(previousEntry!==this.config.entry_id){this._data=null;this._dataSignature=null;this._error="";this._expanded.clear();this._closeMap(false);this._selectedComponent=null;if(this._active){this.render();this._load();}}}
  connectedCallback(){this._active=true;this._fontListener=()=>this._measureGroupWidths();document.fonts?.addEventListener("loadingdone",this._fontListener);this._load();this._timer=setInterval(()=>this._load(),Math.max(15,Number(this.config?.refresh_seconds)||60)*1000);}
  disconnectedCallback(){this._active=false;clearInterval(this._timer);document.fonts?.removeEventListener("loadingdone",this._fontListener);this._closeMap(false);this._mapDialog?.remove();this._mapDialog=null;this._mapMarkup=null;}
  set hass(hass){this._hass=hass;if(this._active&&!this._data&&!this._loading)this._load();}
  getCardSize(){return 8;}
  getGridOptions(){return {columns:"full",rows:"auto"};}
  async _load(){
    if(!this._hass||this._loading||!this._active)return;
    this._loading=true;
    const requestedEntry=this.config.entry_id;
    try{
      const response=await this._hass.callWS({type:"call_service",domain:"fritzbox_network_insight",service:"topology_view",service_data:this.config.entry_id?{entry_id:this.config.entry_id}:{},return_response:true});
      if(requestedEntry!==this.config.entry_id)return;
      const data=response?.response??response?.service_response??response;
      if(!this._validData(data))throw Error(data?.error||"Network Insight: zentrale Kartendaten fehlen. Integration aktualisieren.");
      const signature=JSON.stringify(data);
      const changed=signature!==this._dataSignature||Boolean(this._error);
      this._data=data;this._dataSignature=signature;this._error="";
      if(changed&&this._active)this.render();
    }catch(e){if(requestedEntry!==this.config.entry_id)return;const error=String(e?.message||e);if(error!==this._error){this._error=error;if(this._active)this.render();}}finally{this._loading=false;if(this._active&&requestedEntry!==this.config.entry_id)this._load();}
  }
  _esc(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
  _id(n){return n.id;}
  _kind(n){return n.kind;}
  _kindLabel(n){return ({router:"Router",switch:"Switch",repeater:"Repeater",access_point:"Access Point",device:"Gerät"})[n.kind]||"";}
  _online(n){return n.online;}
  _validData(data){
    const v=data?.network_center;
    return v?.schema_version===1&&Array.isArray(v.nodes)&&Array.isArray(v.component_ids)&&Array.isArray(v.groups)&&Array.isArray(v.offline_ids)&&Array.isArray(v.unassigned_ids)&&Array.isArray(v.component_edges)&&Array.isArray(v.layout_rows)&&Boolean(v.stats);
  }
  _signalIcon(n){
    const signal=n.signal;
    if(!signal)return "";
    const color=({good:"#2cc89a",fair:"#f2b84b",poor:"#ed795c"})[signal.quality];
    if(!color)return "";
    return '<svg class="fnc-signal" aria-hidden="true" width="32" height="22" viewBox="0 0 48 32">'+[9,16,23,30].map((h,i)=>'<rect x="'+(i*12)+'" y="'+(32-h)+'" width="9" height="'+h+'" rx="2" fill="'+(i<signal.bars?color:"#29404d")+'"/>').join("")+'</svg>';
  }
  _view(){
    const v=this._data?.network_center;
    if(!v)return {nodes:[],components:[],groups:new Map(),groupInfo:new Map(),other:[],offline:[],stats:{},edges:[],rows:[],unassignedCount:0};
    const byId=new Map(v.nodes.map(n=>[n.id,n]));
    const lookup=ids=>ids.map(id=>byId.get(id)).filter(Boolean);
    return {nodes:v.nodes,components:lookup(v.component_ids),
      groups:new Map(v.groups.map(g=>[g.component_id,lookup(g.device_ids)])),
      groupInfo:new Map(v.groups.map(g=>[g.component_id,g])),
      other:lookup(v.unassigned_ids),offline:lookup(v.offline_ids),stats:v.stats,
      edges:v.component_edges,rows:v.layout_rows,unassignedCount:v.unassigned_count};
  }
  _mapHtml(view){
    const esc=v=>this._esc(v),{components,groups,groupInfo,stats,edges,rows}=view;
    const byId=new Map(components.map(n=>[n.id,n]));
    const selected=byId.get(this._selectedComponent);
    const w=Math.max(900,...rows.map(row=>row.length*230)),h=Math.max(410,rows.length*185+20);
    const positions=new Map();
    // Only graphical coordinates; the backend supplies rows and every edge.
    rows.forEach((row,level)=>row.forEach((id,index)=>positions.set(id,{x:w*(index+.5)/row.length,y:34+level*185})));
    const node=n=>{
      const id=n.id,p=positions.get(id),g=groupInfo.get(id);
      if(!p||!g)return "";
      return '<button class="fnc-map-node '+esc(n.kind)+'" data-component="'+esc(id)+'" style="left:'+(p.x-100)+'px;top:'+p.y+'px"><span class="fnc-map-icon">'+({router:"◉",switch:"▦",repeater:"⌁",access_point:"⌁"}[n.kind]||"●")+'</span><span><strong>'+esc(n.name)+'</strong><small>'+esc(this._kindLabel(n))+(n.ip_address?' · '+esc(n.ip_address):"")+'</small><small>'+g.device_count+' Geräte · '+g.component_neighbor_count+' Komponenten</small></span><b>›</b></button>';
    };
    const animateConnections=this.config?.animate_connections!==false;
    const line=(e,index)=>{
      const p=positions.get(e.source),q=positions.get(e.target);
      if(!p||!q)return "";
      const upper=p.y<=q.y?p:q,lower=p.y<=q.y?q:p;
      const path=upper.y===lower.y
        ? 'M '+upper.x+' '+(upper.y+46)+' L '+lower.x+' '+(lower.y+46)
        : 'M '+upper.x+' '+(upper.y+92)+' C '+upper.x+' '+(upper.y+140)+', '+lower.x+' '+(lower.y-45)+', '+lower.x+' '+lower.y;
      const kind=e.physical_link_confirmed?"confirmed":"reported";
      const base='<path class="'+kind+'" d="'+path+'"><title>'+esc(e.evidence)+'</title></path>';
      // Decorative pulse only: never represents measured traffic or an additional edge.
      return base+(animateConnections?'<path class="fnc-map-pulse '+kind+'" d="'+path+'" aria-hidden="true" style="animation-delay:'+(-(index*0.19)).toFixed(2)+'s"></path>':"");
    };
    const counters='<div class="fnc-stats">'+[['Geräte gesamt',stats.total],['Netzwerkkomponenten',stats.components],['Online',stats.online],['Offline',stats.offline]].map(([k,v])=>'<div class="fnc-stat"><strong>'+esc(v)+'</strong><small>'+k+'</small></div>').join("")+'</div>';
    const content=selected?'<button data-map-back>← Gesamtübersicht</button><h3>'+esc(selected.name)+'</h3><div class="fnc-other">'+(groups.get(selected.id)||[]).map(n=>'<button class="fnc-device" data-device="'+esc(n.id)+'">'+esc(n.name)+'</button>').join("")+'</div>':
      '<h3>GRAFISCHE NETZWERKTOPOLOGIE – KNOTEN AUSWÄHLEN FÜR DETAILS</h3><div class="fnc-map-scroll"><div class="fnc-map-canvas" style="width:'+w+'px;height:'+h+'px"><svg viewBox="0 0 '+w+' '+h+'">'+edges.map(line).join("")+'</svg>'+components.map(node).join("")+'</div></div><h3>Weitere / nicht zugeordnete Geräte: '+esc(view.unassignedCount)+'</h3>';
    return '<div class="fnc-map-head">Netzwerk-Gesamtübersicht · Datenquelle: Network Insight</div>'+counters+content;
  }
  _openMap(){
    if(!this._data||this._standaloneMap)return;
    if(!this._mapDialog){
      const dialog=this.ownerDocument.createElement("dialog");
      dialog.className="fnc-map-dialog";
      dialog.setAttribute("aria-label","Netzwerk-Map");
      dialog.innerHTML='<div class="fnc-map-dialog-shell"><header class="fnc-map-dialog-header"><strong>Netzwerk-Map</strong><button type="button" class="fnc-map-close" aria-label="Fenster schließen" autofocus>×</button></header><div class="fnc-map-dialog-content"></div></div>';
      this.append(dialog);
      this._mapDialog=dialog;
      this._mapMarkup=null;
      dialog.querySelector(".fnc-map-close").addEventListener("click",()=>this._closeMap());
      dialog.addEventListener("cancel",e=>{e.preventDefault();this._closeMap();});
      let backdropPressed=false;
      dialog.addEventListener("pointerdown",e=>{backdropPressed=e.target===dialog;});
      dialog.addEventListener("pointercancel",()=>{backdropPressed=false;});
      dialog.addEventListener("click",e=>{
        if(backdropPressed&&e.target===dialog)this._closeMap();
        backdropPressed=false;
      });
      // Also handle a native close (e.g. by the browser).
      dialog.addEventListener("close",()=>{if(!dialog.open&&this._mapDialog===dialog){this._selectedComponent=null;this.querySelector(".fnc-map-toggle")?.focus({preventScroll:true});}});
    }
    const dialog=this._mapDialog;
    if(dialog.open)return;
    this._selectedComponent=null;
    this._syncMapDialog(this._view());
    this._applyPalette();
    dialog.showModal();
  }
  _closeMap(restoreFocus=true){
    const dialog=this._mapDialog;
    if(!dialog?.open)return;
    dialog.close();
    this._selectedComponent=null;
    if(restoreFocus)this.querySelector(".fnc-map-toggle")?.focus({preventScroll:true});
  }
  _syncMapDialog(view){
    const dialog=this._mapDialog;
    if(!dialog)return;
    const content=dialog.querySelector(".fnc-map-dialog-content");
    const markup=this._mapHtml(view);
    if(markup===this._mapMarkup)return;
    const left=content.scrollLeft,top=content.scrollTop;
    const mapScroll=content.querySelector(".fnc-map-scroll");
    const graphLeft=mapScroll?.scrollLeft||0,graphTop=mapScroll?.scrollTop||0;
    content.innerHTML=markup;
    this._mapMarkup=markup;
    this._bindMapClicks(content);
    this._bindDeviceClicks(content);
    content.scrollLeft=left;content.scrollTop=top;
    const newMapScroll=content.querySelector(".fnc-map-scroll");
    if(newMapScroll){newMapScroll.scrollLeft=graphLeft;newMapScroll.scrollTop=graphTop;}
  }
  _selectMapComponent(id){
    this._selectedComponent=id;
    if(this._mapDialog?.open){this._syncMapDialog(this._view());this._applyPalette();}
    else if(this._standaloneMap)this.render();
  }
  _applyPalette(){
    const palettes={
      "modern-dark":{background:"#171b22",panel:"#222a35",border:"#394454",text:"#f1f5f9",accent:"#03a9f4"},
      "modern-light":{background:"#ffffff",panel:"#f1f5f9",border:"#d8dee8",text:"#1f2937",accent:"#0284c7"},
      "lcars":{background:"#071522",panel:"#102b3c",border:"#0b7896",text:"#e7f5ff",accent:"#00bfff"},
      "cyber":{background:"#0c1422",panel:"#17273b",border:"#22658c",text:"#e6f5ff",accent:"#00c8ff"},
      "custom":{background:"#171b22",panel:"#222a35",border:"#394454",text:"#f1f5f9",accent:"#03a9f4"}
    };
    const palette={...(palettes[this.config.design]||palettes["modern-dark"])};
    if(this.config.theme==="light"&&this.config.design==="modern-dark")Object.assign(palette,palettes["modern-light"]);
    const safe=v=>typeof v==="string"&&/^(#[0-9a-fA-F]{3,8}|(?:rgb|hsl)a?\([\d.,%\s]+\))$/.test(v.trim())?v.trim():null;
    palette.background=safe(this.config.background_color)||palette.background;
    const heading=safe(this.config.heading_color)||palette.text;
    const force=(selector,props)=>this.querySelectorAll(selector).forEach(el=>Object.entries(props).forEach(([k,v])=>el.style.setProperty(k,v,"important")));
    force(".fnc-card,.fnc-wrap,.fnc-map-dialog",{"background-color":palette.background,color:palette.text});
    force(".fnc-stat",{"background-color":palette.background,color:palette.text,"border-color":palette.border});
    force(".fnc-stat strong,.fnc-group-head b",{"color":palette.accent});
    force(".fnc-group-head,.fnc-device,.fnc-search,.fnc-filter,.fnc-map-node,.fnc-map-close",{"background-color":palette.panel,color:palette.text,"border-color":palette.border});
    force(".fnc-group-head strong,.fnc-device strong",{color:palette.text});
    force(".fnc-group-head small,.fnc-device small",{color:palette.text==="\x231f2937"?"#526277":"#a6bce1"});
    force(".fnc-wrap h2,.fnc-wrap h3",{"color":heading});
    force(".fnc-map-toggle",{"background-color":palette.accent});
    force(".fnc-exact-result",{"background-color":palette.panel,"border-color":palette.border,color:palette.text});
    force(".fnc-exact-owner",{"border-color":palette.border});
    force(".fnc-exact-owner strong,.fnc-exact-text strong",{color:palette.text});
  }
  render(searchOnly=false){
    if(!this.config)return;
    const activeSearch=this.querySelector(".fnc-search");
    const restoreFocus=!searchOnly&&activeSearch&&this.contains(document.activeElement)&&document.activeElement===activeSearch;
    const selectionStart=restoreFocus?activeSearch.selectionStart:null;
    const selectionEnd=restoreFocus?activeSearch.selectionEnd:null;
    const esc=v=>this._esc(v),data=this._data,view=this._view();
    const {nodes,components,groups,groupInfo,other,stats:summary}=view;
    const search=this._search.trim().toLowerCase();
    const ipSearch=/^\d{1,3}(?:\.\d{1,3}){3}$/.test(search);
    const matches=n=>!search||(ipSearch
      ? String(n.ip_address||"").trim()===search
      : [n.name,n.mac,n.ip_address].some(v=>String(v||"").toLowerCase().includes(search)));
    const filter=n=>this._filter==="all"||this._filter===this._kind(n);
    const shown=n=>matches(n)&&filter(n);
    const online=summary.online,offline=summary.offline,connectionCount=summary.connections;
    const item=n=>'<button class="fnc-device" data-device="'+esc(this._id(n))+'"><span class="fnc-dot '+(this._online(n)===true?"on":"")+'"></span><span class="fnc-device-text"><strong>'+esc(n.name||n.mac)+'</strong><small>'+esc(this._kindLabel(n))+(n.ip_address?' · '+esc(n.ip_address):"")+'</small></span>'+this._signalIcon(n)+'</button>';
    const tiles=components.filter(c=>filter(c)||this._filter==="device").map(c=>{
      const devices=groups.get(this._id(c))||[];
      const visible=devices.filter(shown);
      if(search&&!matches(c)&&!visible.length)return "";
      if(this._filter==="device"&&!visible.length)return "";
      const id=this._id(c),expanded=this._expanded.has(id)||(Boolean(search)&&visible.length>0);
      return '<section class="fnc-group"><button class="fnc-group-head" data-group="'+esc(id)+'"><span><strong>'+esc(c.name||c.mac)+'</strong><small>'+esc(groupInfo.get(id).device_count)+' zugeordnete Geräte</small></span><b>'+(expanded?"−":"+")+'</b></button>'+(expanded?'<div class="fnc-group-items">'+(visible.map(item).join("")||'<span class="fnc-empty">Keine passenden Geräte</span>')+'</div>':"")+'</section>';
    }).join("");
    const offlineDevices=view.offline;
    const otherVisible=other.filter(shown);
    // Complete IPv4 queries are exact device lookups, not component-group filters.
    // Keep the associated component as context only; never display its full group.
    const searchResults=search?nodes.filter(shown):[];
    const searchResultHtml=searchResults.map(n=>{
      const owner=n.peer;
      const onlineState=this._online(n);
      const stateLabel=onlineState===true?"Online":onlineState===false?"Offline":"";
      return '<button class="fnc-exact-result" data-device="'+esc(this._id(n))+'">'+
        '<span class="fnc-exact-main"><span class="fnc-dot '+(onlineState===true?"on":"")+'"></span><span class="fnc-exact-text">'+
        '<strong>'+esc(n.name||n.mac||n.ip_address)+'</strong><small>'+esc(this._kindLabel(n))+(stateLabel?' · '+stateLabel:"")+'</small></span></span>'+
        (owner?.name?'<span class="fnc-exact-owner"><span>Gemeldeter Netzwerkpartner</span><strong>'+esc(owner.name)+'</strong></span>':'')+
        '</button>';
    }).join("");
    const resultTiles=search?"":tiles;
    const resultOther=search?searchResultHtml:offlineDevices.filter(shown).map(item).join("");
    const unassignedHtml=!search&&otherVisible.length?'<h3 class="fnc-unassigned-heading">WEITERE GERÄTE</h3><div class="fnc-unassigned">'+otherVisible.map(item).join("")+'</div>':"";
    if(searchOnly){
      const groupContainer=this.querySelector(".fnc-groups");
      const otherContainer=this.querySelector(".fnc-other");
      if(groupContainer)groupContainer.innerHTML=resultTiles;
      if(otherContainer)otherContainer.innerHTML=resultOther;
      const unassignedContainer=this.querySelector(".fnc-unassigned-container");
      if(unassignedContainer)unassignedContainer.innerHTML=unassignedHtml;
      const groupHeading=this.querySelector(".fnc-groups-heading");
      const otherHeading=this.querySelector(".fnc-other-heading");
      if(groupHeading){groupHeading.textContent=search?"":"NETZWERKKOMPONENTEN UND ZUGEORDNETE GERÄTE";groupHeading.style.display=search?"none":"";}
      if(otherHeading)otherHeading.textContent=search?"SUCHERGEBNIS":"OFFLINE-GERÄTE";
      this._bindResultClicks(nodes);
      this._applyPalette();
      return;
    }
    const allCount=summary.total;
    const stats=[["Geräte gesamt",allCount],["Verbindungen",connectionCount],["Online",online],["Offline",offline]];
    if(!this._overviewRoot){this._overviewRoot=this.ownerDocument.createElement("div");this.append(this._overviewRoot);}
    this._overviewRoot.innerHTML='<ha-card class="fnc-card"><div class="fnc-wrap"><h2>'+esc(this.config.title||"Network Center")+'</h2>'+
      '<div class="fnc-stats">'+stats.map(([label,value])=>'<div class="fnc-stat"><strong>'+esc(value)+'</strong><small>'+label+'</small></div>').join("")+'</div>'+
      '<div class="fnc-meta"><span>Router: '+esc(summary.router)+'</span><span>Switch: '+esc(summary.switch)+'</span><span>Repeater: '+esc(summary.repeater)+'</span>'+(summary.access_point?'<span>Access Point: '+esc(summary.access_point)+'</span>':"")+'</div>'+
      (this._standaloneMap?"":'<div class="fnc-actions"><button class="fnc-map-toggle" type="button" aria-haspopup="dialog" '+(!data?'disabled':'')+'>→ Netzwerk-Map öffnen</button></div>')+
      (this._error?'<p class="fnc-error">'+esc(this._error)+'</p>':"")+
      (!data?'<p>Topologiedaten werden geladen …</p>':
      '<div class="fnc-controls"><input class="fnc-search" type="search" placeholder="Gerät, IP oder MAC suchen ..." value="'+esc(this._search)+'"><select class="fnc-filter"><option value="all">Alle Geräte</option><option value="router">Router</option><option value="switch">Switches</option><option value="repeater">Repeater</option><option value="access_point">Access Points</option><option value="device">Geräte</option></select></div>'+
      (this._standaloneMap?this._mapHtml(view):
      '<h3 class="fnc-groups-heading">'+(search?"":"NETZWERKKOMPONENTEN UND ZUGEORDNETE GERÄTE")+'</h3><div class="fnc-groups">'+resultTiles+'</div><h3 class="fnc-other-heading">'+(search?"SUCHERGEBNIS":"OFFLINE-GERÄTE")+'</h3><div class="fnc-other">'+resultOther+'</div><div class="fnc-unassigned-container">'+unassignedHtml+'</div>')+
      '<footer>Datenquelle: Network Insight · topology_view. Durchgezogene Linien: zuletzt bestätigte LLDP-Verbindung. Gestrichelte Linien: gemeldete Zuordnung, keine bestätigte Direktverkabelung.</footer>')+
      '</div></ha-card><style>'+
      ':host{display:block;width:100%;min-width:0}.fnc-card{background:#161a20;color:#e7eaf0;border-radius:30px;overflow:hidden}.fnc-wrap{padding:14px;box-sizing:border-box;font-family:inherit}.fnc-wrap h2{font-size:22px;font-weight:500;margin:0 0 32px}.fnc-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}.fnc-stat{border:1px solid #344052;border-radius:10px;padding:12px;min-height:75px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center}.fnc-stat strong{font-size:26px;color:#03a9f4;line-height:1.1}.fnc-stat small{font-size:12px;color:#b8c8e0}.fnc-meta{display:flex;gap:12px;margin-top:12px;font-size:12px;color:#a8bde0}.fnc-actions{display:flex;justify-content:flex-end;margin:12px 0 10px}.fnc-map-toggle{background:#03a9f4;color:#071522;border:0;border-radius:9px;padding:12px 18px;cursor:pointer;font-weight:600}.fnc-controls{display:flex;gap:8px;margin:8px 0 16px}.fnc-search,.fnc-filter{background:#222c3a;border:1px solid #354357;border-radius:9px;color:#e7eaf0;padding:12px;font:inherit;box-sizing:border-box}.fnc-search{flex:1;min-width:0}.fnc-filter{width:135px}.fnc-wrap h3{font-size:12px;margin:16px 0 10px;font-weight:700}.fnc-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,var(--fnc-group-min-width,100%)),1fr));gap:8px}.fnc-group{min-width:0;align-self:start}.fnc-group-items{min-width:0;grid-template-columns:minmax(0,1fr)}.fnc-group-head{width:100%;min-height:72px;display:flex;align-items:center;justify-content:space-between;text-align:left;gap:4px;border:1px solid #344052;background:#222c3a;color:#e7eaf0;border-radius:10px;padding:12px;cursor:pointer}.fnc-group-head strong,.fnc-device strong{display:block;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fnc-group-head small,.fnc-device small{display:block;font-size:11px;color:#a6bce1;margin-top:5px}.fnc-group-head>span{min-width:0}.fnc-group-head b{color:#03a9f4;flex:none}.fnc-group-items{display:grid;gap:5px;padding-top:6px}.fnc-other,.fnc-unassigned{display:flex;flex-wrap:wrap;gap:8px}.fnc-device{display:flex;align-items:center;gap:8px;min-width:190px;max-width:100%;border:1px solid #344052;border-radius:9px;background:#222c3a;color:#e7eaf0;text-align:left;padding:10px;cursor:pointer}.fnc-group-items .fnc-device{width:100%;min-width:0}.fnc-device-text{min-width:0}.fnc-signal{flex:none;margin-left:auto;display:block}.fnc-dot{width:8px;height:8px;flex:none;background:#697383;border-radius:50%}.fnc-dot.on{background:#31cb8b}.fnc-wrap footer{font-size:11px;color:#a6bce1;margin-top:14px}.fnc-error{color:#ff9999}.fnc-info{padding:24px;border:1px solid #344052;border-radius:10px}@media(max-width:850px){.fnc-stats{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:520px){.fnc-controls{flex-wrap:wrap}.fnc-filter{width:100%}}'+
      '.fnc-exact-result{display:flex;flex-direction:column;gap:10px;min-width:300px;max-width:400px;width:100%;background:#222c3a;color:#f1f5f9;border:1px solid #394454;border-radius:10px;padding:12px;text-align:left;cursor:pointer;font:inherit}.fnc-exact-main{display:flex;align-items:center;gap:12px;min-width:0}.fnc-exact-text{min-width:0}.fnc-exact-text strong{display:block;font-size:14px;overflow-wrap:anywhere}.fnc-exact-text small{display:block;font-size:12px;color:#a6bce1;margin-top:4px}.fnc-exact-owner{display:flex;align-items:center;gap:8px;flex-wrap:wrap;border-top:1px solid #394454;padding-top:10px;font-size:12px;color:#a6bce1}.fnc-exact-owner strong{color:#f1f5f9;font-weight:600}'+
      '.fnc-map-scroll{overflow:auto;width:100%}.fnc-map-canvas{position:relative;margin:0 auto}.fnc-map-canvas>svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.fnc-map-canvas path{fill:none;stroke:#7692ad;stroke-width:2}.fnc-map-canvas path.reported{stroke-dasharray:6 5}.fnc-map-canvas path.fnc-map-pulse{fill:none;stroke:#39e8ff;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:9 25;stroke-dashoffset:0;opacity:.98;animation:fnc-connection-flow 3.2s linear infinite}.fnc-map-canvas path.fnc-map-pulse.reported{stroke-dasharray:3 31;stroke-width:2.5}@keyframes fnc-connection-flow{to{stroke-dashoffset:-34}}@media(prefers-reduced-motion:reduce){.fnc-map-canvas path.fnc-map-pulse{display:none;animation:none}}.fnc-map-node{position:absolute;width:200px;height:92px;display:flex;align-items:center;gap:8px;text-align:left;background:#222c3a;color:#e7eaf0;border:1px solid #344052;border-radius:10px;padding:10px;box-sizing:border-box;cursor:pointer}.fnc-map-node>span:nth-child(2){min-width:0;flex:1}.fnc-map-node strong,.fnc-map-node small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fnc-map-node small{font-size:10px;margin-top:4px}.fnc-map-icon{font-size:22px}.fnc-map-node b{color:#03a9f4}'+
      '.fnc-map-dialog{position:fixed;inset:0;margin:auto;padding:0;width:94vw;height:90vh;max-width:none;max-height:none;box-sizing:border-box;border:1px solid #394454;border-radius:14px;background:#171b22;color:#f1f5f9;overflow:hidden}.fnc-map-dialog::backdrop{background:rgba(0,0,0,.68)}.fnc-map-dialog-shell{display:flex;flex-direction:column;height:100%;min-height:0}.fnc-map-dialog-header{display:flex;flex:none;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid #394454;font-size:18px}.fnc-map-close{width:38px;height:38px;border:1px solid #394454;border-radius:9px;font-size:28px;line-height:1;background:#222a35;color:inherit;cursor:pointer}.fnc-map-dialog-content{flex:1;min-height:0;overflow:auto;padding:14px;box-sizing:border-box}.fnc-map-dialog-content h3{font-size:12px;margin:16px 0 10px}.fnc-map-toggle:disabled{opacity:.5;cursor:default}'+
      '</style>';

    this._applyPalette();
    const groupHeading=this.querySelector(".fnc-groups-heading");
    if(groupHeading)groupHeading.style.display=search?"none":"";
    const input=this.querySelector(".fnc-search");
    if(restoreFocus&&input){input.focus({preventScroll:true});try{input.setSelectionRange(selectionStart,selectionEnd);}catch(_){}}
    if(input){input.addEventListener("input",e=>{this._search=e.target.value;this.render(true);});}
    const select=this.querySelector(".fnc-filter");
    if(select){select.value=this._filter;select.addEventListener("change",e=>{this._filter=e.target.value;this.render();});}
    this.querySelector(".fnc-map-toggle")?.addEventListener("click",()=>this._openMap());
    this._bindResultClicks(nodes);
    if(this._mapDialog?.open){this._syncMapDialog(view);this._applyPalette();}
  }
  _measureGroupWidths(){
    const grid=this.querySelector(".fnc-groups");
    if(!grid)return;
    if(this._groupMinWidth)grid.style.setProperty("--fnc-group-min-width",this._groupMinWidth);
    let widest=0;
    for(const button of grid.querySelectorAll(".fnc-group-head")){
      const probe=button.cloneNode(true);
      try{
        Object.assign(probe.style,{position:"absolute",visibility:"hidden",width:"max-content",maxWidth:"none",minWidth:"0",boxSizing:"border-box",left:"0",right:"auto",top:"0",bottom:"auto"});
        grid.appendChild(probe);
        widest=Math.max(widest,probe.getBoundingClientRect().width);
      }finally{probe.remove();}
    }
    if(widest>0){
      this._groupMinWidth=Math.ceil(widest)+"px";
      grid.style.setProperty("--fnc-group-min-width",this._groupMinWidth);
    }
  }
  _bindResultClicks(nodes){
    this._measureGroupWidths();
    this.querySelectorAll("[data-group]").forEach(b=>b.addEventListener("click",()=>{const id=b.dataset.group;if(this._expanded.has(id))this._expanded.delete(id);else this._expanded.add(id);this.render();requestAnimationFrame(()=>this._measureGroupWidths());}));
    this._bindMapClicks(this._overviewRoot||this);
    this._bindDeviceClicks(this._overviewRoot||this);
  }
  _bindMapClicks(root){
    root.querySelectorAll("[data-component]").forEach(b=>b.addEventListener("click",()=>this._selectMapComponent(b.dataset.component)));
    root.querySelectorAll("[data-map-back]").forEach(b=>b.addEventListener("click",()=>this._selectMapComponent(null)));
  }
  _bindDeviceClicks(root){
    root.querySelectorAll("[data-device]").forEach(b=>b.addEventListener("click",()=>{
      const n=this._view().nodes.find(x=>x.id===b.dataset.device);
      if(n?.status_entity_id){
        // Close the native modal first so HA's own more-info dialog is accessible.
        if(this._mapDialog?.open&&this._mapDialog.contains(b))this._closeMap(false);
        this.dispatchEvent(new CustomEvent("hass-more-info",{bubbles:true,composed:true,detail:{entityId:n.status_entity_id}}));
      }
    }));
  }
}
if(!customElements.get("fritz-network-insight-map-card"))customElements.define("fritz-network-insight-map-card",FritzNetworkInsightMapCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="fritz-network-insight-map-card"))window.customCards.push({type:"fritz-network-insight-map-card",name:"FRITZ!Box Network Insight Map",description:"Network Center using existing integration data"});

class FritzNetworkInsightMapCardEditor extends HTMLElement {
  setConfig(config){this._config={title:"Network Center",theme:"auto",design:"modern-dark",heading_color:"",background_color:"",animate_connections:true,...config};this._render();}
  set hass(hass){this._hass=hass;this._render();}
  _render(){
    if(!this._hass||!this._config)return;
    if(!this._form){
      this.innerHTML='<ha-form></ha-form><p style="font-size:12px;opacity:.8">Die Karte verwendet die vorhandenen Network-Insight-Daten.</p>';
      this._form=this.querySelector("ha-form");
      this._form.addEventListener("value-changed",ev=>{
        ev.stopPropagation();this._config={...this._config,...ev.detail.value};
        this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:this._config},bubbles:true,composed:true}));
      });
    }
    const form=this._form;form.hass=this._hass;
    form.data={entry_id:this._config.entry_id||"",title:this._config.title,theme:this._config.theme,design:this._config.design,heading_color:this._config.heading_color,background_color:this._config.background_color,animate_connections:this._config.animate_connections!==false};
    form.schema=[
      {name:"entry_id",label:"Config Entry ID (optional)",selector:{text:{}}},
      {name:"title",label:"Titel",selector:{text:{}}},
      {name:"theme",label:"Theme",selector:{select:{mode:"dropdown",options:[{value:"auto",label:"Automatisch"},{value:"light",label:"Hell"},{value:"dark",label:"Dunkel"}]}}},
      {name:"design",label:"Design",selector:{select:{mode:"dropdown",options:[{value:"modern-dark",label:"Modern Dark"},{value:"modern-light",label:"Modern Light"},{value:"lcars",label:"LCARS"},{value:"cyber",label:"Cyber"},{value:"custom",label:"Benutzerdefiniert"}]}}},
      {name:"animate_connections",label:"Verbindungslinien animieren",selector:{boolean:{}}},
      {name:"heading_color",label:"Überschriftenfarbe",selector:{text:{placeholder:"z. B. #00bfff (leer = Designfarbe)"}}},
      {name:"background_color",label:"Hintergrundfarbe",selector:{text:{placeholder:"z. B. #111827 (leer = Designfarbe)"}}}
    ];
  }
}
if(!customElements.get("fritz-network-insight-map-card-editor"))customElements.define("fritz-network-insight-map-card-editor",FritzNetworkInsightMapCardEditor);
