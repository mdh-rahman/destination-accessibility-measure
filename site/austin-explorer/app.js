const $=id=>document.getElementById(id);
const state={catalog:null,grid:null,scenario:null,mode:'drive',period:'am_peak',series:null,result:null,displaySeries:null,region:'metro',cityBounds:null,populationGroup:'total_population'};
const overlays={};
const destinationFiles={grocery_third_nearest:'groceries.geojson',childcare_fifth_nearest:'childcare.geojson',park_reachable_supply:'parks.geojson',library_nearest:'libraries.geojson',pharmacy_nearest:'pharmacies.geojson',hospital_second_nearest:'hospitals.geojson',urgent_care_third_nearest:'urgent-care.geojson',public_center_nearest:'public-centers.geojson'};
Object.assign(destinationFiles,{grocery_nearest:'groceries.geojson',childcare_nearest:'childcare.geojson',hospital_nearest:'hospitals.geojson',urgent_care_nearest:'urgent-care.geojson',park_nearest:'parks.geojson'});
const palette=['#f2e85c','#9bd37f','#43b59f','#2f7c91','#3b437d'];
const lowPalette=[...palette].reverse();
const map=L.map('map',{preferCanvas:true,zoomControl:false}).setView([30.32,-97.7],9);
L.control.zoom({position:'bottomright'}).addTo(map);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'}).addTo(map);
let gridLayer;

const fmt=(v,u)=>v==null?'Not accessible':u==='indicator'?(v===1?'Within 15 minutes':'Not within 15 minutes'):u==='types'?`${Number.isInteger(v)?v:v.toFixed(1)} of 8 types`:u==='minutes'?`${v.toFixed(1)} min`:u==='acres'?`${Math.round(v).toLocaleString()} acres`:u==='jobs'?Math.round(v).toLocaleString():u==='ratio'?`${Math.round(v*100)}%`:`${v.toFixed(2)}`;
const quantile=(a,q)=>{if(!a.length)return null;const p=(a.length-1)*q,b=Math.floor(p),r=p-b;return a[b+1]!==undefined?a[b]+r*(a[b+1]-a[b]):a[b]};
Object.assign(destinationFiles,{community_social_recreation_nearest:'community_social_recreation.geojson',senior_center_nearest:'senior_centers.geojson',urgent_care_clinic_nearest:'urgent_care_clinics.geojson',urgent_care_clinic_third_nearest:'urgent_care_clinics.geojson'});
function scenario(){return state.catalog.scenarios.find(s=>s.id===state.scenario)}
function currentSeries(){return state.displaySeries||state.result?.series.find(s=>s.id===state.series)}
function showStatus(t){$('status').textContent=t;$('status').classList.add('show');setTimeout(()=>$('status').classList.remove('show'),1800)}
function setOptions(el,items,value,label=x=>x){el.innerHTML=items.map(x=>`<option value="${x}">${label(x)}</option>`).join('');if(items.includes(value))el.value=value;return el.value}
function updateURL(){const u=new URL(location.href);u.search='';['scenario','mode','series','region','populationGroup'].forEach(k=>u.searchParams.set(k,state[k]));if(window.equityViewActive?.())u.searchParams.set('view','equity');history.replaceState(null,'',u)}

let resultRequest=0;
async function loadResult(){
  const request=++resultRequest;
  state.displaySeries=null;
  const s=scenario(); const actualMode=state.mode==='comparison'?'drive':state.mode;
  const file=s.files[`${actualMode}:${state.period}`];
  if(!file){showStatus('This combination is not available');return}
  const result=await fetch(file).then(r=>r.json());
  if(request!==resultRequest)return;
  state.result=result;
  let transit=null;
  if(state.mode==='comparison'){
    const transitFile=s.files[`walk_transit:${state.period}`];
    if(!transitFile){showStatus('Transit comparison unavailable');return}
    transit=await fetch(transitFile).then(r=>r.json());
    if(request!==resultRequest)return;
  }
  let choices=state.result.series.map(x=>x.id);
  if(transit)choices=choices.filter(id=>transit.series.some(x=>x.id===id));
  state.series=setOptions($('metric'),choices,choices.includes(state.series)?state.series:choices[0],id=>state.result.series.find(x=>x.id===id).label);
  let values=[...currentSeries().values];
  if(transit){
    const tv=transit.series.find(x=>x.id===state.series)?.values||[];
    const direction=currentSeries().direction;
    values=values.map((auto,i)=>{const tr=tv[i];if(auto==null||tr==null)return null;return direction==='higher'?(auto>0?tr/auto:null):(tr>0?auto/tr:null)});
    state.displaySeries={id:state.series,label:'Transit access relative to auto',unit:'ratio',direction:'higher',values};
  }
  render(); updateURL();
}

