"""Offline evaluation AFTER selection is frozen; never imported by selector."""
import hashlib,json,sys
from pathlib import Path
import numpy as np
p=Path(sys.argv[1]);blob=(p/'selection.json').read_bytes()
assert hashlib.sha256(blob).hexdigest()==(p/'selection.sha256').read_text().strip()
r=json.loads(blob);cfg=json.loads((p/'config.json').read_text())
qpath=Path(cfg['workload'])/'queries.json';qb=qpath.read_bytes();assert hashlib.sha256(qb).hexdigest()==r['workload_hash']
lookup={q['id']:q for q in json.loads(qb)};qs=[lookup[i] for i in r['query_ids']]
assert all(q['split']=='development' for q in qs)
# Ground truth comes only from the already-inspected offline development report.
prior=json.loads((Path(cfg['input_runs'])/'results.json').read_text())
truth_map=dict(zip(prior['query_ids'],prior['oracle']));truth=np.array([truth_map[q['id']] for q in qs])
scored=[]
for row in r['runs']:
    if not row['feasible']:continue
    errors=abs(np.array(row['predictions'])-truth);metrics={}
    for agg in ('count','sum_bytes'):
        ix=np.array([q['aggregate']==agg for q in qs]);e=errors[ix]
        metrics[agg]=dict(mae=float(e.mean()),median=float(np.median(e)),p95=float(np.quantile(e,.95)))
    scored.append(dict(seed=row['seed'],width=row['width'],cap=row['cap'],strategy=row['strategy'],bytes=row['bytes'],selected=row['selected'],summary_answers=sum(x!='generator' for x in row['routes']),metrics=metrics))
(p/'evaluation.json').write_text(json.dumps(dict(selection_hash=hashlib.sha256(blob).hexdigest(),split='development',runs=scored),indent=2))
for cap in cfg['byte_caps']:
    for width in cfg['hidden_widths']:
        for strategy in cfg['strategies']:
            group=[x for x in scored if (x['cap'],x['width'],x['strategy'])==(cap,width,strategy)]
            if group:print(cap,width,strategy,'N',len(group),'size',max(x['bytes'] for x in group),'summary answers',np.mean([x['summary_answers'] for x in group]),'MAE', [np.mean([x['metrics'][a]['mae'] for x in group]) for a in ('count','sum_bytes')])
