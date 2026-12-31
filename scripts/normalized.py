"""Exploratory comparison. Run from repository root with the package installed."""
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from choicegate.active_review import evaluate_query_candidates,query_interval,apply_query_answer,_scalar_truth,select_query
from choicegate.solver import _coerce_spec
from choicegate import infer_contrasts
D=Path(__file__).resolve().parents[1]/'data'
def pick(c,policy='dt_width',video=False):
    rows=evaluate_query_candidates(c)
    if video: rows=[r for r in rows if r.query[1]=='counts']
    def rank(r):
        q=r.query
        _,key,i=q
        l,u=query_interval(c,q)
        w=((c.times[i+1]-c.times[i]) if i+1<len(c.times) else 0) if key in ('counts','totals') else 1
        scale=2*c.cap*(c.times[-1]-c.times[0]) if key in ('counts','totals') else 2*(len(c.times)-1)*c.inferred_event_cap()
        return (-(u-l)*w/scale if scale else 0,q)
    if not rows:return None
    return (min(rows,key=rank) if policy=='dt_width' else select_query(c,rows,policy=policy)).query
def run(x):
    c=_coerce_spec(x['case'])
    path=[]
    out=[]
    for b in range(7):
        r=infer_contrasts(c)
        out.append([x['identity'],b,r.certified_count,r.entry_status,r.occupancy_status,path[:],r.ranges])
        if b<6:
            q=pick(c)
            if q is not None:
                v=_scalar_truth(x['truth'],q)
                c=apply_query_answer(c,q,v)
                path.append([*q,v])
    return out
if __name__=='__main__':
    items=json.loads((D/'fixed_inputs.json').read_text(encoding='utf8'))
    with ProcessPoolExecutor(4) as pool: rows=[r for group in pool.map(run,items) for r in group]
    (D/'normalized_results.json').write_text(json.dumps(rows))
    for suite in ('synthetic','annotation'):
        print(suite,[sum(r[2] for r in rows if r[0].startswith(suite) and r[1]==b) for b in range(7)])
    ref=json.loads((D/'complete_results.json').read_text(encoding='utf8'))['rows']
    paths={(r['identity'],r['budget'],r['policy']):r['queries'] for r in ref}
    for p,q in [('decision_full','endpoint_width'),('decision_no_mean','endpoint_width'),('decision_no_worst','decision_full')]:
        print(p,q,sum(paths[x,b,p]!=paths[x,b,q] for x,b,*_ in rows))
