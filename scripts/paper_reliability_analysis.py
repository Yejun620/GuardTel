"""Offline metrics and independent arithmetic after all decisions are sealed."""
from collections import Counter
import math
import resource
import time
from scripts.paper_reliability_common import *


def metric(rows):
    shown=[r for r in rows if r['shown']];wrong=sum(r['serious'] for r in shown)
    return dict(queries=len(rows),answered=len(shown),serious_errors=wrong,
        coverage=len(shown)/len(rows) if rows else None,risk=wrong/len(shown) if shown else None)


def paired_bootstrap(rows,reference='hybrid',reps=2000):
    import numpy as np
    rng=np.random.default_rng(2026120306);result=[]
    for family in ['ALL']+sorted({r['family'] for r in rows}):
        selected=[r for r in rows if family=='ALL' or r['family']==family]
        groups=sorted({r['group'] for r in selected});draws=rng.integers(0,len(groups),(reps,len(groups)))
        arrays={}
        for method in sorted({r['method'] for r in selected}):
            counts={g:[0,0,0] for g in groups}
            for r in selected:
                if r['method']==method:
                    a=counts[r['group']];a[0]+=1;a[1]+=r['shown'];a[2]+=r['serious']
            sums=np.asarray([counts[g] for g in groups])[draws].sum(axis=1)
            coverage=sums[:,1]/np.maximum(sums[:,0],1)
            risk=np.divide(sums[:,2],sums[:,1],out=np.full(reps,np.nan),where=sums[:,1]>0)
            arrays[method]=(coverage,risk)
        for method,(coverage,risk) in arrays.items():
            if method==reference:continue
            dc=coverage-arrays[reference][0];dr=risk-arrays[reference][1];dr=dr[np.isfinite(dr)]
            result.append(dict(method=method,reference=reference,family=family,
                coverage_change_ci95=np.quantile(dc,[.025,.975]).tolist(),
                risk_change_ci95=np.quantile(dr,[.025,.975]).tolist() if len(dr) else None,
                defined_risk_replicates=len(dr)))
    return result


def compare_answers(actual,expected,label):
    if set(actual)!=set(expected):raise ValueError('Independent answer IDs differ: '+label)
    for key,value in actual.items():
        if not math.isclose(value,expected[key],rel_tol=1e-12,abs_tol=1e-8):raise ValueError('Independent answer differs: '+label+':'+key)


