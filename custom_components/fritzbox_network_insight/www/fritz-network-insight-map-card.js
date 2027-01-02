import networkCenterDe from "./translations/de.js?v=124-full-map1";
import networkCenterEn from "./translations/en.js?v=124-full-map1";
import networkCenterNl from "./translations/nl.js?v=124-full-map1";
import networkCenterIt from "./translations/it.js?v=124-full-map1";
import networkCenterFr from "./translations/fr.js?v=124-full-map1";
import networkCenterPl from "./translations/pl.js?v=124-full-map1";
import networkCenterEs from "./translations/es.js?v=124-full-map1";
const NETWORK_CENTER_TRANSLATIONS={de:networkCenterDe,en:networkCenterEn,nl:networkCenterNl,it:networkCenterIt,fr:networkCenterFr,pl:networkCenterPl,es:networkCenterEs};

function networkCenterLanguage(hass){
  const code=String(hass?.language||hass?.locale?.language||"en").toLowerCase().split(/[-_]/)[0];
  return Object.hasOwn(NETWORK_CENTER_TRANSLATIONS,code)?code:"en";
}
function networkCenterText(hass,key,params={}){
  const translations=NETWORK_CENTER_TRANSLATIONS[networkCenterLanguage(hass)];
  return String(translations["nc."+key]??networkCenterEn["nc."+key]??key).replace(/\{(\w+)\}/g,(match,name)=>Object.hasOwn(params,name)?String(params[name]):match);
}
function networkCenterMapHeight(value){
  const n=typeof value==="number"?value:NaN;
  return Number.isFinite(n)?Math.max(300,Math.min(1200,Math.round(n))):620;
}
// Static device pictograms. The backend selects the category; no frontend guessing.
const MAP_DEVICE_ICONS=Object.freeze({
  unknown:'<path d="M40 5 70 21 70 45 40 60 10 45 10 21z" fill="#204b63"/><path d="M10 21 40 37 70 21M40 37v23M40 12v13m-7-7 7 7 7-7" fill="none"/><circle cx="23" cy="33" r="2" fill="currentColor"/><circle cx="57" cy="33" r="2" fill="currentColor"/>',
  computer:'<rect x="7" y="6" width="50" height="37" rx="4" fill="#315c73"/><rect x="12" y="11" width="40" height="26" rx="2" fill="#0b263a"/><path d="M32 43v11m-13 3h26M15 57h35" fill="none"/><rect x="62" y="10" width="12" height="46" rx="2" fill="#204b63"/><path d="M65 19h6m-6 7h6"/><circle cx="68" cy="49" r="2" fill="currentColor"/>',
  raspberry_pi:'<path d="M16 20h48M29 20v17q0 12-10 15M51 20v25q0 8 8 8h5" fill="none" stroke-width="6"/>',
  laptop:'<path d="M15 7h50v36H15z" fill="#315c73"/><path d="M19 11h42v27H19z" fill="#0b263a"/><path d="M15 43 5 54h70L65 43z" fill="#204b63"/><path d="M30 50h20" fill="none"/>',
  server:'<rect x="11" y="6" width="58" height="15" rx="3" fill="#315c73"/><rect x="11" y="25" width="58" height="15" rx="3" fill="#204b63"/><rect x="11" y="44" width="58" height="15" rx="3" fill="#315c73"/><path d="M21 13h8m-8 19h8m-8 19h8M56 13h5m-5 19h5m-5 19h5"/>',
  nas:'<rect x="13" y="8" width="54" height="48" rx="5" fill="#315c73"/><rect x="19" y="14" width="18" height="31" rx="2" fill="#0b263a"/><rect x="43" y="14" width="18" height="31" rx="2" fill="#0b263a"/><path d="M24 39h8m16 0h8M20 50h7m8 0h7"/><circle cx="59" cy="50" r="2" fill="currentColor"/>',
  phone:'<rect x="25" y="3" width="30" height="58" rx="6" fill="#315c73"/><rect x="29" y="9" width="22" height="44" rx="2" fill="#0b263a"/><path d="M36 56h8M36 6h8"/>',
  tablet:'<rect x="9" y="5" width="62" height="53" rx="6" fill="#315c73"/><rect x="14" y="10" width="52" height="40" rx="2" fill="#0b263a"/><circle cx="40" cy="54" r="1.5" fill="currentColor"/>',
  printer:'<path d="M24 4h32v18H24z" fill="#6d9bad"/><rect x="9" y="20" width="62" height="30" rx="5" fill="#315c73"/><path d="M23 39h34v20H23z" fill="#b3d4de"/><path d="M30 45h20m-20 6h20" stroke="#315c73"/><circle cx="62" cy="29" r="2" fill="currentColor"/>',
  scanner:'<path d="M17 7h46l-6 29H23z" fill="#b3d4de"/><path d="M26 16h28m-29 7h27" stroke="#315c73"/><path d="M12 30h56l6 12-6 14H12L6 42z" fill="#315c73"/><path d="M20 39h40m-30 9h20"/>',
  camera:'<rect x="5" y="34" width="9" height="25" rx="2" fill="#6d9bad"/><path d="M14 48h14l10-17" stroke-width="6" fill="none" stroke="#315c73"/><path d="M14 48h14l10-17" fill="none"/><circle cx="36" cy="33" r="4" fill="#6d9bad"/><g transform="rotate(18 40 22)"><rect x="11" y="12" width="51" height="25" rx="4" fill="#6d9bad"/><path d="M17 29h32" stroke="#315c73"/><ellipse cx="62" cy="24.5" rx="9" ry="12.5" fill="#163a51"/><ellipse cx="63" cy="24.5" rx="5.5" ry="8" fill="#0b263a"/><circle cx="64" cy="22" r="1.7" fill="#b3d4de" stroke="none"/><path d="M7 7h66l-5 8H10z" fill="#b3d4de"/></g>',
  camera_hub:'<rect x="9" y="15" width="62" height="40" rx="5" fill="#315c73"/><rect x="17" y="22" width="24" height="18" rx="2" fill="#0b263a"/><circle cx="29" cy="31" r="6" fill="#204b63"/><path d="M49 25h14m-14 8h14m-14 8h9M19 48h42"/>',
  smart_plug:'<rect x="17" y="8" width="46" height="46" rx="12" fill="#315c73"/><circle cx="40" cy="31" r="16" fill="#0b263a"/><circle cx="33" cy="31" r="3" fill="currentColor"/><circle cx="47" cy="31" r="3" fill="currentColor"/><path d="M37 20h6m-6 22h6M34 54v6m12-6v6"/>',
  power_strip:'<path d="M5 31C-1 16 11 7 22 12" fill="none" stroke-width="3"/><g transform="rotate(-10 40 34)"><rect x="4" y="23" width="72" height="27" rx="5" fill="#204b63"/><rect x="4" y="19" width="72" height="25" rx="5" fill="#6d9bad"/><circle cx="13" cy="32" r="7.5" fill="#0b263a"/><circle cx="10.4" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="15.6" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="31" cy="32" r="7.5" fill="#0b263a"/><circle cx="28.4" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="33.6" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="49" cy="32" r="7.5" fill="#0b263a"/><circle cx="46.4" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="51.6" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="67" cy="32" r="7.5" fill="#0b263a"/><circle cx="64.4" cy="32" r="1.25" fill="currentColor" stroke="none"/><circle cx="69.6" cy="32" r="1.25" fill="currentColor" stroke="none"/></g>',
  energy_meter:'<rect x="19" y="6" width="42" height="52" rx="4" fill="#315c73"/><rect x="25" y="11" width="30" height="11" rx="2" fill="#0b263a"/><path d="M43 25 31 39h9l-3 13 13-16H41z" fill="currentColor"/><path d="M26 56v5m14-5v5m14-5v5"/>',
  smart_home_hub:'<path d="M10 22 40 11l30 11v22L40 55 10 44z" fill="#315c73"/><path d="M10 22 40 34 70 22M40 34v21"/><path d="M27 21Q40 11 53 21M31 25Q40 18 49 25M36 28q4-3 8 0" fill="none"/><circle cx="51" cy="43" r="2" fill="currentColor"/>',
  smart_home:'<path d="M10 28 40 5l30 23v30H10z" fill="#315c73"/><path d="M24 32h32v19H24z" fill="#0b263a"/><path d="M27 42h6l4-7 7 12 4-5h6" fill="none"/>',
  robot_vacuum:'<ellipse cx="40" cy="31" rx="32" ry="24" fill="#315c73"/><path d="M8 31v9c0 11 64 11 64 0v-9" fill="#204b63"/><ellipse cx="40" cy="29" rx="32" ry="23" fill="#315c73"/><circle cx="40" cy="18" r="8" fill="#163a51"/><path d="M25 35q15 9 30 0M36 52l-6 5m14-5 6 5"/>',
  television:'<rect x="5" y="9" width="70" height="42" rx="4" fill="#315c73"/><rect x="10" y="14" width="60" height="31" rx="2" fill="#0b263a"/><path d="M21 51l-6 8m44-8 6 8"/>',
  media_player:'<rect x="10" y="24" width="60" height="30" rx="6" fill="#315c73"/><path d="M34 30v17l15-8z" fill="currentColor"/><path d="M26 18Q40 6 54 18M32 21Q40 14 48 21" fill="none"/>',
  speaker:'<rect x="20" y="4" width="40" height="56" rx="6" fill="#315c73"/><circle cx="40" cy="19" r="7" fill="#0b263a"/><circle cx="40" cy="42" r="13" fill="#0b263a"/><circle cx="40" cy="42" r="5" fill="#315c73"/>',
  light:'<path d="M23 22a17 17 0 1 1 34 0c0 14-9 15-10 24H33c-1-9-10-10-10-24z" fill="#315c73"/><path d="M33 46h14v8H33zm2 12h10M40 0v4M15 7l4 4m46-4-4 4M6 22h8m52 0h8"/>',
  washing_machine:'<rect x="16" y="5" width="48" height="54" rx="4" fill="#315c73"/><path d="M21 16h38m-34-5h9m15 0h6"/><circle cx="40" cy="36" r="15" fill="#0b263a"/><path d="M28 37q6-5 12 0t12 0" fill="none"/>',
  dryer:'<rect x="16" y="5" width="48" height="54" rx="4" fill="#315c73"/><path d="M21 16h38m-34-5h9m15 0h6"/><circle cx="40" cy="36" r="15" fill="#0b263a"/><path d="M31 43q-5-7 0-14m9 14q-5-7 0-14m9 14q-5-7 0-14" fill="none"/>',
  air_purifier:'<rect x="19" y="6" width="42" height="52" rx="10" fill="#315c73"/><circle cx="40" cy="32" r="13" fill="#0b263a"/><path d="M40 20q9 2 6 10l-6 2m12 0q-2 9-10 6l-2-6m0 12q-9-2-6-10l6-2m-12 0q2-9 10-6l2 6M28 11h24"/>',
  humidifier:'<path d="M25 14h30l8 13v25q0 8-8 8H25q-8 0-8-8V27z" fill="#315c73"/><path d="M25 14h30v10H25z" fill="#6d9bad"/><rect x="22" y="27" width="36" height="22" rx="4" fill="#0b263a"/><path d="M40 30c-2 5-7 9-7 13a7 7 0 0 0 14 0c0-4-5-8-7-13z" fill="#6d9bad"/><path d="M31 9q-5-4 0-8M40 9q-5-4 0-8M49 9q-5-4 0-8" fill="none"/><circle cx="40" cy="55" r="2" fill="currentColor"/>',
  air_fryer:'<rect x="15" y="5" width="50" height="55" rx="11" fill="#315c73"/><rect x="24" y="10" width="32" height="13" rx="4" fill="#0b263a"/><path d="M31 16h18M18 29h44" fill="none"/><path d="M21 33h38v17q0 5-5 5H26q-5 0-5-5z" fill="#204b63"/><rect x="35" y="30" width="10" height="25" rx="3" fill="#6d9bad"/><path d="M39 35h2" fill="none"/>',
});
const MAP_INFRASTRUCTURE_ICONS=Object.freeze({router:"◉",switch:"▦",repeater:"⌁",access_point:"⌁"});
/* Network Insight – Network Center view. Read-only; no topology inference. */
class FritzNetworkInsightMapCard extends HTMLElement {
  static getConfigElement(){return document.createElement("fritz-network-insight-map-card-editor");}
  static getStubConfig(){return {design:"modern-dark",display_mode:"network_center",map_layout:"classic",holographic_glow:true,holographic_grid:true,holographic_legend:true,holographic_status:true,holographic_summary:true,holographic_traffic:true,height:620,animate_connections:true};}
  setConfig(config){
    const previousEntry=this.config?.entry_id,previousMode=this._standaloneMap,previousLayout=this.config?.map_layout;
    this.config={title:"Network Center",theme:"auto",design:"modern-dark",display_mode:"network_center",map_layout:"classic",holographic_glow:true,holographic_grid:true,holographic_legend:true,holographic_status:true,holographic_summary:true,holographic_traffic:true,heading_color:"",background_color:"",height:620,animate_connections:true,...config};
    this._standaloneMap=this.config.display_mode==="map";
    const entryChanged=this._stateInitialized&&previousEntry!==this.config.entry_id;
    const modeChanged=this._stateInitialized&&previousMode!==this._standaloneMap;
    if(!this._stateInitialized){
      this._data=null;this._error="";this._search="";this._filter="all";this._expanded=new Set();
      this._selectedComponent=null;this._selectedDns=null;this._mapZoom=1;this._mapAutoFit=this._standaloneMap;
      this._mapScope="infrastructure";this._mapShowOffline=true;this._mapSearch="";
      this._selectedDevice=null;this._deviceReturn=null;this._mapDirectDevice=false;this._mapReturnDeviceId=null;this._stateInitialized=true;
    }else if(entryChanged||modeChanged){
      this._closeMap(false);this._stopMapResize();
      this._selectedComponent=null;this._selectedDevice=null;this._selectedDns=null;this._deviceReturn=null;
      this._mapZoom=1;this._mapAutoFit=this._standaloneMap;this._infoDiagnosticsOpen=false;
      this._mapScope="infrastructure";this._mapShowOffline=true;this._mapSearch="";
      this._embeddedContent=null;this._embeddedMarkup=null;
      if(entryChanged){this._data=null;this._dataSignature=null;this._error="";this._expanded.clear();}
    }else if(previousLayout!==this.config.map_layout&&this._standaloneMap){
      this._mapZoom=1;this._mapAutoFit=true;
    }
    if(this._active){
      if(entryChanged)this._unsubscribe();
      this.render();
      if(entryChanged)this._subscribe();
    }
  }
  connectedCallback(){this._active=true;this._fontListener=()=>this._scheduleGroupMeasure();document.fonts?.addEventListener("loadingdone",this._fontListener);if(!this._standaloneMap)this._observeGroupWidths();this._subscribe();}
  disconnectedCallback(){this._active=false;this._unsubscribe();document.fonts?.removeEventListener("loadingdone",this._fontListener);this._closeMap(false);this._mapDialog?.remove();this._mapDialog=null;this._mapMarkup=null;this._stopMapResize();this._stopGroupResize();}
  set hass(hass){
    const changed=networkCenterLanguage(this._hass)!==networkCenterLanguage(hass);
    const connectionChanged=this._hass?.connection!==hass?.connection;
    if(connectionChanged){this._unsubscribe();this._data=null;this._dataSignature=null;this._error="";}
    this._hass=hass;
    if(this._active&&(changed||connectionChanged)&&this.config){this._groupMinWidth=null;this.render();}
    this._subscribe();
  }
  _t(key,params){return networkCenterText(this._hass,key,params);}
  _metricValue(v,unit){
    const lang=networkCenterLanguage(this._hass);
    if(typeof v==="number")return new Intl.NumberFormat(lang,{useGrouping:false,maximumFractionDigits:20}).format(v);
    // The backend already provides the observed band. Localize its decimal separator only.
    if(v==="2,4 GHz"||v==="2.4 GHz")return lang==="en"?"2.4 GHz":"2,4 GHz";
    return v;
  }
  getCardSize(){return this._standaloneMap?Math.ceil((networkCenterMapHeight(this.config.height)+28)/50):8;}
  getGridOptions(){return {columns:"full",rows:"auto"};}
  _unsubscribe(){
    const token=this._subscription;this._subscription=null;
    if(token?.unsubscribe)Promise.resolve().then(()=>token.unsubscribe()).catch(()=>{});
  }
  async _subscribe(){
    const connection=this._hass?.connection;
    if(!this._active||!this.config||!connection||this._subscription)return;
    const token={};this._subscription=token;
    try{
      const unsubscribe=await connection.subscribeMessage(data=>{
        if(this._subscription!==token||!this._active)return;
        if(!this._validData(data)){
          const error=this._t(data?.error==="entry_multiple"?"entry_multiple":"missing_data");
          const changed=Boolean(this._data)||error!==this._error;
          this._data=null;this._dataSignature=null;this._error=error;
          if(changed)this.render();
          return;
        }
        const signature=JSON.stringify(data);
        const changed=signature!==this._dataSignature||Boolean(this._error);
        this._data=data;this._dataSignature=signature;this._error="";
        if(changed)this.render();
      },{type:"fritzbox_network_insight/subscribe_network_center",
        ...(this.config.entry_id?{entry_id:this.config.entry_id}:{})});
      if(this._subscription!==token||!this._active){
        try{await unsubscribe();}catch(e){}
      }else token.unsubscribe=unsubscribe;
    }catch(e){
      if(this._subscription!==token||!this._active)return;
      this._data=null;this._dataSignature=null;this._error=this._t("missing_data");this.render();
    }
  }
  _esc(v){return String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
  _id(n){return n.id;}
  _kind(n){return n.kind;}
  _kindLabel(n){return ["router","switch","repeater","access_point","device"].includes(n.kind)?this._t(n.kind):"";}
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
    if(!v)return {nodes:[],components:[],groups:new Map(),groupInfo:new Map(),other:[],offline:[],stats:{},edges:[],rows:[],detailViews:{},unassignedCount:0};
    const byId=new Map(v.nodes.map(n=>[n.id,n]));
    const lookup=ids=>ids.map(id=>byId.get(id)).filter(Boolean);
    return {nodes:v.nodes,components:lookup(v.component_ids),
      groups:new Map(v.groups.map(g=>[g.component_id,lookup(g.device_ids)])),
      groupInfo:new Map(v.groups.map(g=>[g.component_id,g])),
      other:lookup(v.unassigned_ids),offline:lookup(v.offline_ids),stats:v.stats,networkStatus:v.network_status||{},dns:v.dns||{},
      edges:v.component_edges,rows:v.layout_rows,detailViews:v.detail_views||{},fullView:v.full_view,unassignedCount:v.unassigned_count};
  }
  _mapGraph(view){
    // Full-view node IDs, rows, and edges are supplied by the backend. The
    // offline switch only filters the presentation; it never creates links.
    const all=view.fullView;
    if(!this._selectedComponent&&this._mapScope==="all"&&all&&Array.isArray(all.node_ids)&&Array.isArray(all.edges)&&Array.isArray(all.layout_rows)){
      const hidden=new Set(this._mapShowOffline===false?all.offline_ids||[]:[]);
      const byId=new Map(view.nodes.map(n=>[n.id,n]));
      const ids=new Set(all.node_ids.filter(id=>!hidden.has(id)&&byId.has(id)));
      return {full:true,nodes:Array.from(ids,id=>byId.get(id)),
        edges:all.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)),
        rows:all.layout_rows.map(row=>row.filter(id=>ids.has(id))).filter(row=>row.length),
        // Use the backend's infrastructure rows and explicit groups, not
        // inferred parent relationships from the full graph.
        componentRows:view.rows.map(row=>row.filter(id=>ids.has(id))).filter(row=>row.length),
        groups:new Map(Array.from(view.groups,([id,members])=>[id,members.map(n=>n.id).filter(id=>ids.has(id))])),
        offlineIds:new Set(view.offline.map(n=>n.id)),
        dnsServers:view.dns?.items||[]};
    }
    if(!this._selectedComponent)return {nodes:view.components,edges:view.edges,rows:view.rows,dnsServers:view.dns?.items||[]};
    const detail=view.detailViews?.[this._selectedComponent];
    if(!detail)return null;
    const byId=new Map(view.nodes.map(node=>[node.id,node]));
    return {nodes:detail.node_ids.map(id=>byId.get(id)).filter(Boolean),
      edges:detail.edges,rows:detail.layout_rows};
  }
  _mapGeometry(rows, availableWidth, availableHeight, zoom=1){
    // Pure visual layout: preserve every row and node supplied by Python.
    const count=Math.max(1,...rows.map(row=>row.length));
    const levels=Math.max(1,rows.length);
    const holo=this.config?.map_layout==="holographic";
    const padding=12, minGap=16, minWidth=168, minHeight=holo?158:88, minLevelGap=holo?28:24;
    const width=Math.max(Math.floor(availableWidth)||0,2*padding+count*minWidth+(count-1)*minGap);
    const height=Math.max(Math.floor(availableHeight)||0,2*padding+levels*minHeight+(levels-1)*minLevelGap);
    const cardWidth=Math.min(300,Math.max(minWidth,(width-2*padding-(count-1)*minGap)/count));
    const cardHeight=Math.min(holo?184:120,Math.max(minHeight,(height-2*padding-(levels-1)*minLevelGap)/levels));
    const levelGap=levels>1?Math.max(minLevelGap,Math.min(96,(height-2*padding-levels*cardHeight)/(levels-1))):0;
    const usedHeight=levels*cardHeight+(levels-1)*levelGap;
    const top=(height-usedHeight)/2;
    const positions=new Map();
    rows.forEach((row,level)=>{
      const gap=row.length>1?Math.min(100,(width-2*padding-row.length*cardWidth)/(row.length-1)):0;
      const usedWidth=row.length*cardWidth+Math.max(0,row.length-1)*gap;
      const left=(width-usedWidth)/2;
      row.forEach((id,index)=>positions.set(id,{
        x:(left+cardWidth/2+index*(cardWidth+gap))*zoom,
        y:(top+level*(cardHeight+levelGap))*zoom,level
      }));
    });
    return {width:width*zoom,height:height*zoom,cardWidth:cardWidth*zoom,
      cardHeight:cardHeight*zoom,fontSize:Math.min(16,Math.max(12,cardWidth/19))*zoom,
      positions,rail:6*zoom,levelGap:levelGap*zoom};
  }
  _detailMapGeometry(rows,availableWidth,availableHeight,zoom=1){
    // Visual reflow only. Python supplies the selected root, endpoint IDs and edges.
    // The central gutter is empty on every multi-row layout, so paths never
    // need to detour around the outside of the viewport.
    const root=rows[0]?.[0],ids=rows.slice(1).flat();
    const padding=12,gap=18,gutter=56,minWidth=168,maxWidth=300;
    const available=Math.max(0,Math.floor(availableWidth)||0);
    // Keep an airy single row for small groups, never squeeze eight long names
    // into it. Larger groups use balanced rows around the central drawing gutter.
    const singleWidth=ids.length*240+Math.max(0,ids.length-1)*gap+2*padding;
    const single=ids.length<=6&&(ids.length<=1||singleWidth<=available);
    const holo=this.config?.map_layout==="holographic";
    const pairs=Math.max(1,Math.floor((available-2*padding-gutter+2*gap)/(2*(minWidth+gap))));
    let capacity=2*Math.min(3,pairs);
    if(holo&&!single){
      // Evaluate balanced even-column layouts within the available width.
      // Favor readable fitted labels and use of the horizontal space, rather
      // than a fixed maximum of six devices per row. Keep the central gutter.
      const viewportHeight=Math.max(1,Math.floor(availableHeight)||1);
      const viewportWidth=Math.max(1,available);
      let best=-Infinity;
      for(let candidate=2;candidate<=2*Math.min(pairs,Math.ceil(ids.length/2));candidate+=2){
        const rows=Math.ceil(ids.length/candidate);
        const cols=2*Math.ceil(Math.ceil(ids.length/rows)/2);
        const spacing=gutter+Math.max(0,cols-2)*gap;
        const width=Math.max(available,2*padding+cols*minWidth+spacing);
        const card=Math.min(maxWidth,(width-2*padding-spacing)/cols);
        const height=Math.max(viewportHeight,(rows+1)*166+rows*48+2*padding);
        const scale=Math.min(1,viewportWidth/width,viewportHeight/height);
        const font=Math.min(16,Math.max(12,card/17))*scale;
        const occupied=(cols*card+spacing)*scale/viewportWidth;
        const score=font*(.75+.25*Math.min(1,occupied));
        if(score>best+1e-9){best=score;capacity=candidate;}
      }
    }
    const rowCount=single?(ids.length?1:0):Math.ceil(ids.length/capacity);
    const largestRow=rowCount?Math.ceil(ids.length/rowCount):1;
    const columns=single?Math.max(1,ids.length):2*Math.ceil(largestRow/2);
    const spacing=single?Math.max(0,columns-1)*gap:gutter+Math.max(0,columns-2)*gap;
    const width=Math.max(available,2*padding+columns*minWidth+spacing);
    const cardWidth=Math.min(maxWidth,(width-2*padding-spacing)/columns);
    const deviceRows=[];
    let next=0;
    for(let i=0;i<rowCount;i++){
      const size=Math.floor(ids.length/rowCount)+(i<ids.length%rowCount?1:0);
      deviceRows.push(ids.slice(next,next+size));
      next+=size;
    }
    const levels=1+deviceRows.length;
    const levelGap=48,cardHeight=holo?166:cardWidth>=240?100:116;
    const used=levels*cardHeight+Math.max(0,levels-1)*levelGap;
    const height=Math.max(Math.floor(availableHeight)||0,used+2*padding);
    const top=padding;
    const center=width/2;
    const positions=new Map();
    if(root)positions.set(root,{x:center*zoom,y:top*zoom,level:0});
    deviceRows.forEach((row,index)=>{
      const y=(top+(index+1)*(cardHeight+levelGap))*zoom;
      if(single){
        const span=row.length*cardWidth+Math.max(0,row.length-1)*gap;
        row.forEach((id,i)=>positions.set(id,{
          x:(center-span/2+cardWidth/2+i*(cardWidth+gap))*zoom,y,level:index+1
        }));
      }else{
        const leftCount=Math.ceil(row.length/2);
        row.forEach((id,i)=>{
          const x=i<leftCount
            ? center-gutter/2-cardWidth/2-(leftCount-1-i)*(cardWidth+gap)
            : center+gutter/2+cardWidth/2+(i-leftCount)*(cardWidth+gap);
          positions.set(id,{x:x*zoom,y,level:index+1});
        });
      }
    });
    return {width:width*zoom,height:height*zoom,cardWidth:cardWidth*zoom,
      cardHeight:cardHeight*zoom,fontSize:Math.min(16,Math.max(12,cardWidth/17))*zoom,
      positions,detailRoot:root,detailCenter:center*zoom,levelGap:levelGap*zoom,
      detailSingle:single};
  }
  _fullMapGeometry(graph,componentRows,zoom=1){
    // Full-view presentation only: a central infrastructure backbone with
    // adjacent client panels on both sides. Rows, membership and edge media
    // are published by the backend. Never select a network partner here.
    const holo=this.config?.map_layout==="holographic";
    const cardWidth=264,cardHeight=holo?184:116;
    const clientWidth=194,clientHeight=holo?144:102;
    const padding=32,gap=20,rowGap=44,maxColumns=7,sideGap=104;
    const positions=new Map(),blocks=new Map(),owners=new Map(),panels=[],labels=[];
    const dnsIds=new Set((graph.dnsServers||[]).map(row=>"dns-service:"+row.id));
    const components=new Set(componentRows.flat().filter(id=>!dnsIds.has(id)));
    const infrastructure=graph.edges.filter(e=>components.has(e.source)&&components.has(e.target));
    const kind=e=>e.medium==="lan"?"lan":e.medium==="wlan"?"wlan":"unknown";
    const localEdges=new Map();
    for(const edge of graph.edges){
      for(const [owner,child] of [[edge.source,edge.target],[edge.target,edge.source]]){
        if(!components.has(owner)||components.has(child))continue;
        if(!localEdges.has(owner))localEdges.set(owner,new Map());
        const members=localEdges.get(owner);
        if(!members.has(child))members.set(child,new Set());
        members.get(child).add(kind(edge));
      }
    }
    const placed=new Set(),bands=[];
    const makeWing=(groups,side)=>{
      const children=[...groups.values()].flat();
      const sections=[...groups].filter(([,ids])=>ids.length).map(([medium,ids])=>({medium,ids,columns:1}));
      // Allocate a bounded column count proportionally to the number of
      // clients per medium, keeping each section entirely separate.
      let remaining=Math.min(maxColumns,children.length)-sections.length;
      while(remaining>0){
        const candidate=[...sections].filter(s=>s.columns<s.ids.length)
          .sort((a,b)=>b.ids.length/b.columns-a.ids.length/a.columns)[0];
        if(!candidate)break;
        candidate.columns++;remaining--;
      }
      for(const section of sections){
        const {columns,ids}=section,rows=Math.ceil(ids.length/columns);
        section.width=40+columns*clientWidth+(columns-1)*gap+16;
        section.height=46+rows*clientHeight+(rows-1)*rowGap+16;
      }
      const width=sections.reduce((sum,s)=>sum+s.width,0)+Math.max(0,sections.length-1)*gap;
      return {side,sections,width};
    };
    const entry=(id,level,side,split=false)=>{
      const children=(graph.groups.get(id)||[]).filter(child=>!components.has(child)&&!placed.has(child));
      const groups=new Map([["lan",[]],["wlan",[]],["unknown",[]]]);
      for(const child of children){
        const media=localEdges.get(id)?.get(child);
        groups.get(media?.size===1?[...media][0]:"unknown").push(child);
        placed.add(child);
      }
      // A large solitary top-level component can use both wings, but a
      // medium is indivisible: two WLAN panels would imply two networks.
      // Keep LAN and WLAN on opposite sides and place unknown media on
      // the less populated side. Only presentation changes.
      if(split&&children.length>10){
        const lan=groups.get("lan"),wlan=groups.get("wlan"),unknown=groups.get("unknown");
        const left=new Map([["lan",lan]]),right=new Map([["wlan",wlan]]);
        (lan.length<=wlan.length?left:right).set("unknown",unknown);
        return {id,level,side:0,wings:[makeWing(left,-1),makeWing(right,1)]};
      }
      return {id,level,side,wings:[makeWing(groups,side)]};
    };
    componentRows.forEach((row,level)=>{
      const ids=row.filter(id=>!dnsIds.has(id));
      for(let i=0;i<ids.length;i+=2){
        // Preserve the supplied row and order; the two wings are only a
        // spatial subdivision, not an assignment of upstream parents.
        bands.push(ids[i+1]!==undefined?[entry(ids[i],level,-1),entry(ids[i+1],level,1)]:[entry(ids[i],level,1,level===0&&ids.length===1)]);
      }
    });
    const entries=bands.flat(),wings=entries.flatMap(e=>e.wings);
    const layout=new Map(bands.flatMap((band,index)=>band.map(e=>[e.id,{band:index,side:e.side}])));
    const endOf=e=>{
      const a=layout.get(e.source),b=layout.get(e.target);
      return a.band<=b.band?b:a;
    };
    // Place long routes in lanes ordered by their destination side.
    // The nearest left exit is on the leftmost lane, and vice versa.
    // Adjacent bands need no central detour at all.
    const tracks=new Map([...infrastructure].sort((a,b)=>{
      const x=endOf(a),y=endOf(b);
      return x.side-y.side||(x.side<0?x.band-y.band:y.band-x.band);
    }).map((edge,index)=>[edge,index]));
    const centered=entries.some(e=>e.side===0);
    const wingWidth=side=>Math.max(0,...wings.filter(w=>w.side===side).map(w=>w.width));
    const leftIn=padding+wingWidth(-1)+sideGap+cardWidth;
    const corridorWidth=Math.max(centered?cardWidth+40:96,96+tracks.size*22),rightIn=leftIn+corridorWidth;
    const railStart=(leftIn+rightIn-Math.max(0,tracks.size-1)*22)/2;
    const rightEdge=rightIn+cardWidth+sideGap+wingWidth(1);
    const looseCount=new Set(graph.rows.flat().filter(id=>!components.has(id)&&!dnsIds.has(id)&&!placed.has(id))).size;
    const minLooseColumns=Math.min(8,looseCount);
    const width=Math.max(rightEdge+padding,2*padding+minLooseColumns*clientWidth+Math.max(0,minLooseColumns-1)*gap);
    const place=(id,x,y,level,component=false)=>positions.set(id,{
      x,y,level,width:component?cardWidth:clientWidth,
      height:component?cardHeight:clientHeight,fontSize:component?15:13
    });
    const bandBounds=[];
    let top=padding;
    bands.forEach((band,bandIndex)=>{
      let bottom=top+cardHeight,clear=bottom;
      for(const {id,level,side,wings} of band){
        const x=side<0?leftIn-cardWidth/2:side>0?rightIn+cardWidth/2:(leftIn+rightIn)/2;
        place(id,x,top,level,true);placed.add(id);
        const block={left:x-cardWidth/2,right:x+cardWidth/2,top,bottom:top+cardHeight,center:x,level,side,band:bandIndex};
        blocks.set(id,block);
        for(const {side:wingSide,sections} of wings){
          let edge=side===0?(wingSide<0?leftIn-cardWidth-sideGap:rightIn+cardWidth+sideGap):
            x+wingSide*(cardWidth/2+sideGap);
          sections.forEach((section,index)=>{
            const {medium,ids,columns,width:panelWidth,height:panelHeight}=section;
            const panelTop=top+52,left=wingSide<0?edge-panelWidth:edge;
            const rail=edge+wingSide*17,lead=top+46-index*9,firstBranch=panelTop+30;
            panels.push({x:left,y:panelTop,width:panelWidth,height:panelHeight,medium,owner:id,side:wingSide});
            labels.push({key:medium==="lan"?"holo_lan":medium==="wlan"?"holo_wlan":"holo_unknown",
              x:edge+wingSide*39,y:panelTop+24,medium,align:wingSide<0?"end":"start"});
            ids.forEach((child,i)=>{
              const r=Math.floor(i/columns),column=i%columns;
              place(child,edge+wingSide*(40+clientWidth/2+column*(clientWidth+gap)),
                panelTop+46+r*(clientHeight+rowGap),level);
              owners.set(child,{id,medium,rail,lead,firstBranch,index,count:sections.length,side:wingSide});
            });
            edge+=wingSide*(panelWidth+gap);
            block.bottom=Math.max(block.bottom,panelTop+panelHeight);
          });
        }
        bottom=Math.max(bottom,block.bottom);
      }
      // DNS badges are independent of topology and never get graph edges.
      // Use the opposite free infrastructure slot when possible.
      if(bandIndex===0&&band.length===1){
        let dnsTop=top+(band[0].side===0?cardHeight*.75:0);
        for(const id of dnsIds){
          place(id,leftIn-cardWidth/2,dnsTop,band[0].level,true);
          placed.add(id);dnsTop+=cardHeight+16;
        }
        if(dnsIds.size){
          clear=Math.max(clear,dnsTop-16);
          bottom=Math.max(bottom,clear);
        }
      }
      bandBounds.push({top,clear,bottom});
      top=bottom+50;
    });
    // DNS-only snapshots and configurations with two first-row components.
    for(const id of dnsIds)if(!placed.has(id)){
      place(id,leftIn-cardWidth/2,top,0,true);placed.add(id);top+=cardHeight+16;
    }
    const loose=[...new Set(graph.rows.flat())].filter(id=>!placed.has(id));
    const looseColumns=Math.max(1,Math.min(12,Math.floor((width-2*padding+gap)/(clientWidth+gap))));
    for(const [key,ids] of [["other",loose.filter(id=>!graph.offlineIds.has(id))],
      ["offline_devices",loose.filter(id=>graph.offlineIds.has(id))]]){
      if(!ids.length)continue;
      labels.push({key,x:padding,y:top+20,align:"start"});
      top+=42;
      for(let i=0;i<ids.length;i+=looseColumns){
        ids.slice(i,i+looseColumns).forEach((id,j)=>place(id,padding+clientWidth/2+j*(clientWidth+gap),top,componentRows.length));
        top+=clientHeight+rowGap;
      }
    }
    const height=Math.max(cardHeight+2*padding,top+padding);
    if(zoom!==1){
      for(const p of positions.values())for(const k of ["x","y","width","height","fontSize"])p[k]*=zoom;
      for(const b of blocks.values())for(const k of ["left","right","center","top","bottom"])b[k]*=zoom;
      for(const b of panels)for(const k of ["x","y","width","height"])b[k]*=zoom;
      for(const b of labels){b.x*=zoom;b.y*=zoom;}
      for(const owner of owners.values()){owner.rail*=zoom;owner.lead*=zoom;owner.firstBranch*=zoom;}
      for(const band of bandBounds)for(const k of ["top","clear","bottom"])band[k]*=zoom;
    }
    return {full:true,width:width*zoom,height:height*zoom,cardWidth:cardWidth*zoom,
      cardHeight:cardHeight*zoom,fontSize:15*zoom,positions,blocks,owners,panels,labels,tracks,bandBounds,
      rail:railStart*zoom,levelGap:rowGap*zoom,unit:zoom};
  }
  _graphGeometry(graph,width,height,zoom=this._mapZoom||1){
    if(this._selectedComponent)return this._detailMapGeometry(graph.rows,width,height,zoom);
    // DNS service badges participate only in drawing layout, never graph edges.
    const dnsIds=(graph.dnsServers||[]).map(row=>"dns-service:"+row.id);
    const base=graph.full?graph.componentRows:graph.rows;
    const rows=dnsIds.length?[...(base.length?[[...dnsIds,...base[0]],...base.slice(1)]:[dnsIds])]:base;
    return graph.full?this._fullMapGeometry(graph,rows,zoom):this._mapGeometry(rows,width,height,zoom);
  }
  _roundedFullMapPath(points,radius){
    // Round only the visual corners of the route, without changing its
    // endpoints. Keep short bends inside the available drawing gutters.
    const clean=points.filter((p,i)=>!i||p[0]!==points[i-1][0]||p[1]!==points[i-1][1]);
    if(clean.length<2)return "";
    let path="M "+clean[0].join(" ");
    for(let i=1;i<clean.length-1;i++){
      const a=clean[i-1],b=clean[i],c=clean[i+1];
      const ab=Math.hypot(a[0]-b[0],a[1]-b[1]),bc=Math.hypot(c[0]-b[0],c[1]-b[1]);
      const r=Math.min(radius,ab/2,bc/2);
      if(!r){path+=" L "+b.join(" ");continue;}
      const before=[b[0]+(a[0]-b[0])*r/ab,b[1]+(a[1]-b[1])*r/ab];
      const after=[b[0]+(c[0]-b[0])*r/bc,b[1]+(c[1]-b[1])*r/bc];
      path+=" L "+before.join(" ")+" Q "+b.join(" ")+" "+after.join(" ");
    }
    return path+" L "+clean.at(-1).join(" ");
  }
  _fullMapCardPath(edge,geometry,p,q){
    const {owners,tracks,unit:u}=geometry;
    const a=owners.get(edge.target),b=owners.get(edge.source);
    const owner=a?.id===edge.source?a:b?.id===edge.target?b:null;
    const anchor=(id,pos,side)=>{
      const measured=geometry.platformAnchors?.get(id)?.[side];
      if(measured)return [measured.x,measured.y];
      const holo=this.config?.map_layout==="holographic";
      if(side==="back")return [pos.x,pos.y];
      if(side==="front")return [pos.x,pos.y+pos.height*(holo ? .48 : 1)];
      return [pos.x+(side==="left"?-1:1)*pos.width*(holo ? .33 : .5),pos.y+pos.height*(holo ? .39 : .5)];
    };
    if(owner){
      const rootId=owner.id,childId=rootId===edge.source?edge.target:edge.source;
      const root=geometry.positions.get(rootId),child=geometry.positions.get(childId);
      const from=anchor(rootId,root,owner.side<0?"left":"right"),to=anchor(childId,child,"back");
      // Nearest panel: take the direct, smooth route to its first
      // branch. No upward detour to an unnecessary header corridor.
      from[1]+=((owner.count-1)/2-owner.index)*8*u;
      const branch=child.y-16*u;
      if(owner.index===0){
        const mid=(from[0]+owner.rail)/2;
        const first=[owner.rail,owner.firstBranch];
        const curve="M "+from.join(" ")+" C "+[mid,from[1],mid,first[1],...first].join(" ");
        const rest=this._roundedFullMapPath([first,[owner.rail,branch],[child.x,branch],[child.x,child.y],to],16*u);
        return curve+rest.slice(("M "+first.join(" ")).length);
      }
      // Farther media use their own header corridor, clear of the
      // nearer panel and its client cards.
      const exit=root.x+owner.side*(root.width/2+(owner.count-owner.index)*19*u);
      const mid=(from[0]+exit)/2;
      const start=[exit,owner.lead];
      const curve="M "+from.join(" ")+" C "+[mid,from[1],mid,start[1],...start].join(" ");
      const rest=this._roundedFullMapPath([start,[owner.rail,owner.lead],[owner.rail,branch],
        [child.x,branch],[child.x,child.y],to],16*u);
      return curve+rest.slice(("M "+start.join(" ")).length);
    }
    const index=tracks.get(edge);
    if(index!==undefined){
      // Layout routing only. The backend still supplies the endpoints.
      // Between consecutive bands use the front and back of the device
      // platforms, with a direct vertical or gently curved connection.
      // Only a link passing other bands needs a central transit lane.
      const railFor=e=>geometry.rail+tracks.get(e)*22*u;
      const upper=p.y<q.y||(p.y===q.y&&p.x<=q.x);
      const pId=upper?edge.source:edge.target,qId=upper?edge.target:edge.source;
      const start=upper?p:q,end=upper?q:p;
      const sourceBand=geometry.blocks.get(pId).band,targetBand=geometry.blocks.get(qId).band;
      const opposite=(e,id)=>e.source===id?e.target:e.source;
      const incident=(id,down)=>{
        const band=geometry.blocks.get(id).band;
        return [...tracks.keys()].filter(e=>{
          if(e.source!==id&&e.target!==id)return false;
          const other=geometry.blocks.get(opposite(e,id)).band;
          return down?other>band:other<band;
        }).sort((a,b)=>{
          const x=e=>{
            const peer=opposite(e,id),block=geometry.blocks.get(peer);
            return Math.abs(block.band-band)===1?geometry.positions.get(peer).x:railFor(e);
          };
          return x(a)-x(b)||tracks.get(a)-tracks.get(b);
        });
      };
      const offset=(id,down)=>{
        const edges=incident(id,down);
        return (edges.indexOf(edge)-(edges.length-1)/2)*Math.min(16,56/Math.max(1,edges.length-1))*u;
      };
      const curve=(x,y,nx,ny)=>{
        const mid=(y+ny)/2;
        return " C "+[x,mid,nx,mid,nx,ny].join(" ");
      };
      const line=(x,y)=>" L "+x+" "+y;
      if(sourceBand===targetBand){
        const from=anchor(pId,start,"right"),to=anchor(qId,end,"left");
        const peers=[...tracks.keys()].filter(e=>
          (e.source===pId&&e.target===qId)||(e.source===qId&&e.target===pId));
        const shift=(peers.indexOf(edge)-(peers.length-1)/2)*Math.min(10,24/Math.max(1,peers.length-1))*u;
        from[1]+=shift;to[1]+=shift;
        const mid=(from[0]+to[0])/2;
        return "M "+from.join(" ")+" C "+[mid,from[1],mid,to[1],...to].join(" ");
      }
      const from=anchor(pId,start,"front"),to=anchor(qId,end,"back");
      from[0]+=offset(pId,true);to[0]+=offset(qId,false);
      // Fan out below the upper cards and any independent DNS badge.
      // All departing lines use the same bend height so their order is
      // preserved instead of producing reversed U-shaped crossings.
      const bounds=geometry.bandBounds,clear=bounds[sourceBand].clear+8*u;
      const fanY=clear+(bounds[sourceBand+1].top-clear)*.64;
      let path="M "+from.join(" ")+line(from[0],clear);
      if(targetBand===sourceBand+1){
        return path+curve(from[0],clear,to[0],fanY)+line(...to);
      }
      const rail=railFor(edge);
      // Start the final bend as soon as the preceding infrastructure
      // cards are clear, rather than making a sharp last-minute turn.
      const approach=bounds[targetBand-1].clear+8*u,entry=end.y-8*u;
      return path+curve(from[0],clear,rail,fanY)+line(rail,approach)
        +curve(rail,approach,to[0],entry)+line(...to);
    }
    // Defensive rendering of a future supplied edge outside a group.
    // Do not synthesize missing relationships.
    const from=anchor(edge.source,p,"back"),to=anchor(edge.target,q,"back");
    return "M "+from.join(" ")+" C "+from[0]+" "+(from[1]-30*u)+", "+to[0]+" "+(to[1]-30*u)+", "+to.join(" ");
  }
  _mapPath(edge,geometry){
    const base=this._mapCardPath(edge,geometry);
    if(!base||geometry.full||this.config?.map_layout!=="holographic")return base;
    const anchors=geometry.platformAnchors;
    if(!anchors)return base;
    const p=geometry.positions.get(edge.source),q=geometry.positions.get(edge.target);
    if(!p||!q)return base;
    let first=edge.source,last=edge.target;
    if(geometry.detailRoot&&(first===geometry.detailRoot||last===geometry.detailRoot)){
      if(last===geometry.detailRoot)[first,last]=[last,first];
    }else if(p.y>q.y||(p.y===q.y&&p.x>q.x))[first,last]=[last,first];
    const a=anchors.get(first),b=anchors.get(last);
    if(!a||!b)return base;
    const sameRow=p.y===q.y;
    // Use side rims on horizontal links; front/back rims for vertical links.
    const from=sameRow?a.right:a.front,to=sameRow?b.left:b.back;
    const start=base.match(/^M ([\d.eE+\-]+) ([\d.eE+\-]+)/);
    if(!start)return base;
    return 'M '+from.x+' '+from.y+' L '+start[1]+' '+start[2]+base.slice(start[0].length)+' L '+to.x+' '+to.y;
  }
  _measurePlatformAnchors(canvas,zoom){
    const anchors=new Map();
    if(!canvas?.getBoundingClientRect||!Number.isFinite(zoom)||zoom<=0)return anchors;
    const origin=canvas.getBoundingClientRect();
    for(const node of canvas.querySelectorAll("[data-map-node]")){
      const rim=node.querySelector?.("[data-holo-rim]");
      const matrix=rim?.getScreenCTM?.();
      if(!matrix)continue;
      // The ellipse belongs to the existing category illustration.
      // getScreenCTM includes the SVG aspect ratio, actual label height and zoom.
      const point=(x,y)=>({x:(matrix.a*x+matrix.c*y+matrix.e-origin.left)/zoom,
        y:(matrix.b*x+matrix.d*y+matrix.f-origin.top)/zoom});
      const a={front:point(80,89),back:point(80,61),left:point(7,75),right:point(153,75)};
      if(Object.values(a).every(p=>Number.isFinite(p.x)&&Number.isFinite(p.y)))anchors.set(node.dataset.mapNode,a);
    }
    return anchors;
  }
  _mapCardPath(edge,geometry){
    const p=geometry.positions.get(edge.source),q=geometry.positions.get(edge.target);
    if(!p||!q)return "";
    const h=geometry.cardHeight;
    if(geometry.full){const path=this._fullMapCardPath(edge,geometry,p,q);if(path)return path;}
    if(geometry.detailRoot&&(edge.source===geometry.detailRoot||edge.target===geometry.detailRoot)){
      const root=edge.source===geometry.detailRoot?p:q;
      const child=root===p?q:p;
      const start=root.y+h,end=child.y,center=geometry.detailCenter;
      if(child.level===1){
        const bend=(end-start)/2;
        return 'M '+root.x+' '+start+' C '+root.x+' '+(start+bend)+', '+child.x+' '+(end-bend)+', '+child.x+' '+end;
      }
      const railY=end-geometry.levelGap/2;
      return 'M '+center+' '+start+' V '+railY+' H '+child.x+' V '+end;
    }
    if(p.y===q.y){
      const left=p.x<=q.x?p:q,right=left===p?q:p;
      return 'M '+(left.x+geometry.cardWidth/2)+' '+(left.y+h/2)+' L '+(right.x-geometry.cardWidth/2)+' '+(right.y+h/2);
    }
    const upper=p.y<=q.y?p:q,lower=upper===p?q:p;
    const start=upper.y+h,end=lower.y,bend=(end-start)/2;
    // Long edges use the outer gutter and the free space between rows.
    // This is a drawing route, not a network hop or a new connection.
    if(lower.level-upper.level>1){
      const offset=geometry.levelGap/2,rail=geometry.rail;
      return 'M '+upper.x+' '+start+' V '+(start+offset)+' H '+rail+' V '+(end-offset)+' H '+lower.x+' V '+end;
    }
    return 'M '+upper.x+' '+start+' C '+upper.x+' '+(start+bend)+', '+lower.x+' '+(end-bend)+', '+lower.x+' '+end;
  }
  _mergedHolographicPaths(graph,geometry){
    // Visual union of the existing absolute SVG paths, separately per medium.
    // Preserve each original edge for its tooltip and motion path.
    const result=geometry.full?{lan:"",wlan:"",unknown:""}:{lan:"",wlan:""};
    for(const medium of Object.keys(result)){
      const intervals=new Map(),other=new Set();
      const segment=(x,y,nx,ny)=>{
        if(x===nx&&y===ny)return;
        if(x===nx||y===ny){
          const vertical=x===nx,fixed=vertical?x:y;
          const key=(vertical?"V":"H")+fixed;
          if(!intervals.has(key))intervals.set(key,{vertical,fixed,ranges:[]});
          const a=vertical?y:x,b=vertical?ny:nx;
          intervals.get(key).ranges.push([Math.min(a,b),Math.max(a,b)]);
        }else other.add("M "+x+" "+y+" L "+nx+" "+ny);
      };
      for(const edge of graph.edges){
        const kind=geometry.full&&!["lan","wlan"].includes(edge.medium)?"unknown":edge.medium;
        if(kind!==medium)continue;
        const path=this._mapPath(edge,geometry);
        let x=0,y=0;
        // Full-map bends also use absolute quadratic curves.
        for(const match of path.matchAll(/([MLCVHQ])\s*([^MLCVHQ]*)/g)){
          const v=match[2].trim().split(/[\s,]+/).map(Number);
          if(!v.every(Number.isFinite))continue;
          switch(match[1]){
            case "M": [x,y]=v;break;
            case "L": segment(x,y,v[0],v[1]);[x,y]=v;break;
            case "V": segment(x,y,x,v[0]);y=v[0];break;
            case "H": segment(x,y,v[0],y);x=v[0];break;
            case "C": other.add("M "+x+" "+y+" C "+v.join(" "));x=v[4];y=v[5];break;
            case "Q": other.add("M "+x+" "+y+" Q "+v.join(" "));x=v[2];y=v[3];break;
          }
        }
      }
      for(const {vertical,fixed,ranges} of intervals.values()){
        ranges.sort((a,b)=>a[0]-b[0]);
        let [start,end]=ranges[0];
        const emit=()=>other.add(vertical?"M "+fixed+" "+start+" V "+end:"M "+start+" "+fixed+" H "+end);
        for(const [a,b] of ranges.slice(1)){
          if(a<=end)end=Math.max(end,b);
          else{emit();start=a;end=b;}
        }
        emit();
      }
      result[medium]=Array.from(other).join(" ");
    }
    return result;
  }
  _mergedFullMapPaths(graph,geometry){
    // Client panels share strokes per medium; distinct infrastructure
    // relations retain their own paths even where they run in parallel.
    const result={};
    const clients=graph.edges.filter(e=>!geometry.tracks.has(e));
    for(const [medium,d] of Object.entries(this._mergedHolographicPaths({edges:clients},geometry)))
      result["client:"+medium]=d;
    for(const medium of ["lan","wlan","unknown"]){
      result["infrastructure:"+medium]=graph.edges.filter(e=>geometry.tracks.has(e)&&
        (["lan","wlan"].includes(e.medium)?e.medium:"unknown")===medium).map(e=>this._mapPath(e,geometry)).join(" ");
    }
    return result;
  }
  _autoFitScale(geometry,width,height){
    // Fit may go below the manual minimum for exceptionally large maps.
    // Never enlarge a map automatically or change its supplied relationships.
    return Math.min(1,width/geometry.width,height/geometry.height);
  }
  _embeddedMapObstacles(graph,geometry,scale,dx){
    // Collision rectangles for presentation only. The supplied nodes and
    // edges remain unchanged. A cubic curve lies within its control hull.
    const rect=points=>({
      left:dx+Math.min(...points.map(p=>p[0]))*scale,
      right:dx+Math.max(...points.map(p=>p[0]))*scale,
      top:Math.min(...points.map(p=>p[1]))*scale,
      bottom:Math.max(...points.map(p=>p[1]))*scale
    });
    const half=geometry.cardWidth/2;
    const boxes=Array.from(geometry.positions.values(),p=>rect([
      [p.x-half,p.y],[p.x+half,p.y+geometry.cardHeight]
    ]));
    for(const edge of graph.edges){
      if(edge.medium!=="lan"&&edge.medium!=="wlan")continue;
      let x=0,y=0;
      // The base path contains absolute M/L/C/V/H commands. Extensions
      // to the illustrated platform rims are inside the node rectangles.
      for(const match of this._mapCardPath(edge,geometry).matchAll(/([MLCVH])\s*([^MLCVH]*)/g)){
        const v=match[2].trim().split(/[\s,]+/).map(Number);
        if(!v.every(Number.isFinite))continue;
        if(match[1]==="M"){[x,y]=v;continue;}
        const points=[[x,y]];
        if(match[1]==="L"){[x,y]=v;}
        else if(match[1]==="V"){y=v[0];}
        else if(match[1]==="H"){x=v[0];}
        else if(match[1]==="C"){points.push([v[0],v[1]],[v[2],v[3]]);x=v[4];y=v[5];}
        points.push([x,y]);
        boxes.push(rect(points));
      }
    }
    return boxes;
  }
  _placeHolographicPanels(root){
    const frame=root?.querySelector?.(".fnc-map-frame");
    if(!frame)return;
    const graph=this._mapGraph(this._view());
    if(!graph||this._selectedComponent)return;
    const width=frame.clientWidth,height=frame.clientHeight;
    if(!width||!height)return;
    const panels=Array.from(frame.querySelectorAll("[data-holo-panel]"));
    const disclosures=Array.from(frame.querySelectorAll(".fnc-holo-disclosure"));
    const wasCompact=frame.classList.contains("fnc-holo-compact");
    const expanded=new Set(wasCompact?disclosures.filter(d=>d.open).map(d=>d.dataset.holoKey):[]);
    const gap=12;
    // Measure the intended overlay layout, not the stretched normal-flow panels.
    // The frame retains its allocated size in either mode.
    frame.classList.remove("fnc-holo-compact");
    frame.classList.add("fnc-holo-overlays");
    for(const d of disclosures)d.open=true;
    const viewport=frame.querySelector(".fnc-map-scroll");
    const w=viewport?.clientWidth||width,h=viewport?.clientHeight||height;
    const geometry=this._graphGeometry(graph,w,h,1);
    const scale=this._mapAutoFit?this._autoFitScale(geometry,w,h):(this._mapZoom||1);
    const drawingWidth=geometry.width*scale,drawingHeight=geometry.height*scale;
    const dx=Math.max(0,(w-drawingWidth)/2);
    const boxes=Array.from(geometry.positions.values());
    const rowBounds=(ids)=>{
      const row=ids.map(id=>geometry.positions.get(id)).filter(Boolean);
      if(!row.length)return null;
      return {left:Math.min(...row.map(p=>dx+(p.x-geometry.cardWidth/2)*scale)),
        right:Math.max(...row.map(p=>dx+(p.x+geometry.cardWidth/2)*scale)),
        top:Math.min(...row.map(p=>p.y*scale)),
        bottom:Math.max(...row.map(p=>(p.y+geometry.cardHeight)*scale))};
    };
    const upper=rowBounds(graph.rows[0]||[]),lower=rowBounds(graph.rows[graph.rows.length-1]||[]);
    const obstacles=this._standaloneMap?this._embeddedMapObstacles(graph,geometry,scale,dx):null;
    const occupied=[];
    const safe=drawingWidth<=w+.5&&drawingHeight<=h+.5&&upper&&lower&&panels.every(panel=>{
      const key=panel.dataset.holoPanel;
      const top=key==="holo_legend"||key==="holo_status";
      const left=key==="holo_legend"||key==="holo_summary";
      const c=top?upper:lower;
      const pw=panel.offsetWidth,ph=panel.offsetHeight;
      if(!pw||!ph)return false;
      const x=left?gap:w-gap-pw,y=top?gap:h-gap-ph;
      if(x<gap||y<gap||x+pw>w-gap+.5||y+ph>h-gap+.5)return false;
      if(occupied.some(b=>x<b.x+b.w+gap&&x+pw+gap>b.x&&y<b.y+b.h+gap&&y+ph+gap>b.y))return false;
      occupied.push({x,y,w:pw,h:ph});
      // Embedded cards may have relatively short first/last rows despite
      // ample clear corners. Check every node and routed link instead of
      // requiring the panel to fit strictly within the row's vertical span.
      if(obstacles)return obstacles.every(b=>x+pw+gap<=b.left||x-gap>=b.right||y+ph+gap<=b.top||y-gap>=b.bottom);
      // Preserve the established modal layout behavior.
      if(top?y+ph>c.bottom:y<c.top)return false;
      if(left?x+pw+gap>c.left:x-gap<c.right)return false;
      return boxes.every(p=>x+pw+gap<=dx+(p.x-geometry.cardWidth/2)*scale||x-gap>=dx+(p.x+geometry.cardWidth/2)*scale||y+ph<=p.y*scale||y>= (p.y+geometry.cardHeight)*scale);
    });
    frame.classList.toggle("fnc-holo-overlays",Boolean(safe));
    frame.classList.toggle("fnc-holo-compact",!safe);
    if(!safe){
      // Popups are bounded by the map itself, not the browser viewport.
      frame.style?.setProperty("--fnc-holo-popup-width",Math.max(1,width-16)+"px");
      frame.style?.setProperty("--fnc-holo-popup-height",Math.max(1,height-100)+"px");
      // A transition from full overlays always starts with closed controls.
      // Subsequent refits preserve the explicitly opened compact panel.
      for(const d of disclosures)d.open=expanded.has(d.dataset.holoKey);
    }
  }
  _fitMap(root){
    this._placeHolographicPanels(root);
    const viewport=root?.querySelector?.(".fnc-map-scroll");
    const stage=viewport?.querySelector?.(".fnc-map-stage");
    const canvas=stage?.querySelector?.(".fnc-map-canvas");
    if(!canvas||!viewport.clientWidth||!viewport.clientHeight)return;
    const graph=this._mapGraph(this._view());
    if(!graph)return;
    const geometry=this._graphGeometry(graph,viewport.clientWidth,viewport.clientHeight,1);
    if(this._mapAutoFit)this._mapZoom=this._autoFitScale(geometry,viewport.clientWidth,viewport.clientHeight);
    const zoom=this._mapZoom||1;
    if(graph.full)viewport._fniFullGeometry=geometry;
    // Scale the entire drawing uniformly, including labels, padding, icons
    // and strokes. The clipped stage owns the actual scrollable dimensions.
    stage.style.width=geometry.width*zoom+"px";
    stage.style.height=geometry.height*zoom+"px";
    canvas.style.width=geometry.width+"px";
    canvas.style.height=geometry.height+"px";
    canvas.style.transform="scale("+zoom+")";
    const svg=canvas.querySelector("svg");
    svg?.setAttribute("viewBox","0 0 "+geometry.width+" "+geometry.height);
    for(const node of canvas.querySelectorAll("[data-map-node]")){
      const p=geometry.positions.get(node.dataset.mapNode);
      if(!p)continue;
      Object.assign(node.style,{left:(p.x-(p.width??geometry.cardWidth)/2)+"px",top:p.y+"px",
        width:(p.width??geometry.cardWidth)+"px",height:(p.height??geometry.cardHeight)+"px",fontSize:(p.fontSize??geometry.fontSize)+"px"});
    }
    for(const node of canvas.querySelectorAll("[data-dns-node]")){
      const p=geometry.positions.get("dns-service:"+node.dataset.dnsNode);
      if(!p)continue;
      Object.assign(node.style,{left:(p.x-(p.width??geometry.cardWidth)/2)+"px",top:p.y+"px",
        width:(p.width??geometry.cardWidth)+"px",height:(p.height??geometry.cardHeight)+"px",fontSize:(p.fontSize??geometry.fontSize)+"px"});
    }
    if(this.config?.map_layout==="holographic")geometry.platformAnchors=this._measurePlatformAnchors(canvas,zoom);
    for(const path of canvas.querySelectorAll("[data-edge-index]")){
      const edge=graph.edges[Number(path.dataset.edgeIndex)];
      if(edge){const next=this._mapPath(edge,geometry);if(path.getAttribute?.("d")!==next)path.setAttribute("d",next);}
    }
    if(graph.full){
      const merged=this._mergedFullMapPaths(graph,geometry);
      for(const path of canvas.querySelectorAll("[data-full-merged]")){
        const next=merged[path.dataset.fullMerged];
        if(next!==undefined&&path.getAttribute?.("d")!==next)path.setAttribute("d",next);
      }
    }
    if(this.config?.map_layout==="holographic"){
      for(const halo of canvas.querySelectorAll("[data-halo-edge]")){
        const edge=graph.edges[Number(halo.dataset.haloEdge)];
        if(edge){const next=this._mapPath(edge,geometry);if(halo.getAttribute?.("d")!==next)halo.setAttribute("d",next);}
      }
      if(this._selectedComponent){
        const merged=this._mergedHolographicPaths(graph,geometry);
        for(const path of canvas.querySelectorAll("[data-holo-merged]")){
          const next=merged[path.dataset.holoMerged];
          if(next!==undefined&&path.getAttribute?.("d")!==next)path.setAttribute("d",next);
        }
      }
      if(!graph.full&&this.config?.animate_connections!==false)this._prepareMapMotion(canvas);
    }
    const label=root.querySelector("[data-zoom-label]");
    if(label)label.textContent=Math.round((this._mapZoom||1)*100)+" %";
    const minus=root.querySelector('[data-map-zoom="out"]');
    const plus=root.querySelector('[data-map-zoom="in"]');
    if(minus)minus.disabled=zoom<=(graph.full?this._fullMinZoom(viewport,geometry):.5);
    if(plus)plus.disabled=zoom>=(graph.full?3:2);
    const fit=root.querySelector('[data-map-zoom="fit"]');
    if(fit)fit.setAttribute("aria-pressed",String(Boolean(this._mapAutoFit)));
    if(this._mapAutoFit){viewport.scrollLeft=0;viewport.scrollTop=0;}
    if(graph.full)this._updateFullMinimap(root,viewport);
  }
  _prepareMapMotion(canvas){
    // Read SVG geometry once per changed path, never during an animation frame.
    const paths=new Map(Array.from(canvas.querySelectorAll("[data-edge-index]"),p=>[String(p.dataset.edgeIndex),p]));
    for(const pulse of canvas.querySelectorAll("[data-motion-edge]")){
      const path=paths.get(String(pulse.dataset.motionEdge));
      if(!path?.getTotalLength||!path?.getPointAtLength||!pulse.animate)continue;
      const shape=path.getAttribute("d");
      if(!shape||pulse.dataset.motionPath===shape)continue;
      pulse._fniMotion?.cancel();
      let length;
      try{length=path.getTotalLength();}catch(e){continue;}
      if(!Number.isFinite(length)||length<=0)continue;
      const frames=[];
      // 120 discrete positions per four seconds, no timer or frame loop.
      for(let i=0;i<=120;i++){
        const point=path.getPointAtLength(length*i/120);
        frames.push({offset:i/120,transform:"translate3d("+point.x.toFixed(2)+"px,"+point.y.toFixed(2)+"px,0)",easing:"steps(1,end)"});
      }
      pulse._fniMotion=pulse.animate(frames,{duration:4000,iterations:Infinity,delay:-Number(pulse.dataset.motionEdge)*190});
      pulse.dataset.motionPath=shape;
      pulse.style.visibility="visible";
    }
    this._mapMotionCanvas=canvas;
    if(!this._mapMotionVisibility){
      this._mapMotionVisibility=()=>{
        const hidden=this.ownerDocument?.hidden||this.ownerDocument?.defaultView?.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
        for(const pulse of this._mapMotionCanvas?.querySelectorAll?.("[data-motion-edge]")||[]){
          if(hidden)pulse._fniMotion?.pause();else pulse._fniMotion?.play();
        }
      };
      this.ownerDocument?.addEventListener?.("visibilitychange",this._mapMotionVisibility);
      this._mapMotionPreference=this.ownerDocument?.defaultView?.matchMedia?.("(prefers-reduced-motion: reduce)");
      this._mapMotionPreference?.addEventListener?.("change",this._mapMotionVisibility);
    }
    this._mapMotionVisibility();
  }
  _stopMapMotion(){
    for(const pulse of this._mapMotionCanvas?.querySelectorAll?.("[data-motion-edge]")||[]){
      pulse._fniMotion?.cancel();
      pulse._fniMotion=null;
      delete pulse.dataset.motionPath;
      pulse.style.visibility="hidden";
    }
    this._mapMotionCanvas=null;
    this.ownerDocument?.removeEventListener?.("visibilitychange",this._mapMotionVisibility);
    this._mapMotionPreference?.removeEventListener?.("change",this._mapMotionVisibility);
    this._mapMotionPreference=null;
    this._mapMotionVisibility=null;
  }
  _stopMapResize(){
    this._stopMapMotion();
    this._mapResizeObserver?.disconnect();
    this._mapResizeObserver=null;
    this._mapResizeTarget=null;
  }
  _observeMap(root){
    const viewport=root?.querySelector?.(".fnc-map-scroll");
    if(this._mapResizeTarget!==viewport){
      this._stopMapResize();
      if(viewport&&typeof ResizeObserver!=="undefined"){
        this._mapResizeObserver=new ResizeObserver(()=>this._fitMap(root));
        this._mapResizeObserver.observe(viewport);
        this._mapResizeTarget=viewport;
      }
    }
    this._fitMap(root);
  }
  _changeMapZoom(action,root){
    const viewport=root?.querySelector?.(".fnc-map-scroll");
    if(viewport?._fniFullGeometry&&action!=="fit"){
      const bounds=viewport.getBoundingClientRect();
      this._zoomFullMap(root,(this._mapZoom||1)*(action==="in"?1.25:.8),
        bounds.left+viewport.clientWidth/2,bounds.top+viewport.clientHeight/2);
      return;
    }
    const current=this._mapZoom||1;
    this._mapAutoFit=action==="fit";
    if(this._mapAutoFit)this._mapZoom=1;
    else this._mapZoom=Math.max(.5,Math.min(2,Math.round((current+(action==="in"?.25:-.25))*100)/100));
    this._fitMap(root);
  }
  _fullMinZoom(viewport,geometry){
    return Math.min(.06,this._autoFitScale(geometry,viewport.clientWidth,viewport.clientHeight));
  }
  _zoomFullMap(root,requested,x,y,targetX=x,targetY=y){
    const viewport=root.querySelector(".fnc-map-scroll");
    const geometry=viewport?._fniFullGeometry;
    const stage=viewport?.querySelector(".fnc-map-stage");
    const canvas=stage?.querySelector(".fnc-map-canvas");
    if(!geometry||!canvas||!Number.isFinite(requested)||!viewport.clientWidth||!viewport.clientHeight)return;
    const old=this._mapZoom||1,zoom=Math.max(this._fullMinZoom(viewport,geometry),Math.min(3,requested));
    const before=stage.getBoundingClientRect();
    const worldX=(x-before.left)/old,worldY=(y-before.top)/old;
    this._mapAutoFit=false;this._mapZoom=zoom;
    // Transform only. No path measurements, DOM rebuild or topology work
    // during wheel and pinch events.
    stage.style.width=geometry.width*zoom+"px";
    stage.style.height=geometry.height*zoom+"px";
    canvas.style.transform="scale("+zoom+")";
    const after=stage.getBoundingClientRect();
    viewport.scrollLeft+=after.left+worldX*zoom-targetX;
    viewport.scrollTop+=after.top+worldY*zoom-targetY;
    if(root.querySelector("[data-zoom-label]"))root.querySelector("[data-zoom-label]").textContent=Math.round(zoom*100)+" %";
    const minus=root.querySelector('[data-map-zoom="out"]'),plus=root.querySelector('[data-map-zoom="in"]');
    if(minus)minus.disabled=zoom<=this._fullMinZoom(viewport,geometry);
    if(plus)plus.disabled=zoom>=3;
    root.querySelector('[data-map-zoom="fit"]')?.setAttribute("aria-pressed","false");
    this._updateFullMinimap(root,viewport);
  }
  _updateFullMinimap(root,viewport){
    const geometry=viewport?._fniFullGeometry,mini=root.querySelector("[data-map-minimap]");
    const stage=viewport?.querySelector(".fnc-map-stage");
    if(!geometry||!mini||!stage||!viewport.getBoundingClientRect)return;
    const z=this._mapZoom||1,bounds=viewport.getBoundingClientRect(),drawing=stage.getBoundingClientRect();
    const x=Math.max(0,(bounds.left-drawing.left)/z),y=Math.max(0,(bounds.top-drawing.top)/z);
    const w=Math.min(geometry.width-x,viewport.clientWidth/z-(Math.max(0,drawing.left-bounds.left)/z));
    const h=Math.min(geometry.height-y,viewport.clientHeight/z-(Math.max(0,drawing.top-bounds.top)/z));
    const windowRect=mini.querySelector?.("[data-minimap-window]");
    if(windowRect)for(const [key,value] of Object.entries({x,y,width:Math.max(0,w),height:Math.max(0,h)}))
      windowRect.setAttribute(key,String(value));
  }
  _fullMapSearchMatches(view){
    const query=(this._mapSearch||"").trim().toLowerCase();
    if(!query)return [];
    return (this._mapGraph(view)?.nodes||[]).filter(n=>
      [n.name,n.ip_address,n.mac,n.dns_name].some(value=>
        String(value??"").toLowerCase().includes(query)));
  }
  _fullMapSearchOptions(view){
    const matches=this._fullMapSearchMatches(view);
    return '<option value="">'+this._esc(this._t(this._mapSearch?.trim()&&!matches.length?"no_devices":"search_results"))+'</option>'+
      matches.map(n=>'<option value="'+this._esc(n.id)+'">'+
        this._esc(n.name+(n.ip_address?" · "+n.ip_address:""))+'</option>').join("");
  }
  _centerFullMapNode(root,id){
    const viewport=root.querySelector(".fnc-map-scroll"),geometry=viewport?._fniFullGeometry;
    const stage=viewport?.querySelector(".fnc-map-stage"),position=geometry?.positions.get(id);
    if(!position||!stage)return;
    const old=this._mapZoom||1,bounds=viewport.getBoundingClientRect(),drawing=stage.getBoundingClientRect();
    this._zoomFullMap(root,Math.max(old,1),drawing.left+position.x*old,
      drawing.top+(position.y+(position.height??geometry.cardHeight)/2)*old,bounds.left+viewport.clientWidth/2,
      bounds.top+viewport.clientHeight/2);
    for(const node of viewport.querySelectorAll("[data-map-node]")){
      node.classList.toggle("fnc-map-found",node.dataset.mapNode===id);
      if(node.dataset.mapNode===id)node.focus?.({preventScroll:true});
    }
  }
  _bindFullMapSearch(root){
    const search=root.querySelector("[data-full-map-search]"),results=root.querySelector("[data-full-map-results]");
    if(!search||!results)return;
    search.addEventListener("input",()=>{
      this._mapSearch=search.value;results.innerHTML=this._fullMapSearchOptions(this._view());
    });
    search.addEventListener("keydown",event=>{
      if(event.key!=="Enter")return;
      event.preventDefault();
      const first=this._fullMapSearchMatches(this._view())[0];
      if(first)this._centerFullMapNode(root,first.id);
    });
    results.addEventListener("change",()=>{if(results.value)this._centerFullMapNode(root,results.value);});
  }
  _bindMapFullscreen(root){
    const button=root.querySelector("[data-map-fullscreen]");
    if(!button)return;
    const update=()=>{
      const active=this.ownerDocument?.fullscreenElement===root;
      root.querySelector("[data-map-fullscreen]")?.setAttribute("aria-pressed",String(active));
    };
    if(!root._fniFullscreenBound){
      root._fniFullscreenBound=true;root.addEventListener("fullscreenchange",update);
    }
    button.addEventListener("click",async()=>{
      const feedback=root.querySelector("[data-fullscreen-feedback]");
      try{
        if(this.ownerDocument.fullscreenElement===root)await this.ownerDocument.exitFullscreen();
        else await root.requestFullscreen();
        if(feedback)feedback.textContent="";
      }catch(_){if(feedback)feedback.textContent=this._t("map_fullscreen_unavailable");}
      update();
    });
    update();
  }
  _selectMapScope(scope){
    if(scope!=="all"&&scope!=="infrastructure")return;
    if(scope==="all"&&!this._view().fullView)return;
    if(this._mapScope===scope)return;
    this._mapScope=scope;
    this._selectedComponent=null;this._selectedDevice=null;this._selectedDns=null;
    this._deviceReturn=null;
    this._mapZoom=1;this._mapAutoFit=true;this._mapSearch="";
    const viewport=this._deviceMapRoot()?.querySelector(".fnc-map-scroll");
    if(viewport){viewport.scrollLeft=0;viewport.scrollTop=0;}
    this._renderDeviceMap();
  }
  _bindFullMapGestures(root){
    const viewport=root.querySelector(".fnc-full-map-scroll");
    if(!viewport||viewport._fniGesturesBound)return;
    viewport._fniGesturesBound=true;
    const pointers=new Map();
    let dragging=false,blockClick=false;
    const point=e=>({x:e.clientX,y:e.clientY});
    const pair=()=>{
      const [a,b]=Array.from(pointers.values());
      return b?{x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.hypot(a.x-b.x,a.y-b.y)}:null;
    };
    const finish=e=>{
      if(e.type==="lostpointercapture"&&e.target!==viewport)return;
      if(!pointers.delete(e.pointerId))return;
      if(pointers.size)return;
      if(dragging)blockClick=true;
      dragging=false;viewport._fniDragging=false;
      viewport.classList.remove("fnc-map-dragging");
      if(this._deferredMapRender){
        this._deferredMapRender=false;this._renderDeviceMap();
      }
    };
    viewport.addEventListener("scroll",()=>this._updateFullMinimap(root,viewport),{passive:true});
    viewport.addEventListener("wheel",e=>{
      if(!viewport._fniFullGeometry)return;
      const unit=e.deltaMode===1?16:e.deltaMode===2?viewport.clientHeight:1;
      const dx=e.deltaX*unit,dy=e.deltaY*unit;
      // Browsers expose pinch-to-zoom as ctrl+wheel. Discrete mouse-wheel
      // steps zoom; smooth two-axis/trackpad scrolling pans.
      const stepped=e.deltaMode!==0||(Math.abs(dy)>=50&&!dx&&Number.isInteger(dy));
      e.preventDefault();
      if(e.ctrlKey||stepped&&!e.shiftKey){
        this._zoomFullMap(root,(this._mapZoom||1)*Math.exp(-Math.max(-240,Math.min(240,dy))*.0025),e.clientX,e.clientY);
      }else{
        this._mapAutoFit=false;
        viewport.scrollLeft+=e.shiftKey&&!dx?dy:dx;
        viewport.scrollTop+=e.shiftKey&&!dx?0:dy;
        root.querySelector('[data-map-zoom="fit"]')?.setAttribute("aria-pressed","false");
      }
    },{passive:false});
    viewport.addEventListener("pointerdown",e=>{
      if(!pointers.size)blockClick=false;
      if(e.pointerType==="mouse"&&(e.button!==0||e.target.closest?.("button")))return;
      if(pointers.size>=2)return;
      if(!pointers.size){blockClick=false;dragging=false;}
      pointers.set(e.pointerId,{...point(e),startX:e.clientX,startY:e.clientY});
      if(e.pointerType==="mouse")viewport.setPointerCapture?.(e.pointerId);
      if(pointers.size===2){
        dragging=true;blockClick=true;viewport._fniDragging=true;
        for(const id of pointers.keys())try{viewport.setPointerCapture?.(id);}catch(_){}
      }
    });
    viewport.addEventListener("pointermove",e=>{
      const previous=pointers.get(e.pointerId);
      if(!previous)return;
      const oldPair=pair(),next=point(e);
      pointers.set(e.pointerId,{...previous,...next});
      const newPair=pair();
      if(!dragging&&Math.hypot(next.x-previous.startX,next.y-previous.startY)<5)return;
      if(!dragging){
        dragging=true;viewport._fniDragging=true;blockClick=true;
        try{viewport.setPointerCapture?.(e.pointerId);}catch(_){}
      }
      viewport.classList.add("fnc-map-dragging");
      e.preventDefault();
      if(oldPair&&newPair&&oldPair.d>0&&newPair.d>0){
        this._zoomFullMap(root,(this._mapZoom||1)*newPair.d/oldPair.d,
          oldPair.x,oldPair.y,newPair.x,newPair.y);
      }else{
        this._mapAutoFit=false;
        viewport.scrollLeft+=previous.x-next.x;
        viewport.scrollTop+=previous.y-next.y;
        root.querySelector('[data-map-zoom="fit"]')?.setAttribute("aria-pressed","false");
      }
    });
    viewport.addEventListener("pointerup",finish);
    viewport.addEventListener("pointercancel",finish);
    viewport.addEventListener("lostpointercapture",finish);
    viewport.addEventListener("click",e=>{
      if(blockClick&&e.detail!==0){e.preventDefault();e.stopImmediatePropagation();}
      blockClick=false;
    },true);
  }
  _deviceInfoHtml(view){
    const esc=v=>this._esc(v),t=(k,p)=>this._t(k,p);
    const n=view.nodes.find(node=>node.id===this._selectedDevice);
    const back=this._mapDirectDevice?"":'<div class="fnc-map-tools"><button type="button" class="fnc-map-back" data-device-back>'+esc(t("back_map"))+'</button><h3>'+esc(t("details"))+'</h3></div>';
    if(!n)return '<div class="fnc-map-page">'+back+'<p>'+esc(t("missing_device"))+'</p></div>';
    const valid=v=>v!==null&&v!==undefined&&v!==""&&!["unknown","unbekannt","unavailable"].includes(String(v).toLowerCase());
    const value=(v,unit)=>esc(this._metricValue(v,unit))+(unit?' '+esc(unit):'');
    const row=(label,v,unit)=>valid(v)?'<div class="fnc-info-row"><dt>'+esc(label)+'</dt><dd>'+value(v,unit)+'</dd></div>':"";
    const diagnostic=[];
    const note=(label,v)=>{if(valid(v))diagnostic.push(row(label,v));};
    const metrics=n.connection_metrics||{};
    const metric=(label,key)=>{
      const m=metrics[key];
      return m?row(label,m.value,m.unit):"";
    };
    const metricTile=(label,key)=>{
      const m=metrics[key];
      return m&&valid(m.value)?'<div class="fnc-info-metric"><dt>'+esc(label)+'</dt><dd>'+value(m.value,m.unit)+'</dd></div>':"";
    };
    const section=(title,body)=>body?'<section class="fnc-info-section"><h3>'+esc(title)+'</h3><dl>'+body+'</dl></section>':"";
    const status=n.online===true?t("online"):n.online===false?t("offline"):null;
    const statusHtml=status?'<span class="fnc-info-status '+(n.online===true?'online':'offline')+'"><span aria-hidden="true"></span>'+status+'</span>':"";
    const dns=String(n.dns_name||"").trim().toLowerCase();
    const name=String(n.name||"").trim().toLowerCase();
    const basic=row(t("ip"),n.ip_address)+row(t("mac"),n.mac)+(dns!==name?row(t("dns"),n.dns_name):"");
    const identity=row(t("manufacturer"),n.device_manufacturer)+row(t("model"),n.device_model)+row(t("model_id"),n.device_model_id)+row(t("hardware"),n.device_hardware_version)+row(t("firmware"),n.device_software_version)+row(t("mac_vendor"),n.mac_vendor);
    const peer=n.peer;
    const connection=row(t("connection_type"),({lan:t("lan"),wlan:t("wlan")})[n.connection_type])+row(t("peer"),peer?.name)+row(t("peer_mac"),peer?.mac);
    // The backend owns identity provenance; the card only labels and renders it.
    const identityFields=[["manufacturer","device_manufacturer"],["model","device_model"],["model_id","device_model_id"],["hardware","device_hardware_version"],["firmware","device_software_version"],["mac_vendor","mac_vendor"]];
    for(const [label,field] of identityFields){
      if(valid(n[field]))note(t("source",{label:t(label)}),n.identity_sources?.[field]);
    }
    note(t("source",{label:t("status")}),n.status_source);
    note(t("evidence",{label:t("peer_short")}),peer?.evidence);
    const sources=(label,key)=>{
      const m=metrics[key];
      if(!m||!valid(m.value))return;
      note(t("source",{label}),m.speed_source||m.source||m.evidence);
      if(m.source_field&&m.source==="tr064")note(t("raw_field",{label}),m.source_field);
      if(m.speed_source&&m.evidence)note(t("evidence",{label}),m.evidence);
      note(t("scope",{label}),m.measurement_scope);
    };
    let radio="",lan="";
    if(n.connection_type==="wlan"){
      const fields=[[t("band"),"band"],[t("channel"),"channel"],[t("channel_width"),"channel_width"],[t("signal"),"signal_strength"],[t("rx_rate"),"rx_rate"],[t("tx_rate"),"tx_rate"]];
      fields.forEach(([label,key])=>sources(label,key));
      const signal=metrics.signal_strength;
      const signalHtml=signal&&valid(signal.value)?'<div class="fnc-info-signal"><div><dt>'+esc(t("signal"))+'</dt><dd>'+value(signal.value,signal.unit)+'</dd></div>'+this._signalIcon(n)+'</div>':"";
      const rates=metricTile(t("rx"),"rx_rate")+metricTile(t("tx"),"tx_rate");
      radio=signalHtml+metric(t("band"),"band")+metric(t("channel"),"channel")+metric(t("channel_width"),"channel_width")+(rates?'<div class="fnc-info-rates">'+rates+'</div>':"");
    }else if(n.connection_type==="lan"||metrics.switch_port||metrics.port_speed){
      const port=metrics.switch_port;
      const speed=metrics.port_speed;
      const portLabel=port?.direct_connection==="unconfirmed"?t("port_reachable"):t("port");
      const speedLabel=speed?.direct_connection==="unconfirmed"?t("speed_reachable"):t("speed");
      if(port&&valid(port.value)){
        // Format the reported interface name only; no port number is inferred.
        const display=String(port.value).replace(/^gigabitEthernet\s*/i,"Gigabit Ethernet ");
        lan+=row(portLabel,display,port.unit);
        note(t("original_port"),port.value);
      }
      lan+=metricTile(speedLabel,"port_speed");
      lan+=metric(t("avm_lan_port"),"avm_lan_port");
      lan+=metricTile(t("avm_lan_speed"),"avm_lan_speed");
      sources(t("avm_lan_port"),"avm_lan_port");
      sources(t("avm_lan_speed"),"avm_lan_speed");
      sources(t("port"),"switch_port");
      sources(t("port_speed"),"port_speed");
    }
    const diagnosis=diagnostic.length?'<details class="fnc-info-section fnc-info-diagnostics" data-info-diagnostics'+(this._infoDiagnosticsOpen?' open':'')+'><summary>'+esc(t("diagnostics"))+'</summary><dl>'+diagnostic.join("")+'</dl></details>':"";
    return '<div class="fnc-map-page fnc-device-info">'+back+'<div class="fnc-info-body"><div class="fnc-info-title"><h2>'+esc(n.name)+'</h2>'+statusHtml+'</div><div class="fnc-info-grid">'+section(t("network"),basic)+section(t("identity"),identity)+section(t("connection"),connection)+section(t("wlan"),radio)+section(t("lan"),lan)+'</div>'+diagnosis+'</div></div>';
  }
  _mapIconKind(node){
    // Backward compatibility: old snapshots contain only infrastructure kind.
    const icon=node.map_icon;
    if(typeof icon==="string")return Object.hasOwn(MAP_DEVICE_ICONS,icon)||Object.hasOwn(MAP_INFRASTRUCTURE_ICONS,icon)?icon:"unknown";
    return Object.hasOwn(MAP_INFRASTRUCTURE_ICONS,node.kind)?node.kind:"unknown";
  }
  _mapDeviceIconBody(kind){
    const paths=Object.hasOwn(MAP_DEVICE_ICONS,kind)?MAP_DEVICE_ICONS[kind]:MAP_DEVICE_ICONS.unknown;
    return '<g stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'+paths+'</g>';
  }
  _classicMapIcon(kind){
    if(Object.hasOwn(MAP_INFRASTRUCTURE_ICONS,kind))return MAP_INFRASTRUCTURE_ICONS[kind];
    return '<svg class="fnc-classic-device-icon" width="26" height="24" viewBox="0 0 80 64" aria-hidden="true" focusable="false">'+this._mapDeviceIconBody(kind)+'</svg>';
  }
  _holographicIcon(kind){
    // Illustrative category symbols, not model-specific hardware or live LEDs.
    const platform='<ellipse cx="80" cy="79" rx="76" ry="15" fill="#082336" stroke="#226b8b"/><ellipse data-holo-rim="" cx="80" cy="75" rx="73" ry="14" fill="#0b293e" stroke="currentColor" stroke-width="1.5"/><ellipse cx="80" cy="75" rx="54" ry="10" fill="none" stroke="currentColor" opacity=".55"/><ellipse cx="80" cy="75" rx="41" ry="7" fill="#159fc322" stroke="#269cb766"/><circle cx="80" cy="89" r="2" fill="currentColor"/>';
    const router='<path d="M37 44L108 35 133 50 61 61Z" fill="#b9dbe5" stroke="#effcff"/><path d="M37 44L61 61 61 70 37 53Z" fill="#55798d"/><path d="M61 61L133 50 133 59 61 70Z" fill="#234c62" stroke="#6ca5bf"/><path d="M43 40L42 18M113 36L113 12" stroke="#97c9dc" stroke-width="4" stroke-linecap="round"/><path d="M51 46L112 39" stroke="#24718e" stroke-width="3"/><path d="M68 63L75 62 M81 61L88 60 M94 59L101 58" stroke="#7ee8fc" stroke-width="1.5"/>';
    const switchBody='<path d="M26 39L112 29 139 43 53 54Z" fill="#4a718b" stroke="#8bd3f4"/><path d="M26 39L53 54 53 68 26 53Z" fill="#132f46" stroke="#5d9bb8"/><path d="M53 54L139 43 139 57 53 68Z" fill="#102331" stroke="#84bfd6"/>'+Array.from({length:8},(_,i)=>'<path d="M'+(59+i*9)+' '+(55-i*1.15)+' l6 -.8 v7 l-6 .8z" fill="#08101a" stroke="#88aaba" stroke-width=".8"/>').join("");
    const radio='<path d="M60 25L83 18 98 28 98 65 75 73 60 63Z" fill="#7294a6" stroke="#c6edf5"/><path d="M60 25L75 35 98 28 83 18Z" fill="#ddf3f5"/><path d="M75 35L98 28 98 65 75 73Z" fill="#294a60"/><path d="M60 25L75 35 75 73 60 63Z" fill="#a2c2d0"/><path d="M81 42L92 39M81 47L92 44" stroke="#739aa9"/><circle cx="87" cy="58" r="1.5" fill="currentColor"/>';
    const waves='<g fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" opacity=".8"><path d="M61 12Q80 -3 99 12"/><path d="M67 17Q80 7 93 17"/><path d="M74 22Q80 17 86 22"/></g>';
    const body=kind==="router"?router:kind==="switch"?switchBody:kind==="repeater"||kind==="access_point"?radio+waves:'<g transform="translate(40 10)">'+this._mapDeviceIconBody(kind)+'</g>';
    // Layered translucent outlines provide a static halo without SVG/CSS filters.
    const halo=this.config?.holographic_glow!==false?'<g class="fnc-holo-halo" fill="none" stroke="currentColor" pointer-events="none"><ellipse cx="80" cy="75" rx="76" ry="17" stroke-width="9" opacity=".045"/><ellipse cx="80" cy="75" rx="75" ry="16" stroke-width="6" opacity=".10"/><ellipse cx="80" cy="75" rx="74" ry="15" stroke-width="3" opacity=".24"/><ellipse cx="80" cy="44" rx="48" ry="32" fill="currentColor" stroke="none" opacity=".035"/><ellipse cx="80" cy="44" rx="38" ry="26" fill="currentColor" stroke="none" opacity=".045"/></g>':"";
    return '<svg class="fnc-holo-icon" viewBox="0 0 160 96" aria-hidden="true" focusable="false">'+halo+platform+body+'</svg>';
  }
  _holographicPanels(view){
    const t=k=>this._esc(this._t(k)),esc=v=>this._esc(v);
    const enabled=k=>this.config?.[k]!==false;
    const panel=(name,body)=>'<details class="fnc-holo-disclosure" data-holo-key="'+name+'"><summary>'+t(name)+'</summary><section class="fnc-holo-panel" data-holo-panel="'+name+'"><h4>'+t(name)+'</h4>'+body+'</section></details>';
    const item=(icon,label)=>'<div class="fnc-holo-legend-item">'+icon+'<span>'+t(label)+'</span></div>';
    const legend=enabled("holographic_legend")?panel("holo_legend",
      '<div class="fnc-holo-legend">'+
      ["router","switch","repeater","access_point"].map(kind=>item(this._holographicIcon(kind),kind)).join("")+
      (view.dns?.items?.length?item(this._holographicIcon("server"),"dns_server"):"")+
      item('<i class="fnc-holo-line lan"></i>',"holo_lan")+
      item('<i class="fnc-holo-line wlan"></i>',"holo_wlan")+'</div>'):"";
    const stateRow=(label,state,value)=>'<div class="fnc-holo-state"><i class="'+state+'"></i><span>'+t(label)+'</span><strong>'+esc(value)+'</strong></div>';
    const reachability=(label,kinds)=>{
      const nodes=view.components.filter(n=>kinds.includes(n.kind));
      const online=nodes.filter(n=>n.online===true).length;
      const offline=nodes.filter(n=>n.online===false).length;
      const state=!nodes.length||online+offline<nodes.length?"unknown":offline===0?"ok":online===0?"offline":"warning";
      return stateRow(label,state,nodes.length?online+" / "+nodes.length:t("holo_unknown"));
    };
    const diagnostic=(label,key)=>{
      const row=view.networkStatus?.[key]||{};
      const states={success:"ok",failed:"offline",stale:"warning",partial:"warning",pending:"warning",not_configured:"unknown",unknown:"unknown",connected:"ok",disconnected:"offline"};
      const state=Object.hasOwn(states,row.state)?row.state:"unknown";
      const labelKey=state==="success"&&key==="avm"?"holo_current":"holo_"+state;
      const date=typeof row.last_success==="string"?new Date(row.last_success):null;
      const lines=[];
      if(date&&Number.isFinite(date.getTime()))lines.push(this._t("holo_last_success")+": "+date.toLocaleString(this.hass?.locale?.language||this.hass?.language||undefined));
      let value=this._t(labelKey);
      if(key==="snmp"&&Number.isInteger(row.total)&&row.total>0&&Number.isInteger(row.successful)&&row.successful>=0&&row.successful<=row.total){
        lines.push(value);
        value=row.successful+" / "+row.total;
        if(Array.isArray(row.targets))for(const target of row.targets){
          const status=Object.hasOwn(states,target.state)?target.state:"unknown";
          const reason=target.result==="no_response"?"holo_no_response":"holo_"+status;
          lines.push(String(target.name||"")+": "+this._t(reason));
        }
      }
      const tooltip=lines.length?' title="'+esc(lines.join("\n"))+'"':"";
      return '<div class="fnc-holo-state"'+tooltip+'><i class="'+states[state]+'"></i><span>'+t(label)+'</span><strong>'+esc(value)+'</strong></div>';
    };
    const health=enabled("holographic_status")?panel("holo_status",
      diagnostic("holo_internet","wan")+
      reachability("holo_router_reach",["router"])+
      reachability("holo_mesh_reach",["repeater","access_point"])+
      reachability("holo_switch_reach",["switch"])+
      diagnostic("holo_snmp","snmp")+
      diagnostic("holo_avm","avm")+
      '<small>'+t("holo_status_note")+'</small>'):"";
    const stats=view.stats||{};
    const value=k=>Number.isInteger(stats[k])&&stats[k]>=0?stats[k]:t("holo_unknown");
    const endDevices=Number.isInteger(stats.total)&&Number.isInteger(stats.components)&&stats.total>=stats.components&&stats.components>=0?stats.total-stats.components:t("holo_unknown");
    const summary=enabled("holographic_summary")?panel("holo_summary",
      '<div class="fnc-holo-summary">'+[["holo_components",value("components")],["holo_end_devices",endDevices],["online",value("online")],["offline",value("offline")]].map(([label,v])=>'<div><strong>'+esc(v)+'</strong><small>'+t(label)+'</small></div>').join("")+'</div>'):"";
    const rates=view.networkStatus?.traffic||{};
    const locale=this.hass?.locale?.language||this.hass?.language||undefined;
    const rate=value=>["success","partial"].includes(rates.state)&&typeof value==="number"&&Number.isFinite(value)&&value>=0?new Intl.NumberFormat(locale,{minimumFractionDigits:2,maximumFractionDigits:2}).format(value):"—";
    const measured=typeof rates.observed_at==="string"?new Date(rates.observed_at):null;
    const timeLabel=measured&&Number.isFinite(measured.getTime())?' title="'+esc(this._t("holo_last_success")+": "+measured.toLocaleString(locale))+'"':"";
    const traffic=enabled("holographic_traffic")?panel("holo_traffic",
      '<div class="fnc-holo-traffic"'+timeLabel+'><span>↓ RX <strong>'+esc(rate(rates.rx_mbps))+'</strong></span><span>↑ TX <strong>'+esc(rate(rates.tx_mbps))+'</strong></span></div><small>'+t("holo_traffic_note")+(rates.state==="stale"?" · "+t("holo_stale"):"")+'</small>'):"";
    return {top:legend||health?'<div class="fnc-holo-panels fnc-holo-top">'+legend+health+'</div>':"",
      bottom:summary||traffic?'<div class="fnc-holo-panels fnc-holo-bottom">'+summary+traffic+'</div>':""};
  }
  _dnsStatusLabel(row){
    return this._t(row.status==="success"?"dns_success":row.status==="failed"?"dns_failed":"holo_unknown");
  }
  _dnsRate(row){
    // Formatting only; the backend owns validity, measurement and status.
    return row.response_ms===null||row.response_ms===undefined?"—":
      new Intl.NumberFormat(this.hass?.locale?.language||this.hass?.language||undefined,
        {maximumFractionDigits:1}).format(row.response_ms)+" ms";
  }
  _dnsInfoHtml(view){
    const esc=v=>this._esc(v),t=k=>esc(this._t(k));
    const r=(view.dns?.items||[]).find(row=>row.id===this._selectedDns);
    const back='<div class="fnc-map-tools"><button type="button" class="fnc-map-back" data-dns-back>'+t("back_map")+'</button><h3>'+t(r?.local_resolver?"dns_local_resolver":"dns_server")+'</h3></div>';
    if(!r)return '<div class="fnc-map-page">'+back+'<p>'+t("missing_details")+'</p></div>';
    const row=(key,value)=>'<div class="fnc-info-row"><dt>'+t(key)+'</dt><dd>'+esc(value??"—")+'</dd></div>';
    const stamp=r.observed_at?new Date(r.observed_at).toLocaleString(this.hass?.locale?.language||this.hass?.language||undefined):"—";
    const source=(r.sources||[]).map(key=>this._t("dns_source_"+key)).join(" · ");
    return '<div class="fnc-map-page fnc-device-info">'+back+'<div class="fnc-info-body"><div class="fnc-info-title"><h2>'+esc(r.name)+'</h2></div><section class="fnc-info-section"><dl>'+
      row("status",this._dnsStatusLabel(r))+row("ip",r.address)+row("mac",r.mac)+row("dns_endpoint",r.id)+
      row("dns_latency",this._dnsRate(r))+row("dns_probe",r.probe_name||view.dns.probe_name)+row("dns_result",this._t("dns_result_"+r.result))+(r.rcode!=null?row("dns_rcode",r.rcode):"")+
      row("dns_source",source)+row("dns_observed",stamp)+'</dl><small>'+t("dns_scope")+'</small>'+(r.local_resolver?'<small>'+t("dns_local_scope")+'</small>':"")+'</section></div></div>';
  }
  _dnsMapNode(row,geometry,holographic){
    const esc=v=>this._esc(v),p=geometry.positions.get("dns-service:"+row.id);
    if(!p)return "";
    const cardWidth=p.width??geometry.cardWidth,cardHeight=p.height??geometry.cardHeight,fontSize=p.fontSize??geometry.fontSize;
    const state=({success:"online",failed:"offline",unknown:"unknown"})[row.status]||"unknown";
    const status=esc(this._dnsStatusLabel(row));
    const kind=this._t(row.local_resolver?"dns_local_resolver":"dns_server");
    const icon=holographic?this._holographicIcon("server"):this._classicMapIcon("server");
    return '<button type="button" class="fnc-map-node fnc-dns-node" data-dns-node="'+esc(row.id)+'" data-dns-state="'+state+'"'+
      (holographic?' data-holo-status="'+state+'"':"")+' title="'+esc(row.name+" · "+this._dnsStatusLabel(row))+'" aria-label="'+esc(row.name+" · "+kind)+
      '" style="left:'+(p.x-cardWidth/2)+'px;top:'+p.y+'px;width:'+cardWidth+'px;height:'+cardHeight+'px;font-size:'+fontSize+'px"><span class="fnc-map-icon">'+icon+
      '</span><span><strong>'+esc(row.name)+'</strong><small>'+esc(kind)+' · '+esc(row.address)+'</small><small>'+status+' · '+esc(this._dnsRate(row))+'</small></span><b>›</b></button>';
  }
  _mapHtml(view){
    if(this._selectedDns)return this._dnsInfoHtml(view);
    if(this._selectedDevice)return this._deviceInfoHtml(view);
    const esc=v=>this._esc(v),t=(k,p)=>esc(this._t(k,p)),{groupInfo}=view;
    const selected=view.components.find(n=>n.id===this._selectedComponent);
    const graph=this._mapGraph(view);
    const heading=selected?'<button type="button" class="fnc-map-back" data-map-back>'+t("back_overview")+'</button><h3>'+esc(selected.name)+' · '+t("assigned")+'</h3>':'<h3>'+t("topology_heading")+'</h3>';
    if(!graph)return '<div class="fnc-map-page"><div class="fnc-map-tools">'+heading+'</div><p>'+t("missing_details")+'</p></div>';
    const holographic=this.config?.map_layout==="holographic";
    const full=Boolean(graph.full);
    const geometry=this._graphGeometry(graph,900,450,1);
    const zoom=this._mapZoom||1;
    const {width:w,height:h,positions}=geometry;
    const node=n=>{
      const id=n.id,p=positions.get(id),g=groupInfo.get(id);
      if(!p)return "";
      const cardWidth=p.width??geometry.cardWidth,cardHeight=p.height??geometry.cardHeight,fontSize=p.fontSize??geometry.fontSize;
      const component=Boolean(g);
      const isSelected=selected?.id===id;
      const action=component&&!full?(isSelected?' data-device="'+esc(id)+'"':' data-component="'+esc(id)+'"'):' data-device="'+esc(id)+'"';
      const status=n.online===true?t("online"):n.online===false?t("offline"):'';
      const signal=component?'':this._signalIcon(n);
      const detail=component?'<small>'+t(g.device_count===1?"device_count":"devices_count",{count:g.device_count})+'</small>':((status||signal)?'<small class="fnc-map-device-status">'+(status?'<span>'+status+'</span>':'')+signal+'</small>':'');
      const displayName=component&&!isSelected?esc(n.name):esc(n.name).replace(/([.-])/g,"$1<wbr>");
       const iconKind=this._mapIconKind(n);
       const icon=holographic?this._holographicIcon(iconKind):this._classicMapIcon(iconKind);
       const state=holographic?' data-holo-status="'+(n.online===true?"online":n.online===false?"offline":"unknown")+'"':"";
      return '<button type="button" class="fnc-map-node '+esc(n.kind)+(isSelected?' fnc-map-selected':'')+'" data-map-node="'+esc(id)+'"'+action+state+' title="'+esc(n.name)+'" aria-label="'+esc(n.name)+'" style="left:'+(p.x-cardWidth/2)+'px;top:'+p.y+'px;width:'+cardWidth+'px;height:'+cardHeight+'px;font-size:'+fontSize+'px"><span class="fnc-map-icon">'+icon+'</span><span><strong>'+displayName+'</strong><small>'+esc(this._kindLabel(n))+(n.ip_address?' · '+esc(n.ip_address):"")+'</small>'+detail+'</span><b>›</b></button>';
    };
    const animateConnections=!full&&this.config?.animate_connections!==false;
    const mergedDetail=holographic&&Boolean(selected);
    const merged=mergedDetail?this._mergedHolographicPaths(graph,geometry):{};
    const mergedLines=Object.entries(merged).filter(([,path])=>path).map(([kind,path])=>{
      const shared=' data-holo-merged="'+kind+'" d="'+path+'" aria-hidden="true"/>';
      const halo=this.config?.holographic_glow!==false?'<path class="fnc-holo-edge-halo '+kind+'"'+shared+'<path class="fnc-holo-edge-halo inner '+kind+'"'+shared:"";
      return halo+'<path class="'+kind+'"'+shared;
    }).join("");
    const fullLines=full?Object.entries(this._mergedFullMapPaths(graph,geometry)).map(([key,d])=>{
      const [role,medium]=key.split(":");
      return '<path class="'+medium+'" data-full-merged="'+key+'" data-full-stroke="'+role+'" d="'+d+'" aria-hidden="true"/>';
    }).join(""):"";
    const line=(e,index)=>{
      const path=this._mapPath(e,geometry);
      if(!path)return "";
      // The backend owns both endpoints and the connection medium.
      // Evidence is retained in the tooltip; reported LAN is still LAN.
      if(!full&&holographic&&e.medium!=="lan"&&e.medium!=="wlan")return "";
      const kind=(holographic||full)?(e.medium==="lan"||e.medium==="wlan"?e.medium:"unknown"):(e.physical_link_confirmed?"confirmed":"reported");
      const base='<path class="'+kind+'" data-edge-index="'+index+'"'+(full?' data-full-edge-type="'+(geometry.tracks.has(e)?"infrastructure":"client")+'"':"")+' d="'+path+'"'+(mergedDetail?' data-holo-motion-source=""':'')+'><title>'+esc(e.evidence)+'</title></path>';
      const halo=holographic&&!full&&!mergedDetail&&this.config?.holographic_glow!==false?'<path class="fnc-holo-edge-halo '+kind+'" data-halo-edge="'+index+'" d="'+path+'" aria-hidden="true"/><path class="fnc-holo-edge-halo inner '+kind+'" data-halo-edge="'+index+'" d="'+path+'" aria-hidden="true"/>':"";
      return halo+base+(!holographic&&animateConnections?'<path class="fnc-map-pulse '+kind+'" data-edge-index="'+index+'" d="'+path+'" aria-hidden="true" style="animation-delay:'+(-(index*0.19)).toFixed(2)+'s"></path>':"");
    };
    const pulses=holographic&&animateConnections?graph.edges.map((e,index)=>{
      if(e.medium!=="lan"&&e.medium!=="wlan")return "";
      const path=this._mapPath(e,geometry);
      if(!path)return "";
      return '<span class="fnc-holo-motion '+e.medium+'" data-motion-edge="'+index+'" aria-hidden="true"></span>';
    }).join(""):"";
    const panels=holographic&&!selected&&!full?this._holographicPanels(view):{top:"",bottom:""};
    const scopes=!selected&&view.fullView?'<div class="fnc-map-scopes"><button type="button" data-map-scope="infrastructure" aria-pressed="'+!full+'">'+t("map_infrastructure")+'</button><button type="button" data-map-scope="all" aria-pressed="'+full+'">'+t("all")+'</button></div>':"";
    const offline=full?'<label class="fnc-map-offline"><input type="checkbox" data-map-offline'+(this._mapShowOffline!==false?' checked':'')+'>'+t("offline_devices")+'</label>':"";
    const search=full?'<div class="fnc-full-search"><input type="search" data-full-map-search aria-label="'+t("search")+'" placeholder="'+t("search")+'" value="'+esc(this._mapSearch||"")+'"><select data-full-map-results aria-label="'+t("search_results")+'">'+this._fullMapSearchOptions(view)+'</select></div>':"";
    const fullscreen=full&&this.ownerDocument?.fullscreenEnabled?'<button type="button" class="fnc-map-fullscreen" data-map-fullscreen aria-pressed="false">'+t("map_fullscreen")+'</button><span data-fullscreen-feedback role="status"></span>':"";
    const statuses=full?new Map(graph.nodes.map(n=>[n.id,n.online])):null;
    const mini=full?'<svg class="fnc-map-minimap" data-map-minimap role="img" aria-label="'+t("map_minimap")+'" viewBox="0 0 '+w+' '+h+'">'+
      Array.from(positions,([id,p])=>'<rect x="'+(p.x-p.width/2)+'" y="'+p.y+'" width="'+p.width+'" height="'+p.height+'" rx="6" fill="'+(statuses.get(id)===false?'#e98787':'#65cee6')+'"/>').join("")+
      '<rect data-minimap-window x="0" y="0" width="'+w+'" height="'+h+'" fill="#ffffff15" stroke="#fff" vector-effect="non-scaling-stroke" stroke-width="1.5"/></svg>':"";
    const legend=full?'<div class="fnc-full-legend"><span><i class="lan"></i>'+t("holo_lan")+'</span><span><i class="wlan"></i>'+t("holo_wlan")+'</span></div>':"";
    const controls=scopes+offline+search+fullscreen+mini+legend;
    const groupPanels=full?geometry.panels.map(b=>'<rect class="fnc-full-group-panel" data-medium="'+b.medium+'" x="'+b.x+'" y="'+b.y+'" width="'+b.width+'" height="'+b.height+'" rx="14" />').join("")+geometry.labels.map(b=>'<text class="fnc-full-section-label"'+(b.medium?' data-medium="'+b.medium+'"':"")+' x="'+b.x+'" y="'+b.y+'" text-anchor="'+(b.align||"middle")+'">'+t(b.key)+'</text>').join(""):"";
    const content='<div class="fnc-map-tools">'+heading+controls+'<div class="fnc-map-zoom"><button type="button" data-map-zoom="out" aria-label="'+t("zoom_out")+'">−</button><span data-zoom-label>'+Math.round((this._mapZoom||1)*100)+' %</span><button type="button" data-map-zoom="in" aria-label="'+t("zoom_in")+'">+</button><button type="button" data-map-zoom="fit" aria-pressed="'+Boolean(this._mapAutoFit)+'">'+t("fit")+'</button></div></div>'+(panels.top||panels.bottom?'<div class="fnc-map-frame">':'')+panels.top+'<div class="fnc-map-scroll'+(full?' fnc-full-map-scroll':'')+'" tabindex="0" aria-label="'+t("topology")+'"><div class="fnc-map-stage" style="width:'+(w*zoom)+'px;height:'+(h*zoom)+'px"><div class="fnc-map-canvas" style="width:'+w+'px;height:'+h+'px;transform:scale('+zoom+')"><svg viewBox="0 0 '+w+' '+h+'">'+groupPanels+mergedLines+fullLines+graph.edges.map(line).join("")+'</svg>'+pulses+graph.nodes.map(node).join("")+(graph.dnsServers||[]).map(row=>this._dnsMapNode(row,geometry,holographic)).join("")+'</div></div></div>'+panels.bottom+(panels.top||panels.bottom?'</div>':'')+(selected?'':'<h3>'+t("unassigned")+': '+esc(view.unassignedCount)+'</h3>');
    return '<div class="fnc-map-page'+(holographic?' fnc-holographic'+(this.config.holographic_glow!==false?' fnc-holo-glow':'')+(this.config.holographic_grid!==false?' fnc-holo-grid':''):'')+'">'+content+'</div>';
  }
  _openMap(deviceId=null){
    if(!this._data||this._standaloneMap)return;
    if(!this._mapDialog){
      const dialog=this.ownerDocument.createElement("dialog");
      dialog.className="fnc-map-dialog";
      dialog.setAttribute("aria-label",this._t("map"));
      dialog.innerHTML='<div class="fnc-map-dialog-shell"><header class="fnc-map-dialog-header"><strong></strong><button type="button" class="fnc-map-close" aria-label="" autofocus>×</button></header><div class="fnc-map-dialog-content"></div></div>';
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
      dialog.addEventListener("close",()=>{if(!dialog.open&&this._mapDialog===dialog&&this._mapSessionOpen)this._finishMapClose(true);});
    }
    const dialog=this._mapDialog;
    if(dialog.open)return;
    this._selectedComponent=null;
    this._selectedDevice=deviceId;
    this._selectedDns=null;
    this._mapDirectDevice=deviceId!==null;
    this._mapReturnDeviceId=deviceId;
    this._deviceReturn=null;
    this._infoDiagnosticsOpen=false;
    this._mapZoom=1;
    this._mapAutoFit=deviceId===null&&this.config?.map_layout==="holographic";
    this._mapSessionOpen=true;
    dialog.className="fnc-map-dialog"+(this._mapDirectDevice?" fnc-direct-device-dialog":"");
    this._localizeDialogHeader(dialog);
    const content=dialog.querySelector(".fnc-map-dialog-content");
    if(content){content.scrollTop=0;content.scrollLeft=0;}
    this._syncMapDialog(this._view());
    this._applyPalette();
    dialog.showModal();
    this._observeMap(dialog.querySelector(".fnc-map-dialog-content"));
  }
  _closeMap(restoreFocus=true){
    const dialog=this._mapDialog;
    if(!dialog?.open)return;
    // Finish before the asynchronous native close event can restore focus twice.
    this._finishMapClose(restoreFocus);
    dialog.close();
    if(restoreFocus)this._restoreMapFocus();
  }
  _finishMapClose(restoreFocus){
    this._mapSessionOpen=false;
    this._stopMapResize();
    this._selectedComponent=null;
    this._selectedDevice=null;
    this._selectedDns=null;
    this._deviceReturn=null;
    this._mapDirectDevice=false;
    this._infoDiagnosticsOpen=false;
    if(restoreFocus&&!this._mapDialog?.open)this._restoreMapFocus();
    if(!restoreFocus)this._mapReturnDeviceId=null;
  }
  _restoreMapFocus(){
    const id=this._mapReturnDeviceId;
    this._mapReturnDeviceId=null;
    const tile=id!==null&&id!==undefined
      ?Array.from(this._overviewRoot?.querySelectorAll?.("[data-device]")||[]).find(b=>b.dataset.device===id)
      :null;
    (tile||this.querySelector(".fnc-map-toggle"))?.focus?.({preventScroll:true});
  }
  _localizeDialogHeader(dialog){
    const title=this._t(this._mapDirectDevice?"details":"map");
    dialog.setAttribute("aria-label",title);
    const heading=dialog.querySelector(".fnc-map-dialog-header strong");
    if(heading)heading.textContent=title;
    dialog.querySelector(".fnc-map-close")?.setAttribute?.("aria-label",this._t("close"));
  }
  _syncMapDialog(view){
    const dialog=this._mapDialog;
    if(!dialog)return;
    this._localizeDialogHeader(dialog);
    const content=dialog.querySelector(".fnc-map-dialog-content");
    this._syncMapContent(content,this._mapHtml(view),"_mapMarkup",dialog.open);
  }
  _syncMapContent(content,markup,cacheKey,observe){
    if(markup===this[cacheKey]){if(observe)this._observeMap(content);return;}
    const left=content.scrollLeft,top=content.scrollTop;
    const mapScroll=content.querySelector(".fnc-map-scroll");
    if(mapScroll?._fniDragging){this._deferredMapRender=true;return;}
    const graphLeft=mapScroll?.scrollLeft||0,graphTop=mapScroll?.scrollTop||0;
    const oldSearch=content.querySelector("[data-full-map-search]");
    const searchFocused=oldSearch?.matches?.(":focus");
    const selection=searchFocused?[oldSearch.selectionStart,oldSearch.selectionEnd]:null;
    const oldFrame=content.querySelector(".fnc-map-frame.fnc-holo-compact");
    const openPanels=oldFrame?Array.from(oldFrame.querySelectorAll(".fnc-holo-disclosure[open]")).map(d=>d.dataset.holoKey):[];
    content.innerHTML=markup;
    const newFrame=content.querySelector(".fnc-map-frame");
    if(oldFrame&&newFrame){
      newFrame.classList.add("fnc-holo-compact");
      for(const d of newFrame.querySelectorAll(".fnc-holo-disclosure"))d.open=openPanels.includes(d.dataset.holoKey);
    }
    this[cacheKey]=markup;
    this._bindMapClicks(content);
    this._bindDeviceClicks(content);
    this._bindFullMapGestures(content);
    this._bindFullMapSearch(content);
    this._bindMapFullscreen(content);
    content.scrollLeft=left;content.scrollTop=top;
    const newMapScroll=content.querySelector(".fnc-map-scroll");
    if(observe)this._observeMap(content);
    if(newMapScroll){newMapScroll.scrollLeft=graphLeft;newMapScroll.scrollTop=graphTop;}
    if(searchFocused){
      const search=content.querySelector("[data-full-map-search]");
      search?.focus?.({preventScroll:true});if(selection&&search)search.setSelectionRange?.(...selection);
    }
  }
  _selectMapComponent(id){
    this._selectedComponent=id;
    this._selectedDevice=null;
    this._selectedDns=null;
    this._deviceReturn=null;
    this._mapZoom=1;
    this._mapAutoFit=this._standaloneMap||this.config?.map_layout==="holographic";
    const viewport=(this._mapDialog?.open?this._mapDialog:this._overviewRoot)?.querySelector(".fnc-map-scroll");
    if(viewport){viewport.scrollLeft=0;viewport.scrollTop=0;}
    if(this._mapDialog?.open){this._syncMapDialog(this._view());this._applyPalette();}
    else if(this._standaloneMap)this.render();
  }
  _deviceMapRoot(){
    return this._mapDialog?.open?this._mapDialog.querySelector(".fnc-map-dialog-content"):this._overviewRoot;
  }
  _renderDeviceMap(){
    if(this._mapDialog?.open){this._syncMapDialog(this._view());this._applyPalette();}
    else if(this._standaloneMap)this.render();
  }
  _openMapDevice(id){
    if(this._selectedDevice)return;
    const root=this._deviceMapRoot();
    this._placeHolographicPanels(root);
    const viewport=root?.querySelector(".fnc-map-scroll");
    this._deviceReturn={left:viewport?.scrollLeft||0,top:viewport?.scrollTop||0,
      zoom:this._mapZoom||1,autoFit:Boolean(this._mapAutoFit),component:this._selectedComponent};
    this._selectedDevice=id;
    this._infoDiagnosticsOpen=false;
    this._renderDeviceMap();
    this._deviceMapRoot()?.querySelector("[data-device-back]")?.focus({preventScroll:true});
  }
  _backMapDevice(){
    const saved=this._deviceReturn;
    this._selectedDevice=null;
    this._deviceReturn=null;
    if(saved){
      this._selectedComponent=saved.component;
      this._mapZoom=saved.zoom;
      this._mapAutoFit=saved.autoFit;
    }
    this._renderDeviceMap();
    const viewport=this._deviceMapRoot()?.querySelector(".fnc-map-scroll");
    if(viewport&&saved){viewport.scrollLeft=saved.left;viewport.scrollTop=saved.top;}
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
    force(".fnc-group-head,.fnc-device,.fnc-search,.fnc-filter,.fnc-map-node:not([data-holo-status]),.fnc-map-close,.fnc-map-back,.fnc-map-zoom button,.fnc-map-scopes button,.fnc-map-fullscreen,.fnc-full-search input,.fnc-full-search select",{"background-color":palette.panel,color:palette.text,"border-color":palette.border});
    force(".fnc-group-head strong,.fnc-device strong",{color:palette.text});
    force(".fnc-group-head small,.fnc-device small",{color:palette.text==="\x231f2937"?"#526277":"#a6bce1"});
    force(".fnc-wrap h2,.fnc-wrap h3",{"color":heading});
    force(".fnc-map-toggle",{"background-color":palette.accent});
    force(".fnc-info-section",{"background-color":palette.panel,"border-color":palette.border,color:palette.text});
    force(".fnc-info-status.online",{color:palette.text==="#1f2937"?"#08764c":"#2cc89a"});
    force(".fnc-info-status.offline",{color:palette.text==="#1f2937"?"#b42318":"#ff8b87"});
    force(".fnc-exact-result",{"background-color":palette.panel,"border-color":palette.border,color:palette.text});
    force(".fnc-exact-owner",{"border-color":palette.border});
    force(".fnc-exact-owner strong,.fnc-exact-text strong",{color:palette.text});
  }
  _fullMapBackgroundStyles(){
    // The full-map stage can be much smaller OR much larger than the
    // viewport. Paint a horizon-free perspective grid on the viewport
    // itself so fitting, panning and zooming cannot uncover blank margins.
    // The original infrastructure/detail canvas grid is not changed.
    return `
      .fnc-holographic.fnc-holo-grid .fnc-full-map-scroll {
        background-color:#061321;
        background-image:
          repeating-conic-gradient(from 0deg at 50% -55%,#439ac526 0deg .08deg,transparent .08deg 5deg),
          linear-gradient(to bottom,transparent 0%,
          transparent 5%,
          #439ac526 5% calc(5% + 1px),
          transparent calc(5% + 1px),
          transparent 12%,
          #439ac526 12% calc(12% + 1px),
          transparent calc(12% + 1px),
          transparent 20%,
          #439ac526 20% calc(20% + 1px),
          transparent calc(20% + 1px),
          transparent 29%,
          #439ac526 29% calc(29% + 1px),
          transparent calc(29% + 1px),
          transparent 39%,
          #439ac526 39% calc(39% + 1px),
          transparent calc(39% + 1px),
          transparent 50%,
          #439ac526 50% calc(50% + 1px),
          transparent calc(50% + 1px),
          transparent 62%,
          #439ac526 62% calc(62% + 1px),
          transparent calc(62% + 1px),
          transparent 75%,
          #439ac526 75% calc(75% + 1px),
          transparent calc(75% + 1px),
          transparent 89%,
          #439ac526 89% calc(89% + 1px),
          transparent calc(89% + 1px),
          transparent 100%),
          radial-gradient(ellipse at 50% 35%,#12364d55,transparent 70%);
        background-size:100% 100%;
        background-attachment:scroll;
        background-repeat:no-repeat;
        background-position:center;
      }
      .fnc-holographic.fnc-holo-grid .fnc-full-map-scroll .fnc-map-canvas:before {
        content:none;
      }
    `;
  }
  _cardStyles(){
    return ':host{display:block;width:100%;min-width:0}.fnc-card{background:#161a20;color:#e7eaf0;border-radius:30px;overflow:hidden}.fnc-wrap{padding:14px;box-sizing:border-box;font-family:inherit}.fnc-wrap h2{font-size:22px;font-weight:500;margin:0 0 32px}.fnc-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px}.fnc-stat{border:1px solid #344052;border-radius:10px;padding:12px;min-height:75px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center}.fnc-stat strong{font-size:26px;color:#03a9f4;line-height:1.1}.fnc-stat small{font-size:12px;color:#b8c8e0}.fnc-meta{display:flex;gap:12px;margin-top:12px;font-size:12px;color:#a8bde0}.fnc-actions{display:flex;justify-content:flex-end;margin:12px 0 10px}.fnc-map-toggle{background:#03a9f4;color:#071522;border:0;border-radius:9px;padding:12px 18px;cursor:pointer;font-weight:600}.fnc-controls{display:flex;gap:8px;margin:8px 0 16px}.fnc-search,.fnc-filter{background:#222c3a;border:1px solid #354357;border-radius:9px;color:#e7eaf0;padding:12px;font:inherit;box-sizing:border-box}.fnc-search{flex:1;min-width:0}.fnc-filter{width:135px}.fnc-wrap h3{font-size:12px;margin:16px 0 10px;font-weight:700}.fnc-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,var(--fnc-group-min-width,190px)),1fr));gap:8px}.fnc-group{min-width:0;align-self:start}.fnc-group-items{min-width:0;grid-template-columns:minmax(0,1fr)}.fnc-group-head{width:100%;min-height:72px;display:flex;align-items:center;justify-content:space-between;text-align:left;gap:4px;border:1px solid #344052;background:#222c3a;color:#e7eaf0;border-radius:10px;padding:12px;cursor:pointer}.fnc-group-head strong,.fnc-device strong{display:block;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fnc-group-head small,.fnc-device small{display:block;font-size:11px;color:#a6bce1;margin-top:5px}.fnc-group-head>span{min-width:0}.fnc-group-head b{color:#03a9f4;flex:none}.fnc-group-items{display:grid;gap:5px;padding-top:6px}.fnc-other,.fnc-unassigned{display:flex;flex-wrap:wrap;gap:8px}.fnc-device{display:flex;align-items:center;gap:8px;min-width:190px;max-width:100%;border:1px solid #344052;border-radius:9px;background:#222c3a;color:#e7eaf0;text-align:left;padding:10px;cursor:pointer}.fnc-group-items .fnc-device{width:100%;min-width:0}.fnc-device-text{min-width:0}.fnc-signal{flex:none;margin-left:auto;display:block}.fnc-dot{width:8px;height:8px;flex:none;background:#697383;border-radius:50%}.fnc-dot.on{background:#31cb8b}.fnc-wrap footer{font-size:11px;color:#a6bce1;margin-top:14px}.fnc-error{color:#ff9999}.fnc-info{padding:24px;border:1px solid #344052;border-radius:10px}@media(max-width:850px){.fnc-stats{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:520px){.fnc-controls{flex-wrap:wrap}.fnc-filter{width:100%}}'+
      '.fnc-exact-result{display:flex;flex-direction:column;gap:10px;min-width:300px;max-width:400px;width:100%;background:#222c3a;color:#f1f5f9;border:1px solid #394454;border-radius:10px;padding:12px;text-align:left;cursor:pointer;font:inherit}.fnc-exact-main{display:flex;align-items:center;gap:12px;min-width:0}.fnc-exact-text{min-width:0}.fnc-exact-text strong{display:block;font-size:14px;overflow-wrap:anywhere}.fnc-exact-text small{display:block;font-size:12px;color:#a6bce1;margin-top:4px}.fnc-exact-owner{display:flex;align-items:center;gap:8px;flex-wrap:wrap;border-top:1px solid #394454;padding-top:10px;font-size:12px;color:#a6bce1}.fnc-exact-owner strong{color:#f1f5f9;font-weight:600}'+
      '.fnc-map-page{display:flex;flex-direction:column;gap:8px;min-width:0;box-sizing:border-box}.fnc-map-tools{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;flex:none}.fnc-map-page .fnc-map-tools h3{margin:0;flex:1;min-width:160px}.fnc-map-page>h3{margin:0;flex:none}.fnc-map-zoom{display:flex;align-items:center;gap:6px;flex:none;font-size:12px}.fnc-map-back,.fnc-map-zoom button{min-width:44px;min-height:44px;border:1px solid #394454;border-radius:8px;background:#222a35;color:inherit;padding:5px 10px;font:inherit;cursor:pointer}.fnc-map-zoom button:disabled{opacity:.45;cursor:default}.fnc-map-zoom span{min-width:45px;text-align:center}.fnc-map-scroll{overflow:auto;width:100%;height:clamp(300px,65vh,760px);min-height:0;flex:none;box-sizing:border-box}.fnc-map-dialog-content>.fnc-map-page:not(.fnc-map-detail){height:100%;min-height:0}.fnc-map-dialog-content .fnc-map-page>.fnc-map-scroll{flex:1 1 0;height:auto;min-height:120px}@media(max-height:650px){.fnc-map-dialog-content .fnc-map-page{gap:5px}.fnc-map-dialog-content .fnc-map-dialog-content h3{margin:0}}.fnc-map-stage{position:relative;overflow:hidden;margin:0 auto;flex:none}.fnc-map-canvas{position:absolute;top:0;left:0;transform-origin:top left;margin:0}.fnc-map-zoom button[aria-pressed="true"]{outline:2px solid #03a9f4;outline-offset:-2px}.fnc-map-canvas>svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.fnc-map-canvas>svg>path{fill:none;stroke:#7692ad;stroke-width:2}.fnc-map-canvas>svg>path.reported{stroke-dasharray:6 5}.fnc-map-canvas>svg>path.fnc-map-pulse{fill:none;stroke:#39e8ff;stroke-width:3;stroke-linecap:round;stroke-linejoin:round;stroke-dasharray:9 25;stroke-dashoffset:0;opacity:.98;animation:fnc-connection-flow 3.2s linear infinite}.fnc-map-canvas>svg>path.fnc-map-pulse.reported{stroke-dasharray:3 31;stroke-width:2.5}@keyframes fnc-connection-flow{to{stroke-dashoffset:-34}}@media(prefers-reduced-motion:reduce){.fnc-map-canvas>svg>path.fnc-map-pulse{display:none;animation:none}}.fnc-map-node{position:absolute;display:flex;align-items:center;gap:8px;text-align:left;background:#222c3a;color:#e7eaf0;border:1px solid #344052;border-radius:10px;padding:10px;box-sizing:border-box;cursor:pointer}.fnc-map-node>span:nth-child(2){min-width:0;flex:1}.fnc-map-node strong,.fnc-map-node small{display:block;overflow-wrap:anywhere;white-space:normal;line-height:1.18}.fnc-map-node strong{font-size:1em;font-weight:650}.fnc-map-node small{font-size:.82em;margin-top:4px}.fnc-map-icon{font-size:1.5em;flex:none}.fnc-map-node b{color:#03a9f4}.fnc-map-node.fnc-map-selected{outline:2px solid #03a9f4;outline-offset:-2px}.fnc-map-node.device .fnc-map-icon{color:#a6bce1}.fnc-map-node .fnc-signal{width:24px;flex-shrink:0}.fnc-map-node .fnc-map-device-status{display:flex;align-items:center;gap:6px;min-height:16px}.fnc-map-device-status .fnc-signal{height:16px;margin-left:auto}.fnc-map-back{flex:none}.fnc-device-info{height:auto!important;min-height:0}.fnc-info-body{width:100%;max-width:1060px;margin:0 auto;box-sizing:border-box}.fnc-info-title h2{margin:8px 0;font-size:22px;overflow-wrap:anywhere;min-width:0}.fnc-info-title{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:4px 0 14px}.fnc-info-status{display:inline-flex;align-items:center;gap:7px;font-size:14px;font-weight:650;flex:none}.fnc-info-status.online{color:#2cc89a}.fnc-info-status.offline{color:#ff8b87}.fnc-info-status>span{width:9px;height:9px;background:currentColor;border-radius:50%}.fnc-info-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));gap:12px;align-items:stretch}.fnc-info-section{border:1px solid #394454;border-radius:12px;padding:16px;background:#222a35;min-width:0;box-sizing:border-box}.fnc-info-section h3{margin:0 0 12px!important;font-size:15px!important}.fnc-info-section dl{margin:0}.fnc-info-row{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:9px 0;border-top:1px solid #64748b55;font-size:13px}.fnc-info-row dt{flex:1;min-width:0;overflow-wrap:anywhere}.fnc-info-row dd{margin:0;flex:1;text-align:right;font-weight:600;min-width:0;overflow-wrap:anywhere}.fnc-info-signal{display:flex;align-items:center;gap:16px;padding:5px 0 14px}.fnc-info-signal dt,.fnc-info-metric dt{font-size:12px;opacity:.8}.fnc-info-signal dd{margin:5px 0 0;font-weight:650;font-size:24px;overflow-wrap:anywhere}.fnc-info-signal .fnc-signal{width:44px;height:30px}.fnc-info-rates{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,130px),1fr));gap:10px;border-top:1px solid #64748b55;padding-top:12px}.fnc-info-metric{padding:10px 0;min-width:0}.fnc-info-metric dd{margin:5px 0 0;font-size:20px;font-weight:650;overflow-wrap:anywhere}.fnc-info-diagnostics{margin-top:12px}.fnc-info-diagnostics summary{cursor:pointer;min-height:44px;display:list-item;align-content:center;font-size:14px;font-weight:600}.fnc-info-diagnostics[open] summary{margin-bottom:8px}'+
      '.fnc-map-dialog{position:fixed;inset:0;margin:auto;padding:0;width:94vw;height:90vh;height:90dvh;max-width:none;max-height:none;box-sizing:border-box;border:1px solid #394454;border-radius:14px;background:#171b22;color:#f1f5f9;overflow:hidden}.fnc-map-dialog.fnc-direct-device-dialog{width:min(94vw,920px);height:fit-content;max-height:90vh;max-height:90dvh}.fnc-direct-device-dialog .fnc-map-dialog-shell{height:auto;max-height:calc(90vh - 2px);max-height:calc(90dvh - 2px)}.fnc-direct-device-dialog .fnc-map-dialog-content{flex:1 1 auto;min-height:0;overflow:auto}.fnc-map-dialog::backdrop{background:rgba(0,0,0,.68)}.fnc-map-dialog-shell{display:flex;flex-direction:column;height:100%;min-height:0}.fnc-map-dialog-header{display:flex;flex:none;align-items:center;justify-content:space-between;padding:10px 16px;border-bottom:1px solid #394454;font-size:18px}.fnc-map-close{width:44px;height:44px;border:1px solid #394454;border-radius:9px;font-size:28px;line-height:1;background:#222a35;color:inherit;cursor:pointer}.fnc-map-dialog-content{flex:1;min-height:0;overflow:auto;padding:14px;box-sizing:border-box}.fnc-map-dialog-content h3{font-size:12px;margin:16px 0 10px}.fnc-map-toggle:disabled{opacity:.5;cursor:default}'+
      ".fnc-holographic .fnc-map-scroll{background:radial-gradient(ellipse at 50% 35%,#12364d55,transparent 70%),#061321;border:1px solid #23566c;border-radius:12px}.fnc-holographic.fnc-holo-grid .fnc-map-canvas:before{content:\"\";position:absolute;inset:0;pointer-events:none;background-image:linear-gradient(30deg,transparent 49%,#3f9fbb24 50%,transparent 51%),linear-gradient(150deg,transparent 49%,#3f9fbb24 50%,transparent 51%);background-size:64px 38px;mask-image:linear-gradient(transparent,#000 22%,#000 85%,transparent)}.fnc-holographic .fnc-map-node{--holo:#63dfff;background-image:linear-gradient(135deg,#102e43,#081827);border-radius:8px;color:#e0f7ff!important;border-color:#307e99!important;gap:6px;padding:8px}.fnc-holographic .fnc-map-node.router{--holo:#6af4ff;border-width:2px}.fnc-holographic .fnc-map-node.switch{--holo:#71baff}.fnc-holographic .fnc-map-node.repeater,.fnc-holographic .fnc-map-node.access_point{--holo:#ffd38b}.fnc-holographic .fnc-map-node[data-holo-status=\"offline\"]{--holo:#ff8585}.fnc-holographic .fnc-map-node[data-holo-status=\"unknown\"]{--holo:#9ba9b9}.fnc-holographic .fnc-map-icon{color:var(--holo)!important;width:3.3em;flex:none}.fnc-holographic .fnc-holo-icon{display:block;width:100%;height:auto}.fnc-holographic .fnc-map-node:after{content:\"\";position:absolute;top:6px;right:6px;width:6px;height:6px;background:#9ba9b9;border-radius:50%}.fnc-holographic .fnc-map-node[data-holo-status=\"online\"]:after{background:#45e6a3}.fnc-holographic .fnc-map-node[data-holo-status=\"offline\"]:after{background:#ff8585}.fnc-holographic .fnc-map-node b{color:var(--holo)}.fnc-holographic .fnc-map-node:hover,.fnc-holographic .fnc-map-node:focus-visible{outline:2px solid var(--holo);outline-offset:-2px}.fnc-holographic .fnc-map-canvas>svg>path.confirmed{stroke:#53c9f5}.fnc-holographic .fnc-map-canvas>svg>path.reported{stroke:#dfa76a}.fnc-holographic.fnc-holo-glow .fnc-map-node{box-shadow:0 0 14px #3ecaff30,inset 0 0 10px #3ecaff12}.fnc-holographic .fnc-map-scroll{background:radial-gradient(ellipse at 50% 20%,#12384e88,transparent 65%),#061321}.fnc-holographic.fnc-holo-grid .fnc-map-canvas:before{inset:-55% -40% -50%;transform:perspective(520px) rotateX(46deg);transform-origin:center 45%;background-image:linear-gradient(#439ac52c 1px,transparent 1px),linear-gradient(90deg,#439ac52c 1px,transparent 1px);background-size:50px 50px;mask-image:linear-gradient(transparent,#000 22%,#000 85%,transparent)}.fnc-holographic .fnc-map-node{display:grid;grid-template-columns:1fr;grid-template-rows:minmax(0,1fr) auto;align-content:stretch;justify-items:center;gap:0;padding:0 6px 6px;border:0!important;background-color:transparent!important;background-image:none;box-shadow:none!important;text-align:center}.fnc-holographic .fnc-map-node>span:nth-child(2){width:100%;box-sizing:border-box;min-width:0;background:linear-gradient(145deg,#102f43,#081827);border:1px solid #347c99;border-radius:8px;padding:8px 18px 13px 10px;text-align:left;overflow:hidden}.fnc-holographic .fnc-map-node.router>span:nth-child(2){border-color:#54c6e8}.fnc-holographic .fnc-map-node>span:nth-child(2) strong{font-size:.92em;line-height:1.15}.fnc-holographic .fnc-map-node>span:nth-child(2) small{font-size:.78em;margin-top:3px;line-height:1.15}.fnc-holographic .fnc-map-node .fnc-map-icon{width:min(88%,180px);height:100%;min-height:0;display:flex;align-items:flex-end;justify-content:center}.fnc-holographic .fnc-holo-icon{width:100%;height:100%;max-height:106px;overflow:visible}.fnc-holographic .fnc-map-node b{position:absolute;bottom:15px;right:13px;font-size:.95em}.fnc-holographic .fnc-map-node:after{top:auto;bottom:12px;left:13px;right:auto;width:5px;height:5px}.fnc-holographic.fnc-holo-glow .fnc-map-node>span:nth-child(2){box-shadow:0 0 12px #3ecaff25}.fnc-holographic .fnc-map-node:hover>span:nth-child(2),.fnc-holographic .fnc-map-node:focus-visible>span:nth-child(2){border-color:var(--holo)}.fnc-holographic .fnc-map-stage{isolation:isolate}.fnc-holographic .fnc-map-canvas{overflow:hidden}.fnc-holographic .fnc-map-node{background:none!important}.fnc-holographic .fnc-map-node:after{display:none}.fnc-holographic .fnc-map-node strong:before{content:\"\";display:inline-block;width:6px;height:6px;border-radius:50%;background:#9ba9b9;vertical-align:middle;margin-right:6px}.fnc-holographic .fnc-map-node[data-holo-status=\"online\"] strong:before{background:#45e6a3}.fnc-holographic .fnc-map-node[data-holo-status=\"offline\"] strong:before{background:#ff8585}.fnc-holographic .fnc-map-node>span:nth-child(2){padding-bottom:8px}.fnc-holographic .fnc-map-node b{bottom:12px}.fnc-holographic .fnc-map-node.fnc-map-selected{outline:none}.fnc-holographic .fnc-map-node.fnc-map-selected>span:nth-child(2){outline:2px solid #03a9f4;outline-offset:-2px}.fnc-holo-panels{display:flex;justify-content:space-between;align-items:stretch;gap:8px;flex:none;flex-wrap:wrap}.fnc-holo-panel{min-width:0;box-sizing:border-box;flex:0 1 auto;padding:8px 12px;border:1px solid #28617a;border-radius:9px;background:linear-gradient(145deg,#102a3d,#081827);color:#e0f7ff;font-size:12px}.fnc-holo-panel h4{margin:0 0 6px;font-size:13px;font-weight:650}.fnc-holo-panel small{display:block;color:#9eb9cb;font-size:11px}.fnc-holo-legend{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 12px}.fnc-holo-legend-item{display:flex;align-items:center;gap:5px;min-width:0}.fnc-holo-legend-item .fnc-holo-icon{width:26px;height:20px;flex:none;color:#64d9fc;filter:none!important}.fnc-holo-line{width:24px;flex:none;border-top:2px solid #53c9f5}.fnc-holo-line.reported{border-top:2px dashed #dfa76a}.fnc-holo-panel[data-holo-panel=\"holo_status\"]{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:4px 14px}.fnc-holo-panel[data-holo-panel=\"holo_status\"] h4,.fnc-holo-panel[data-holo-panel=\"holo_status\"] small{grid-column:1/-1;margin:0}.fnc-holo-state{display:flex;align-items:center;gap:5px;white-space:normal}.fnc-holo-state i{width:7px;height:7px;flex:none;border-radius:50%;background:#8797a8}.fnc-holo-state i.ok{background:#45e6a3}.fnc-holo-state i.warning{background:#ffd38b}.fnc-holo-state i.offline{background:#ff8585}.fnc-holo-state strong{margin-left:auto;font-size:11px;font-weight:600;white-space:nowrap}.fnc-holo-summary{display:flex;flex-wrap:wrap;gap:7px 20px}.fnc-holo-summary strong{display:block;color:#79e3ff;font-size:19px;line-height:1.05}.fnc-holo-traffic{display:flex;gap:16px;margin-bottom:4px}.fnc-holo-traffic strong{margin-left:5px;color:#a6c4d6}.fnc-holo-panel[data-holo-panel=\"holo_traffic\"]{max-width:100%}.fnc-holo-top .fnc-holo-panel{max-width:100%}@media(max-width:600px){.fnc-holo-panels .fnc-holo-panel{flex:1 1 100%}.fnc-holo-panel[data-holo-panel=\"holo_status\"]{grid-template-columns:1fr}.fnc-map-dialog-content>.fnc-holographic{height:auto;min-height:100%}.fnc-map-dialog-content .fnc-holographic>.fnc-map-scroll{flex:none;height:clamp(300px,60vh,650px)}}.fnc-map-frame{position:relative;display:flex;flex-direction:column;gap:8px;min-height:0;min-width:0}.fnc-map-dialog-content .fnc-map-page>.fnc-map-frame{flex:1 1 0}.fnc-map-dialog-content .fnc-map-frame>.fnc-map-scroll{flex:1 1 0;height:auto;min-height:120px}.fnc-map-frame.fnc-holo-overlays>.fnc-map-scroll{flex:1 1 auto;height:100%;min-height:0}.fnc-map-frame.fnc-holo-overlays>.fnc-holo-panels{position:absolute;left:12px;right:12px;z-index:2;pointer-events:none;align-items:flex-start;flex-wrap:nowrap}.fnc-map-frame.fnc-holo-overlays>.fnc-holo-top{top:12px}.fnc-map-frame.fnc-holo-overlays>.fnc-holo-bottom{bottom:12px;align-items:flex-end}.fnc-map-frame.fnc-holo-overlays .fnc-holo-panel{pointer-events:auto;background:linear-gradient(145deg,#102a3df2,#081827f2)}.fnc-map-frame.fnc-holo-overlays .fnc-holo-panel[data-holo-panel=\"holo_status\"],.fnc-map-frame.fnc-holo-overlays .fnc-holo-panel[data-holo-panel=\"holo_traffic\"]{margin-left:auto}.fnc-map-frame.fnc-holo-overlays .fnc-holo-panel[data-holo-panel=\"holo_legend\"],.fnc-map-frame.fnc-holo-overlays .fnc-holo-panel[data-holo-panel=\"holo_summary\"]{margin-right:auto}.fnc-holo-panel[data-holo-panel=\"holo_status\"]{max-width:380px}.fnc-holo-panel[data-holo-panel=\"holo_legend\"]{max-width:300px}.fnc-holo-panel[data-holo-panel=\"holo_summary\"]{max-width:330px}.fnc-holo-panel[data-holo-panel=\"holo_traffic\"]{max-width:270px}@media(max-width:600px){.fnc-map-dialog-content .fnc-map-page>.fnc-map-frame{flex:none}.fnc-map-dialog-content .fnc-map-frame>.fnc-map-scroll{flex:none;height:clamp(300px,60vh,650px)}}.fnc-holo-panel[data-holo-panel=\"holo_status\"]{width:260px;max-width:100%;grid-template-columns:minmax(0,1fr);gap:3px}.fnc-holo-state{display:grid;grid-template-columns:7px minmax(0,1fr) auto;gap:5px;align-items:center}.fnc-holo-state span{min-width:0;overflow-wrap:anywhere}.fnc-holo-state strong{margin-left:0;white-space:normal;text-align:right}.fnc-holo-panel[data-holo-panel=\"holo_status\"] small{font-size:10px;line-height:1.2}.fnc-holo-top,.fnc-holo-bottom{align-items:flex-start}.fnc-holo-panel[data-holo-panel=\"holo_legend\"]{width:230px;max-width:100%}.fnc-holo-legend{grid-template-columns:minmax(0,1fr);gap:3px}.fnc-holo-legend-item .fnc-holo-icon{height:16px}.fnc-holo-panel[data-holo-panel=\"holo_summary\"]{width:240px;max-width:100%}.fnc-holo-summary{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:5px 10px}.fnc-holo-summary small{overflow-wrap:anywhere}.fnc-holo-panel[data-holo-panel=\"holo_traffic\"]{width:200px;max-width:100%}.fnc-map-frame.fnc-holo-overlays>.fnc-holo-panels{align-items:flex-start}.fnc-map-frame.fnc-holo-overlays>.fnc-holo-bottom{align-items:flex-end}.fnc-map-dialog-content{overflow-x:hidden}.fnc-map-frame{max-width:100%}.fnc-holo-panels{min-width:0;max-width:100%}.fnc-holographic .fnc-map-canvas>svg>path.lan{stroke:#53c9f5;stroke-dasharray:none}.fnc-holographic .fnc-map-canvas>svg>path.wlan{stroke:#dfa76a;stroke-dasharray:6 5}.fnc-holo-line.wlan{border-top:2px dashed #dfa76a}.fnc-holographic .fnc-map-node{z-index:1}.fnc-holographic .fnc-map-canvas>svg>path.lan,.fnc-holographic .fnc-map-canvas>svg>path.wlan{stroke-linejoin:round;stroke-linecap:round}"+
      '.fnc-dns-node small{overflow-wrap:anywhere;white-space:normal!important}.fnc-dns-node:not([data-holo-status]) strong:before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:#9ba9b9;margin-right:5px}.fnc-dns-node:not([data-holo-status])[data-dns-state="online"] strong:before{background:#45e6a3}.fnc-dns-node:not([data-holo-status])[data-dns-state="offline"] strong:before{background:#ff8585}'+
      '.fnc-holo-disclosure{min-width:0;max-width:100%;flex:0 1 auto}.fnc-holo-disclosure>summary{cursor:pointer;box-sizing:border-box;color:#e0f7ff;background:#102a3d;border:1px solid #28617a;border-radius:8px;padding:8px 10px;font-size:12px;line-height:1.2;overflow-wrap:anywhere}.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure{pointer-events:auto}.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure>summary{display:none}.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure[data-holo-key="holo_status"],.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure[data-holo-key="holo_traffic"]{margin-left:auto}.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure[data-holo-key="holo_legend"],.fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure[data-holo-key="holo_summary"]{margin-right:auto}.fnc-map-frame.fnc-holo-compact{box-sizing:border-box;padding-top:38px;padding-bottom:38px}.fnc-map-frame.fnc-holo-compact>.fnc-holo-panels{position:absolute;left:8px;right:8px;flex-wrap:nowrap;align-items:flex-start;z-index:3;gap:8px;pointer-events:none}.fnc-map-frame.fnc-holo-compact:not(:has(>.fnc-holo-top)){padding-top:0}.fnc-map-frame.fnc-holo-compact:not(:has(>.fnc-holo-bottom)){padding-bottom:0}.fnc-map-frame.fnc-holo-compact>.fnc-holo-top{top:4px}.fnc-map-frame.fnc-holo-compact>.fnc-holo-bottom{bottom:4px;align-items:flex-end}.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure{flex:0 1 auto;max-width:calc((100% - 8px)/2);position:relative;pointer-events:auto}.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure>summary{padding:7px 9px;width:fit-content;max-width:100%;font-size:12px}.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_status"],.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_traffic"]{margin-left:auto}.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_legend"],.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_summary"]{margin-right:auto}.fnc-map-frame.fnc-holo-compact .fnc-holo-panel{position:absolute;left:0;top:calc(100% + 4px);width:min(260px,var(--fnc-holo-popup-width,80vw));max-width:min(260px,var(--fnc-holo-popup-width,80vw));max-height:var(--fnc-holo-popup-height,40vh);overflow:auto;box-shadow:0 4px 16px #0008}.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_status"]>.fnc-holo-panel,.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_traffic"]>.fnc-holo-panel{left:auto;right:0}.fnc-map-frame.fnc-holo-compact>.fnc-holo-bottom .fnc-holo-panel{top:auto;bottom:calc(100% + 4px)}.fnc-map-frame.fnc-holo-compact .fnc-holo-summary small{overflow-wrap:normal;word-break:normal;hyphens:auto}.fnc-map-dialog-content>.fnc-holographic:not(.fnc-map-detail){height:100%;min-height:0}.fnc-map-dialog-content .fnc-holographic>.fnc-map-frame{flex:1 1 0;min-height:120px}.fnc-map-dialog-content .fnc-holographic .fnc-map-frame>.fnc-map-scroll{flex:1 1 0;height:auto;min-height:0}.fnc-map-dialog-content .fnc-holographic>.fnc-map-scroll{flex:1 1 0;height:auto;min-height:120px}'+
      '.fnc-holographic .fnc-map-canvas>svg>path[data-holo-merged]{pointer-events:none}.fnc-holographic .fnc-map-canvas>svg>path[data-holo-motion-source]{opacity:0;pointer-events:stroke}.fnc-holographic .fnc-map-canvas>svg>path.fnc-holo-edge-halo{stroke-width:9;stroke:#63dfff;opacity:.07;pointer-events:none}.fnc-holographic .fnc-map-canvas>svg>path.fnc-holo-edge-halo.inner{stroke-width:5;opacity:.16}.fnc-holographic .fnc-map-canvas>svg>path.fnc-holo-edge-halo.wlan{stroke:#ffd38b;stroke-dasharray:6 5}.fnc-holo-motion{position:absolute;left:-2.5px;top:-2.5px;width:5px;height:5px;border-radius:50%;background:#b2f6ff;pointer-events:none;visibility:hidden;will-change:transform;z-index:0}.fnc-holo-motion.wlan{background:#ffe0a6}@media(prefers-reduced-motion:reduce){.fnc-holo-motion{display:none!important}}'+
      '.fnc-embedded-map{height:var(--fnc-embedded-height,620px);min-width:0;box-sizing:border-box;overflow:auto;overflow-x:hidden}.fnc-embedded-map>.fnc-map-page:has(.fnc-map-scroll){height:100%;min-height:0}.fnc-embedded-map .fnc-map-page>.fnc-map-frame{flex:1 1 0;min-height:120px}.fnc-embedded-map .fnc-map-page>.fnc-map-scroll,.fnc-embedded-map .fnc-map-frame>.fnc-map-scroll{flex:1 1 0;height:auto;min-height:120px}.fnc-embedded-map .fnc-map-tools{flex-wrap:wrap}.fnc-embedded-map .fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure{max-width:min(260px,calc((100% - 8px)/2))}.fnc-embedded-map .fnc-holo-disclosure[data-holo-key="holo_status"],.fnc-embedded-map .fnc-holo-disclosure[data-holo-key="holo_traffic"]{margin-left:auto}.fnc-embedded-map .fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_status"]>.fnc-holo-panel,.fnc-embedded-map .fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure[data-holo-key="holo_traffic"]>.fnc-holo-panel{left:auto;right:0}'+
      '.fnc-full-search{display:flex;gap:4px;flex-wrap:wrap;min-width:0}.fnc-full-search input,.fnc-full-search select,.fnc-map-fullscreen{box-sizing:border-box;font:inherit;font-size:12px;padding:7px;min-width:0;max-width:180px;border:1px solid #394454;border-radius:7px;background:#222c3a;color:#e7eaf0}.fnc-holographic .fnc-map-canvas>svg>path.unknown{stroke:#94a3b8;stroke-dasharray:3 5;opacity:.7}.fnc-map-minimap{display:block;width:132px;height:58px;max-width:100%;border:1px solid #23566c;border-radius:6px;background:#0a1c2a;flex:none}.fnc-map-fullscreen{cursor:pointer}.fnc-map-found{outline:3px solid #f6cf73!important;outline-offset:3px}.fnc-embedded-map:fullscreen,.fnc-map-dialog-content:fullscreen{height:100%!important;width:100%;padding:12px;box-sizing:border-box;background:#071522}.fnc-map-dialog-content:fullscreen>.fnc-map-page:has(.fnc-map-scroll){height:100%;min-height:0}.fnc-map-dialog-content:fullscreen .fnc-map-scroll{flex:1 1 0;height:auto}.fnc-map-scopes{display:flex;gap:4px;flex-wrap:wrap;flex:none}.fnc-map-scopes button{font:inherit;font-size:12px;padding:7px 10px;border:1px solid #394454;border-radius:7px;cursor:pointer}.fnc-map-scopes button[aria-pressed="true"]{outline:2px solid #03a9f4;outline-offset:-2px;font-weight:600}.fnc-map-offline{display:flex;align-items:center;gap:5px;font-size:12px;white-space:nowrap;cursor:pointer}.fnc-full-map-scroll{touch-action:none;overscroll-behavior:contain;cursor:grab}.fnc-full-legend{display:flex;flex-direction:column;gap:4px;font-size:11px;white-space:nowrap}.fnc-full-legend span{display:flex;align-items:center;gap:6px}.fnc-full-legend i{width:20px;border-top:2px solid #53c9f5}.fnc-full-legend i.wlan{border-top:2px dashed #dfa76a}.fnc-full-section-label{fill:currentColor;font:600 19px sans-serif}.fnc-full-group-panel{fill:#4ebde90a;stroke:#4ebde937;stroke-width:1}.fnc-full-group-panel[data-medium="wlan"]{fill:#dfa76a08;stroke:#dfa76a44}.fnc-full-group-panel[data-medium="unknown"]{fill:#94a3b80a;stroke:#94a3b837}.fnc-full-section-label[data-medium]{font-size:15px;fill:#78cfe9}.fnc-full-section-label[data-medium="wlan"]{fill:#e2b37a}.fnc-full-section-label[data-medium="unknown"]{fill:#9ba9b9}.fnc-full-map-scroll .fnc-map-canvas>svg>path[data-full-stroke="client"]{stroke-width:1.75;stroke-linecap:round;stroke-linejoin:round}.fnc-full-map-scroll .fnc-map-canvas>svg>path[data-full-stroke="infrastructure"]{stroke-width:3;stroke-linecap:round;stroke-linejoin:round}.fnc-full-map-scroll .fnc-map-canvas>svg>path.lan{stroke:#53c9f5;stroke-dasharray:none}.fnc-full-map-scroll .fnc-map-canvas>svg>path.wlan{stroke:#dfa76a;stroke-dasharray:6 5}.fnc-full-map-scroll .fnc-map-canvas>svg>path.unknown{stroke:#91a5b5;stroke-dasharray:2 5}.fnc-full-map-scroll .fnc-map-canvas>svg>path.fnc-full-muted{opacity:.13}.fnc-full-map-scroll .fnc-map-canvas>svg>path[data-full-merged]{pointer-events:none}.fnc-full-map-scroll .fnc-map-canvas>svg>path[data-full-edge-type]:not(.fnc-full-active){opacity:0;pointer-events:stroke}.fnc-full-map-scroll .fnc-map-canvas>svg>path.fnc-full-active{stroke-width:4;opacity:1}.fnc-full-map-scroll.fnc-map-dragging,.fnc-full-map-scroll.fnc-map-dragging *{cursor:grabbing!important;user-select:none}'+
      this._fullMapBackgroundStyles();
  }
  _renderEmbeddedMap(view){
    const esc=v=>this._esc(v),t=k=>esc(this._t(k));
    if(!this._overviewRoot){this._overviewRoot=this.ownerDocument.createElement("div");this.append(this._overviewRoot);}
    if(!this._embeddedContent){
      this._stopGroupResize();
      this._overviewRoot.innerHTML='<ha-card class="fnc-card"><div class="fnc-wrap"><div class="fnc-embedded-map"></div></div></ha-card><style>'+this._cardStyles()+'</style>';
      this._embeddedContent=this._overviewRoot.querySelector(".fnc-embedded-map");
      this._embeddedMarkup=null;
    }
    const content=this._embeddedContent;
    content.style.setProperty("--fnc-embedded-height",networkCenterMapHeight(this.config.height)+"px");
    const markup=(this._error?'<p class="fnc-error">'+esc(this._error)+'</p>':"")+
      (this._data?this._mapHtml(view):'<p>'+t("loading")+'</p>');
    this._syncMapContent(content,markup,"_embeddedMarkup",true);
    this._applyPalette();
  }
  render(searchOnly=false){
    if(!this.config)return;
    if(this._standaloneMap){this._renderEmbeddedMap(this._view());return;}
    this._embeddedContent=null;this._embeddedMarkup=null;
    const activeSearch=this.querySelector(".fnc-search");
    const restoreFocus=!searchOnly&&activeSearch&&this.contains(document.activeElement)&&document.activeElement===activeSearch;
    const selectionStart=restoreFocus?activeSearch.selectionStart:null;
    const selectionEnd=restoreFocus?activeSearch.selectionEnd:null;
    const esc=v=>this._esc(v),t=(k,p)=>esc(this._t(k,p)),data=this._data,view=this._view();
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
      return '<section class="fnc-group"><button class="fnc-group-head" data-group="'+esc(id)+'"><span><strong>'+esc(c.name||c.mac)+'</strong><small>'+t(groupInfo.get(id).device_count===1?"assigned_one":"assigned_count",{count:groupInfo.get(id).device_count})+'</small></span><b>'+(expanded?"−":"+")+'</b></button>'+(expanded?'<div class="fnc-group-items">'+(visible.map(item).join("")||'<span class="fnc-empty">'+t("no_devices")+'</span>')+'</div>':"")+'</section>';
    }).join("");
    const offlineDevices=view.offline;
    const otherVisible=other.filter(shown);
    // Complete IPv4 queries are exact device lookups, not component-group filters.
    // Keep the associated component as context only; never display its full group.
    const searchResults=search?nodes.filter(shown):[];
    const searchResultHtml=searchResults.map(n=>{
      const owner=n.peer;
      const onlineState=this._online(n);
      const stateLabel=onlineState===true?t("online"):onlineState===false?t("offline"):"";
      return '<button class="fnc-exact-result" data-device="'+esc(this._id(n))+'">'+
        '<span class="fnc-exact-main"><span class="fnc-dot '+(onlineState===true?"on":"")+'"></span><span class="fnc-exact-text">'+
        '<strong>'+esc(n.name||n.mac||n.ip_address)+'</strong><small>'+esc(this._kindLabel(n))+(stateLabel?' · '+stateLabel:"")+'</small></span></span>'+
        (owner?.name?'<span class="fnc-exact-owner"><span>'+t("peer")+'</span><strong>'+esc(owner.name)+'</strong></span>':'')+
        '</button>';
    }).join("");
    const resultTiles=search?"":tiles;
    const resultOther=search?searchResultHtml:offlineDevices.filter(shown).map(item).join("");
    const unassignedHtml=!search&&otherVisible.length?'<h3 class="fnc-unassigned-heading">'+t("other")+'</h3><div class="fnc-unassigned">'+otherVisible.map(item).join("")+'</div>':"";
    if(searchOnly){
      const groupContainer=this.querySelector(".fnc-groups");
      const otherContainer=this.querySelector(".fnc-other");
      if(groupContainer)groupContainer.innerHTML=resultTiles;
      if(otherContainer)otherContainer.innerHTML=resultOther;
      const unassignedContainer=this.querySelector(".fnc-unassigned-container");
      if(unassignedContainer)unassignedContainer.innerHTML=unassignedHtml;
      const groupHeading=this.querySelector(".fnc-groups-heading");
      const otherHeading=this.querySelector(".fnc-other-heading");
      if(groupHeading){groupHeading.textContent=search?"":this._t("groups");groupHeading.style.display=search?"none":"";}
      if(otherHeading)otherHeading.textContent=search?this._t("search_results"):this._t("offline_devices");
      this._bindResultClicks(nodes);
      this._applyPalette();
      return;
    }
    const allCount=summary.total;
    const stats=[[t("total"),allCount],[t("connections"),connectionCount],[t("online"),online],[t("offline"),offline]];
    if(!this._overviewRoot){this._overviewRoot=this.ownerDocument.createElement("div");this.append(this._overviewRoot);}
    this._overviewRoot.innerHTML='<ha-card class="fnc-card"><div class="fnc-wrap"><h2>'+esc(this.config.title||"Network Center")+'</h2>'+
      '<div class="fnc-stats">'+stats.map(([label,value])=>'<div class="fnc-stat"><strong>'+esc(value)+'</strong><small>'+label+'</small></div>').join("")+'</div>'+
      '<div class="fnc-meta"><span>'+t("router")+': '+esc(summary.router)+'</span><span>'+t("switch")+': '+esc(summary.switch)+'</span><span>'+t("repeater")+': '+esc(summary.repeater)+'</span>'+(summary.access_point?'<span>'+t("access_point")+': '+esc(summary.access_point)+'</span>':"")+'</div>'+
      '<div class="fnc-actions"><button class="fnc-map-toggle" type="button" aria-haspopup="dialog" '+(!data?'disabled':'')+'>'+t("open_map")+'</button></div>'+
      (this._error?'<p class="fnc-error">'+esc(this._error)+'</p>':"")+
      (!data?'<p>'+t("loading")+'</p>':
      '<div class="fnc-controls"><input class="fnc-search" type="search" placeholder="'+t("search")+'" value="'+esc(this._search)+'"><select class="fnc-filter"><option value="all">'+t("all")+'</option><option value="router">'+t("router")+'</option><option value="switch">'+t("switches")+'</option><option value="repeater">'+t("repeater")+'</option><option value="access_point">'+t("access_points")+'</option><option value="device">'+t("devices")+'</option></select></div>'+
      '<h3 class="fnc-groups-heading">'+(search?"":this._t("groups"))+'</h3><div class="fnc-groups">'+resultTiles+'</div><h3 class="fnc-other-heading">'+(search?this._t("search_results"):this._t("offline_devices"))+'</h3><div class="fnc-other">'+resultOther+'</div><div class="fnc-unassigned-container">'+unassignedHtml+'</div>'+
      '<footer>'+t("footer")+'</footer>')+
      '</div></ha-card><style>'+
      this._cardStyles()+'</style>';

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
  _stopGroupResize(){
    this._groupResizeObserver?.disconnect();
    this._groupResizeObserver=null;
    this._groupResizeTarget=null;
    this._groupObservedWidth=null;
    if(this._groupMeasureFrame!=null&&typeof cancelAnimationFrame==="function")cancelAnimationFrame(this._groupMeasureFrame);
    this._groupMeasureFrame=null;
  }
  _scheduleGroupMeasure(){
    if(!this._active||this._groupMeasureFrame!=null||typeof requestAnimationFrame!=="function")return;
    this._groupMeasureFrame=requestAnimationFrame(()=>{
      this._groupMeasureFrame=null;
      if(this._active)this._measureGroupWidths();
    });
  }
  _observeGroupWidths(){
    const grid=this.querySelector(".fnc-groups");
    if(this._groupResizeTarget!==grid){
      this._stopGroupResize();
      this._groupResizeTarget=grid;
      if(grid&&this._active&&typeof ResizeObserver!=="undefined"){
        this._groupResizeObserver=new ResizeObserver(()=>{
          if(!this._active||this._groupResizeTarget!==grid)return;
          const width=grid.clientWidth;
          // Ignore height changes caused by expanding groups or measuring labels.
          if(width!==this._groupObservedWidth){
            this._groupObservedWidth=width;
            if(width>0)this._scheduleGroupMeasure();
          }
        });
        this._groupResizeObserver.observe(grid);
      }
    }
    this._measureGroupWidths();
    this._scheduleGroupMeasure();
  }
  _measureGroupWidths(){
    const grid=this.querySelector(".fnc-groups");
    if(!grid)return;
    if(this._groupMinWidth)grid.style.setProperty("--fnc-group-min-width",this._groupMinWidth);
    // HA can attach the card while its containing view is still hidden.
    // Do not cache zero-width measurements from that initial layout.
    if(!grid.clientWidth)return;
    let widest=0;
    for(const button of grid.querySelectorAll(".fnc-group-head")){
      const probe=button.cloneNode(true);
      try{
        Object.assign(probe.style,{position:"absolute",visibility:"hidden",width:"max-content",maxWidth:"none",minWidth:"0",boxSizing:"border-box",left:"0",right:"auto",top:"0",bottom:"auto"});
        grid.appendChild(probe);
        widest=Math.max(widest,probe.offsetWidth||0);
      }finally{probe.remove();}
    }
    if(widest>0){
      const width=Math.ceil(widest)+"px";
      if(this._groupMinWidth!==width){
        this._groupMinWidth=width;
        grid.style.setProperty("--fnc-group-min-width",width);
      }
    }
  }
  _bindResultClicks(nodes){
    this._observeGroupWidths();
    this.querySelectorAll("[data-group]").forEach(b=>b.addEventListener("click",()=>{const id=b.dataset.group;if(this._expanded.has(id))this._expanded.delete(id);else this._expanded.add(id);this.render();}));
    this._bindMapClicks(this._overviewRoot||this);
    this._bindDeviceClicks(this._overviewRoot||this);
  }
  _highlightFullMapNode(root,id){
    const graph=this._mapGraph(this._view());
    if(!graph?.full)return;
    const canvas=root.querySelector(".fnc-map-canvas");
    if(!canvas)return;
    for(const path of canvas.querySelectorAll("[data-full-merged]"))path.classList.toggle("fnc-full-muted",Boolean(id));
    for(const path of canvas.querySelectorAll("[data-edge-index]")){
      const edge=graph.edges[Number(path.dataset.edgeIndex)];
      const active=Boolean(id&&edge&&(edge.source===id||edge.target===id));
      path.classList.toggle("fnc-full-muted",Boolean(id)&&!active);
      path.classList.toggle("fnc-full-active",active);
    }
  }
  _bindFullMapHighlight(root){
    const canvas=root.querySelector?.(".fnc-full-map-scroll .fnc-map-canvas");
    if(!canvas||canvas._fniHighlightBound)return;
    canvas._fniHighlightBound=true;
    for(const node of canvas.querySelectorAll("[data-map-node]")){
      const highlight=()=>this._highlightFullMapNode(root,node.dataset.mapNode);
      const clear=()=>this._highlightFullMapNode(root,null);
      node.addEventListener("pointerenter",highlight);
      node.addEventListener("pointerleave",clear);
      node.addEventListener("focus",highlight);
      node.addEventListener("blur",clear);
    }
  }
  _bindMapClicks(root){
    this._bindFullMapHighlight(root);
    root.querySelectorAll("[data-dns-node]").forEach(b=>b.addEventListener("click",()=>{
      this._selectedDns=b.dataset.dnsNode;
      this._renderDeviceMap();
      this._deviceMapRoot()?.querySelector("[data-dns-back]")?.focus({preventScroll:true});
    }));
    root.querySelectorAll("[data-dns-back]").forEach(b=>b.addEventListener("click",()=>{
      const id=this._selectedDns;
      this._selectedDns=null;
      this._renderDeviceMap();
      Array.from(this._deviceMapRoot()?.querySelectorAll("[data-dns-node]")||[])
        .find(node=>node.dataset.dnsNode===id)?.focus({preventScroll:true});
    }));
    root.querySelectorAll("[data-component]").forEach(b=>b.addEventListener("click",()=>this._selectMapComponent(b.dataset.component)));
    root.querySelectorAll("[data-map-back]").forEach(b=>b.addEventListener("click",()=>this._selectMapComponent(null)));
    root.querySelectorAll("[data-device-back]").forEach(b=>b.addEventListener("click",()=>this._backMapDevice()));
    root.querySelectorAll("[data-info-diagnostics]").forEach(d=>d.addEventListener("toggle",()=>{if(d.isConnected)this._infoDiagnosticsOpen=d.open;}));
    root.querySelectorAll("[data-map-zoom]").forEach(b=>b.addEventListener("click",()=>this._changeMapZoom(b.dataset.mapZoom,root)));
    root.querySelectorAll("[data-map-scope]").forEach(b=>b.addEventListener("click",()=>this._selectMapScope(b.dataset.mapScope)));
    root.querySelectorAll("[data-map-offline]").forEach(b=>b.addEventListener("change",()=>{
      this._mapShowOffline=b.checked;this._mapAutoFit=true;this._renderDeviceMap();
    }));
  }
  _bindDeviceClicks(root){
    root.querySelectorAll("[data-device]").forEach(b=>b.addEventListener("click",()=>{
      const n=this._view().nodes.find(x=>x.id===b.dataset.device);
      if(!n)return;
      if((this._mapDialog?.open&&this._mapDialog.contains(b))||this._standaloneMap){
        this._openMapDevice(n.id);
      }else{
        this._openMap(n.id);
      }
    }));
  }
}
if(!customElements.get("fritz-network-insight-map-card"))customElements.define("fritz-network-insight-map-card",FritzNetworkInsightMapCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="fritz-network-insight-map-card"))window.customCards.push({type:"fritz-network-insight-map-card",name:"FRITZ!Box Network Insight Map",description:"Network Center using existing integration data"});

