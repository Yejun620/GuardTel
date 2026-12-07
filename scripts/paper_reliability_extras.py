"""Calibration stability and CPU policy cost, without changing any fitted rule."""
from collections import Counter,defaultdict
import math
from pathlib import Path
import resource
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_reliability_common import *


def run():
    import numpy as np
    from app.paper_reliability import decide
    from app.paper_stats import serious
    from scripts.paper_reliability_cpu import fit_rules
    p=read(DEFS/'protocol.json');verify(p['files'])
    folder=OUT/'extras';folder.mkdir(parents=True,exist_ok=True)
    if (folder/'completed.json').exists():return
    files=[Path(__file__),OUT/'serving/features.json',OUT/'calibration/thresholds.json',
        OUT/'offline_labels/calibration_truth.json',DEFS/'protocol.json',DEFS/'queries.json']
    manifest=dict(registered_utc=now(),files={str(f.relative_to(ROOT)):sha(f) for f in files},
        scope='Supplemental calibration-only resampling and decision-function timing; no final-label selection, threshold changes or automatic promotion',
        bootstrap_replicates=100,bootstrap_seed=2026120307,**FLAGS)
    if not (folder/'manifest.json').exists():write(folder/'manifest.json',manifest,exclusive=True)
    else:verify(read(folder/'manifest.json')['files'])
    began=time.monotonic();queries=read(DEFS/'queries.json');indexed={q['id']:q for q in queries}
    features=read(OUT/'serving/features.json');thresholds=read(OUT/'calibration/thresholds.json')
    truths=read(OUT/'offline_labels/calibration_truth.json')['truths']
    if any(indexed[k]['split']!='calibration' for k in truths):raise ValueError('Calibration-only audit violated')
    diagnostics=[];timings=[];stability=[]
    rng=np.random.default_rng(manifest['bootstrap_seed'])
    for seed,items in features['native'].items():
        cal=[r for r in items if indexed[r['id']]['split']=='calibration']
        for score in ('base','hetero'):
            for family in sorted({q['family'] for q in queries}):
                subset=[r for r in cal if indexed[r['id']]['family']==family];candidates=[]
                for quantile in p['calibration']['quantiles']:
                    cut=float(np.quantile([r['scores'][score] for r in subset],quantile,method='higher'))
                    selected=[r for r in subset if r['evidence']['support']>0 and r['scores'][score]<=cut]
                    groups={indexed[r['id']]['group'] for r in selected}
                    if len(selected)>=p['calibration']['min_answers'] and len(groups)>=p['calibration']['min_groups']:
                        candidates.append(sum(serious(indexed[r['id']],r['point'],truths[r['id']]) for r in selected)/len(selected))
                diagnostics.append(dict(seed=int(seed),score=score,family=family,
                    available_calibration_queries=len(subset),available_groups=len({indexed[r['id']]['group'] for r in subset}),
                    valid_cuts=len(candidates),best_observed_calibration_risk=min(candidates) if candidates else None,
                    note='Diagnostic only; original targets/minimum samples/cuts remain unchanged'))
        groups=defaultdict(list)
        for row in cal:groups[indexed[row['id']]['group']].append(row)
        families=defaultdict(list)
        for group,rows in groups.items():
            family='operational' if indexed[rows[0]['id']]['family'] in ('count','sum') else indexed[rows[0]['id']]['family']
            families[family].append(group)
        cuts=defaultdict(list)
        for replicate in range(manifest['bootstrap_replicates']):
            sampled=[]
            for family,values in sorted(families.items()):
                order=sorted(values)
                for ix in rng.integers(0,len(order),len(order)):sampled.extend(groups[order[ix]])
            fit=fit_rules(sampled,queries,truths,p)
            for label,byfamily in fit.items():
                for family,rule in byfamily.items():cuts[(label,family)].append(rule['cutoff'])
            if replicate%20==0:write(folder/'state.json',dict(status='running',seed=int(seed),replicate=replicate,utc=now()))
        for (label,family),values in cuts.items():
            valid=[x for x in values if x is not None]
            stability.append(dict(seed=int(seed),rule=label,family=family,replicates=len(values),
                feasible_fraction=len(valid)/len(values),cutoff_median=float(np.median(valid)) if valid else None,
                cutoff_ci95=np.quantile(valid,[.025,.975]).tolist() if valid else None))
        for method in METHODS:
            times=[]
            # Deterministic input sample; includes all splits but no labels.
            for i in range(0,len(queries),5):
                start=time.perf_counter_ns()
                decide(method,queries[i],items[i],features['summary'][i],thresholds['seeds'][seed])
                times.append((time.perf_counter_ns()-start)/1e6)
            timings.append(dict(method=method,seed=int(seed),calls=len(times),median_ms=float(np.median(times)),
                p95_ms=float(np.quantile(times,.95)),scope='Decision function only, warm retained evidence; excludes feature extraction, loading and web/LLM latency'))
    serving_costs={}
    native=sum((ROOT/b['native']).stat().st_size for b in p['banks'].values())
    hetero=sum((ROOT/b[k]).stat().st_size for b in p['banks'].values() for k in ('tvae','copula'))
    synopsis=sum((ROOT/p['summary']/n).stat().st_size for n in ('metadata.json','cells.npz'))
    for method in METHODS:
        needs_hetero=method=='heterogeneous_veto' or 'hetero' in method or method.startswith('combined_')
        needs_summary=method in ('hybrid','summary_only','summary_first','interval_certificate','heterogeneous_veto') or method.startswith('combined_')
        serving_costs[method]=dict(cohort_seed_banks_bytes=0 if method=='summary_only' else native+(hetero if needs_hetero else 0),
            synopsis_bytes=synopsis if needs_summary else 0,
            caveat='Whole cohort of five seed banks, not one-model cost. Summary-only requires no generated bank; shared artifacts counted once.')
    write(folder/'results.json',dict(status='completed',calibration_feasibility=diagnostics,
        grouped_calibration_bootstrap=stability,decision_latency=timings,retained_serving_costs=serving_costs,
        elapsed_seconds=time.monotonic()-began,peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        thresholds_sha256=sha(OUT/'calibration/thresholds.json'),**FLAGS),exclusive=True)
    verify(read(folder/'manifest.json')['files']);verify(p['files']);verify(p['protected_files'])
    write(folder/'completed.json',dict(status='completed',utc=now(),elapsed_seconds=time.monotonic()-began,**FLAGS),exclusive=True)
    write(folder/'state.json',dict(status='completed',utc=now(),**FLAGS))


if __name__=='__main__':run()
