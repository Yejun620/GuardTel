"""Score frozen v2 selections on inspected development answers only."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
p=Path(sys.argv[1]);blob=(p/'selection.json').read_bytes()
assert hashlib.sha256(blob).hexdigest()==(p/'selection.sha256').read_text().strip()
r=json.loads(blob);cfg=json.loads((p/'config.json').read_text());qb=(Path(cfg['workload'])/'queries.json').read_bytes()
assert hashlib.sha256(qb).hexdigest()==r['workload_hash']
lookup={q['id']:q for q in json.loads(qb)};qs=[lookup[i] for i in r['query_ids']]
assert all(q['split']=='development' for q in qs)
old=json.loads((Path(cfg['input_runs'])/'results.json').read_text());truthmap=dict(zip(old['query_ids'],old['oracle']));truth=np.array([truthmap[q['id']] for q in qs])
rows=[]
for run in r['runs']:
    if not run['feasible']:continue
    metrics={}
    for agg in ('count','sum_bytes'):
        ix=np.array([q['aggregate']==agg and v is not None for q,v in zip(qs,run['predictions'])])
        values=np.array([np.nan if v is None else v for v in run['predictions']]);err=abs(values-truth)[ix]
        metrics[agg]=dict(covered=int(ix.sum()),total=sum(q['aggregate']==agg for q in qs),covered_query_ids=[q['id'] for q,m in zip(qs,ix) if m],mae=float(err.mean()) if len(err) else None)
    rows.append({k:run[k] for k in ('seed','width','cap','strategy','bytes','coverage','selected')}|dict(metrics=metrics))
(p/'evaluation.json').write_text(json.dumps(dict(selection_hash=hashlib.sha256(blob).hexdigest(),runs=rows),indent=2))
for cap in cfg['byte_caps']:
 for width in cfg['hidden_widths']+[0]:
  for strategy in (cfg['strategies'] if width else ['uniform','discrepancy']):
   group=[x for x in rows if (x['cap'],x['width'],x['strategy'])==(cap,width,strategy)]
   if group:print(cap,width,strategy,'size',max(x['bytes'] for x in group),'dev coverage', [min(x['metrics'][a]['covered'] for x in group) for a in ('count','sum_bytes')],'MAE',[round(np.mean([x['metrics'][a]['mae'] for x in group]),2) for a in ('count','sum_bytes')],'test schema coverage', [x['coverage']['final_test']['summary_covered'] for x in group])
