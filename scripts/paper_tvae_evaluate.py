"""Seal TVAE answers without raw/labels, then append scores to frozen benchmark."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_tvae_common import OUT,DEFS,BASE_OUT,BASE_DEFS,SEEDS,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,verify


def serve():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    import numpy as np
    from app.paper_stats import Table
    p=read(DEFS/'protocol.json');queries=read(BASE_DEFS/'queries.json')
    base=read(BASE_DEFS/'protocol.json')
    if sha(BASE_DEFS/'queries.json')!=base['queries_sha256']:raise ValueError('Frozen queries changed')
    analysis=read(DEFS/'analysis_manifest.json')
    if sha(Path(__file__))!=analysis['files'][str(Path(__file__).relative_to(ROOT))]:
        raise ValueError('Serving source changed')
    rows={};banks={}
    for seed in SEEDS:
        complete=read(OUT/f'models/seed{seed}/completed.json');path=OUT/f'models/seed{seed}/bank.npz'
        if sha(path)!=complete['bank_sha256']:raise ValueError('TVAE bank changed')
        with np.load(path,allow_pickle=False) as loaded:values=loaded['values']
        if values.shape!=(p['retained']['total_rows'],8):raise ValueError('TVAE row/field mismatch')
        table=Table(values,p['archive']['rows']);answer=[]
        for q in queries:
            point,support=table.evaluate(q)
            answer.append(dict(id=q['id'],point=point,support=support))
        rows[str(seed)]=answer;banks[str(seed)]=complete['bank_sha256']
    if denied:raise PermissionError('TVAE serving attempted raw/labels: '+str(denied))
    result=dict(method='TVAE-UniformPorts',rows=rows,banks=banks,
        boundary=dict(raw_reads=0,label_reads=0,denied_reads=denied,probe_passed=True),**FLAGS)
    write(OUT/'serving/predictions.json',result,exclusive=True)
    write(OUT/'serving/seal.json',dict(predictions_sha256=sha(OUT/'serving/predictions.json'),
        protocol_sha256=sha(DEFS/'protocol.json'),queries_sha256=sha(BASE_DEFS/'queries.json'),
        analysis_manifest_sha256=sha(DEFS/'analysis_manifest.json'),boundary=result['boundary'],**FLAGS),exclusive=True)


def run():
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS,serious,tolerance
    from scripts.paper_evaluate import metrics,automatic_bins_safe,finite
    from scripts.paper_upstream import evaluator
    p=read(DEFS/'protocol.json');verify(p)
    complete=OUT/'evaluation/completed.json'
    if complete.exists():
        for path,expected in read(complete)['files'].items():
            if sha(ROOT/path)!=expected:raise ValueError('Completed TVAE evaluation changed')
        return
    if not (OUT/'serving/seal.json').exists():
        subprocess.run([BASELINE_PYTHON,'-B',str(Path(__file__)),'--serve'],cwd=ROOT,env=CPU_ENV,check=True)
    seal=read(OUT/'serving/seal.json')
    if sha(OUT/'serving/predictions.json')!=seal['predictions_sha256']:raise ValueError('Serving seal mismatch')
    predictions=read(OUT/'serving/predictions.json')
    queries=read(BASE_DEFS/'queries.json');indexed={q['id']:q for q in queries}
    truths=read(BASE_OUT/'offline_labels/truth.json')['truths'];rows=[]
    for seed,answers in predictions['rows'].items():
        if {a['id'] for a in answers}!=set(indexed):raise ValueError('Incomplete TVAE predictions')
        for answer in answers:
            q=indexed[answer['id']];point=answer['point'];truth=truths[q['id']]
            rows.append(dict(method='TVAE-UniformPorts',seed=int(seed),id=q['id'],family=q['family'],
                group=q['group'],split=q['split'],estimate=point,truth=truth,shown=True,
                serious=serious(q,point,truth),normalized_error=abs(point-truth)/tolerance(q,truth)))
    report=[]
    for seed in SEEDS:
        for split in ('calibration','development','evaluation'):
            selected=[r for r in rows if r['seed']==seed and r['split']==split]
            for family in ['ALL']+sorted({r['family'] for r in selected}):
                part=selected if family=='ALL' else [r for r in selected if r['family']==family]
                report.append(dict(method='TVAE-UniformPorts',seed=seed,split=split,family=family,**metrics(part)))
    write(OUT/'evaluation/graded.json',dict(rows=rows,**FLAGS),exclusive=True)
    write(OUT/'evaluation/metrics.json',dict(rows=report,**FLAGS),exclusive=True)
    with (OUT/'evaluation/metrics.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(report[0]));writer.writeheader();writer.writerows(report)
    # Official fidelity functions, unchanged; protection metrics above are
    # separately named extensions, not a claim that abstention fixes a table.
    from scripts.paper_baselines import source
    original=source(p);upstream=evaluator();fidelity=[]
    for seed in SEEDS:
        values=np.load(OUT/f'models/seed{seed}/bank.npz',allow_pickle=False)['values']
        generated=pd.DataFrame(values,columns=COLUMNS)
        safe=[c for c in COLUMNS if all(x[c].nunique()<=10 or automatic_bins_safe(x[c].to_numpy())
                                     for x in (original,generated))]
        entropy=upstream.calculate_entropy_difference(original[safe],generated[safe]) if safe else pd.Series(dtype=float)
        fidelity.append(finite(dict(method='TVAE-UniformPorts',seed=seed,original_rows=len(original),synthetic_rows=len(generated),
            upstream_entropy=entropy.to_dict(),entropy_unavailable=[c for c in COLUMNS if c not in safe],
            upstream_ks=upstream.calculate_ks_test(original,generated).to_dict(),
            upstream_mean_cdf_distance=upstream.calculate_mean_quantile_error(original,generated).to_dict(),
            upstream_cross_dim=upstream.calculate_cross_dim_metrics(original,generated).to_dict())))
    write(OUT/'evaluation/official_fidelity.json',dict(results=fidelity,**FLAGS),exclusive=True)
    files=[OUT/'serving/predictions.json',OUT/'serving/seal.json',OUT/'evaluation/graded.json',
           OUT/'evaluation/metrics.json',OUT/'evaluation/official_fidelity.json']
    write(complete,dict(status='completed',files={str(f.relative_to(ROOT)):sha(f) for f in files},**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--serve',action='store_true')
    if parser.parse_args().serve:serve()
    else:run()
