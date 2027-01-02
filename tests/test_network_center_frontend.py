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

    def test_full_map_backend_projection_and_gestures(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card.setConfig({display_mode:'map',map_layout:'holographic'});
card._hass={language:'de'};
const nodes=[{id:'a',kind:'router',name:'Router',online:true},
 {id:'b',kind:'device',name:'PC',online:true},{id:'c',kind:'device',name:'Offline',online:false},
 {id:'d',kind:'device',name:'Unknown',online:null}];
const link={source:'a',target:'b',medium:'lan',evidence:'backend-only',physical_link_confirmed:false};
card._data={network_center:{schema_version:1,nodes,component_ids:['a'],
 groups:[{component_id:'a',device_count:1,device_ids:['b']}],offline_ids:['c'],unassigned_ids:['d'],
 unassigned_count:1,component_edges:[],layout_rows:[['a']],stats:{total:4},
 full_view:{node_ids:['a','b','c','d'],edges:[link],layout_rows:[['a'],['b'],['d'],['c']],offline_ids:['c']}}};
let view=card._view();assert.equal(card._mapGraph(view).nodes.length,1);
assert(card._mapHtml(view).includes('data-map-scope="all"'));
card._mapScope='all';
const g=card._mapGraph(view),snapshot=JSON.stringify(card._data);
assert.equal(g.nodes.length,4);assert.equal(g.edges.length,1);assert.equal(g.edges[0],link);
let html=card._mapHtml(view);assert(html.includes('fnc-full-map-scroll'));
// The perspective background belongs to the scroll viewport (not the
// transformed drawing). Full fit, panning and zoom cannot uncover margins.
const css=card._cardStyles();
const viewportGrid=css.match(/\.fnc-holographic\.fnc-holo-grid \.fnc-full-map-scroll\s*\{([^}]+)\}/)[1];
assert(viewportGrid.includes('repeating-conic-gradient'));
assert(viewportGrid.includes('background-size:100% 100%'));
assert(viewportGrid.includes('background-attachment:scroll'));
assert(css.match(/\.fnc-holographic\.fnc-holo-grid \.fnc-full-map-scroll \.fnc-map-canvas:before\s*\{\s*content:none;/));
assert(css.includes('.fnc-holographic.fnc-holo-grid .fnc-map-canvas:before{inset:-55%'));
card.config.holographic_grid=false;
assert(!card._mapHtml(view).includes('fnc-holo-grid'));
card.config.holographic_grid=true;
assert(html.includes('data-map-node="a" data-device="a"'));
assert(html.includes('data-map-node="d"'));assert(html.includes('data-map-node="c"'));
assert(!html.includes('data-motion-edge'));
assert(html.includes('data-map-minimap'));assert(html.includes('data-full-map-search'));
card._mapSearch='offline';assert.equal(card._fullMapSearchMatches(view)[0].id,'c');
assert(card._fullMapSearchOptions(view).includes('Offline'));
card._mapShowOffline=false;assert.equal(card._fullMapSearchMatches(view).length,0);
card._mapShowOffline=true;card._mapSearch='';
card._mapShowOffline=false;assert.equal(card._mapGraph(view).nodes.length,3);
assert.equal(card._mapGraph(view).edges[0],link);card._mapShowOffline=true;
const geometry=card._graphGeometry(g,800,400,1);
const same=card._graphGeometry(g,1500,700,1);assert.equal(same.width,geometry.width);assert.equal(same.height,geometry.height);
assert.equal(JSON.stringify([...same.positions]),JSON.stringify([...geometry.positions]));
assert.equal(JSON.stringify(card._data),snapshot);
// Multiple backend groups with both media, chained switches and a long
// infrastructure cross-link. Visual layout may change, topology must not.
const originalData=card._data;
const comps=['r','s','w','t'];
const groupMembers={r:['r1','r2','r3','r4','r5','r6','r7','r8'],
 s:['s1','s2','s3','s4'],w:['w1','w2'],t:['t1']};
const allNodes=[...comps.map((id,i)=>({id,name:id,online:true,kind:i===0?'router':i===2?'repeater':'switch'})),
 ...Object.values(groupMembers).flat().map(id=>({id,name:id,online:true,kind:'device'})),
 {id:'loose',name:'Unassigned',online:true,kind:'device'},
 {id:'off',name:'Offline',online:false,kind:'device'}];
const edge=(source,target,medium)=>({source,target,medium,evidence:'backend-only',physical_link_confirmed:false});
const infra=[edge('r','s','lan'),edge('r','w','wlan'),edge('s','t','lan'),edge('r','t','wlan')];
const links=[...infra,...Object.entries(groupMembers).flatMap(([owner,ids])=>ids.map((id,i)=>edge(owner,id,i%2?'wlan':'lan')))];
const rows=[['r'],['s','w'],['t']];
card._data={network_center:{schema_version:1,nodes:allNodes,component_ids:comps,
 groups:comps.map(id=>({component_id:id,device_count:groupMembers[id].length,device_ids:groupMembers[id]})),
 offline_ids:['off'],unassigned_ids:['loose'],unassigned_count:1,component_edges:infra,
 layout_rows:rows,stats:{total:allNodes.length},full_view:{node_ids:allNodes.map(n=>n.id),edges:links,
 layout_rows:[...rows,...Object.values(groupMembers),['loose'],['off']],offline_ids:['off']}}};
const before=JSON.stringify(card._data),gg=card._mapGraph(card._view()),geom=card._graphGeometry(gg,1000,800,1);
assert.deepEqual(Array.from(gg.edges),links);
assert.equal(geom.positions.size,allNodes.length);
// The infrastructure stays in a central backbone; each supplied row
// has two visual wings without changing ownership or edges.
assert(geom.positions.get('s').x<geom.positions.get('w').x);
assert(geom.positions.get('s').y===geom.positions.get('w').y);
assert(geom.positions.get('r').y<geom.positions.get('s').y);
assert(geom.positions.get('t').y>geom.positions.get('s').y);
assert(geom.positions.get('r').y<geom.positions.get('t').y);
for(const [owner,ids] of Object.entries(groupMembers)){
 const root=geom.positions.get(owner),block=geom.blocks.get(owner);
 for(const id of ids){
  const pos=geom.positions.get(id),placement=geom.owners.get(id);
  assert.equal(placement.id,owner);
  assert.equal(placement.medium,links.find(e=>e.source===owner&&e.target===id).medium);
  const panel=geom.panels.find(p=>p.owner===owner&&p.medium===placement.medium);
  assert(placement.side>0?pos.x-pos.width/2>root.x+root.width/2:pos.x+pos.width/2<root.x-root.width/2);
  assert(pos.x-pos.width/2>=panel.x&&pos.x+pos.width/2<=panel.x+panel.width);
  assert(pos.y>=panel.y&&pos.y+pos.height<=panel.y+panel.height);
  assert(pos.y+pos.height<=block.bottom);
  assert(pos.width<root.width&&pos.height<root.height);
 }
}
function sampleFullPath(path){
 const points=[];
 let from;
 for(const match of path.matchAll(/([MLQC])\s*([^MLQC]*)/g)){
  const nums=match[2].trim().split(/\s+/).map(Number);
  const to=nums.slice(-2);
  if(match[1]==='M')points.push(to);
  else{
   // Sample by control-polygon length, including sharp turns.
   let length=0,last=from;
   for(let j=0;j<nums.length;j+=2){
    length+=Math.hypot(nums[j]-last[0],nums[j+1]-last[1]);
    last=nums.slice(j,j+2);
   }
   const samples=Math.max(1,Math.ceil(length/3));
   for(let i=1;i<=samples;i++){
    const t=i/samples,v=1-t;
    const point=match[1]==='Q'?[v*v*from[0]+2*v*t*nums[0]+t*t*to[0],v*v*from[1]+2*v*t*nums[1]+t*t*to[1]]
     :match[1]==='C'?[v*v*v*from[0]+3*v*v*t*nums[0]+3*v*t*t*nums[2]+t*t*t*to[0],v*v*v*from[1]+3*v*v*t*nums[1]+3*v*t*t*nums[3]+t*t*t*to[1]]
     :[v*from[0]+t*to[0],v*from[1]+t*to[1]];
    points.push(point);
   }
  }
  from=to;
 }
 return points;
}
function verifyFullGeometry(geom,links,infra){
for(const [id,p] of geom.positions){
 assert(p.x-p.width/2>=0&&p.x+p.width/2<=geom.width&&p.y>=0&&p.y+p.height<=geom.height);
 for(const [other,q] of geom.positions){
  if(id===other)continue;
  assert(Math.abs(p.x-q.x)>=(p.width+q.width)/2||
   p.y+p.height<=q.y||q.y+q.height<=p.y,'overlapping cards '+id+'/'+other);
 }
}
for(const a of geom.panels)for(const b of geom.panels)if(a!==b){
 assert(a.x+a.width<=b.x||b.x+b.width<=a.x||a.y+a.height<=b.y||b.y+b.height<=a.y,'overlapping media panels');
}
const leftOfBackbone=Math.max(0,...geom.panels.filter(p=>p.side<0).map(p=>p.x+p.width));
const rightOfBackbone=Math.min(geom.width,...geom.panels.filter(p=>p.side>0).map(p=>p.x));
for(const e of links){
 const path=card._mapPath(e,geom);
 assert(path.startsWith('M '));assert(path.includes(' Q ')||path.includes(' C '));
 // Sample the real quadratic/line drawing routes rather than only testing
 // endpoints: no relation may traverse an unrelated device's rectangle.
 const points=sampleFullPath(path);
 for(const [x,y] of points){
  assert(Number.isFinite(x)&&Number.isFinite(y));
  if(infra.includes(e))assert(x>leftOfBackbone&&x<rightOfBackbone,'infrastructure crosses clients');
  for(const [id,p] of geom.positions){
   if(id===e.source||id===e.target)continue;
   assert(!(x>p.x-p.width/2+1&&x<p.x+p.width/2-1&&y>p.y+1&&y<p.y+p.height-1),
    'path crosses unrelated card '+e.source+'/'+e.target+'/'+id);
  }
 }
 if(infra.includes(e)&&geom.blocks.get(e.source).band!==geom.blocks.get(e.target).band){
  assert(points.every((p,i)=>!i||p[1]>=points[i-1][1]-1e-6),'infrastructure loops back vertically');
  if(Math.abs(geom.blocks.get(e.source).band-geom.blocks.get(e.target).band)===1){
   const direction=Math.sign(points.at(-1)[0]-points[0][0]);
   assert(points.every((p,i)=>!i||direction*(p[0]-points[i-1][0])>=-1e-6),'adjacent link detours sideways');
   assert.equal((path.match(/ C /g)||[]).length,1);
  }
 }

}
}
verifyFullGeometry(geom,links,infra);
assert.notEqual(geom.owners.get('r1').rail,geom.owners.get('r2').rail);
assert.notEqual(geom.owners.get('r1').lead,geom.owners.get('r2').lead);
assert.equal(geom.labels.filter(label=>!label.medium).length,2);
assert.equal(new Set(geom.tracks.values()).size,infra.length);
// A nearest panel must not first rise above its platform rim then dip.
const directEdge=links.find(e=>e.source==='t'&&e.target==='t1');
const directPath=card._mapPath(directEdge,geom);
const initial=directPath.match(/^M ([^ ]+) ([^ ]+) C ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+)/).slice(1).map(Number);
assert(initial[3]>=Math.min(initial[1],initial[7])&&initial[3]<=Math.max(initial[1],initial[7]));
assert(initial[5]>=Math.min(initial[1],initial[7])&&initial[5]<=Math.max(initial[1],initial[7]));
assert.equal(initial[7],geom.owners.get('t1').firstBranch);
assert(!geom.owners.has('loose')&&!geom.owners.has('off'));
assert(geom.labels.some(label=>label.medium==='lan')&&geom.labels.some(label=>label.medium==='wlan'));
const scaled=card._graphGeometry(gg,1000,800,.5);
assert.equal(scaled.width,geom.width*.5);
assert.equal(scaled.positions.get('r1').width,geom.positions.get('r1').width*.5);
assert.equal(scaled.owners.get('r1').rail,geom.owners.get('r1').rail*.5);
assert.equal(JSON.stringify(card._data),before);
const markup=card._mapHtml(card._view());
assert(markup.includes('fnc-full-group-panel" data-medium="lan"'));
assert(markup.includes('fnc-full-group-panel" data-medium="wlan"'));
assert(markup.includes('data-full-edge-type="infrastructure"'));
assert(markup.includes('data-full-edge-type="client"'));
assert(markup.includes('data-full-merged="client:wlan"'));
assert(markup.includes('data-full-merged="infrastructure:lan"'));
const union=card._mergedFullMapPaths(gg,geom);
assert(union['client:wlan'].includes(' Q '));
assert(union['client:lan']);
assert.equal(union['client:unknown'],'');
assert.equal(gg.edges.length,links.length);
assert(markup.includes('fnc-full-legend'));
assert(!markup.includes('data-halo-edge')); // no stacked glows
assert(markup.includes('class="lan" data-edge-index="0"'));
assert(markup.includes('class="wlan" data-edge-index="1"'));
// Focus highlights only the supplied incident edges, never inferred links.
const elements=links.map((e,i)=>({dataset:{edgeIndex:i},flags:{},classList:{toggle(k,v){elements[i].flags[k]=v;}}}));
const fakeRoot={querySelector:()=>({querySelectorAll:()=>elements})};
card._highlightFullMapNode(fakeRoot,'r1');
for(let i=0;i<links.length;i++)assert.equal(elements[i].flags['fnc-full-active'],links[i].target==='r1');
card._highlightFullMapNode(fakeRoot,null);
assert(elements.every(e=>!e.flags['fnc-full-muted']));
// A realistic large LAN/WLAN layout with seven infrastructure nodes,
// 60 assigned end devices, six loose/offline nodes, and a DNS service.
const largeIds=['lr','lf','lk','ls','lx','lw','lt'];
const largeRows=[[largeIds[0]],largeIds.slice(1,5),largeIds.slice(5)];
const sizes=[17,12,11,5,1,14,0];
const largeInfra=[[0,1,'wlan'],[0,2,'wlan'],[0,3,'lan'],[0,4,'lan'],[3,5,'lan'],[3,6,'lan']]
 .map(([a,b,m])=>edge(largeIds[a],largeIds[b],m));
