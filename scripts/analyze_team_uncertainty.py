#!/usr/bin/env python3
"""CPU-only uncertainty checks on fixed development decisions and box noise.

No policy/threshold/retained artifact changes; no final-suite reads or scoring.
COUNT/SUM pairs are resampled together, preserving the declared stratum mix.
Noise draws are all reported, never selected to replace the retained summary.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from app.team_hybrid_v2 import route
from studio import ports as P
from studio.guard3 import EDGES, LAST_CLIP, _box_test, bucket_clip, byte_bucket, fits, proto_group


def distribution(values):
    a=np.asarray(values,float);a=a[np.isfinite(a)]
    if not len(a):return dict(mean=None,median=None,interval_95=None)
    return dict(mean=float(a.mean()),median=float(np.median(a)),
                interval_95=[float(v) for v in np.quantile(a,[.025,.975])])


def paired_bootstrap(group_counts,strata,repeats=10000,seed=310):
    """Rows per group: answered_G2, bad_G2, answered_hybrid, bad_hybrid."""
    counts=np.asarray(group_counts,int);strata=np.asarray(strata)
    rng=np.random.default_rng(seed);totals=np.zeros((repeats,4),int)
    for name in np.unique(strata):
        members=np.flatnonzero(strata==name)
        choices=rng.choice(members,size=(repeats,len(members)),replace=True)
        totals+=counts[choices].sum(axis=1)
    def rates(bad,answered):
        return np.divide(bad,answered,out=np.full(repeats,np.nan),where=answered>0)
    return dict(resamples=repeats,unit='predicate group; paired COUNT/SUM; resampled within stratum',
        answered_difference=distribution(totals[:,2]-totals[:,0]),
        serious_count_difference=distribution(totals[:,3]-totals[:,1]),
        acceptable_answer_difference=distribution((totals[:,2]-totals[:,3])-(totals[:,0]-totals[:,1])),
        serious_rate_difference=distribution(rates(totals[:,3],totals[:,2])-rates(totals[:,1],totals[:,0])))


def exact_boxes(frame,keys):
    lookup={key:i for i,key in enumerate(keys)}
    counts=np.zeros(len(keys));clipped=np.zeros(len(keys));full=np.zeros(len(keys))
    for protocol,port,size in frame[['PROTOCOL','L4_DST_PORT','IN_BYTES']].itertuples(index=False,name=None):
        bucket=byte_bucket(size)
        i=lookup[f'{proto_group(protocol)}|{P.port_class(port)}|{bucket}']
        counts[i]+=1;clipped[i]+=min(int(size),bucket_clip(bucket));full[i]+=int(size)
    return counts,clipped,full


def noisy_boxes(counts,clipped,full,clips,seed):
    rng=np.random.default_rng(seed)
    noise=rng.laplace(size=(len(counts),2))
    noisy_count=np.round(counts+noise[:,0]/.5,2)
    noisy_clipped=np.round(clipped+noise[:,1]*clips/.5,1)
    return noisy_count,noisy_clipped,noisy_clipped+(full-clipped)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--noise-repeats',type=int,default=100)
    parser.add_argument('--bootstrap-repeats',type=int,default=10000)
    args=parser.parse_args()
    if args.noise_repeats<2 or args.bootstrap_repeats<2:parser.error('At least two repetitions required')
    out=ROOT/'runs/team_followup_2026-11-21'
    rows=json.loads((out/'scale20k_development_predictions.json').read_text())
    suite=ROOT/'configs/integration/team_scale_v2_2026-11-21/development.json'
    allowed={q['id']:q for q in json.loads(suite.read_text())['queries']}
    from guardtel.query import canonical
    rows=[r for r in rows if r['query']['partition']=='development']
    if len(rows)!=len(allowed) or any(canonical(r['query'])!=canonical(allowed[r['query']['id']]) for r in rows):
        raise ValueError('Only the pinned public development workload is eligible')
    from guardtel.contract import load_contract
    from guardtel.oracle import truths
    from guardtel.metrics import serious
    contract=load_contract(require_frozen=True)
    labels=truths([r['query'] for r in rows],contract)
    groups=defaultdict(lambda:np.zeros(4,dtype=int));group_stratum={};failures=[]
    for row in rows:
        q=row['query'];truth=labels[q['id']]['truth']
        a=row['g2_decision']=='ANSWER';b=bool(serious(row['model_estimate'],truth,q,contract)) if a else False
        c=row['estimate'] is not None;d=bool(serious(row['estimate'],truth,q,contract)) if c else False
        groups[q['group']]+=np.array([a,b,c,d],dtype=int);group_stratum[q['group']]=q['stratum']
        if d:
            failures.append(dict(query=q,truth=truth,estimate=row['estimate'],decision=row['decision'],
                summary_supported=row['summary_supported'],support=row['signals']['support'],
                seed_disagreement=row['signals']['seed_disagreement'],
                model_estimate=row['model_estimate'],summary_estimate=row['summary_estimate']))
    bootstrap=paired_bootstrap(list(groups.values()),[group_stratum[g] for g in groups],args.bootstrap_repeats)
    # Exact sufficient statistics are constructed offline, separately from serving.
    base=json.loads((ROOT/'sunghyun_lab/guard3/artifacts/summary_table.json').read_text())
    keys=list(base['cells']);boxes=[(a,b,int(c)) for a,b,c in (key.split('|') for key in keys)]
    clips=np.array([bucket_clip(box[2]) for box in boxes],float)
    mask=[];supported=[];sd=[]
    for row in rows:
        q=row['query'];fit=fits(q);supported.append(fit)
        tests=[_box_test(p) for p in q['predicates']] if fit else []
        m=np.array([all(test(box) for test in tests) for box in boxes],float) if fit else np.zeros(len(keys))
        mask.append(m)
        sd.append(float(np.sqrt(m.sum()*2/.5**2)) if q['aggregate']['function']=='count'
                  else float(np.sqrt(m@(2*(clips/.5)**2))))
    mask=np.array(mask);is_count=np.array([r['query']['aggregate']['function']=='count' for r in rows])
    scales={};source_pins={}
    for name,path,expected in [('20k',contract['archive']['path'],contract['archive']['sha256']),
        ('100k','data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv',
         '106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d')]:
        source=ROOT/path;actual=hashlib.sha256(source.read_bytes()).hexdigest()
        if actual!=expected:raise ValueError('Archive checksum mismatch')
        frame=pd.read_csv(source);counts,clipped,full=exact_boxes(frame,keys)
        draws=[];policies={'clipped_precision':[],'tail_precision':[]}
        for repetition in range(args.noise_repeats):
            nc,ns,nt=noisy_boxes(counts,clipped,full,clips,2026112100+repetition)
            truth=float(full.sum())
            draws.append(dict(clipped_relative_error=abs(max(0,float(ns.sum()))-truth)/truth,
                tail_relative_error=abs(max(0,float(nt.sum()))-truth)/truth))
            if name=='20k':
                count_est=mask@nc
                for policy,sums in [('clipped_precision',ns),('tail_precision',nt)]:
                    estimates=np.maximum(0,np.where(is_count,count_est,mask@sums));shown=bad=0
                    for i,row in enumerate(rows):
                        estimate=float(estimates[i]) if supported[i] else None
                        decision=route(row,estimate,sd[i] if supported[i] else None,supported[i],True)
                        if decision['estimate'] is not None:
                            shown+=1;bad+=bool(serious(decision['estimate'],labels[row['query']['id']]['truth'],row['query'],contract))
                    policies[policy].append(dict(answered=shown,serious_errors=bad,risk=bad/shown if shown else None))
        scales[name]=dict(archive_rows=len(frame),noise_repeats=args.noise_repeats,
            clipped_relative_error=distribution([r['clipped_relative_error'] for r in draws]),
            tail_relative_error=distribution([r['tail_relative_error'] for r in draws]))
        if name=='20k':
            scales[name]['development_routing']={policy:{key:distribution([r[key] for r in measures])
                for key in ('answered','serious_errors','risk')} for policy,measures in policies.items()}
        source_pins[path]=actual
    report=dict(scope='CPU development diagnostics: fixed policy, paired cluster bootstrap, 100 independent research noise draws',
        development_queries=len(rows),predicate_groups=len(groups),bootstrap=bootstrap,noise=scales,
        remaining_failures=dict(total=len(failures),by_route=dict(Counter(r['decision'] for r in failures)),
            by_summary_support=dict(Counter(str(r['summary_supported']) for r in failures)),
            by_stratum=dict(Counter(r['query']['stratum'] for r in failures))),
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,final_queries_executed=0,
        policy_retuned=False,production_noise_replaced=False,
        limitations=['Bootstrap intervals describe this small paired development benchmark; they are not final-test evidence.',
            'Noise intervals describe summary randomness with fixed data/model/policy; they do not measure training-seed variability.',
            'Exact non-private excess sums are retained; private-summary superiority is not claimed.'],
        source_sha256={**source_pins,'development_predictions':hashlib.sha256((out/'scale20k_development_predictions.json').read_bytes()).hexdigest(),
            'script':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()})
    (out/'uncertainty_diagnostics.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    (out/'offline_truth_error_drilldown.json').write_text(json.dumps(failures,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=='__main__':main()
