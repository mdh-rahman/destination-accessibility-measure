#!/usr/bin/env python3
"""Build a new matched team snapshot from verified existing AM outputs.
No routing or inventory changes. Run the clinic third-nearest scenario first.
"""
import argparse, csv, hashlib, json, math, shutil, subprocess, tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

P=argparse.ArgumentParser()
P.add_argument('--root',required=True,type=Path)
P.add_argument('--baseline',required=True,type=Path)
P.add_argument('--output',required=True,type=Path)
a=P.parse_args(); root=a.root.resolve(); base=a.baseline.resolve(); out=a.output.resolve()
assert not out.exists(), 'Never overwrite a snapshot'
build_utc=datetime.now(timezone.utc).isoformat()
source_commit=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
work=root/'case-studies/austin/outputs/working'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
 with p.open(newline='') as f:return list(csv.DictReader(f))
def write(p,rows):
 with p.open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def val(x):return None if x in ('NA','','NaN') else float(x)
manifest=json.loads((base/'manifest.json').read_text())
for f in manifest['files']:
 p=base/f['path'];assert p.stat().st_size==f['bytes'] and sha(p)==f['sha256'],str(p)
results=read(base/'accessibility/accessibility_results.csv'); dictionary=read(base/'accessibility/measure_dictionary.csv')
area={r['h3_id']:r['in_austin'] for r in results}; ids=sorted(area); assert len(ids)==13189
sources={};audit=[];manifests={}
def load(sc,mode):
 p=work/sc/mode/'am_peak';m=json.loads((p/'run_manifest.json').read_text())
 inv=root/m['inventory_path']
 if not inv.exists(): inv=root/'case-studies/austin'/m['inventory_path']
 assert hashlib.md5(inv.read_bytes()).hexdigest()==m['inventory_md5'],sc
 assert m['mode']==mode and m['period']=='am_peak' and m['origin_records']==len(ids)
 if mode=='walk_transit': assert m['maximum_trip_minutes']==90 and m['maximum_walk_minutes']==20 and m['transit_percentile']==50
 rr=read(p/'accessibility.csv');assert len(rr)==len(ids) and {x['geography_id'] for x in rr}==set(ids)
 data={x['geography_id']:val(x['access_value']) for x in rr}
 for x in rr:
  v=data[x['geography_id']];assert (x['is_reachable'].lower()=='true')==(v is not None)
  assert v is None or 0<=v<=m['maximum_trip_minutes']
 for src in [p/'accessibility.csv',p/'run_manifest.json',inv]: sources[str(src.relative_to(root))]=sha(src)
 manifests[f'{sc}__{mode}.json']=p/'run_manifest.json'
 audit.append(dict(scenario=sc,mode=mode,origins=len(data),inventory_records=m['inventory_records'],inventory_hash_matches=True,modeled=sum(v is not None for v in data.values())))
 return data
