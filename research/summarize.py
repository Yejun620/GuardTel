"""Offline diagnostic reporting; no tuning or selection uses these results."""
import json, sys
from pathlib import Path
import numpy as np
p=Path(sys.argv[1]); r=json.loads((p/'results.json').read_text())
summary={}
# Floors fixed for diagnostic report: one flow and one clipped-flow byte cap.
for stage in [k for k in ['private_histogram','private_representation_large','private_table','generator_large'] if k in r['queries'][0]]:
    truth=np.array([q['oracle'] for q in r['queries']])
    pred=np.array([q[stage] for q in r['queries']])
    err=np.abs(pred-truth)
    summary[stage]={}
    for i,name in enumerate(['count','sum_bytes']):
        rel=err[:,i]/np.maximum(truth[:,i],[1,1048576][i])
        summary[stage][name]={'median_absolute':float(np.median(err[:,i])), 'p95_absolute':float(np.quantile(err[:,i],.95)), 'median_stabilized_relative':float(np.median(rel)), 'p95_stabilized_relative':float(np.quantile(rel,.95))}
summary['zero_groups']=int(sum(q['oracle'][0]==0 for q in r['queries']))
summary['rare_nonzero_groups_le_50']=int(sum(0<q['oracle'][0]<=50 for q in r['queries']))
(p/'summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2))
