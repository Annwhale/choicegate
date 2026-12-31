import json
from pathlib import Path
from run_empirical_video_review import _poly_count
D=Path(__file__).resolve().parents[1]/'data'
def read(name):return json.loads((D/name).read_text(encoding='utf8'))
frames=read('video_audit/reference_and_predictions.json')['frames']
for e in (0,1,2):
 print('margin',e,sum(max(0,_poly_count(f,.50)-e)<=len(f['reference_centres'])<=min(19,max(_poly_count(f,.50),_poly_count(f,.05))+e) for f in frames))
times=sorted({sum(x*y for x,y in zip(map(int,f['clock_candidate'].split(':')),[3600,60,1])) for f in frames})
slots={f['seconds'] for f in read('video_audit/full_sample_predictions.json')}
print(len(slots),[(b-a,len(slots.intersection(range(a,b)))) for a,b in zip(times,times[1:])])
rows=[r for r in read('complete_results.json')['rows'] if r['budget']==6 and r['suite']=='annotation']
for s in sorted({r['source'] for r in rows}):
 print(s,[(p,sum(r['certified'] for r in rows if r['source']==s and r['policy']==p)) for p in ('endpoint_width','decision_full','path_mass_decision')])

lookup={x['seconds']:x for x in read('video_audit/full_sample_predictions.json')}
for f in frames:
 t=sum(x*y for x,y in zip(map(int,f['clock_candidate'].split(':')),[3600,60,1]))
 assert all(f[k]==lookup[t]['camera'+str(f['camera'])][k] for k in ['boxes','scores'])
assert len(frames)==24 and len(lookup)==671
print('All 24 camera-time prediction arrays match the longer record.')
for suite in ['synthetic','annotation']:
 data=[r for r in read('complete_results.json')['rows'] if r['suite']==suite and r['budget']==6]
 for src in sorted({r['source'] for r in data})+['TOTAL']:
  print(suite,src,[sum(r['certified'] for r in data if r['policy']==p and (src=='TOTAL' or r['source']==src)) for p in ('endpoint_width','decision_full','path_mass_decision')])