const largeEdges=[...largeInfra],largeGroups=new Map();
for(const [i,id] of largeIds.entries()){
 const members=[];
 for(let j=0;j<sizes[i];j++){
  const child=id+'-'+j,medium=(i===0?j===0:[3,4,6].includes(i))?'lan':'wlan';
  members.push(child);
  // A reversed published edge must still render the same association.
  largeEdges.push(j%2?edge(child,id,medium):edge(id,child,medium));
 }
 largeGroups.set(id,members);
}
const largeLoose=['unknown-device','off1','off2','off3','off4','off5'];
const largeGraph={full:true,componentRows:largeRows,groups:largeGroups,edges:largeEdges,
 rows:[...largeRows,...largeGroups.values(),largeLoose],offlineIds:new Set(largeLoose.slice(1)),
 dnsServers:[{id:'dns'}]};
const largeGeometry=card._graphGeometry(largeGraph,1920,900,1);
assert.equal(largeGeometry.positions.size,74); // 73 devices + independent DNS badge
assert(largeGeometry.width>largeGeometry.height); // suited to landscape display
assert(largeGeometry.owners.get('lr-0').medium==='lan');
assert(largeGeometry.owners.get('lr-1').medium==='wlan');
assert.equal(largeGeometry.blocks.get('lr').side,0);
assert.deepEqual(new Set(largeGroups.get('lr').map(id=>largeGeometry.owners.get(id).side)),new Set([-1,1]));
// A component may use both drawing wings, but every reported medium has
// precisely one panel. Even an unbalanced 1 LAN / 16 WLAN split must
// not create two WLAN boxes or duplicate device-to-parent assignments.
function verifyOnePanelPerMedium(graph,geometry){
 const keys=geometry.panels.map(p=>p.owner+':'+p.medium);
 assert.equal(new Set(keys).size,keys.length,'duplicate owner/medium panel');
 const labels=geometry.labels.filter(label=>label.medium);
 assert.equal(labels.length,geometry.panels.length);
 for(const [owner,members] of graph.groups){
  for(const id of members){
   const placement=geometry.owners.get(id);
   assert.equal(placement.id,owner);
   const pos=geometry.positions.get(id);
   const panel=geometry.panels.find(p=>p.owner===owner&&p.medium===placement.medium);
   assert(panel,'missing owner/medium panel');
   assert.equal(placement.side,panel.side);
   assert(pos.x-pos.width/2>=panel.x&&pos.x+pos.width/2<=panel.x+panel.width);
   assert(pos.y>=panel.y&&pos.y+pos.height<=panel.y+panel.height);
  }
 }
}
verifyOnePanelPerMedium(largeGraph,largeGeometry);
assert.equal(largeGeometry.panels.filter(p=>p.owner==='lr'&&p.medium==='wlan').length,1);
assert.equal(largeGeometry.owners.get('lr-0').side,-1);
assert(largeGroups.get('lr').slice(1).every(id=>largeGeometry.owners.get(id).side===1));
// A heavily populated top-level component with one medium must also
// keep that medium in a single box. No empty panel or new edge is added.
const singleMediaGraph={...largeGraph,edges:largeGraph.edges.map(e=>
 e.source==='lr-0'||e.target==='lr-0'?{...e,medium:'wlan'}:e)};
const singleMediaBefore=JSON.stringify(singleMediaGraph.edges);
const singleMediaGeom=card._graphGeometry(singleMediaGraph,1920,900,1);
verifyOnePanelPerMedium(singleMediaGraph,singleMediaGeom);
assert.equal(singleMediaGeom.panels.filter(p=>p.owner==='lr').length,1);
assert.equal(singleMediaGeom.panels.find(p=>p.owner==='lr').medium,'wlan');
assert.equal(JSON.stringify(singleMediaGraph.edges),singleMediaBefore);
verifyFullGeometry(singleMediaGeom,singleMediaGraph.edges,largeInfra);
// An explicit unknown medium is left as unknown and has its own single panel.
const mixedMediaGraph={...largeGraph,edges:largeGraph.edges.map(e=>
 e.source==='lr-16'||e.target==='lr-16'?{...e,medium:null}:e)};
const mixedMediaGeom=card._graphGeometry(mixedMediaGraph,1920,900,1);
verifyOnePanelPerMedium(mixedMediaGraph,mixedMediaGeom);
assert.deepEqual(new Set(mixedMediaGeom.panels.filter(p=>p.owner==='lr').map(p=>p.medium)),
 new Set(['lan','wlan','unknown']));
assert.equal(mixedMediaGeom.owners.get('lr-16').medium,'unknown');
verifyFullGeometry(mixedMediaGeom,mixedMediaGraph.edges,largeInfra);
assert.equal(new Set(largeGeometry.tracks.values()).size,largeInfra.length);
assert(largeGeometry.positions.has('dns-service:dns'));
assert(!largeGeometry.owners.has('dns-service:dns'));
verifyFullGeometry(largeGeometry,largeEdges,largeInfra);
verifySeparatedInfrastructure(largeGeometry);
// Simulate SVG rim coordinates from the actual holographic DOM. Both
// the measured and fallback routes must remain clear of unrelated cards.
largeGeometry.platformAnchors=new Map([...largeGeometry.positions].map(([id,p])=>[id,{
 left:{x:p.x-p.width*.32,y:p.y+p.height*.48},
 right:{x:p.x+p.width*.32,y:p.y+p.height*.48},
 back:{x:p.x,y:p.y+p.height*.35},
 front:{x:p.x,y:p.y+p.height*.58}
}]));
verifyFullGeometry(largeGeometry,largeEdges,largeInfra);
// Representative topology from the reported U-shaped connections:
// four children of the router, two children of the left switch.
// Distinct infrastructure strokes must neither touch nor cross.
function verifySeparatedInfrastructure(geometry){
 const paths=largeInfra.map(e=>sampleFullPath(card._mapPath(e,geometry)));
 const xAt=(points,y)=>{
  const i=points.findIndex(p=>p[1]>=y);
  if(i<=0)return points[0][0];
  const a=points[i-1],b=points[i],t=(y-a[1])/(b[1]-a[1]||1);
  return a[0]+t*(b[0]-a[0]);
 };
 for(let i=0;i<paths.length;i++)for(let j=i+1;j<paths.length;j++){
  const a=paths[i],b=paths[j],lo=Math.max(a[0][1],b[0][1]),hi=Math.min(a.at(-1)[1],b.at(-1)[1]);
  if(lo>hi)continue;
  const direction=Math.sign(xAt(a,lo)-xAt(b,lo));
  for(let y=lo;y<=hi;y+=2){
   const separation=direction*(xAt(a,y)-xAt(b,y));
   assert(separation>=4,'joined or crossed infrastructure strokes '+i+'/'+j+' at '+y);
  }
 }
}
verifySeparatedInfrastructure(largeGeometry);
const switchClient=largeEdges.find(e=>e.source==='ls'&&e.target==='ls-0');
const switchPath=card._mapPath(switchClient,largeGeometry);
const smooth=switchPath.match(/^M ([^ ]+) ([^ ]+) C ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+) ([^ ]+)/).slice(1).map(Number);
assert.equal(smooth[1],largeGeometry.platformAnchors.get('ls').left.y);
assert.equal(smooth[3],smooth[1]);
assert.equal(smooth[5],smooth[7]);
assert.equal(smooth[7],largeGeometry.owners.get('ls-0').firstBranch);
const ends=largeInfra.slice(0,2).map(e=>card._mapPath(e,largeGeometry).split(' ').slice(-2).map(Number));
assert.notEqual(ends[0][0],ends[1][0]); // separate WLAN destination platforms
// A published same-band cross-link remains a direct horizontal curve
// instead of being dropped or routed through a fictitious parent.
const sameBand=edge('ls','lx','lan'),sameBandReverse=edge('lx','ls','wlan');
const sameBandGraph={...largeGraph,edges:[...largeEdges,sameBand,sameBandReverse]};
const sameBandGeom=card._graphGeometry(sameBandGraph,1920,900,1);
for(const relation of [sameBand,sameBandReverse]){
 const path=card._mapPath(relation,sameBandGeom),points=sampleFullPath(path);
 assert.equal((path.match(/ C /g)||[]).length,1);
 assert(points.every((p,i)=>!i||p[0]>=points[i-1][0]-1e-6));
 assert(points.every(p=>Math.abs(p[1]-points[0][1])<=1e-6));
}
assert.notEqual(card._mapPath(sameBand,sameBandGeom),card._mapPath(sameBandReverse,sameBandGeom));
assert.equal(sameBandGraph.edges.length,largeEdges.length+2);


