"""Derived development diagnostics; no changes to trained models or releases."""
import json,sys
from pathlib import Path
import numpy as np

p=Path(sys.argv[1]);r=json.loads((p/'results.json').read_text());cfg=json.loads((p/'config.json').read_text())
qs={q['id']:q for q in json.loads((Path(cfg['workload'])/'queries.json').read_text())}
queries=[qs[i] for i in r['query_ids']]
assert all(q['split']=='development' for q in queries)
truth=np.array(r['oracle']);reports=[]
for run in r['runs']:
    folder=p/f"{run['layout']}-{run['seed']}";m=json.loads((folder/'metadata.json').read_text())
    predicted=dict(run['predictions'])
    predicted['normalized_count_reconstruction']=(np.array(predicted['cell_reconstructed'])*m['archive_rows_public']/run['noisy_total']).tolist()
    summary={}
    for method,values in predicted.items():
        summary[method]={}
        for agg in ('count','sum_bytes'):
            mask=np.array([q['aggregate']==agg for q in queries]);e=abs(np.array(values)-truth)[mask]
            summary[method][agg]={'mae':float(e.mean()),'p95':float(np.quantile(e,.95))}
    reports.append(dict(layout=run['layout'],seed=run['seed'],shape=run['shape'],noisy_total=run['noisy_total'],metrics=summary,
        fits_caps={method:{str(cap):size<=cap for cap in cfg['storage_caps']} for method,size in run['retained_bytes'].items()}))
(p/'diagnostics.json').write_text(json.dumps(reports,indent=2))
for layout in cfg['layouts']:
    rr=[x for x in reports if x['layout']==layout];print(layout,'shape',rr[0]['shape'],'noisy_total',[round(x['noisy_total']) for x in rr])
    for method in rr[0]['metrics']:
        print(method,[float(np.mean([x['metrics'][method][agg]['mae'] for x in rr])) for agg in ('count','sum_bytes')])