function render(){
  const s=scenario(), ser=currentSeries();
  const active=state.grid.features.map((f,i)=>state.region==='metro'||f.properties.region==='austin'?i:-1).filter(i=>i>=0);
  const allValues=active.map(i=>ser.values[i]).filter(v=>v!=null&&Number.isFinite(v));
  const positive=allValues.filter(v=>v>0).sort((a,b)=>a-b);
  const vals=[...allValues].sort((a,b)=>a-b);
  const cumulative=ser.direction==='higher'&&ser.unit!=='ratio';
  const colors=ser.direction==='lower'?lowPalette:palette;
  const breaks=ser.unit==='types'?[2,4,6]:ser.unit==='ratio'?[.25,.5,.75,1]:cumulative?[.25,.5,.75].map(q=>quantile(positive,q)):[.2,.4,.6,.8].map(q=>quantile(vals,q));
  gridLayer.eachLayer(layer=>{
    const i=layer.feature._i, inRegion=state.region==='metro'||layer.feature.properties.region==='austin', v=ser.values[i];
    if(!inRegion){layer.setStyle({fillOpacity:0,opacity:0});return}
    let c='#c9ced0';
    if(v!=null){
      if(ser.unit==='indicator')c=v===1?'#117d78':'#eee9d2';
      else if(cumulative&&v===0)c='#eee9d2';
      else{let k=breaks.findIndex(b=>v<=b);if(k<0)k=breaks.length;c=colors[cumulative?Math.min(k+1,4):k]}
    }
    layer.setStyle({fillColor:c,fillOpacity:v==null?.28:.76,color:'#fff',opacity:1,weight:.25});
  });
  const modeLabel=state.mode==='drive'?'Auto':state.mode==='walk_transit'?'Transit + walk':'Transit / auto';
  const periodLabel=state.period==='am_peak'?'Morning peak':'Midday';
  const regionLabel=state.region==='austin'?'City of Austin':'Austin metro';
  $('mapKicker').textContent=`${modeLabel.toUpperCase()} · ${periodLabel.toUpperCase()} · ${regionLabel.toUpperCase()}`;
  $('mapTitle').textContent=state.mode==='comparison'?'How closely does transit match auto access?':ser.label;
  let labels=[];
  if(ser.unit==='indicator')labels=[['Within 15 minutes','#117d78'],['Not within 15 minutes','#eee9d2']];
  else if(ser.unit==='ratio')labels=[['< 25%',colors[0]],['25–50%',colors[1]],['50–75%',colors[2]],['75–100%',colors[3]],['≥ 100%',colors[4]]];
  else if(ser.unit==='types')labels=[['0 types','#eee9d2'],['1–2 types',colors[1]],['3–4 types',colors[2]],['5–6 types',colors[3]],['7–8 types',colors[4]]];
  else if(cumulative)labels=[['0', '#eee9d2'],[`0–${fmt(breaks[0],ser.unit)}`,colors[1]],[`${fmt(breaks[0],ser.unit)}–${fmt(breaks[1],ser.unit)}`,colors[2]],[`${fmt(breaks[1],ser.unit)}–${fmt(breaks[2],ser.unit)}`,colors[3]],[`> ${fmt(breaks[2],ser.unit)}`,colors[4]]];
  else{const edges=[-Infinity,...breaks,Infinity];labels=colors.map((c,i)=>[i===0?`≤ ${fmt(edges[1],ser.unit)}`:i===4?`> ${fmt(edges[4],ser.unit)}`:`${fmt(edges[i],ser.unit)}–${fmt(edges[i+1],ser.unit)}`,c])}
  $('legend').innerHTML=`<h3>${ser.unit==='indicator'?'15-minute access':ser.unit==='ratio'?'Transit / auto':ser.unit}</h3>`+labels.map(([t,c])=>`<div class="legend-row"><i class="swatch" style="background:${c}"></i><span>${t}</span></div>`).join('')+`<div class="legend-row"><i class="swatch" style="background:#c9ced0"></i><span>${ser.unit==='indicator'?'Unavailable':s.measure==='aggregate'?'Incomplete / unavailable':'Not accessible'}</span></div>`;
  updateDestinationOverlay();
  if(window.syncEquity)window.syncEquity();
  if(window.renderMapInsights)window.renderMapInsights();
}
async function updateDestinationOverlay(){if(overlays.destination){map.removeLayer(overlays.destination);delete overlays.destination}if(!$('destinationsToggle').checked||!destinationFiles[state.scenario])return;const gj=await fetch(`data/${destinationFiles[state.scenario]}`).then(r=>r.json());overlays.destination=L.geoJSON(gj,{pointToLayer:(f,ll)=>L.circleMarker(ll,{radius:4,fillColor:'#d34949',fillOpacity:.9,color:'#fff',weight:1}),style:{color:'#34865e',weight:1,fillOpacity:.14},onEachFeature:(f,l)=>l.bindPopup(`<strong>${f.properties.name||f.properties.NAME||f.properties.facility_name||'Destination'}</strong>`)}).addTo(map)}
async function toggleOverlay(key,file,style,checked){if(overlays[key]){map.removeLayer(overlays[key]);delete overlays[key]}if(!checked)return;const gj=await fetch(`data/${file}`).then(r=>r.json());overlays[key]=L.geoJSON(gj,{style,interactive:false}).addTo(map);overlays[key].bringToBack()}
async function changeScenario(){state.period='am_peak';await loadResult()}
function updateRegion(){
  state.region=$('region').value;
  if(overlays.cityBoundary){map.removeLayer(overlays.cityBoundary);delete overlays.cityBoundary}
  if(state.region==='austin'){
    overlays.cityBoundary=L.geoJSON(state.cityBoundary,{interactive:false,style:{color:'#d2772e',weight:2,fillOpacity:0}}).addTo(map);
    map.fitBounds(overlays.cityBoundary.getBounds(),{padding:[18,18]});
  }else map.fitBounds(gridLayer.getBounds(),{padding:[20,20]});
  render();updateURL();
}