def analyze():
    import numpy as np
    from scripts.paper_baselines import source
    from scripts.paper_completion_audit import independent_answers
    from app.paper_stats import Table,COLUMNS,serious,absolute_floor
    from app.paper_reliability import certified
    seal=read(OUT/'serving/decisions_seal.json');decisions=OUT/'serving/decisions.json'
    if sha(decisions)!=seal['sha256'] or sha(OUT/'calibration/thresholds.json')!=seal['thresholds_sha256']:
        raise ValueError('Decision or threshold seal differs')
    p=read(DEFS/'protocol.json');queries=read(DEFS/'queries.json');indexed={q['id']:q for q in queries}
    state=lambda step:write(OUT/'analysis_progress.json',dict(step=step,utc=now()))
    state('construct_offline_labels_after_decision_seal')
    raw=source(p);table=Table(raw[list(COLUMNS)].to_numpy(),len(raw))
    truths={q['id']:table.evaluate(q)[0] for q in queries}
    cal=OUT/'offline_labels/calibration_truth.json'
    if cal.exists():compare_answers(read(cal)['truths'],{q['id']:truths[q['id']] for q in queries if q['split']=='calibration'},'calibration unchanged')
    write(OUT/'offline_labels/evaluation_truth.json',dict(truths=truths,after_decisions_sha256=sha(decisions),utc=now()),exclusive=True)
    compare_answers(truths,independent_answers(raw[list(COLUMNS)].to_numpy(),queries),'all source labels')
    evidence=read(OUT/'serving/features.json');independent_estimates=0
    for seed,items in evidence['native'].items():
        for kind in ('native','tvae','copula'):
            state(f'independent_{kind}_seed{seed}')
            values=np.load(ROOT/p['banks'][seed][kind],allow_pickle=False)['values']
            actual={r['id']:r['point'] if kind=='native' else r['other_points'][kind] for r in items}
            compare_answers(actual,independent_answers(values,queries),f'{kind} seed{seed}')
            independent_estimates+=len(actual)
    interval_count=0
    for item in evidence['summary']:
        if item['interval'] is None:continue
        lo,hi=item['interval'];truth=truths[item['id']]
        if not lo<=truth<=hi:raise ValueError('Summary interval excludes source answer')
        if item['point'] is not None and not certified(indexed[item['id']],item['point'],item['interval']):
            raise ValueError('Summary point lacks whole-interval certificate')
        interval_count+=1
    state('grade_all_frozen_decisions')
    graded=[];report=[]
    for row in read(decisions)['rows']:
        q=indexed[row['id']];truth=truths[row['id']];shown=row['estimate'] is not None
        wrong=shown and serious(q,row['estimate'],truth)
        independent_wrong=(abs(row['estimate']-truth)>max(.5*abs(truth),p['evaluation']['serious_error']['floors'][q['family']])) if shown else False
        if wrong!=independent_wrong:raise ValueError('Serious-error arithmetic differs')
        if row['source']=='MODEL_CERTIFIED' and not certified(q,row['estimate'],evidence['summary'][queries.index(q)]['interval']):
            raise ValueError('Model point lacks whole-interval certificate')
        graded.append(dict(row,truth=truth,shown=shown,serious=bool(wrong)))
    write(OUT/'evaluation/graded.json',dict(rows=graded,**FLAGS),exclusive=True)
    evaluation=[r for r in graded if r['split']=='evaluation']
    for split in ('calibration','development','evaluation'):
        for method in p['methods']:
            selected=[r for r in graded if r['split']==split and r['method']==method]
            for seed in [None]+p['seeds']:
                part=selected if seed is None else [r for r in selected if r['seed']==seed]
                for family in ['ALL']+sorted({r['family'] for r in part}):
                    subset=part if family=='ALL' else [r for r in part if r['family']==family]
                    report.append(dict(split=split,method=method,seed=seed,family=family,**metric(subset)))
    write(OUT/'evaluation/metrics.json',dict(rows=report,**FLAGS),exclusive=True)
    state('paired_uncertainty_and_sensitivity')
    write(OUT/'evaluation/paired_bootstrap.json',dict(rows=paired_bootstrap(evaluation,reps=p['evaluation']['bootstrap_replicates']),
        scope='Paired predicate/field-pair groups, conditional on one archive; repeated training seeds are not independent datasets',**FLAGS),exclusive=True)
    sensitivity=[];sources=[]
    for method in p['methods']:
        rows=[r for r in evaluation if r['method']==method]
        for tau in (.1,.25,.5,1.):
            for zero in ('ALL','zero','nonzero'):
                subset=[dict(r,serious=(abs(r['estimate']-r['truth'])>max(tau*abs(r['truth']),p['evaluation']['serious_error']['floors'][r['family']])) if r['shown'] else False)
                        for r in rows if zero=='ALL' or (r['truth']==0)==(zero=='zero')]
                sensitivity.append(dict(method=method,tau=tau,stratum=zero,**metric(subset)))
        sources.append(dict(method=method,counts=dict(Counter(r['source'] for r in rows)),
            model_correct=sum(r['shown'] and not r['serious'] and r['source'].startswith('MODEL') for r in rows),
            model_wrong=sum(r['serious'] and r['source'].startswith('MODEL') for r in rows)))
    write(OUT/'evaluation/sensitivity_sources.json',dict(sensitivity=sensitivity,answer_sources=sources,**FLAGS),exclusive=True)
    # All risk/coverage curves rank sealed features and never tune on these labels.
    curves=[];matched=[]
    for seed in p['seeds']:
        items=[r for r in evidence['native'][str(seed)] if indexed[r['id']]['split']=='evaluation' and r['evidence']['support']>0]
        for score in ('base','hetero'):
            ordered=sorted(items,key=lambda r:(r['scores'][score],r['id']));wrong=0
            for i,item in enumerate(ordered):
                wrong+=serious(indexed[item['id']],item['point'],truths[item['id']])
                curves.append(dict(seed=seed,score=score,answered=i+1,queries=sum(q['split']=='evaluation' for q in queries),
                    risk=wrong/(i+1)))
        for method in p['methods']:
            subset=[r for r in evaluation if r['seed']==seed and r['method']==method];k=sum(r['shown'] for r in subset)
            target=metric(subset)
            byscore={}
            for score in ('base','hetero'):
                comparison=next((r for r in curves if r['seed']==seed and r['score']==score and r['answered']==k),None)
                byscore[score]=dict(risk=comparison['risk'],answered=k) if comparison else None
            matched.append(dict(seed=seed,method=method,method_result=target,ranked_model_at_same_answer_count=byscore,
                unavailable_reason='No supported model prefix of this exact size' if any(x is None for x in byscore.values()) else None))
    write(OUT/'evaluation/risk_coverage_matched.json',dict(curves=curves,matched=matched,
        note='Diagnostic matched counts using only frozen feature ranks; no final-label-based rule selection or promotion',**FLAGS),exclusive=True)
    summary=[r for r in report if r['split']=='evaluation' and r['family']=='ALL' and r['seed'] is None]
    costs=dict(retained_inputs_bytes=sum((ROOT/n).stat().st_size for b in p['banks'].values() for n in b.values()),
        thresholds_bytes=(OUT/'calibration/thresholds.json').stat().st_size,
        summary_bytes=sum((ROOT/p['summary']/name).stat().st_size for name in ('metadata.json','cells.npz')),
        peak_process_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        caveat='Input total includes 15 banks; heterogeneous checks require extra retained banks. CPU evaluation RSS is not online service RAM.')
    write(OUT/'evaluation/costs.json',dict(costs,**FLAGS),exclusive=True)
    result=dict(status='completed',pooled_evaluation=summary,unique_queries=len(queries),seeds=p['seeds'],
        independent_truths=len(truths),independent_generated_estimates=independent_estimates,
        independently_checked_error_flags=len(graded),summary_intervals_checked=interval_count,
        calibration_only_fit=True,all_decisions_sealed_before_evaluation_truth=True,
        scope=p['scope'],automatic_promotion=False)
    write(OUT/'evaluation/summary.json',result,exclusive=True)
    return result