const unknownGraph={full:true,componentRows:[['a']],groups:new Map([['a',['b','c']]]),
 edges:[edge('a','b',null)],rows:[['a'],['b','c']],offlineIds:new Set(),dnsServers:[]};
const unknownGeom=card._graphGeometry(unknownGraph,800,400,1);
assert.equal(unknownGeom.owners.get('b').medium,'unknown');
assert.equal(unknownGeom.owners.get('c').medium,'unknown');
assert.equal(unknownGraph.edges.length,1); // no edge fabricated for c
assert(card._mergedFullMapPaths(unknownGraph,unknownGeom)['client:unknown']);
card._data=originalData;
// Mock native scroll geometry: zoom is anchored to the point under the cursor.
const handlers={},canvas={style:{}},stage={style:{},querySelector:()=>canvas,
 getBoundingClientRect:()=>({left:10-viewport.scrollLeft,top:20-viewport.scrollTop})};
const viewport={_fniFullGeometry:geometry,clientWidth:300,clientHeight:250,scrollLeft:40,scrollTop:80,
 querySelector:()=>stage,getBoundingClientRect:()=>({left:10,top:20}),
 addEventListener:(type,fn)=>handlers[type]=fn,setPointerCapture(){},classList:{add(){},remove(){}}};
const controls={};
const root={querySelector:s=>s==='.fnc-map-scroll'||s==='.fnc-full-map-scroll'?viewport:
 controls[s]||(controls[s]={setAttribute(k,v){this[k]=v}})};