async function init(){
  const [catalog,grid,cityBoundary]=await Promise.all([fetch('data/catalog.json').then(r=>r.json()),fetch('data/h8-grid.geojson').then(r=>r.json()),fetch('data/austin-full-purpose.geojson').then(r=>r.json())]);state.catalog=catalog;state.grid=grid;state.cityBoundary=cityBoundary;grid.features.forEach((f,i)=>f._i=i);
  const q=new URLSearchParams(location.search);state.scenario=q.get('scenario')||'grocery_third_nearest';state.mode=q.get('mode')||'drive';state.period='am_peak';state.series=q.get('series');state.region=q.get('region')||'metro';$('region').value=state.region;
  const aliases={public_center_nearest:'community_social_recreation_nearest',urgent_care_nearest:'urgent_care_clinic_nearest',urgent_care_third_nearest:'urgent_care_clinic_third_nearest'};if(aliases[state.scenario]){state.scenario=aliases[state.scenario];state.series=null;}
  setOptions($('destination'),catalog.scenarios.map(x=>x.id),state.scenario,id=>catalog.scenarios.find(x=>x.id===id).destination);state.scenario=$('destination').value;document.querySelectorAll('.mode-tabs button').forEach(b=>b.classList.toggle('active',b.dataset.mode===state.mode));
  gridLayer=L.geoJSON(grid,{onEachFeature:(f,l)=>l.on('click',()=>{if((state.region==='metro'||f.properties.region==='austin')&&window.selectInsight)window.selectInsight(f._i);}),style:{fillColor:'#ddd',fillOpacity:.4,color:'#fff',weight:.25}}).addTo(map);map.fitBounds(gridLayer.getBounds(),{padding:[20,20]});
  await initPopulation();
  await toggleOverlay('counties','county-boundaries.geojson',{color:'#344e5c',weight:1.3,dashArray:'5 4',fillOpacity:0},true);await changeScenario();if(state.region==='austin')updateRegion();$('status').classList.remove('show');
}
$('destination').addEventListener('change',async e=>{state.scenario=e.target.value;state.series=null;await changeScenario()});$('metric').addEventListener('change',async e=>{state.series=e.target.value;if(state.mode==='comparison')await loadResult();else{state.displaySeries=null;render();updateURL()}});document.querySelectorAll('.mode-tabs button').forEach(b=>b.addEventListener('click',async()=>{state.mode=b.dataset.mode;document.querySelectorAll('.mode-tabs button').forEach(x=>x.classList.toggle('active',x===b));await loadResult()}));
$('region').addEventListener('change',updateRegion);
$('destinationsToggle').addEventListener('change',updateDestinationOverlay);$('countiesToggle').addEventListener('change',e=>toggleOverlay('counties','county-boundaries.geojson',{color:'#344e5c',weight:1.3,dashArray:'5 4',fillOpacity:0},e.target.checked));$('blocksToggle').addEventListener('change',e=>toggleOverlay('blocks','census-block-groups.geojson',{color:'#596b75',weight:.45,fillOpacity:0},e.target.checked));$('shareButton').addEventListener('click',async()=>{await navigator.clipboard.writeText(location.href);showStatus('View link copied')});$('menuButton').addEventListener('click',()=>{$('sidebar').classList.toggle('open')});
init().catch(e=>{console.error(e);$('status').textContent='Unable to load the prototype data';$('status').classList.add('show')});

function basketPopup(i){
 if(state.scenario!=='essential_destinations'||state.mode==='comparison')return '';
 const d=state.result;
 return `<p><b>${d.categories_reached[i]} of 8 types reached</b> within the ${d.routing_limit_minutes}-minute search limit.</p><table>${d.basket.map((label,j)=>`<tr><td>${label}</td><td>${d.nearest_times[i][j]==null?'Not reached':fmt(d.nearest_times[i][j],'minutes')}</td></tr>`).join('')}</table><small>Average requires all eight types. Equal category weights; no partial average.</small>`;
}