cats=[('grocery','Grocery stores','grocery_nearest'),('childcare','Childcare','childcare_nearest'),('pharmacy','Pharmacies','pharmacy_nearest'),('urgent_care_clinics','Urgent care/clinics','urgent_care_clinic_nearest'),('hospital','Hospitals','hospital_nearest'),('park','Parks and open space','park_nearest'),('library','Libraries','library_nearest'),('community_social_recreation','Community/social/recreation centers','community_social_recreation_nearest'),('senior_center','Senior centers','senior_center_nearest')]
nearest={key:load(sc,'walk_transit') for key,label,sc in cats}
third={mode:load('urgent_care_clinic_third_nearest',mode) for mode in ['drive','walk_transit']}
grocery={mode:load('grocery_third_nearest',mode) for mode in ['drive','walk_transit']}
# Independently reconstruct the third order statistic from saved OD times.
with tempfile.TemporaryDirectory() as td:
 dest=Path(td)/'cells.csv'
 code='''suppressPackageStartupMessages({library(sf);library(h3jsr)})
x=st_read("case-studies/austin/data/destinations/center_clinic_update_2026-11-17/urgent_care_clinics.gpkg",quiet=TRUE)
x=st_transform(x,4326)
write.csv(data.frame(cell=h3jsr::point_to_cell(suppressWarnings(st_point_on_surface(x)),res=8,simple=TRUE)),commandArgs(TRUE)[1],row.names=FALSE)
'''
 subprocess.run(['Rscript','-e',code,str(dest)],cwd=root,check=True)
 weights=Counter(x['cell'] for x in read(dest)); assert sum(weights.values())==72
 for mode in third:
  matrix=work/'urgent_care_clinic_nearest'/mode/'am_peak/travel_matrix_subset.csv'
  sources[str(matrix.relative_to(root))]=sha(matrix)
  times=defaultdict(list)
  for x in read(matrix):
   assert x['from_id'] in area
   w=weights[x['to_id']] if mode=='drive' else 1
   assert w>0
   times[x['from_id']].extend([float(x['travel_time'])]*w)
  for i in ids:
   tt=sorted(times[i]);expected=tt[2] if len(tt)>=3 else None;got=third[mode][i]
   assert (got is None and expected is None) or (got is not None and expected is not None and abs(got-expected)<1e-7),(mode,i,got,expected)
  first=load('urgent_care_clinic_nearest',mode)
  assert all(v is None or first[i] is not None and v>=first[i]-1e-7 for i,v in third[mode].items())
# Preserve established baseline schema and all historical series.
new=[];newdict=[]
def append(sc,label,mode,mid,title,unit,direction,values,statuses=None):
 newdict.append(dict(scenario=sc,destination=label,mode=mode,period='am_peak',measure_id=mid,label=title,unit=unit,direction=direction))
 for i in ids:
  v=values[i]
  new.append(dict(h3_id=i,in_austin=area[i],scenario=sc,destination=label,mode=mode,period='am_peak',measure_id=mid,value='' if v is None else v,unit=unit,direction=direction,result_status=(statuses[i] if statuses else 'modeled' if v is not None else 'not_reached_within_model')))
for key,label,sc in cats:
 values={i:int(nearest[key][i] is not None and nearest[key][i]<=15) for i in ids}
 append(sc.replace('_nearest','_within_15_minutes'),label,'walk_transit','reachable__15','At least one '+label.lower()+' within 15 minutes','indicator','higher',values)
count={i:sum(nearest[key][i] is not None and nearest[key][i]<=15 for key,_,_ in cats) for i in ids}
append('everyday_destinations_current','All nine current destination types','walk_transit','category_count__15','Destination types within 15 minutes (current nine types)','types','higher',count)
for mode in third:
 append('urgent_care_clinic_third_nearest','Urgent care/clinics',mode,'facility_count__3','Travel time to third-nearest urgent care/clinic','minutes','lower',third[mode])
oldkeys={(r['scenario'],r['mode'],r['period'],r['measure_id']) for r in dictionary}
assert not oldkeys.intersection((r['scenario'],r['mode'],r['period'],r['measure_id']) for r in newdict)
# Keep a compact, directly usable table alongside the full snapshot.
wide=[]
for i in ids:
 row=dict(h3_id=i,in_austin=area[i])
 for key,label,sc in cats:
  v=nearest[key][i];row[key+'_nearest_transit_minutes']='' if v is None else v;row[key+'_within_15_transit']=int(v is not None and v<=15)
 row['destination_types_within_15_transit']=count[i]
 for mode in third:
  for category,data in [('grocery',grocery),('urgent_care_clinics',third)]:
   v=data[mode][i];row[f'{category}_third_nearest_{mode}_minutes']='' if v is None else v
   row[f'{category}_third_nearest_{mode}_status']='modeled' if v is not None else 'not_reached_within_model'
   for t in ([5,10,15] if mode=='drive' else [15,30,45]): row[f'{category}_three_within_{t}_{mode}']=int(v is not None and v<=t)
 wide.append(row)