class FritzNetworkInsightMapCardEditor extends HTMLElement {
  setConfig(config){
    this._config={title:"Network Center",theme:"auto",design:"modern-dark",display_mode:"network_center",height:620,map_layout:"classic",holographic_glow:true,holographic_grid:true,holographic_legend:true,holographic_status:true,holographic_summary:true,holographic_traffic:true,heading_color:"",background_color:"",animate_connections:true,...config};
    this._render();this._loadEntries();
  }
  set hass(hass){
    const changed=this._hass?.connection!==hass?.connection;
    this._hass=hass;
    if(changed){this._entries=null;this._entryError=false;this._entryRequest=null;}
    this._render();this._loadEntries();
  }
  connectedCallback(){this._loadEntries();}
  async _loadEntries(){
    if(!this._hass||!this._config||this._entryRequest||this._entries||this._entryError)return;
    const token={};this._entryRequest=token;
    try{
      const response=await this._hass.callWS({type:"call_service",domain:"fritzbox_network_insight",service:"network_center_entries",service_data:{},return_response:true});
      if(this._entryRequest!==token)return;
      const data=response?.response??response?.service_response??response;
      if(!Array.isArray(data?.entries))throw Error("Invalid network instance list");
      this._entries=data.entries.filter(e=>typeof e?.entry_id==="string"&&e.entry_id&&typeof e.label==="string");
    }catch(error){
      if(this._entryRequest===token)this._entryError=true;
    }finally{
      if(this._entryRequest===token){this._entryRequest=null;this._render();}
    }
  }
  _entryOptions(){
    const t=(k,p)=>networkCenterText(this._hass,k,p);
    const options=[{value:"__automatic__",label:t("entry_auto")}];
    for(const entry of this._entries||[])options.push({value:entry.entry_id,label:entry.label});
    const selected=this._config?.entry_id;
    if(selected&&!options.some(e=>e.value===selected))options.push({value:selected,label:t("entry_missing",{id:selected})});
    return options;
  }
  _render(){
    if(!this._hass||!this._config)return;
    const t=k=>networkCenterText(this._hass,k);
    if(!this._form){
      this.innerHTML='<ha-form></ha-form><p class="fnc-editor-entry-note" style="font-size:12px;opacity:.8" role="status"></p><button class="fnc-editor-retry" type="button" hidden></button><p class="fnc-editor-note" style="font-size:12px;opacity:.8"></p>';
      this._form=this.querySelector("ha-form");
      this._form.addEventListener("value-changed",ev=>{
        ev.stopPropagation();
        const value={...ev.detail.value};
        // The slider emits numeric values. Never persist an incomplete or
        // out-of-range height from the optional numeric input.
        if(Object.hasOwn(value,"height")&&
          (!Number.isFinite(value.height)||value.height<300||value.height>1200))return;
        // An empty selection means automatic selection. Keep the saved ID
        // on unrelated edits, including while the list is still loading.
        const config={...this._config,...value};
        if(config.entry_id==="__automatic__"||config.entry_id===""||config.entry_id==null)delete config.entry_id;
        this._config=config;
        this.dispatchEvent(new CustomEvent("config-changed",{detail:{config},bubbles:true,composed:true}));
        this._render();
      });
      this.querySelector(".fnc-editor-retry").addEventListener("click",()=>{
        this._entries=null;this._entryError=false;this._render();this._loadEntries();
      });
    }
    const note=this.querySelector(".fnc-editor-note");note.textContent=t("editor_note");
    const entryNote=this.querySelector(".fnc-editor-entry-note");
    entryNote.textContent=this._entryError?t("entry_error"):!this._entries?t("entry_loading"):this._entries.length===0?t("entry_empty"):this._entries.length>1&&!this._config.entry_id?t("entry_multiple"):"";
    const retry=this.querySelector(".fnc-editor-retry");
    retry.hidden=!this._entryError;retry.textContent=t("entry_retry");
    const form=this._form;form.hass=this._hass;
    form.data={entry_id:this._config.entry_id||"__automatic__",display_mode:this._config.display_mode==="map"?"map":"network_center",height:networkCenterMapHeight(this._config.height),title:this._config.title,theme:this._config.theme,design:this._config.design,heading_color:this._config.heading_color,background_color:this._config.background_color,animate_connections:this._config.animate_connections!==false,map_layout:this._config.map_layout==="holographic"?"holographic":"classic",holographic_glow:this._config.holographic_glow!==false,holographic_grid:this._config.holographic_grid!==false,holographic_legend:this._config.holographic_legend!==false,holographic_status:this._config.holographic_status!==false,holographic_summary:this._config.holographic_summary!==false,holographic_traffic:this._config.holographic_traffic!==false};
    const labels={entry_id:"entry",display_mode:"display_mode",height:"map_height",title:"title",theme:"theme",design:"design",map_layout:"map_layout",holographic_glow:"holographic_glow",holographic_grid:"holographic_grid",holographic_legend:"holographic_legend",holographic_status:"holographic_status",holographic_summary:"holographic_summary",holographic_traffic:"holographic_traffic",animate_connections:"animate",heading_color:"heading_color",background_color:"background_color"};
    form.computeLabel=schema=>t(labels[schema.name]||schema.name);
    form.schema=[
      {name:"entry_id",selector:{select:{mode:"dropdown",options:this._entryOptions()}}},
      {name:"display_mode",selector:{select:{mode:"dropdown",options:[{value:"network_center",label:t("display_network_center")},{value:"map",label:t("display_map_only")}]}}},
      ...(form.data.display_mode==="map"?[{name:"height",selector:{number:{min:300,max:1200,step:10,mode:"slider",unit_of_measurement:"px"}}}]:[{name:"title",selector:{text:{}}}]),
      {name:"theme",selector:{select:{mode:"dropdown",options:[{value:"auto",label:t("auto")},{value:"light",label:t("light")},{value:"dark",label:t("dark")}]}}},
      {name:"design",selector:{select:{mode:"dropdown",options:[{value:"modern-dark",label:t("modern_dark")},{value:"modern-light",label:t("modern_light")},{value:"lcars",label:t("lcars")},{value:"cyber",label:t("cyber")},{value:"custom",label:t("custom")}]}}},
      {name:"map_layout",selector:{select:{mode:"dropdown",options:[{value:"classic",label:t("map_classic")},{value:"holographic",label:t("map_holographic")}]}}},
      ...(form.data.map_layout==="holographic"?[{name:"holographic_glow",selector:{boolean:{}}},{name:"holographic_grid",selector:{boolean:{}}},{name:"holographic_legend",selector:{boolean:{}}},{name:"holographic_status",selector:{boolean:{}}},{name:"holographic_summary",selector:{boolean:{}}},{name:"holographic_traffic",selector:{boolean:{}}}]:[]),
      {name:"animate_connections",selector:{boolean:{}}},
      {name:"heading_color",selector:{text:{placeholder:t("heading_placeholder")}}},
      {name:"background_color",selector:{text:{placeholder:t("background_placeholder")}}}
    ];
  }
}
if(!customElements.get("fritz-network-insight-map-card-editor"))customElements.define("fritz-network-insight-map-card-editor",FritzNetworkInsightMapCardEditor);
