"""Two retained-only serving stages: evidence, then fixed policy decisions."""
import argparse
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_reliability_common import *


def features_stage():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    import numpy as np
    from app.paper_stats import Table,features,cutoff
    from app.grid_synopsis import GridSynopsis
    from app.paper_reliability import scores
    p=read(DEFS/'protocol.json');verify(p['files']);queries=read(DEFS/'queries.json');N=p['archive']['rows']
    points={};supports={};spreads={};other={};began=time.monotonic()
    for seed in SEEDS:
        native=np.load(ROOT/p['banks'][str(seed)]['native'],allow_pickle=False)['values']
        table=Table(native,N);batches=[Table(v,N) for v in np.array_split(native,5)]
        answers=[table.evaluate(q) for q in queries]
        points[seed]=[a[0] for a in answers];supports[seed]=[float(np.mean([b.evaluate(q)[1] for b in batches])) for q in queries]
        spreads[seed]=[[b.evaluate(q)[0] for b in batches] for q in queries]
        other[seed]={}
        for kind in ('tvae','copula'):
            values=np.load(ROOT/p['banks'][str(seed)][kind],allow_pickle=False)['values'];t=Table(values,N)
            other[seed][kind]=[t.evaluate(q)[0] for q in queries]
        write(OUT/'feature_progress.json',dict(seed=seed,elapsed_seconds=time.monotonic()-began,utc=now()))
    synopsis=GridSynopsis(ROOT/p['summary']);summary=[]
    contract={'serious_error':{'tau_rel':.5,'tau_abs':{'count':10,'sum:IN_BYTES':49368.737}}}
    for q in queries:
        if q['family'] in ('count','sum'):
            query=dict(aggregate={'function':q['family']},predicates=q['predicates'])
            if q['family']=='sum':query['aggregate']['column']='IN_BYTES'
            a=synopsis.ask(query,contract);summary.append(dict(id=q['id'],point=a['estimate'],interval=a['interval']))
        else:summary.append(dict(id=q['id'],point=None,interval=None))
    output={}
    for seed in SEEDS:
        evidence=[features(q,points[seed][i],supports[seed][i],spreads[seed][i],
            [points[s][i] for s in SEEDS if s!=seed]) for i,q in enumerate(queries)]
        cuts={f:cutoff([evidence[i]['gate_score'] for i,q in enumerate(queries) if q['split']=='calibration' and q['family']==f],.75)
              for f in sorted({q['family'] for q in queries})}
        output[str(seed)]=[dict(id=q['id'],point=points[seed][i],evidence=evidence[i],
            scores=scores(q,points[seed][i],evidence[i],[other[seed][k][i] for k in ('tvae','copula')]),
            other_points={k:other[seed][k][i] for k in ('tvae','copula')},
            base_accepted=evidence[i]['support']>0 and evidence[i]['gate_score']<=cuts[q['family']]) for i,q in enumerate(queries)]
    if denied:raise PermissionError(str(denied))
    write(OUT/'serving/features.json',dict(native=output,summary=summary,
        boundary=dict(raw_reads=0,label_reads=0,denied_reads=denied),seconds=time.monotonic()-began,**FLAGS),exclusive=True)
    write(OUT/'serving/features_seal.json',dict(sha256=sha(OUT/'serving/features.json'),protocol_sha256=sha(DEFS/'protocol.json'),**FLAGS),exclusive=True)


def decisions_stage():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    from app.paper_reliability import decide
    p=read(DEFS/'protocol.json');verify(p['files']);queries=read(DEFS/'queries.json')
    path=OUT/'serving/features.json'
    if sha(path)!=read(OUT/'serving/features_seal.json')['sha256']:raise ValueError('Feature seal changed')
    evidence=read(path);thresholds=read(OUT/'calibration/thresholds.json');rows=[]
    if thresholds['features_sha256']!=sha(path):raise ValueError('Threshold feature provenance differs')
    for seed,items in evidence['native'].items():
        for q,item,summary in zip(queries,items,evidence['summary']):
            if item['id']!=q['id'] or summary['id']!=q['id']:raise ValueError('Query ordering differs')
            for method in p['methods']:
                point,source=decide(method,q,item,summary,thresholds['seeds'][seed])
                rows.append(dict(method=method,seed=int(seed),id=q['id'],family=q['family'],group=q['group'],split=q['split'],
                    estimate=point,source=source,model_point=item['point'],gate_score=item['scores']['base'],
                    hetero_score=item['scores']['hetero'],support=item['evidence']['support']))
    if denied:raise PermissionError(str(denied))
    write(OUT/'serving/decisions.json',dict(rows=rows,boundary=dict(raw_reads=0,label_reads=0),**FLAGS),exclusive=True)
    write(OUT/'serving/decisions_seal.json',dict(sha256=sha(OUT/'serving/decisions.json'),
        thresholds_sha256=sha(OUT/'calibration/thresholds.json'),features_sha256=sha(path),utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions'],required=True);args=parser.parse_args()
    {'features':features_stage,'decisions':decisions_stage}[args.stage]()
