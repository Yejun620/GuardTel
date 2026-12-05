"""Run all four CPU reliability studies, with independent postflight checks."""
import argparse
import fcntl
import math
import os
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_reliability_common import *


def fit_rules(items,queries,truths,p):
    import numpy as np
    from app.paper_stats import serious
    result={};indexed={q['id']:q for q in queries}
    # Enforce calibration-only inputs instead of relying on callers to filter.
    if any(indexed[i]['split']!='calibration' for i in truths):raise ValueError('Non-calibration label supplied')
    for score in ('base','hetero'):
        for target in p['calibration']['targets']:
            rules={}
            for family in sorted({q['family'] for q in queries}):
                cal=[r for r in items if indexed[r['id']]['split']=='calibration' and indexed[r['id']]['family']==family]
                candidates=sorted({float(np.quantile([r['scores'][score] for r in cal],q,method='higher')) for q in p['calibration']['quantiles']})
                viable=[]
                for cut in candidates:
                    shown=[r for r in cal if r['evidence']['support']>0 and r['scores'][score]<=cut]
                    groups={indexed[r['id']]['group'] for r in shown}
                    if len(shown)<p['calibration']['min_answers'] or len(groups)<p['calibration']['min_groups']:continue
                    wrong=sum(serious(indexed[r['id']],r['point'],truths[r['id']]) for r in shown)
                    risk=wrong/len(shown)
                    if risk<=target:viable.append(dict(cutoff=cut,answers=len(shown),groups=len(groups),risk=risk))
                choice=max(viable,key=lambda x:(x['answers'],-x['cutoff'])) if viable else dict(cutoff=None,answers=0,groups=0,risk=None)
                rules[family]=dict(choice,calibration_queries=len(cal),target=target)
            result[f'{score}_{round(target*100):02d}']=rules
    return result


def child(stage):
    path=OUT/'logs'/f'{stage}.log';path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a') as log:
        subprocess.run([PYTHON,'-B','scripts/paper_reliability_serve.py','--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();started=time.monotonic()
    def state(step):write(OUT/'state.json',dict(status='running',step=step,pid=os.getpid(),elapsed_seconds=time.monotonic()-started,utc=now(),**FLAGS))
    try:
        if (OUT/'completed.json').exists():print(read(OUT/'completed.json'));return
        state('retained_only_features')
        if not (OUT/'serving/features_seal.json').exists():child('features')
        queries=read(DEFS/'queries.json');path=OUT/'serving/features.json'
        if sha(path)!=read(OUT/'serving/features_seal.json')['sha256']:raise ValueError('Feature seal mismatch')
        features=read(path)
        if not (OUT/'calibration/thresholds.json').exists():
            state('calibration_only_labels_and_thresholds')
            from scripts.paper_baselines import source
            from app.paper_stats import COLUMNS,Table
            raw=source(p);table=Table(raw[list(COLUMNS)].to_numpy(),len(raw))
            truths={q['id']:table.evaluate(q)[0] for q in queries if q['split']=='calibration'}
            write(OUT/'offline_labels/calibration_truth.json',dict(truths=truths,features_sha256=sha(path)),exclusive=True)
            rules={seed:fit_rules(items,queries,truths,p) for seed,items in features['native'].items()}
            write(OUT/'calibration/thresholds.json',dict(seeds=rules,features_sha256=sha(path),
                fit_labels='Calibration split only',guarantee='Empirical calibration target, no formal risk guarantee',**FLAGS),exclusive=True)
        state('seal_fixed_policy_decisions')
        if not (OUT/'serving/decisions_seal.json').exists():child('decisions')
        state('offline_scoring_and_cpu_diagnostics')
        from scripts.paper_reliability_analysis import analyze
        result=analyze();verify(p['files']);verify(p['protected_files'])
        write(OUT/'completed.json',dict(status='completed',elapsed_seconds=time.monotonic()-started,summary=result,utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',elapsed_seconds=time.monotonic()-started,utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':run()
