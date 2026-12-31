"""Replay at frozen count level. Run from replication root with Python 3.12."""
import json, sys
from pathlib import Path
from itertools import accumulate, product
import numpy as np
from run_empirical_video_review import _poly_count, ROOT
from choicegate import AssaySpec, infer_contrasts, apply_query_answer
from weighted import pick

D = ROOT/'data'
extra = D/'sensitivity_inputs.json'
out = {}
def interval(row,m=1):
    return [max(0,row[2]-m),min(19,max(row[2],row[4])+m)]

def audit(key,dt,B,G,single=False,conflict=False):
    E = [[[0,19]]*11,[[0,0] if single else [0,19]]*11]
    spec = AssaySpec.from_dict(dict(regions=2,region_names=['A','B'],times=[0,*accumulate(dt[:-1])],
        counts=B,entries=E,exits=E,target_pair=[0,1],cap=19,event_cap=19,shared_population=not single))
    truth = sum(w*(a-b) for w,a,b in zip(dt,*G))
    R = out[key] = dict(seconds=sum(dt),contrast=truth,initial=infer_contrasts(spec).occupancy_contrast_range)
    for policy in ['decision_full','endpoint_width','dt_width','chronological']:
        cur = spec
        history = []
        while (result:=infer_contrasts(cur)).occupancy_status=='unresolved':
            q = pick(cur,policy,True)
            r,_,t = q
            cur = apply_query_answer(cur,q,G[r][t])
            history.append((r,t))
        R[policy] = [len(history),result.occupancy_contrast_range,history]
    print(key,truth,[v[0] for v in list(R.values())[3:]],flush=True)
    if conflict: return
    prefix = set(R['decision_full'][2])
    free = [(r,i) for i in range(12) for r in range(1 if single else 2) if (r,i) not in prefix]
    # Maximize the endpoint opposing the reference sign by enumerating integer states.
    sign = 1 if truth<0 else -1
    def extreme(i,checked,changed,d):
        ranges=[]
        for r in (0,1):
            l,h=B[r][i]
            if (r,i) in checked: l=h=G[r][i]
            elif (r,i) in changed: l,h=max(0,l-d),min(19,h+d)
            ranges.append(range(l,h+1))
        return max((sign*(a-b)*dt[i],a,b) for a,b in product(*ranges) if single or a+b<=19)
    for d in (1,2):
        base=[extreme(i,prefix,[],0) for i in range(12)]
        tests=[]
        for p in free:
            states=base.copy()
            states[p[1]]=extreme(p[1],prefix,[p],d)
            value=sum(s[0] for s in states)
            tests.append([p,sign*value,[s[1:] for s in states]])
        record=R[str(d)]=dict(tests=tests,breakable=sum(sign*v>=0 for _,v,_ in tests))
        if key.startswith('proxy'):continue
        # Dynamic expansion over all subsets of nonterminal labels. For each
        # subset, add the largest one-coordinate penalty to the nominal sum.
        n=1 if single else 2
        nominal=penalty=size=np.array([0],dtype=np.int32)
        for i in range(11):
            rows=[]
            for mask in range(2**n):
                checked={(r,i) for r in range(n) if mask>>r&1}
                z=extreme(i,checked,[],0)[0]
                rows.append((z,max(extreme(i,checked,[(r,i)],d)[0]-z for r in range(n)),len(checked)))
            nominal=np.concatenate([nominal+z for z,_,_ in rows])
            penalty=np.concatenate([np.maximum(penalty,p) for _,p,_ in rows])
            size=np.concatenate([size+k for _,_,k in rows])
        worst=nominal+penalty
        prefixmask=sum(1<<(n*i+r) for r,i in prefix)
        for name,mask in [('all',0),('extend',prefixmask)]:
            valid=np.flatnonzero((worst<0)&((np.arange(len(size),dtype=np.int32)&mask)==mask))
            k=int(size[valid].min())
            candidates=valid[size[valid]==k]
            j=int(candidates[worst[candidates].argmin()])
            record[name]=[k,int(sign*worst[j]),[(b%n,b//n) for b in range(11*n) if j>>b&1]]
        print(d,record['breakable'],record['all'],record['extend'],flush=True)
    if key=='May18':
        R['joint']=[sum(extreme(i,prefix,free,1)[0] for i in range(12))]
        sign=-1
        R['joint'].insert(0,-sum(extreme(i,prefix,free,1)[0] for i in range(12)))

frames=json.loads((D/'video_audit/reference_and_predictions.json').read_text(encoding='utf8'))['frames']
cams=[sorted([f for f in frames if int(f['camera'])==c],key=lambda f:f['id']) for c in (2,4)]
times=[sum(a*int(b) for a,b in zip([3600,60,1],f['clock_candidate'].split(':'))) for f in cams[0]]
B=[[interval([0,0,*[_poly_count(f,t) for t in (.5,.1,.05)]]) for f in cam] for cam in cams]
G=[[len(f['reference_centres']) for f in cam] for cam in cams]
out['original']=[B,G]
audit('May18',np.diff(times).tolist()+[0],B,G)
if not extra.exists():
    assert out['May18']['joint']==[-3439,716]
    assert [out['May18'][str(d)]['all'][:2] for d in (1,2)]==[[8,-127],[9,-173]]
    (D/'sensitivity_results.json').write_text(json.dumps(out,indent=2),encoding='utf8')
    print('Public May 18 replay complete. No optional cross-date inputs found.')
    sys.exit(0)
data=json.loads(extra.read_text())
rows=sum(data['human'].values(),[])
out['coverage']=[sum(interval(x,m)[0]<=x[1]<=interval(x,m)[1] for x in rows) for m in range(3)]
out['mae']=[sum(abs(x[j]-x[1]) for x in rows)/len(rows) for j in (2,3,4)]
for c,x in data['human'].items():
    for m in ([1,0] if c=='4' else [1]):
        audit('May24_C'+c+'_m'+str(m),np.diff([r[0] for r in x]).tolist()+[0],
              [[interval(r,m) for r in x],[[1,1]]*12],[[r[1] for r in x],[1]*12],True,m==0)
for day,(dt,a,b) in data['paired'].items():
    audit('proxy'+day,dt,[a,b],[[sum(p)//2 for p in arm] for arm in [a,b]])
out['duration']={}
for label,condition in [('all',lambda x:True),('C2',lambda x:x[0]==2),('C4',lambda x:x[0]==4),
                        ('overlap',lambda x:x[2]),('positive',lambda x:x[4]>0),('unresolved',lambda x:x[4]<=0<=x[5])]:
    z=[x for x in data['runs'] if condition(x)]
    out['duration'][label]=[len(z),round(sum(x[1] for x in z),2),sum(x[3] for x in z)]
N,A=data['slots']
out['missing']=[N-A,19*(N-A),19*A]
assert (data['may16_pairs']-1)*5==out['proxy16']['seconds']
assert out['coverage']==[23,24,24] and out['May18']['joint']==[-3439,716]
assert [out['May18'][str(d)]['all'][:2] for d in (1,2)]==[[8,-127],[9,-173]]
(D/'sensitivity_results.json').write_text(json.dumps(out,indent=2),encoding='utf8')
