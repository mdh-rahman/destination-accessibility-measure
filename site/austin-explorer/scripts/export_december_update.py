#!/usr/bin/env python3
"""Publish the validated December clinic and 15-minute indicators to DAM assets."""
import argparse,csv,json,hashlib
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--snapshot',required=True,type=Path);a=ap.parse_args()
site=Path(__file__).resolve().parents[1];data=site/'data'
m=json.loads((a.snapshot/'manifest.json').read_text());assert not m['source_worktree_modified']
source=a.snapshot/'accessibility/december_update/origin_access_review.csv'
entry=next(f for f in m['files'] if f['path']=='accessibility/december_update/origin_access_review.csv');assert hashlib.sha256(source.read_bytes()).hexdigest()==entry['sha256']
rows={r['h3_id']:r for r in csv.DictReader(source.open())}
grid=json.loads((data/'h8-grid.geojson').read_text())['features'];ids=[f['properties']['h3_id'] for f in grid];assert len(ids)==len(rows) and set(ids)==set(rows)
cat=json.loads((data/'catalog.json').read_text())
sc='urgent_care_clinic_third_nearest'
new=dict(id=sc,destination='Urgent care/clinics · third nearest',short='Urgent care/clinics',measure='time',description='Travel time to the third-nearest urgent-care facility or clinic',source='Reviewed 72-location urgent care/clinics inventory; December accessibility update',inventory_count=72,modes=['drive','walk_transit'],periods=['am_peak'],files={})
for mode in ['drive','walk_transit']:
 field=f'urgent_care_clinics_third_nearest_{mode}_minutes';values=[float(rows[i][field]) if rows[i][field] else None for i in ids]
 name=f'data/results/{sc}__{mode}__am_peak.json';new['files'][mode+':am_peak']=name
 obj=dict(scenario=sc,mode=mode,period='am_peak',series=[dict(id='facility_count__3',label='Travel time to the third-nearest urgent care/clinic',unit='minutes',direction='lower',values=values)])
 (site/name).write_text(json.dumps(obj,separators=(',',':')))
cat['scenarios']=[s for s in cat['scenarios'] if s['id']!=sc]
pos=next(i for i,s in enumerate(cat['scenarios']) if s['id']=='urgent_care_clinic_nearest')+1;cat['scenarios'].insert(pos,new)
mapping={'grocery_nearest':'grocery','childcare_nearest':'childcare','pharmacy_nearest':'pharmacy','urgent_care_clinic_nearest':'urgent_care_clinics','hospital_nearest':'hospital','park_nearest':'park','library_nearest':'library','community_social_recreation_nearest':'community_social_recreation','senior_center_nearest':'senior_center'}
for scenario,key in mapping.items():
 c=next(s for s in cat['scenarios'] if s['id']==scenario);p=site/c['files']['walk_transit:am_peak'];obj=json.loads(p.read_text());obj['series']=[s for s in obj['series'] if s['id']!='reachable__15'];v=[int(rows[i][key+'_within_15_transit']) for i in ids]
 obj['series'].append(dict(id='reachable__15',label=f'{c["short"]}: reachable within 15 minutes',unit='indicator',direction='higher',values=v));p.write_text(json.dumps(obj,separators=(',',':')))
cat['december_update']=dict(snapshot=m['snapshot'],source_commit=m['source_commit'],origins=len(ids));(data/'catalog.json').write_text(json.dumps(cat,indent=2))
print('Exported third-nearest clinics in both modes and nine 15-minute transit indicators.')
