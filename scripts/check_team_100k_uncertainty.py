#!/usr/bin/env python3
"""All three 100k seeds: paired development bootstrap and retained-noise replay."""
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.analyze_team_uncertainty import distribution,exact_boxes,noisy_boxes,paired_bootstrap
from scripts.team_scale_postflight import digest,write
from app.team_hybrid_v2 import route
from app.summary_tail import TailSummary
from studio.guard3 import _box_test,bucket_clip,fits
from guardtel.executor import ColumnarTable
from guardtel.metrics import serious


def main():
    contract=json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text())
    spec=contract['suites']['development'];source=ROOT/spec['path']
    if digest(source)!=spec['sha256']:raise ValueError('Public suite changed')
    qs=json.loads(source.read_text())['queries'];ids=[q['id'] for q in qs]
    archive=ROOT/contract['archive_path']
    if digest(archive)!=contract['archive_sha256']:raise ValueError('Archive changed')
    table=ColumnarTable.from_csv(archive);labels={q['id']:table.execute(q,table.rows)['estimate'] for q in qs}
    raw=pd.read_csv(archive)
    summary_path=ROOT/'runs/team_followup_2026-11-21/summary_tail_100k.json'
    summary=TailSummary(summary_path);document=json.loads(summary_path.read_text());keys=list(document['cells'])
    boxes=[(a,b,int(c)) for a,b,c in (key.split('|') for key in keys)]
    clips=np.array([bucket_clip(box[2]) for box in boxes],float)
    counts,clipped,full=exact_boxes(raw,keys)
    mask=[];supported=[];sds=[]
    for q in qs:
        fit=fits(q);supported.append(fit);tests=[_box_test(p) for p in q['predicates']] if fit else []
        m=np.array([all(test(box) for test in tests) for box in boxes],float) if fit else np.zeros(len(keys))
        mask.append(m);sds.append(float(np.sqrt(m.sum()*8)) if q['aggregate']['function']=='count' else float(np.sqrt(m@(8*clips**2))))
    mask=np.array(mask);is_count=np.array([q['aggregate']['function']=='count' for q in qs])
    # Verify the replay against the actual retained table before varying noise.
    count,_,total=noisy_boxes(counts,clipped,full,clips,20261116)
    known=np.maximum(0,np.where(is_count,mask@count,mask@total))
    for i,q in enumerate(qs):
        if supported[i] and not np.isclose(known[i],summary.answer(q),rtol=1e-10,atol=1e-5):
            raise AssertionError('Retained summary noise replay mismatch')
    rows={};groups={};seed_results={};pooled=defaultdict(lambda:np.zeros(4,int));strata={}
    for seed in (42,43,44):
        source=ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}/predictions.json'
        found={r['query']['id']:r for r in json.loads(source.read_text()) if r['query']['partition']=='development'}
        if set(found)!=set(ids):raise ValueError('Only the public development suite is eligible')
        rows[seed]=[found[qid] for qid in ids];groups[seed]=defaultdict(lambda:np.zeros(4,int))
        for r in rows[seed]:
            q=r['query'];a=r['g2_decision']=='ANSWER';c=r['estimate'] is not None
            b=bool(serious(r['model_estimate'],labels[q['id']],q,contract)) if a else False
            d=bool(serious(r['estimate'],labels[q['id']],q,contract)) if c else False
            vector=np.array([a,b,c,d],int);groups[seed][q['group']]+=vector;pooled[q['group']]+=vector;strata[q['group']]=q['stratum']
        seed_results[str(seed)]=dict(bootstrap=paired_bootstrap(list(groups[seed].values()),[strata[g] for g in groups[seed]],10000))
    samples={seed:[] for seed in rows}
    for repetition in range(100):
        count,_,total=noisy_boxes(counts,clipped,full,clips,2026112100+repetition)
        estimates=np.maximum(0,np.where(is_count,mask@count,mask@total))
        for seed,records in rows.items():
            answered=bad=0
            for i,record in enumerate(records):
                decision=route(record,float(estimates[i]) if supported[i] else None,sds[i] if supported[i] else None,supported[i],True)
                if decision['estimate'] is not None:
                    answered+=1;bad+=bool(serious(decision['estimate'],labels[ids[i]],qs[i],contract))
            samples[seed].append(dict(answered=answered,serious_errors=bad,risk=bad/answered))
    for seed in rows:
        seed_results[str(seed)]['noise']={k:distribution([r[k] for r in samples[seed]]) for k in ('answered','serious_errors','risk')}
    report=dict(scope='100k public development144; three fixed models; no retuning',seed_results=seed_results,
        joint_bootstrap=paired_bootstrap(list(pooled.values()),[strata[g] for g in pooled],10000),
        joint_rate_definition='Pooled answer counts across three fixed seeds, resampling paired predicate groups within stratum; not a mean-seed risk CI',
        noise_draws=100,bootstrap_resamples=10000,retained_noise_reproduced=True,
        production_noise_replaced=False,thresholds_changed=False,final_queries_executed=0,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(ROOT/'runs/team_cpu_diagnostics_2026-11-21/uncertainty_100k.json',report)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