shutil.copytree(base,out,copy_function=shutil.copyfile)
folder=out/'accessibility/december_update';folder.mkdir()
write(out/'accessibility/accessibility_results.csv',results+new)
write(out/'accessibility/measure_dictionary.csv',dictionary+newdict)
write(folder/'updated_measures.csv',new);write(folder/'updated_measure_dictionary.csv',newdict)
write(folder/'origin_access_review.csv',wide);write(folder/'source_audit.csv',audit)
summary=[]
for r in newdict:
 rr=[x for x in new if all(x[k]==r[k] for k in ['scenario','mode','measure_id'])]; vv=[float(x['value']) for x in rr if x['value']!='']
 summary.append(dict(scenario=r['scenario'],mode=r['mode'],measure_id=r['measure_id'],origins=len(rr),modeled=len(vv),not_reached=len(rr)-len(vv),minimum=min(vv),maximum=max(vv),positive=sum(v>0 for v in vv)))
write(folder/'qa_summary.csv',summary)
for name,p in manifests.items():shutil.copyfile(p,folder/name)
shutil.copyfile(root/'case-studies/austin/config/accessibility.yml',out/'accessibility/analysis_configuration.yml')
codefolder=folder/'reproduction';codefolder.mkdir()
codefiles=['workflows/04_shared_data/build_december_access_update.py','workflows/03_accessibility/run_accessibility.R','R/accessibility_measures.R','R/accessibility_scenarios.R','R/travel_matrices.R','case-studies/austin/config/accessibility.yml']
for name in codefiles:
 dest=codefolder/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(root/name,dest)
