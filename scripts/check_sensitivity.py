"""Independent arithmetic checks and time-first tie sensitivity."""
from pathlib import Path
import json
D=Path(__file__).resolve().parents[1]/'data'
extra=D/'sensitivity_inputs.json'
y=json.loads((D/'sensitivity_results.json').read_text())
dt=[117,110,68,68,170,202,73,140,67,365,267,0]
B,G=y['original']
a=y['May18']
for key, expected in json.loads((D/'v5_expected.json').read_text()).items():
    if key in ('1','2'):
        assert all(a[key][k]==v for k,v in expected.items())
    else:
        assert a[key]==expected
assert [a[str(d)]['breakable'] for d in (1,2)]==[4,8]
for d in [1,2]:
    for (r,t),v,pairs in a[str(d)]['tests']:
        assert sum((h-l)*w for (h,l),w in zip(pairs,dt))==v
        for i,p in enumerate(pairs):
            assert sum(p)<=19
            for j,z in enumerate(p):
                l,u=B[j][i]
                e=d if (j,i)==(r,t) else 0
                assert max(l-e,0)<=z<=min(u+e,19)
                if [j,i] in a['decision_full'][2]:assert z==G[j][i]
    assert max(q[1] for q in a[str(d)]['tests'])==[0,73,243][d]
    assert a[str(d)]['all']==a[str(d)]['extend']
    assert {tuple(q) for q in a[str(d)]['all'][2]}-set(map(tuple,a['decision_full'][2]))==set([(0,4),(0,7)][:d])
if not extra.exists():
    print('Public witness checks passed.')
    raise SystemExit(0)
x=json.loads(extra.read_text())
assert [y['May24_C'+c+'_m1']['contrast'] for c in '24']==[192,-248]
assert y['May24_C4_m0']['decision_full']==[1,[-299,-114],[[0,2]]]
assert x['human']['4'][3][1:]==[3,4,5,5]
assert y['duration']['all']==[16,26788.63,25695] and y['missing']==[1472,27968,6232]
# At these two grids every combination respects the cap. Compare two tie orders.
for day,(w,A,B) in x['paired'].items():
    assert all(a[1]+b[1]<=19 for a,b in zip(A,B))
    for time_first in (False,True):
        arms=[[p[:] for p in arm] for arm in [A,B]]
        order=sorted([(-(u-l)*w[i],(i,r) if time_first else (r,i),r,i) for r,arm in enumerate(arms) for i,(l,u) in enumerate(arm)])
        for k,(_,_,r,i) in enumerate(order,1):
            arms[r][i]=[sum(arms[r][i])//2]*2
            lo=sum((a[0]-b[1])*t for a,b,t in zip(*arms,w))
            if lo>0:break
        if not time_first:assert k==y['proxy'+day]['dt_width'][0]
        print(day,'May', 'time first' if time_first else 'region first',k,lo)
        if day=='16' and time_first:assert k==19
print('All witness, coverage-conflict, duration and tie checks passed.')