card._mapZoom=1;
card._zoomFullMap(root,2,110,120);
assert.equal(card._mapZoom,2);assert.equal(canvas.style.transform,'scale(2)');
assert.equal(viewport.scrollLeft,180);assert.equal(viewport.scrollTop,260);
card._bindFullMapGestures(root);assert(handlers.wheel);assert(handlers.pointermove);
function e(overrides={}){
 return {pointerId:1,pointerType:'mouse',button:0,target:{closest:()=>false},
  clientX:100,clientY:100,preventDefault(){this.prevented=true;},
  stopImmediatePropagation(){this.stopped=true;},...overrides};
}
const oldZoom=card._mapZoom;
handlers.wheel(e({deltaX:0,deltaY:-100,deltaMode:0,ctrlKey:false,shiftKey:false}));
assert(card._mapZoom>oldZoom);assert.equal(card._mapAutoFit,false);
const left=viewport.scrollLeft,top=viewport.scrollTop;
handlers.wheel(e({deltaX:12,deltaY:14,deltaMode:0,ctrlKey:false,shiftKey:false}));
assert.equal(viewport.scrollLeft,left+12);assert.equal(viewport.scrollTop,top+14);
handlers.pointerdown(e());
const dragTop=viewport.scrollTop;
handlers.pointermove(e({clientY:60}));
assert.equal(viewport.scrollTop,dragTop+40);assert(viewport._fniDragging);
handlers.pointerup(e());assert(!viewport._fniDragging);
const ignored=e({detail:1});handlers.click(ignored);assert(ignored.stopped);
// Starting another tap must not suppress a legitimate device click.
handlers.pointerdown(e({target:{closest:()=>true}}));
const tap=e({detail:1});handlers.click(tap);assert(!tap.stopped);
// Two touch points zoom around their midpoint, not around the page origin.
card._mapZoom=1;
handlers.pointerdown(e({pointerType:'touch',pointerId:1,clientX:80,clientY:100}));
handlers.pointerdown(e({pointerType:'touch',pointerId:2,clientX:120,clientY:100}));
handlers.pointermove(e({pointerType:'touch',pointerId:2,clientX:160,clientY:100}));
assert.equal(card._mapZoom,2);
handlers.pointerup(e({pointerType:'touch',pointerId:1}));
handlers.pointercancel(e({pointerType:'touch',pointerId:2}));
assert(!viewport._fniDragging);
// A stale backend can still render the original infrastructure view safely.
delete card._data.network_center.full_view;view=card._view();
assert.equal(card._mapGraph(view).nodes.length,1);assert(!card._mapHtml(view).includes('data-map-scope="all"'));
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_map_card_subscribes_without_polling_or_service_calls(self):
        source = (WWW / "fritz-network-insight-map-card.js").read_text()
        card_source = source.split("class FritzNetworkInsightMapCardEditor")[0]
        for forbidden in ("setInterval", "setTimeout", "callWS(", "callService(", "refresh_seconds"):
            self.assertNotIn(forbidden, card_source)
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
(async()=>{
 const card=new (registry.get('fritz-network-insight-map-card'))();
 card.setConfig({entry_id:'a',refresh_seconds:15});
 card._active=true;
 card._closeMap=()=>{};
 let renders=0;
 card.render=()=>renders++;
 // The card runs in a VM realm: wait for all cross-realm promise jobs.
 const settle=()=>new Promise(resolve=>setImmediate(resolve));
 const calls=[];
 const connection={subscribeMessage(callback,message){
   let resolve;
   const call={callback,message,stopped:0};
   calls.push(call);
   const p=new Promise(r=>resolve=r);
   call.finish=()=>resolve(()=>{call.stopped++;});
   return p;
 }};
 const valid={network_center:{schema_version:1,nodes:[],component_ids:[],groups:[],
   offline_ids:[],unassigned_ids:[],component_edges:[],layout_rows:[],stats:{total:0}}};
 card.hass={connection,language:'en'};
 card.hass={connection,language:'en'};
 assert.equal(calls.length,1);
 assert.equal(calls[0].message.type,'fritzbox_network_insight/subscribe_network_center');
 assert.equal(calls[0].message.entry_id,'a');
 calls[0].callback(valid);
 assert.equal(card._data,valid);
 card.setConfig({entry_id:'a',display_mode:'map',height:740});
 assert.equal(calls.length,1);
 assert.equal(card._data,valid);
 assert.equal(card.getCardSize(),16);
 card.setConfig({entry_id:'a'});
 assert.equal(card.getCardSize(),8);
 assert.equal(calls.length,1);
 assert.equal(card._data,valid);
 const count=renders;
 calls[0].callback(valid);
 assert.equal(renders,count);
 // An entry change before subscription acknowledgement must not leak the old one.
 card.setConfig({entry_id:'b'});
 assert.equal(calls.length,2);
 calls[0].callback(valid);
 assert.equal(card._data,null);
 calls[0].finish();
 await settle();
 assert.equal(calls[0].stopped,1);
 calls[1].finish();
 await settle();
 calls[1].callback({error:'missing_data'});
 assert(card._error);
 calls[1].callback(valid);
 assert.equal(card._error,'');
 assert.equal(card._data,valid);
 card._active=false;
 card._unsubscribe();
 await settle();
 assert.equal(calls[1].stopped,1);
 calls[1].callback({error:'missing_data'});
 assert.equal(card._data,valid);
 card._active=true;
 card.hass={connection,language:'en'};
 assert.equal(calls.length,3);
 calls[2].finish();
 await settle();
 card._unsubscribe();
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_backend_groups_stats_and_cross_links_are_used(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
const a={id:'a',kind:'router',name:'A',online:true},b={id:'b',kind:'switch',name:'B',online:true},
      c={id:'c',kind:'access_point',name:'C',online:true},d={id:'d',kind:'device',name:'A',online:null,peer:{mac:'b'}};
card._hass={language:'de',get states(){throw Error('sensor states must not be accessed');}};
card._data={network_center:{schema_version:1,nodes:[a,b,c,d],component_ids:['a','b','c'],
 groups:[{component_id:'a',device_ids:['d'],device_count:1,component_neighbor_count:2},
 {component_id:'b',device_ids:[],device_count:0,component_neighbor_count:2},
 {component_id:'c',device_ids:[],device_count:0,component_neighbor_count:2}],
 offline_ids:[],unassigned_ids:[],unassigned_count:0,stats:{total:42,components:3,online:3,offline:0},
 layout_rows:[['a'],['b','c']],component_edges:[{source:'a',target:'b',evidence:'one',physical_link_confirmed:true,medium:'lan'},
 {source:'a',target:'c',evidence:'two',medium:'wlan'},{source:'b',target:'c',evidence:'three',medium:null}]}};
assert(card._validData(card._data));
assert(!card._validData({nodes:[],edges:[]}));
const view=card._view();
assert.equal(view.groups.get('a')[0].id,'d');
assert.equal(view.groups.get('b').length,0);
assert.equal(view.stats.total,42);
assert.equal(card._online(d),null);
card._data.network_center.detail_views={a:{node_ids:['a','d'],
 layout_rows:[['a'],['d']],edges:[
 {source:'a',target:'d',evidence:'assigned-by-backend',physical_link_confirmed:false,medium:'lan'}]}};
const detailView=card._view();
card._selectedComponent='a';
const detailGraph=card._mapGraph(detailView);
assert.equal(detailGraph.nodes.length,2);
assert.equal(detailGraph.edges.length,1);
assert.equal(detailGraph.edges[0].target,'d');
assert.equal(detailView.edges.length,3);
const detailHtml=card._mapHtml(detailView);
assert(detailHtml.includes('data-map-back'));
assert(detailHtml.includes('fnc-map-canvas'));
assert(detailHtml.includes('data-map-node="d" data-device="d"'));
// Only the explicit backend symbol changes presentation. An old/unknown
// device never receives the former default desktop computer.
assert.equal(card._mapIconKind(d),'unknown');
assert.equal(card._mapIconKind({...d,name:'Desktop-PC',device_type:'computer'}),'unknown');
assert.equal(card._mapIconKind({...d,map_icon:'__proto__'}),'unknown');
assert.equal(card._mapIconKind(a),'router');
const neutralClassic=card._classicMapIcon('unknown');
const neutralHolo=card._holographicIcon('unknown');
assert.notEqual(neutralClassic,card._classicMapIcon('computer'));
assert.notEqual(neutralHolo,card._holographicIcon('computer'));
d.map_icon='smart_plug';
assert.equal(card._mapIconKind(d),'smart_plug');
assert(card._mapHtml(detailView).includes(card._classicMapIcon('smart_plug')));
card.config={map_layout:'holographic',animate_connections:false};
assert(card._mapHtml(detailView).includes(card._holographicIcon('smart_plug')));
assert.notEqual(card._holographicIcon('smart_plug'),card._holographicIcon('camera'));
d.map_icon='power_strip';
assert.equal(card._mapIconKind(d),'power_strip');
assert(card._mapHtml(detailView).includes(card._holographicIcon('power_strip')));
assert.notEqual(card._holographicIcon('power_strip'),card._holographicIcon('smart_plug'));
card.config={map_layout:'classic',animate_connections:false};
assert(card._mapHtml(detailView).includes(card._classicMapIcon('power_strip')));
assert.notEqual(card._classicMapIcon('power_strip'),card._classicMapIcon('smart_plug'));
card.config={map_layout:'holographic',animate_connections:false};
assert.notEqual(card._holographicIcon('robot_vacuum'),card._holographicIcon('camera'));
assert.equal(card._mapIconKind({...d,map_icon:undefined,name:'raspberry-pi',mac_vendor:'Raspberry Pi (Trading) Ltd'}),'unknown');
for(const kind of ['air_purifier','humidifier','air_fryer','raspberry_pi']){
 d.map_icon=kind;
 assert.equal(card._mapIconKind(d),kind);
 card.config={map_layout:'holographic',animate_connections:false};
 assert(card._mapHtml(detailView).includes(card._holographicIcon(kind)));
 assert.notEqual(card._holographicIcon(kind),neutralHolo);
 card.config={map_layout:'classic',animate_connections:false};
 assert(card._mapHtml(detailView).includes(card._classicMapIcon(kind)));
 assert.notEqual(card._classicMapIcon(kind),neutralClassic);
}
assert.notEqual(card._holographicIcon('air_purifier'),card._holographicIcon('humidifier'));
assert.notEqual(card._classicMapIcon('humidifier'),card._classicMapIcon('air_fryer'));
card.config={};
delete d.map_icon;
assert(!detailHtml.includes('data-map-node="b"'));
assert(detailHtml.includes('fnc-map-selected'));
assert(detailHtml.includes('<small>1 Gerät</small>'));
assert(!detailHtml.includes('2 Komponenten'));
assert(!detailHtml.includes('data-map-node="c"'));
assert.equal((detailHtml.match(/<path class="(?:confirmed|reported)"/g)||[]).length,1);
assert.equal((detailHtml.match(/<path class="fnc-map-pulse /g)||[]).length,1);
card._selectedComponent='b';
assert.equal(card._mapGraph(detailView),null);
assert(!card._mapHtml(detailView).includes('data-map-node='));
card._selectedComponent=null;
const html=card._mapHtml(view);
assert(html.includes('<small>1 Gerät</small>'));
assert(html.includes('<small>0 Geräte</small>'));
assert(!html.includes('2 Komponenten'));
assert.equal((html.match(/<path class="(?:confirmed|reported)"/g)||[]).length,3);
assert.equal((html.match(/<path class="fnc-map-pulse /g)||[]).length,3);
assert.equal((html.match(/<path class="fnc-map-pulse confirmed"/g)||[]).length,1);
assert.equal((html.match(/<path class="fnc-map-pulse reported"/g)||[]).length,2);
assert(html.includes('animation-delay:-0.19s'));
card.config={animate_connections:false};
const staticHtml=card._mapHtml(view);
assert.equal((staticHtml.match(/<path /g)||[]).length,3);
assert(!staticHtml.includes('fnc-map-pulse'));
card.config={map_layout:'holographic',animate_connections:false};
const holo=card._mapHtml(view);
assert(holo.includes('fnc-holographic fnc-holo-glow fnc-holo-grid'));
assert.equal((holo.match(/class="fnc-holo-icon"/g)||[]).length,7);
for(const key of ['legend','status','summary','traffic'])assert(holo.includes('data-holo-panel="holo_'+key+'"'));
assert(holo.includes('Unbekannt'));
assert(holo.includes('Mbit/s · WAN-Messung (Messreihen gemittelt).'));
assert(holo.includes('RX <strong>—</strong>')&&holo.includes('TX <strong>—</strong>'));
assert(!html.includes('data-holo-panel='));
assert(holo.includes('class="fnc-map-frame"'));
assert(!html.includes('class="fnc-map-frame"'));
const rawMapSource=fs.readFileSync(process.argv[1],'utf8');
assert(rawMapSource.includes('translations/de.js?v=124-full-map1'));
assert(rawMapSource.includes('translations/en.js?v=124-full-map1'));
// The overlay decision must be invoked by the actual fit path.
assert(rawMapSource.includes('_fitMap(root){\n    this._placeHolographicPanels(root);'));
const overlayClasses=new Set();
const overlayPanels=[{dataset:{holoPanel:'holo_legend'},offsetWidth:230,offsetHeight:130},{dataset:{holoPanel:'holo_status'},offsetWidth:260,offsetHeight:145},{dataset:{holoPanel:'holo_summary'},offsetWidth:240,offsetHeight:80},{dataset:{holoPanel:'holo_traffic'},offsetWidth:200,offsetHeight:80}];
const disclosures=overlayPanels.map(p=>({dataset:{holoKey:p.dataset.holoPanel},open:false,setAttribute(k,v){this[k]=v;},removeAttribute(k){delete this[k];}}));
const overlayFrame={clientWidth:1700,clientHeight:610,querySelectorAll:q=>q==='.fnc-holo-disclosure'?disclosures:overlayPanels,querySelector:()=>({clientWidth:overlayFrame.clientWidth-2,clientHeight:overlayFrame.clientHeight-2}),classList:{contains:k=>overlayClasses.has(k),add:k=>overlayClasses.add(k),remove:k=>overlayClasses.delete(k),toggle:(k,on)=>on?overlayClasses.add(k):overlayClasses.delete(k)}};
const overlayRoot={querySelector:q=>q==='.fnc-map-frame'?overlayFrame:null};
const savedView=card._view;
card._view=()=>({...view,rows:[['a'],['b','c'],['d']]});
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-overlays'));
assert(disclosures.every(d=>d.open));
overlayFrame.clientWidth=700;overlayFrame.clientHeight=380;
card._placeHolographicPanels(overlayRoot);
assert(!overlayClasses.has('fnc-holo-overlays'));
assert(overlayClasses.has('fnc-holo-compact'));
assert(disclosures.every(d=>!d.open));
assert(disclosures.every(d=>!d.name));
assert(rawMapSource.includes('.fnc-map-frame.fnc-holo-compact>.fnc-holo-panels{position:absolute;'));
assert(rawMapSource.includes('.fnc-map-frame.fnc-holo-compact .fnc-holo-disclosure{flex:0 1 auto;'));
disclosures[0].open=true;
disclosures[2].open=true;
card._placeHolographicPanels(overlayRoot);
assert(disclosures[0].open&&!disclosures[1].open&&disclosures[2].open&&!disclosures[3].open);
assert(disclosures.every(d=>!d.name));
disclosures[0].open=false;
card._placeHolographicPanels(overlayRoot);
assert(!disclosures[0].open&&disclosures[2].open);
for(const disclosure of disclosures)disclosure.open=true;
card._placeHolographicPanels(overlayRoot);
assert(disclosures.every(d=>d.open&&!d.name));
assert(!rawMapSource.includes('_holoPanelGroup'));
overlayFrame.clientWidth=1700;overlayFrame.clientHeight=610;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-overlays'));
assert(!overlayClasses.has('fnc-holo-compact'));
assert(disclosures.every(d=>d.open&&!d.name));
assert(!rawMapSource.includes('width>=1100'));
// A wide embedded dashboard with a DNS badge and 4 middle-row devices.
// A tall status panel extends below the first row but is still clear of
// the following row and its routed links.
const embeddedRows=[['a'],['b','c','e','f'],['g','h']];
const embeddedEdges=[{source:'a',target:'b',medium:'wlan'},
 {source:'a',target:'c',medium:'wlan'},{source:'a',target:'e',medium:'lan'},
 {source:'a',target:'f',medium:'lan'},{source:'e',target:'g',medium:'lan'},
 {source:'e',target:'h',medium:'lan'}];
card._view=()=>({...view,rows:embeddedRows,edges:embeddedEdges,dns:{items:[{id:'local'}]}});
card._mapZoom=1;card._mapAutoFit=true;
overlayFrame.clientWidth=2000;overlayFrame.clientHeight=710;
overlayPanels[1].offsetHeight=220;
card._standaloneMap=false;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-compact'),'modal keeps the established conservative check');
card._standaloneMap=true;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-overlays'),'embedded clear corners should open');
assert(disclosures.every(d=>d.open));
assert(rawMapSource.includes('.fnc-embedded-map .fnc-map-frame.fnc-holo-overlays .fnc-holo-disclosure{max-width:min(260px,'));
const embeddedGraph=card._mapGraph(card._view());
const geometry=card._graphGeometry(embeddedGraph,1998,708,1);
const obstacles=card._embeddedMapObstacles(embeddedGraph,geometry,1,0);
assert(obstacles.length>geometry.positions.size);
const dns=geometry.positions.get('dns-service:local');
assert(obstacles.some(o=>o.left===dns.x-geometry.cardWidth/2&&o.top===dns.y));
// A long edge is routed via the outer gutter; clear device positions
// alone are not sufficient for placing an overlay.
embeddedEdges.push({source:'a',target:'h',medium:'lan'});
overlayPanels[0].offsetHeight=230;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-compact'),'long edge must not be covered');
embeddedEdges.pop();
overlayPanels[0].offsetHeight=130;
overlayPanels[1].offsetHeight=310; // actual intersection with the rightmost middle node
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-compact'));
overlayPanels[1].offsetHeight=220;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-overlays'));
overlayFrame.clientWidth=700;overlayFrame.clientHeight=380;
card._placeHolographicPanels(overlayRoot);
assert(overlayClasses.has('fnc-holo-compact'));
assert(disclosures.every(d=>!d.open));
card._standaloneMap=false;
card._mapZoom=1;card._mapAutoFit=false;
assert(holo.includes('<details class="fnc-holo-disclosure"'));
assert(holo.includes('<summary>Legende</summary>'));
assert(rawMapSource.includes('this._mapAutoFit=deviceId===null&&this.config?.map_layout==="holographic"'));
card._view=savedView;
const panelView={components:[{kind:'router',online:true},{kind:'switch',online:false},{kind:'switch',online:true},{kind:'repeater',online:null}],stats:{total:9,components:4,online:6,offline:2}};
const panelMarkup=card._holographicPanels(panelView);
const diagnosticMarkup=card._holographicPanels({...panelView,networkStatus:{snmp:{state:'partial'},avm:{state:'success',last_success:'2026-12-10T12:00:00+00:00'}}});
assert(diagnosticMarkup.top.includes('<i class="warning"></i><span>SNMP-Abfrage</span><strong>Teilweise</strong>'));
assert(diagnosticMarkup.top.includes('<i class="ok"></i><span>AVM-Topologieaktualisierung</span><strong>Aktuell</strong>'));
assert(diagnosticMarkup.top.includes('Letzter erfolgreicher Abruf'));
const snmpCount=card._holographicPanels({...panelView,networkStatus:{snmp:{state:'partial',successful:3,total:4,targets:[{name:'SG3428',state:'success',result:'success'},{name:'Scanner <test>',state:'failed',result:'no_response'}]}}});
assert(snmpCount.top.includes('<i class="warning"></i><span>SNMP-Abfrage</span><strong>3 / 4</strong>'));
assert(snmpCount.top.includes('SG3428: Erfolgreich'));
assert(snmpCount.top.includes('Scanner &lt;test&gt;: Keine Antwort / Timeout'));
assert(!snmpCount.top.includes('Scanner <test>'));
assert(diagnosticMarkup.top.includes('<i class="unknown"></i><span>WAN-Verbindung</span>'));
for(const [state,color,label] of [['connected','ok','Verbunden'],['disconnected','offline','Getrennt'],['stale','warning','Veraltet']]){
  const markup=card._holographicPanels({...panelView,networkStatus:{wan:{state}}});
  assert(markup.top.includes('<i class="'+color+'"></i><span>WAN-Verbindung</span><strong>'+label+'</strong>'));
}
assert(panelMarkup.top.includes('<i class="warning"></i><span>Switches online</span><strong>1 / 2</strong>'));
assert(panelMarkup.top.includes('<i class="unknown"></i><span>Repeater / AP online</span>'));
assert(panelMarkup.bottom.includes('<strong>5</strong><small>Endgeräte</small>'));
const trafficView=card._holographicPanels({...panelView,networkStatus:{traffic:{state:'success',rx_mbps:10,tx_mbps:0}}});
assert(trafficView.bottom.includes('WAN-Datenverkehr'));
assert(trafficView.bottom.includes('RX <strong>'+new Intl.NumberFormat(card.hass?.locale?.language||card.hass?.language||undefined,{minimumFractionDigits:2,maximumFractionDigits:2}).format(10)+'</strong>'));
assert(trafficView.bottom.includes('TX <strong>'+new Intl.NumberFormat(card.hass?.locale?.language||card.hass?.language||undefined,{minimumFractionDigits:2,maximumFractionDigits:2}).format(0)+'</strong>'));
const staleTraffic=card._holographicPanels({...panelView,networkStatus:{traffic:{state:'stale',rx_mbps:10,tx_mbps:0}}});
assert(staleTraffic.bottom.includes('RX <strong>—</strong>')&&staleTraffic.bottom.includes('TX <strong>—</strong>'));
assert(staleTraffic.bottom.includes('Veraltet'));
card.config={map_layout:'holographic',holographic_legend:false,holographic_status:false,holographic_summary:false,holographic_traffic:false};
assert(!card._mapHtml(view).includes('data-holo-panel='));
card.config={map_layout:'holographic',animate_connections:false};
assert.equal((holo.match(/<path class="(?:lan|wlan)"/g)||[]).length,2);
assert(holo.includes('class="lan" data-edge-index="0"'));
assert(holo.includes('class="wlan" data-edge-index="1"'));
assert(!holo.includes('data-edge-index="2"'));
assert(holo.includes('LAN-Verbindung')&&holo.includes('WLAN-Verbindung'));
assert(holo.includes('<title>one</title>')&&holo.includes('<title>two</title>'));
const reportedLan={...view,edges:[{...view.edges[0],physical_link_confirmed:false},{...view.edges[1],medium:'unknown'},{...view.edges[2],medium:undefined}]};
const reportedLanHtml=card._mapHtml(reportedLan);
assert(reportedLanHtml.includes('class="lan" data-edge-index="0"'));
assert(!reportedLanHtml.includes('data-edge-index="1"'));
assert(!reportedLanHtml.includes('data-edge-index="2"'));
card._selectedComponent='a';
const holoDetail=card._mapHtml(detailView);
assert(holoDetail.includes('class="lan" data-edge-index="0"'));
assert(holoDetail.includes('data-holo-motion-source=""'));
assert.equal((holoDetail.match(/data-holo-merged="lan"/g)||[]).length,3);
assert(!holoDetail.includes('data-halo-edge='));
assert(holoDetail.includes('<title>assigned-by-backend</title>'));
assert(!holo.includes('data-holo-merged='));
const oldMapPath=card._mapPath;
card._mapPath=e=>e.path;
const unionGraph={edges:[
 {medium:'wlan',path:'M 80 20 V 60 H 20 V 80'},
 {medium:'wlan',path:'M 80 20 V 60 H 140 V 80'},
 {medium:'wlan',path:'M 80 20 V 120 H 20 V 140'},
 {medium:'wlan',path:'M 80 20 V 120 H 140 V 140'},
 {medium:'lan',path:'M 80 20 V 120 H 150'},
 {medium:'unknown',path:'M 0 0 L 9 9'}]};
const unionBefore=JSON.stringify(unionGraph);
const union=card._mergedHolographicPaths(unionGraph,{});
assert.equal((union.wlan.match(/M 80 20 V 120/g)||[]).length,1);
assert(!union.wlan.includes('M 80 20 V 60'));
assert(union.wlan.includes('M 20 60 H 140'));
assert(union.wlan.includes('M 20 120 H 140'));
assert(union.lan.includes('M 80 20 V 120'));
assert(!union.wlan.includes('M 0 0'));
assert.equal(JSON.stringify(unionGraph),unionBefore);
card._mapPath=oldMapPath;
card._selectMapComponent('a');
assert.equal(card._mapAutoFit,true);
card._selectMapComponent(null);
assert.equal(card._mapAutoFit,true);
card._selectedComponent=null;
card.config={map_layout:'holographic',animate_connections:true};
const holoAnimated=card._mapHtml(view);
assert(holoAnimated.includes('class="fnc-holo-motion lan"')&&holoAnimated.includes('class="fnc-holo-motion wlan"'));
assert(!holoAnimated.includes('fnc-map-pulse'));
assert.equal((holoAnimated.match(/data-motion-edge=/g)||[]).length,2);
assert(!holoAnimated.includes('data-motion-edge="2"'));
assert(!holo.includes('data-motion-edge='));
assert(!holoAnimated.includes('offset-path:path('));
assert(!rawMapSource.includes('offset-distance:100%'));
const motionPath={dataset:{edgeIndex:0},getAttribute:()=> 'M 0 0 L 120 0',getTotalLength:()=>120,getPointAtLength:x=>({x,y:0})};
let motionCalls=0,motionFrames,motionOptions,motionCancelled=0;
const motionPulse={dataset:{motionEdge:0},style:{},animate(frames,options){motionCalls++;motionFrames=frames;motionOptions=options;return {cancel(){motionCancelled++;},pause(){},play(){}};}};
const motionCanvas={querySelectorAll:q=>q==='[data-edge-index]'?[motionPath]:[motionPulse]};
card._prepareMapMotion(motionCanvas);
assert.equal(motionCalls,1);
assert.equal(motionFrames.length,121);
assert.equal(motionOptions.duration,4000);
assert.equal(motionFrames[60].transform,'translate3d(60.00px,0.00px,0)');
assert.equal(motionFrames[60].easing,'steps(1,end)');
card._prepareMapMotion(motionCanvas);
assert.equal(motionCalls,1);
card._stopMapMotion();
assert.equal(motionCancelled,1);
assert.equal(motionPulse.style.visibility,'hidden');
assert(!holoAnimated.includes('data-edge-index="2"'));
assert(!rawMapSource.includes('filter:drop-shadow('));
assert(holo.includes('class="fnc-holo-halo"'));
assert.equal((holo.match(/data-halo-edge=/g)||[]).length,4);
assert(!holo.includes('data-halo-edge="2"'));
assert(!rawMapSource.includes('.fnc-holographic.fnc-holo-glow .fnc-map-canvas>svg>path{filter:drop-shadow(0 0 3px #4bdcff80)}'));
card.config={map_layout:'holographic',animate_connections:false};
assert(holo.includes('data-holo-status="online"'));
assert(holo.includes('viewBox="0 0 160 96"'));
assert(holo.includes('<ellipse'));
assert(holo.includes('fill="#b9dbe5"'));
assert(holo.includes('data-holo-status="online"'));
assert(!html.includes('data-holo-status='));
assert(source.includes('.fnc-map-canvas>svg>path{fill:none'));
assert(!source.includes('.fnc-map-canvas path{fill:none'));
assert(source.includes('.fnc-map-node:not([data-holo-status])'));
const holoGeometry=card._graphGeometry(card._mapGraph(view),900,450,1);
assert(holoGeometry.cardHeight>=158);
assert(holoGeometry.positions.size===3);
assert(holo.includes('data-holo-rim=""'));
const platformMatrix={a:1,b:0,c:0,d:1,e:100,f:200};
const platformCanvas={getBoundingClientRect:()=>({left:20,top:40}),querySelectorAll:()=>[
  {dataset:{mapNode:'a'},querySelector:()=>({getScreenCTM:()=>platformMatrix})},
  {dataset:{mapNode:'b'},querySelector:()=>({getScreenCTM:()=>({...platformMatrix,e:300,f:400})})},
  {dataset:{mapNode:'c'},querySelector:()=>null}]};
const anchors=card._measurePlatformAnchors(platformCanvas,2);
assert.equal(anchors.size,2);
assert.equal(anchors.get('a').front.x,80);
assert.equal(anchors.get('a').front.y,124.5);
const anchoredGeometry={...holoGeometry,platformAnchors:anchors};
const anchoredPath=card._mapPath(view.edges[0],anchoredGeometry);
assert(anchoredPath.startsWith('M 80 124.5 L '));
assert(anchoredPath.endsWith(' L 180 210.5'));
assert.equal(card._mapPath(view.edges[1],anchoredGeometry),card._mapCardPath(view.edges[1],anchoredGeometry));
assert(!anchoredPath.includes('NaN'));

card.config={map_layout:'classic'};
const classicGeometry=card._graphGeometry(card._mapGraph(view),900,450,1);
assert(classicGeometry.cardHeight<=120);
assert(classicGeometry.positions.size===holoGeometry.positions.size);
card.config={map_layout:'holographic',animate_connections:false};
assert(!holo.includes('fnc-map-pulse'));
assert(!html.includes('fnc-holo-icon'));
card.config={map_layout:'holographic',holographic_glow:false,holographic_grid:false};
const minimal=card._mapHtml(view);
assert(minimal.includes('fnc-map-page fnc-holographic"'));
assert(!minimal.includes('fnc-holo-glow'));
assert(!minimal.includes('class="fnc-holo-halo"'));
assert(!minimal.includes('data-halo-edge='));
assert(!minimal.includes('fnc-holo-grid'));
card.config=undefined;
assert(!html.includes('fnc-stats'));
assert(!html.includes('Datenquelle:'));
assert(!detailHtml.includes('fnc-stats'));
assert(!detailHtml.includes('Datenquelle:'));
assert.equal(card._signalIcon({}), '');
const snapshot=card._data;
card.setConfig({});
card._data=snapshot;
card._data.network_center.groups[0].device_ids=[];
card._data.network_center.unassigned_ids=['d'];
card._data.network_center.unassigned_count=1;
card.querySelector=()=>null;
card.querySelectorAll=()=>[];
card._overviewRoot={innerHTML:'',querySelectorAll:()=>[]};
card.render();
assert(card._overviewRoot.innerHTML.includes('fnc-unassigned-container'));
assert(card._overviewRoot.innerHTML.includes('data-device="d"'));
assert(!card._overviewRoot.innerHTML.includes('fnc-map-canvas" style='));
assert(card._overviewRoot.innerHTML.includes('aria-haspopup="dialog"'));
assert(card._overviewRoot.innerHTML.includes('class="fnc-stats"'));
assert(card._overviewRoot.innerHTML.includes('var(--fnc-group-min-width,190px)'));
assert(card._overviewRoot.innerHTML.includes('<strong>42</strong>'));
assert(card._overviewRoot.innerHTML.includes('@keyframes fnc-connection-flow'));
assert(card._overviewRoot.innerHTML.includes('.fnc-map-dialog.fnc-direct-device-dialog{width:min(94vw,920px);height:fit-content;max-height:90vh;max-height:90dvh}'));
assert(card._overviewRoot.innerHTML.includes('.fnc-direct-device-dialog .fnc-map-dialog-content{flex:1 1 auto;min-height:0;overflow:auto}'));
assert(card._overviewRoot.innerHTML.includes('@media(prefers-reduced-motion:reduce)'));
assert(html.includes('data-map-zoom="fit"'));
assert(html.includes('data-edge-index="0"'));
card._hass={language:'en-US'};
card.render();
const englishOverview=card._overviewRoot.innerHTML;
assert(englishOverview.includes('Total devices'));
assert(englishOverview.includes('Open network map'));
assert(englishOverview.includes('Network components and assigned devices'));
assert(!englishOverview.includes('Geräte gesamt'));
// Embed the same map with no Network Center tiles, search, or dialog button.
const styles={};
const embedded={scrollLeft:0,scrollTop:0,innerHTML:'',style:{setProperty:(name,value)=>styles[name]=value},
 querySelector:()=>null,querySelectorAll:()=>[]};
card._overviewRoot.querySelector=q=>q==='.fnc-embedded-map'?embedded:null;
const modeData=card._data;
card.setConfig({display_mode:'map',map_layout:'holographic',height:740});
card.render();
assert.strictEqual(card._data,modeData);
assert(card._mapAutoFit);
assert(card._standaloneMap);
assert.equal(styles['--fnc-embedded-height'],'740px');
assert(card._overviewRoot.innerHTML.includes('class="fnc-embedded-map"'));
for(const marker of ['class="fnc-stats"','class="fnc-search"','class="fnc-filter"','class="fnc-map-toggle"','class="fnc-groups"','<footer>']) {
 assert(!card._overviewRoot.innerHTML.includes(marker),marker);
}
assert(embedded.innerHTML.includes('data-map-zoom="fit"'));
assert(embedded.innerHTML.includes('data-map-node="a"'));
assert(embedded.innerHTML.includes('fnc-holographic'));
assert(embedded.innerHTML.includes('holo_legend'));
card._selectMapComponent('a');assert(embedded.innerHTML.includes('data-map-back'));
card._openMapDevice('d');assert(embedded.innerHTML.includes('data-device-back'));
card._backMapDevice();assert(embedded.innerHTML.includes('data-map-back'));
card._selectMapComponent(null);
card._changeMapZoom('in',embedded);
assert.equal(card._mapZoom,1.25);
card.render();assert.equal(card._mapZoom,1.25);
card.setConfig({display_mode:'map',map_layout:'classic',height:-10});
card.render();
assert.equal(styles['--fnc-embedded-height'],'300px');
assert(!embedded.innerHTML.includes('fnc-holographic'));
assert.equal(card._mapZoom,1);
card.setConfig({display_mode:'map',height:'bad'});
card.render();
assert.equal(styles['--fnc-embedded-height'],'620px');
card.setConfig({});
card.render();
assert(!card._standaloneMap);
assert(card._overviewRoot.innerHTML.includes('class="fnc-stats"'));
assert(card._overviewRoot.innerHTML.includes('aria-haspopup="dialog"'));
assert.strictEqual(card._data,modeData);

const englishMap=card._mapHtml(card._view());
assert(englishMap.includes('Network topology'));
assert(englishMap.includes('aria-label="Zoom out"'));
assert(englishMap.includes('0 devices'));
assert(!englishMap.includes('Einpassen'));
assert.equal(card._metricValue('2,4 GHz'), '2.4 GHz');
assert.equal(card._metricValue(286.8), '286.8');
card._hass={language:'de-DE'};
assert.equal(card._metricValue(286.8), '286,8');
assert.equal(card._metricValue('2,4 GHz'), '2,4 GHz');
card._hass={locale:{language:'en'}};
assert.equal(card._t('details'), 'Device information');
card._hass={language:'it'};
assert.equal(card._t('details'), 'Informazioni dispositivo');
card._hass={language:'zz'};
assert.equal(card._t('details'), 'Device information');
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_map_popup_preserves_overview_and_handles_close_paths(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
card._data={network_center:{schema_version:1,nodes:[],component_ids:[],groups:[],
 offline_ids:[],unassigned_ids:[],unassigned_count:0,stats:{total:0,components:0,online:0,offline:0},
 layout_rows:[],component_edges:[]}};
const listeners={};
const closeButton={addEventListener:(name,fn)=>listeners['button:'+name]=fn};
const content={innerHTML:'',scrollLeft:0,scrollTop:0,querySelector:()=>null,querySelectorAll:()=>[]};
const dialog={open:false,innerHTML:'',setAttribute(){},addEventListener:(name,fn)=>listeners[name]=fn,
 querySelector:q=>q==='.fnc-map-close'?closeButton:content,
 showModal(){this.open=true;},close(){this.open=false;}};
let focusCount=0,appends=0;
card.ownerDocument={createElement:tag=>{assert.equal(tag,'dialog');return dialog;}};
card.append=el=>{assert.equal(el,dialog);appends++;};
card.querySelector=q=>q==='.fnc-map-toggle'?{focus:()=>focusCount++}:null;
card.querySelectorAll=()=>[];
card._overviewRoot={innerHTML:'unchanged overview'};
card._search='Schlafzimmer';card._expanded.add('switch');
card._openMap();
assert(dialog.open);
assert.equal(dialog.className,'fnc-map-dialog');
assert(dialog.innerHTML.includes('fnc-map-close'));
assert(content.innerHTML.includes('fnc-map-canvas'));
assert.equal(card._overviewRoot.innerHTML,'unchanged overview');
assert.equal(card._search,'Schlafzimmer');
assert(card._expanded.has('switch'));
card._syncMapDialog(card._view());
assert(dialog.open);
listeners['button:click']();
assert(!dialog.open);
assert.equal(focusCount,1);
card._openMap();
let prevented=false;
listeners.cancel({preventDefault:()=>{prevented=true;}});
assert(prevented&&!dialog.open);
card._openMap();
listeners.pointerdown({target:content});
listeners.click({target:dialog});
assert(dialog.open);
listeners.pointerdown({target:dialog});
listeners.click({target:dialog});
assert(!dialog.open);
assert.equal(appends,1);
assert.equal(card._overviewRoot.innerHTML,'unchanged overview');
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_responsive_map_geometry_and_zoom_preserve_backend_rows(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
const rows=[['router'],['flur','kueche','switch'],['7560','small-switch']];
const original=JSON.stringify(rows);
const desktop=card._mapGeometry(rows,1800,680);
const tablet=card._mapGeometry(rows,850,360);
assert(desktop.cardWidth>tablet.cardWidth);
assert(desktop.fontSize>tablet.fontSize);
assert.equal(tablet.width,850);
assert.equal(tablet.height,360);
assert(tablet.cardWidth>=168&&tablet.cardHeight>=88);
for(const geometry of [desktop,tablet,card._mapGeometry(rows,480,250)]){
  assert.equal(geometry.positions.size,6);
  for(const row of rows){
    let previous=null;
    for(const id of row){
      const p=geometry.positions.get(id);
      assert(p.x-geometry.cardWidth/2>=0);
      assert(p.x+geometry.cardWidth/2<=geometry.width+0.001);
      assert(p.y+geometry.cardHeight<=geometry.height+0.001);
      if(previous)assert(p.x-previous.x>=geometry.cardWidth);
      previous=p;
    }
  }
  assert(geometry.positions.get('switch').y<geometry.positions.get('7560').y);
  const path=card._mapPath({source:'router',target:'switch'},geometry);
  assert(path.startsWith('M '));
  assert(!path.includes('NaN'));
}
const dense=card._mapGeometry([Array.from({length:12},(_,i)=>'n'+i)],850,360);
assert(dense.width>850&&dense.cardWidth>=168);
const zoomed=card._mapGeometry(rows,850,360,1.5);
assert.equal(zoomed.width,tablet.width*1.5);
assert.equal(zoomed.cardWidth,tablet.cardWidth*1.5);
assert.equal(JSON.stringify(rows),original);
const detailRows=[['parent'],['switch'],['a','b','c','d'],['e','f','g','h']];
const detailGeometry=card._mapGeometry(detailRows,850,360);
assert(detailGeometry.height>360);
assert(card._mapPath({source:'switch',target:'h'},detailGeometry).includes(' H '));
assert(!card._mapPath({source:'switch',target:'h'},detailGeometry).includes('NaN'));
const root={querySelector:()=>null};
card._changeMapZoom('in',root);
assert.equal(card._mapZoom,1.25);
card._changeMapZoom('fit',root);
assert.equal(card._mapZoom,1);
card._changeMapZoom('out',root);
assert.equal(card._mapZoom,.75);
assert.equal(card._mapAutoFit,false);
card._changeMapZoom('out',root);
assert.equal(card._mapZoom,.5);
card._changeMapZoom('out',root);
assert.equal(card._mapZoom,.5);
for(let i=0;i<10;i++)card._changeMapZoom('in',root);
assert.equal(card._mapZoom,2);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_detail_graph_reflows_without_outer_detour(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
const rows=[['switch'],['printer','desktop','server','notebook'],['nas','hue']];
const saved=JSON.stringify(rows);
const wide=card._detailMapGeometry(rows,1800,600);
assert.equal(wide.positions.size,7);
assert.equal(wide.width,1800);
assert.equal(new Set(rows.slice(1).flat().map(id=>wide.positions.get(id).y)).size,1);
assert(wide.positions.get('switch').y<wide.positions.get('printer').y);
const compact=card._detailMapGeometry(rows,850,360);
assert.equal(compact.width,850);
assert.equal(compact.positions.size,7);
assert.equal(new Set(rows.slice(1).flat().map(id=>compact.positions.get(id).y)).size,2);
assert(compact.cardWidth>=168);
const check=(g,ids)=>{
  const center=g.detailCenter,half=g.cardWidth/2;
  for(const id of ids){
    const p=g.positions.get(id);
    assert(p.x-half>=-0.001&&p.x+half<=g.width+0.001);
    assert(p.y+g.cardHeight<=g.height+0.001);
    if(!g.detailSingle)assert(Math.abs(p.x-center)-half>=27.99);
    const path=card._mapPath({source:'switch',target:id},g);
    assert(path.startsWith('M '+center+' '));
    assert(!path.includes('NaN'));
    if(p.level>1){
      assert(path.includes(' V '+(p.y-g.levelGap/2)+' H '+p.x+' V '+p.y));
      assert(!path.includes(' H 6 '));
    }
  }
  const points=ids.map(id=>g.positions.get(id));
  for(let i=0;i<points.length;i++)for(let j=i+1;j<points.length;j++){
    if(points[i].y===points[j].y)assert(Math.abs(points[i].x-points[j].x)>=g.cardWidth-0.001);
  }
};
check(wide,rows.slice(1).flat());
check(compact,rows.slice(1).flat());
const many=Array.from({length:23},(_,i)=>'n'+i);
const large=[['switch'],...Array.from({length:6},(_,i)=>many.slice(i*4,i*4+4))];
for(const width of [400,850,1280,1800]){
  const g=card._detailMapGeometry(large,width,360);
  assert.equal(g.positions.size,24);
  check(g,many);
}
const eight=Array.from({length:8},(_,i)=>'k'+i);
const kitchen=[['switch'],eight.slice(0,4),eight.slice(4)];
for(const width of [1280,1800,2200]){
  const g=card._detailMapGeometry(kitchen,width,600);
  assert(!g.detailSingle);
  assert.equal(new Set(eight.map(id=>g.positions.get(id).y)).size,2);
  assert.equal(eight.filter(id=>g.positions.get(id).level===1).length,4);
  assert.equal(eight.filter(id=>g.positions.get(id).level===2).length,4);
  assert(g.cardWidth>=240);
  check(g,eight);
}
const zoomed=card._detailMapGeometry(rows,850,360,1.5);
assert.equal(zoomed.cardWidth,compact.cardWidth*1.5);
assert.equal(zoomed.detailCenter,compact.detailCenter*1.5);
check(zoomed,rows.slice(1).flat());
assert.equal(JSON.stringify(rows),saved);
// Holographic detail layouts choose a balanced row count from both dimensions.
card.config={map_layout:'holographic'};
const denseIds=Array.from({length:24},(_,i)=>'dense'+i);
const denseRows=[['switch'],denseIds];
const denseBefore=JSON.stringify(denseRows);
const balanced=card._detailMapGeometry(denseRows,1730,650);
assert.equal(balanced.positions.size,25);
assert.equal(new Set(denseIds.map(id=>balanced.positions.get(id).level)).size,3);
assert.equal(denseIds.filter(id=>balanced.positions.get(id).level===1).length,8);
assert(card._autoFitScale(balanced,1730,650)>.62);
check(balanced,denseIds);
for(const [w,h] of [[400,800],[850,360],[1280,720],[2560,1440],[1730,350]]){
  const g=card._detailMapGeometry(denseRows,w,h);
  const fit=card._autoFitScale(g,w,h);
  assert(g.width*fit<=w+.001&&g.height*fit<=h+.001);
  assert.equal(g.positions.size,25);
  check(g,denseIds);
}
assert.equal(JSON.stringify(denseRows),denseBefore);
card.config={};
card._selectedComponent='switch';
assert.equal(card._graphGeometry({rows},1800,600).detailRoot,'switch');
card._selectedComponent=null;
assert.equal(card._graphGeometry({rows},1800,600).detailRoot,undefined);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_auto_fit_scales_entire_map_and_tracks_viewport(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
const ids=Array.from({length:23},(_,i)=>'n'+i);
const rows=[['switch'],...Array.from({length:6},(_,i)=>ids.slice(i*4,i*4+4))];
const edges=ids.map(target=>({source:'switch',target}));
const graph={rows,edges};
const before=JSON.stringify(graph);
card._selectedComponent='switch';
card._mapGraph=()=>graph;
const nodes=['switch',...ids].map(id=>({dataset:{mapNode:id},style:{}}));
const paths=edges.map((_,i)=>({dataset:{edgeIndex:i},setAttribute(name,value){this[name]=value;}}));
const svg={setAttribute(name,value){this[name]=value;}};
const canvas={style:{},querySelector:()=>svg,querySelectorAll:s=>s==='[data-map-node]'?nodes:paths};
const stage={style:{},querySelector:()=>canvas};
const viewport={clientWidth:1160,clientHeight:570,scrollLeft:10,scrollTop:90,querySelector:()=>stage};
const label={},minus={},plus={},fit={setAttribute(name,value){this[name]=value;}};
const root={querySelector:s=>({
 '.fnc-map-scroll':viewport,'[data-zoom-label]':label,
 '[data-map-zoom="out"]':minus,'[data-map-zoom="in"]':plus,'[data-map-zoom="fit"]':fit
})[s]};
card._fitMap(root);
assert.equal(card._mapZoom,1);
assert(parseFloat(stage.style.height)>viewport.clientHeight);
const cardWidth=nodes[0].style.width;
const oldPath=paths[0].d;
card._changeMapZoom('fit',root);
assert(card._mapZoom<1&&card._mapZoom>.5);
assert(parseFloat(stage.style.width)<=viewport.clientWidth+0.001);
assert(parseFloat(stage.style.height)<=viewport.clientHeight+0.001);
assert.equal(viewport.scrollTop,0);
assert.equal(viewport.scrollLeft,0);
assert.equal(fit['aria-pressed'],'true');
assert.equal(nodes[0].style.width,cardWidth);
assert.equal(paths[0].d,oldPath);
assert.equal(canvas.style.transform,'scale('+card._mapZoom+')');
const previous=card._mapZoom;
viewport.clientHeight=450;
card._fitMap(root);
assert(card._mapZoom<previous);
assert(parseFloat(stage.style.height)<=450+0.001);
viewport.clientHeight=150;
card._fitMap(root);
assert(card._mapZoom<.5);
assert(minus.disabled);
assert(parseFloat(stage.style.height)<=150+0.001);
card._changeMapZoom('in',root);
assert.equal(card._mapAutoFit,false);
assert(card._mapZoom>=.5);
assert.equal(fit['aria-pressed'],'false');
assert.equal(JSON.stringify(graph),before);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_map_device_details_keep_popup_and_restore_graph_state(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
const n={id:'d',name:'<Test>',mac:'00:11:22:33:44:55',online:true,connection_type:'wlan',
 connection_metrics:{rx_rate:{value:0,unit:'Mbit/s',source:'test-radio'},signal_strength:{value:-43,unit:'dBm',source:'test-radio'}},dns_name:'<Test>',device_model:null};
card._view=()=>({nodes:[n]});
card._selectedComponent='switch';card._mapZoom=.75;card._mapAutoFit=false;
const viewport={scrollLeft:17,scrollTop:230};
let handler,renderCount=0;
const b={dataset:{device:'d'},addEventListener:(name,fn)=>{handler=fn;}};
const root={querySelector:s=>s==='.fnc-map-scroll'&&!card._selectedDevice?viewport:null,querySelectorAll:()=>[b]};
card._mapDialog={open:true,contains:()=>true,querySelector:()=>root};
card._renderDeviceMap=()=>{renderCount++;};
card._bindDeviceClicks(root);
handler();
assert(card._mapDialog.open);
assert.equal(card._selectedDevice,'d');
const html=card._mapHtml(card._view());
assert(html.includes('data-device-back'));
assert(html.includes('&lt;Test&gt;'));
assert(html.includes('0 Mbit/s'));
assert(html.includes('-43 dBm'));
assert(!html.includes('Modell</dt>'));
assert(!html.includes('Switch-Port'));
assert(html.includes('fnc-info-status online'));
assert(!html.includes('DNS-Name</dt>'));
assert(html.includes('class="fnc-info-section fnc-info-diagnostics" data-info-diagnostics>'));
assert(!html.split('<details')[0].includes('test-radio'));
assert(html.split('<details')[1].includes('test-radio'));
card._infoDiagnosticsOpen=true;
assert(card._mapHtml(card._view()).includes('data-info-diagnostics open'));
n.connection_type='lan';n.online=false;n.dns_name='other.example';
n.connection_metrics={switch_port:{value:'gigabitEthernet 1/0/13',direct_connection:'unconfirmed',evidence:'fdb_reachable_via_port'},port_speed:{value:1000,unit:'Mbit/s',direct_connection:'unconfirmed',speed_source:'ifHighSpeed'}};
const lan=card._mapHtml(card._view());
assert(lan.includes('fnc-info-status offline'));
assert(lan.includes('DNS-Name</dt>'));
assert(lan.includes('Gigabit Ethernet 1/0/13'));
assert(lan.includes('1000 Mbit/s'));
card._hass={language:'en-US'};
const english=card._mapHtml(card._view());
assert(english.includes('Device information'));
assert(english.includes('Switch port (reachability)'));
assert(english.includes('Reported switch port speed (reachability)'));
assert(english.includes('1000 Mbit/s'));
assert(!english.includes('Geräteinformationen'));
assert(!english.includes('Erreichbarkeit'));
card._hass={language:'fr'};
assert(card._mapHtml(card._view()).includes('Informations de diagnostic'));
card._hass={language:'zz'};
assert(card._mapHtml(card._view()).includes('Diagnostic information'));
card._hass={language:'de'};
assert(lan.includes('Erreichbarkeit'));
assert(!lan.split('<details')[0].includes('fdb_reachable_via_port'));
assert(lan.split('<details')[1].includes('ifHighSpeed'));
assert(!lan.includes('Signalstärke</dt>'));
n.online=true;
n.connection_metrics={avm_lan_port:{value:2,source:'tr064',source_field:'X_AVM-DE_Port'},avm_lan_speed:{value:1000,unit:'Mbit/s',source:'tr064',source_field:'X_AVM-DE_Speed'}};
const avm=card._mapHtml(card._view());
assert(avm.includes('FRITZ!Box-LAN-Port (gemeldet)'));
assert(avm.includes('Gemeldete LAN-Geschwindigkeit'));
assert(avm.includes('1000 Mbit/s'));
assert(!avm.includes('Switch-Port'));
assert(avm.split('<details')[1].includes('X_AVM-DE_Speed'));
card._hass={language:'en-US'};
const avmEn=card._mapHtml(card._view());
assert(avmEn.includes('Reported FRITZ!Box LAN port'));
assert(avmEn.includes('Reported LAN speed'));
assert(!avmEn.includes('Switch port'));
card._hass={language:'de'};
viewport.scrollLeft=0;viewport.scrollTop=0;
card._backMapDevice();
assert(card._mapDialog.open);
assert.equal(card._selectedDevice,null);
assert.equal(card._selectedComponent,'switch');
assert.equal(card._mapZoom,.75);
assert.equal(viewport.scrollLeft,17);
assert.equal(viewport.scrollTop,230);
assert.equal(renderCount,2);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_group_width_remeasured_when_initially_hidden_view_becomes_visible(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map(),frames=new Map(),observers=[];
let next=0;
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{},
 requestAnimationFrame:fn=>{frames.set(++next,fn);return next;},
 cancelAnimationFrame:id=>frames.delete(id),
 ResizeObserver:class{
   constructor(fn){this.fn=fn;observers.push(this);}
   observe(target){this.target=target;}
   disconnect(){this.disconnected=true;}
 }};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
card._active=true;
const writes={},widths=[146,202,183];
let probes=0,removed=0;
const grid={clientWidth:0,style:{setProperty:(name,value)=>writes[name]=value},
 querySelectorAll:()=>widths.map(width=>({cloneNode:()=>({style:{},offsetWidth:width,remove(){removed++;}})})),
 appendChild(){probes++;}};
card.querySelector=selector=>selector==='.fnc-groups'?grid:null;
const flush=()=>{const pending=[...frames.values()];frames.clear();pending.forEach(fn=>fn());};
card._observeGroupWidths();
assert.equal(observers.length,1);
assert.equal(probes,0);
flush();
assert.equal(card._groupMinWidth,undefined);
grid.clientWidth=1280;
observers[0].fn();
assert.equal(frames.size,1);
flush();
assert.equal(card._groupMinWidth,'202px');
assert.equal(writes['--fnc-group-min-width'],'202px');
assert.equal(probes,3);
assert.equal(removed,3);
observers[0].fn(); // height-only notification must not cause another measure
assert.equal(frames.size,0);
grid.clientWidth=800;
widths[1]=212;
observers[0].fn();
flush();
assert.equal(card._groupMinWidth,'212px');
card._scheduleGroupMeasure();card._scheduleGroupMeasure();
assert.equal(frames.size,1);
card._stopGroupResize();
assert(observers[0].disconnected);
assert.equal(frames.size,0);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_overview_device_click_opens_shared_details_dialog(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const path=require('path');
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
  const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
  return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card._hass={language:'de'};
card.setConfig({});
const d={id:'d',name:'Device',mac:'00:11:22:33:44:55',online:true,connection_type:'wlan',
 connection_metrics:{rx_rate:{value:0,unit:'Mbit/s'},signal_strength:{value:-60,unit:'dBm'}}};
card._data={network_center:{schema_version:1,nodes:[d],component_ids:[],groups:[],
 offline_ids:[],unassigned_ids:['d'],unassigned_count:1,stats:{total:1,components:0,online:1,offline:0},
 layout_rows:[],component_edges:[]}};
let click,focus=0,mapFocus=0;
const tile={dataset:{device:'d'},addEventListener:(name,fn)=>{click=fn;},focus:()=>focus++};
card._overviewRoot={innerHTML:'original overview',querySelectorAll:s=>s==='[data-device]'?[tile]:[]};
const listeners={},header={},attrs={};
const content={innerHTML:'',scrollLeft:0,scrollTop:0,querySelector:()=>null,querySelectorAll:()=>[]};
const closeButton={addEventListener:(name,fn)=>listeners['button:'+name]=fn};
const dialog={open:false,innerHTML:'',setAttribute:(k,v)=>attrs[k]=v,addEventListener:(name,fn)=>listeners[name]=fn,
 querySelector:q=>q==='.fnc-map-close'?closeButton:q==='.fnc-map-dialog-header strong'?header:content,
 contains:()=>false,showModal(){this.open=true;},close(){this.open=false;}};
card.ownerDocument={createElement:()=>dialog};
card.append=()=>{};
card.querySelector=q=>q==='.fnc-map-toggle'?{focus:()=>mapFocus++}:null;
card.querySelectorAll=()=>[];
card.dispatchEvent=()=>{throw Error('must not open HA status dialog');};
card._search='Device';card._expanded.add('switch');
card._bindDeviceClicks(card._overviewRoot);
click();
assert(dialog.open);
assert(dialog.className.includes('fnc-direct-device-dialog'));
assert.equal(header.textContent,'Geräteinformationen');
assert.equal(attrs['aria-label'],'Geräteinformationen');
assert(content.innerHTML.includes('-60 dBm'));
assert(content.innerHTML.includes('0 Mbit/s'));
assert(!content.innerHTML.includes('data-device-back'));
assert(!content.innerHTML.includes('fnc-map-canvas'));
assert.equal(card._selectedDevice,'d');
assert.equal(card._overviewRoot.innerHTML,'original overview');
assert.equal(card._search,'Device');
assert(card._expanded.has('switch'));
d.connection_metrics.signal_strength.value=-62;
card._syncMapDialog(card._view());
assert(content.innerHTML.includes('-62 dBm'));
card._active=true;
const originalRender=card.render;
card.render=()=>card._syncMapDialog(card._view());
card.hass={language:'en-GB'};
assert(dialog.open);
assert.equal(header.textContent,'Device information');
assert(content.innerHTML.includes('Signal strength'));
assert(!content.innerHTML.includes('Signalstärke'));
card.hass={language:'de-DE'};
assert.equal(header.textContent,'Geräteinformationen');
card._active=false;
card.render=originalRender;
listeners['button:click']();
listeners.close();
assert(!dialog.open);
assert.equal(card._selectedDevice,null);
assert.equal(focus,1);
assert.equal(mapFocus,0);
click();
listeners.cancel({preventDefault(){}});
assert.equal(focus,2);
card._openMap();
assert(dialog.open);
assert.equal(dialog.className,'fnc-map-dialog');
assert.equal(header.textContent,'Netzwerk-Map');
assert(content.innerHTML.includes('fnc-map-canvas'));
assert(!content.innerHTML.includes('fnc-info-body'));
card._closeMap();
assert.equal(mapFocus,1);
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_network_center_translation_keys_are_complete(self):
        import json
        translations = []
        for lang in ("de", "en"):
            raw = (WWW / "translations" / f"{lang}.js").read_text()
            translations.append(json.loads(raw[raw.index("{"):raw.rindex("}")+1]))
        self.assertEqual(set(translations[0]), set(translations[1]))
        self.assertTrue(all(v for d in translations for k, v in d.items() if k.startswith("nc.")))
        self.assertGreater(len([k for k in translations[0] if k.startswith("nc.")]), 60)

    def test_editor_instance_dropdown_and_localized_form_labels(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{},
 CustomEvent:class{constructor(type,options){this.type=type;this.detail=options.detail;}}};
vm.createContext(sandbox);
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
 const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
 return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
(async()=>{
 const editor=new (registry.get('fritz-network-insight-map-card-editor'))();
 let handler, retry, calls=0, events=[], pending;
 const form={addEventListener:(name,fn)=>{handler=fn;}};
 const notes={};
 const retryButton={addEventListener:(name,fn)=>{retry=fn;}};
 editor.querySelector=s=>s==='ha-form'?form:s==='.fnc-editor-retry'?retryButton:(notes[s]||={});
 editor.dispatchEvent=e=>events.push(e.detail.config);
 editor.setConfig({entry_id:'saved'});
 const connection={};
 const hass={language:'en',connection,callWS:msg=>{
  calls++;assert.equal(msg.service,'network_center_entries');
  return new Promise((resolve,reject)=>{pending={resolve,reject};});
 }};
 editor.hass=hass;editor.hass=hass;
 assert.equal(calls,1);
 assert.equal(form.data.entry_id,'saved');
 assert.equal(form.schema[0].selector.select.options[0].label,'Automatic selection');
 assert(form.schema[0].selector.select.options[1].label.includes('saved'));
 assert.equal(form.computeLabel({name:'entry_id'}),'Network instance');
 assert.equal(form.computeLabel({name:'animate_connections'}),'Animate connection lines');
 assert.equal(form.data.display_mode,'network_center');
 assert(!form.schema.some(x=>x.name==='height'));
 assert(form.schema.some(x=>x.name==='title'));
 handler({stopPropagation(){},detail:{value:{display_mode:'map',height:740}}});
 assert.equal(form.data.display_mode,'map');
 assert.equal(form.data.height,740);
 assert.equal(events.at(-1).entry_id,'saved');
 assert(form.schema.some(x=>x.name==='height'&&x.selector.number.unit_of_measurement==='px'));
 const slider=form.schema.find(x=>x.name==='height').selector.number;
 assert.equal(slider.mode,'slider');
 assert.equal(slider.min,300);
 assert.equal(slider.max,1200);
 assert.equal(slider.step,10);
 const beforeInvalid=events.length;
 for(const height of ['',null,0,85,1201,NaN]) {
  handler({stopPropagation(){},detail:{value:{height}}});
  assert.equal(events.length,beforeInvalid);
  assert.equal(form.data.height,740);
 }
 handler({stopPropagation(){},detail:{value:{height:850}}});
 assert.equal(form.data.height,850);
 assert.equal(events.at(-1).height,850);
 assert(!form.schema.some(x=>x.name==='title'));
 assert.equal(form.computeLabel({name:'height'}),'Map height');
 handler({stopPropagation(){},detail:{value:{display_mode:'network_center'}}});
 assert(!form.schema.some(x=>x.name==='height'));
 assert.equal(events.at(-1).height,850);
 events.length=0;
 pending.resolve({response:{entries:[{entry_id:'saved',label:'FRITZ!Box 7590 AX'},{entry_id:'second',label:'FRITZ!Box 7530'}]}});
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(form.schema[0].selector.select.options.length,3);
 assert.equal(form.schema[0].selector.select.options[1].label,'FRITZ!Box 7590 AX');
 assert.equal(events.length,0);
 handler({stopPropagation(){},detail:{value:{title:'Test'}}});
 assert.equal(events.at(-1).entry_id,'saved');
 handler({stopPropagation(){},detail:{value:{entry_id:'__automatic__'}}});
 assert(!Object.hasOwn(events.at(-1),'entry_id'));
 assert.equal(form.data.entry_id,'__automatic__');
 assert(notes['.fnc-editor-entry-note'].textContent.includes('multiple'));
 handler({stopPropagation(){},detail:{value:{entry_id:'second'}}});
 assert.equal(events.at(-1).entry_id,'second');
 editor.hass={...hass,language:'de'};
 assert.equal(calls,1);
 assert.equal(form.computeLabel({name:'entry_id'}),'Netzwerkinstanz');
 assert.equal(form.schema[0].selector.select.options[0].label,'Automatische Auswahl');
 editor.hass={...hass,connection:{}};
 pending.reject(Error('offline'));
 await new Promise(resolve=>setImmediate(resolve));
 assert(!retryButton.hidden);
 assert.equal(form.data.entry_id,'second');
 assert(form.schema[0].selector.select.options.some(o=>o.value==='second'));
 retry();
 pending.resolve({response:{entries:[]}});
 await new Promise(resolve=>setImmediate(resolve));
 assert(retryButton.hidden);
 assert.equal(form.data.entry_id,'second');
})().catch(err=>{console.error(err);process.exitCode=1;});
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)

    def test_instance_list_uses_authoritative_router_names_and_excludes_secrets(self):
        import ast
        from types import SimpleNamespace
        source = (WWW.parent / "__init__.py").read_text()
        tree = ast.parse(source)
        helper = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_network_center_entries")
        ns = {"CONF_HOST": "host", "router_mac": lambda c, e: c.mac,
              "router_display_name": lambda c, e, m: c.model}
        exec(compile(ast.Module(body=[helper], type_ignores=[]), "<entry helper>", "exec"), ns)
        entry = lambda title: SimpleNamespace(title=title, data={"host": "fritz.box", "password": "secret", "username": "admin"})
        rows = ns["_network_center_entries"]({
            "a": SimpleNamespace(entry=entry("fritz.box"), mac="AA", model="FRITZ!Box 7590 AX"),
            "b": SimpleNamespace(entry=entry("Backup"), mac=None, model="must not use"),
        })
        self.assertEqual(rows, [{"entry_id": "b", "label": "Backup"},
                                {"entry_id": "a", "label": "FRITZ!Box 7590 AX (fritz.box)"}])
        self.assertEqual(ns["_network_center_entries"]({}), [])
        self.assertNotIn("secret", str(rows))


    def test_device_identity_diagnostic_sources_are_localized_and_optional(self):
        script = r"""
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const registry=new Map();
const sandbox={HTMLElement:class{},customElements:{get:k=>registry.get(k),define:(k,v)=>registry.set(k,v)},window:{}};
vm.createContext(sandbox);
const source=fs.readFileSync(process.argv[1],'utf8').replace(/^import (networkCenter[A-Z][a-z]+) from "(.*?)";$/gm,(_,name,relative)=>{
 const raw=fs.readFileSync(path.resolve(path.dirname(process.argv[1]),relative.split('?')[0]),'utf8');
 return 'const '+name+' = '+raw.slice(raw.indexOf('{'),raw.lastIndexOf('}')+1)+';';
});
vm.runInContext(source,sandbox);
const card=new (registry.get('fritz-network-insight-map-card'))();
card.setConfig({});
card._selectedDevice='d';
const d={id:'d',name:'Device',device_manufacturer:'Meross',device_model:'mss305-un',
 device_hardware_version:'8.0.0',device_software_version:'8.3.15',mac_vendor:'Vendor',
 identity_sources:{device_manufacturer:'ha_registry · meross_lan',device_model:'ha_registry · meross_lan',
 device_hardware_version:'ha_registry · meross_lan',device_software_version:'ha_registry · meross_lan',
 mac_vendor:'ieee_prefix',device_model_id:'must not appear'}};
const view={nodes:[d]};
card._hass={language:'en'};
let html=card._deviceInfoHtml(view);
assert(html.includes('Manufacturer – source</dt><dd>ha_registry · meross_lan'));
assert(html.includes('Model – source</dt><dd>ha_registry · meross_lan'));
assert(html.includes('Hardware – source</dt><dd>ha_registry · meross_lan'));
assert(html.includes('Software version</dt><dd>8.3.15'));
assert(html.includes('Software version – source</dt><dd>ha_registry · meross_lan'));
assert(!html.includes('Firmware – source'));
assert(html.includes('MAC vendor – source</dt><dd>ieee_prefix'));
assert(!html.includes('must not appear'));
assert(!html.split('<details')[0].includes('meross_lan'));
card._hass={language:'de'};
html=card._deviceInfoHtml(view);
assert(html.includes('Hersteller – Quelle</dt><dd>ha_registry · meross_lan'));
assert(html.includes('Softwareversion</dt><dd>8.3.15'));
assert(html.includes('Softwareversion – Quelle</dt><dd>ha_registry · meross_lan'));
assert(!html.includes('Firmware – Quelle'));
d.identity_sources={};
assert(!card._deviceInfoHtml(view).includes('Hersteller – Quelle'));
d.identity_sources={device_model:'<script>'};
assert(card._deviceInfoHtml(view).includes('&lt;script&gt;'));
"""
        subprocess.run(["node", "-e", script, str(WWW / "fritz-network-insight-map-card.js")], check=True)