readme='''DECEMBER 15, 2026 — ACCESSIBILITY UPDATE FOR ALEX KARNER

Use accessibility/december_update/origin_access_review.csv for quick inspection.
It contains all 13,189 metro H3 resolution-8 origins and the nine current destination
nearest-transit times, 15-minute indicators, nine-type count, third-nearest grocery
and urgent care/clinic times for both modes, and threshold qualification flags.
No bonus points or profile weights have been adopted by this data update.

Full integration: point DAM_DATA_DIR to this complete dated snapshot. The existing
accessibility/accessibility_results.csv and measure_dictionary.csv retain all 61
baseline series and append 12 new series (73 total). Updated-only versions are in
accessibility/december_update/. Destination inventories and baseline results are
unchanged. The clinic inventory remains the existing 72-location urgent care/clinics
category. No reclassification or additional inventory screening was performed.

For the 15-minute transit option, add 15 to walk_transit budgets in the team's
config/benefits.yml. The existing current nearest-facility series already contain
the travel times needed; evaluate time <=15, inclusive. Derived indicator series
are supplied as a check, not replacements for the continuous nearest times.
The updated nine-type count is not a housing-profile score. Families/other baskets
and weights should be selected in the team configuration; they are not imposed here.

For clinic variety use urgent_care_clinic_third_nearest, facility_count__3.
Do not use legacy urgent_care_third_nearest: it uses the older NPPES inventory.
Grocery variety uses existing grocery_third_nearest, facility_count__3.
Flags for 5/10/15-minute driving and 15/30/45-minute transit allow threshold review.
The proposed bonus (2.5 points each) is not added to any published score.

Routing assumptions remain July 13, 2026 AM, 07:00–08:59, 50th-percentile transit
travel times, archived CapMetro/OSM, 20-minute walking limit, 90-minute transit cap;
automobile uses the existing ArcGIS AM matrix capped at 60 minutes. The threshold
covers the modeled total transit-plus-walking journey, not just in-vehicle time.
This update reuses saved matrices and does not update or revalidate GTFS services.
A modeled non-reach within the routing cap implies 0 for the 15-minute indicator;
its continuous travel time remains blank with not_reached_within_model status.
Zero minutes is valid. Results do not distinguish a walk-only itinerary from one
using a transit vehicle. No new routing was required.

The baseline in_austin field is the older DAM full-purpose subset (887 origins),
NOT the team's 1,029-cell full/limited-purpose reporting footprint. Join by h3_id
to the team's current geography; do not filter on in_austin for that dashboard.
Historical demographic/equity summaries and old combined-center series in this
snapshot remain historical and have NOT been rebuilt for the new definitions.

VALIDATION: baseline manifest checksums verified; all source inventory hashes
match their run manifests; all series have the same 13,189 unique origins; both
new third-nearest results independently reconstructed from saved OD times and
checked against nearest times. Reproduction code and hashes accompany the data.

The manifest records the exact DAM source commit and bundled code hashes.
source_worktree_modified reports whether bundled workflow/configuration files
differ from that commit. Use a package with false for a reproducible published
code handover. Build each update at a NEW path; preserve earlier snapshots.
'''
(out/'UPDATE_2026-12-15.txt').write_text(readme)
(out/'README.txt').write_text(readme+'\n--- HISTORICAL BASELINE README ---\n'+(base/'README.txt').read_text())
integration = dict(snapshot=build_utc[:10], source_commit=source_commit, transit_budgets=[15,30,45,60], third_nearest_clinic_scenario='urgent_care_clinic_third_nearest', third_nearest_measure_id='facility_count__3')
(folder/'integration_settings.json').write_text(json.dumps(integration,indent=2))
(folder/'INTEGRATION.txt').write_text('Apply snapshot and source_commit from integration_settings.json to config/benefits.yml. The snapshot value follows created_utc because the team importer validates the UTC date; the folder name uses the local work date. Add 15 to walk_transit budgets. Retain existing scenario_map for nearest center/clinic measures. Use urgent_care_clinic_third_nearest for the new third-nearest measure. The manifest records the source commit, bundled code hashes, and whether bundled source files were modified.\n\nReproduce third-nearest measures in DAM:\nRscript workflows/03_accessibility/run_accessibility.R --scenario urgent_care_clinic_third_nearest --mode drive --period am_peak --reuse-matrix case-studies/austin/outputs/working/urgent_care_clinic_nearest/drive/am_peak/travel_matrix_subset.csv\nRscript workflows/03_accessibility/run_accessibility.R --scenario urgent_care_clinic_third_nearest --mode walk_transit --period am_peak --reuse-matrix case-studies/austin/outputs/working/urgent_care_clinic_nearest/walk_transit/am_peak/travel_matrix_subset.csv\npython3 workflows/04_shared_data/build_december_access_update.py --root DAM_ROOT --baseline BASELINE_SNAPSHOT --output NEW_SNAPSHOT\n')
m=dict(manifest);m['baseline_source_commit']=manifest['source_commit'];m['baseline_snapshot']='2026-11-17';m['baseline_manifest_sha256']=sha(base/'manifest.json');m['created_utc']=build_utc;m['snapshot']=build_utc[:10];m['source_commit']=source_commit;m['source_worktree_modified']=any(subprocess.run(['git','-C',str(root),'diff','--quiet','HEAD','--',name]).returncode != 0 or subprocess.run(['git','-C',str(root),'ls-files','--error-unmatch',name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode != 0 for name in codefiles);m['bundled_code_sha256']={s:sha(root/s) for s in codefiles};m['update_source_sha256']=sources;m['series']=len(dictionary+newdict);m['accessibility_rows']=len(results+new);m['update_note']='12 new series: nine 15-minute transit indicators, current nine-type count, and two third-nearest clinic times. Historical summaries retained.'
m['files']=[dict(path=str(p.relative_to(out)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='manifest.json']
(out/'manifest.json').write_text(json.dumps(m,indent=2))
print(json.dumps({'output':str(out),'series':m['series'],'rows':m['accessibility_rows'],'qa':summary},indent=2))
