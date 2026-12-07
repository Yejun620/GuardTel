"""Fifteen resumable CPU experiments; serving children never read raw/labels."""
import argparse
import ast
from collections import Counter
import copy
import inspect
import math
import os
from pathlib import Path
import subprocess
import sys
import textwrap
import time
import traceback
import types

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cpu_extension_common import *


def progress(**fields):
    write(OUT/'worker_progress.json',dict(pid=os.getpid(),utc=now(),**fields))


def child(action, **kwargs):
    command=[PYTHON,'-B',str(Path(__file__).resolve()),'--action',action]
    for key,value in kwargs.items(): command += ['--'+key.replace('_','-'),str(value)]
    subprocess.run(command,cwd=ROOT,env=ENV,check=True)


def install_boundary():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if OUT in path.parents and any(p in path.parts for p in ('offline_labels','evaluation','analysis')):
                denied.append(str(path));raise PermissionError('CPU-extension serving cannot read labels/reports')
    sys.addaudithook(audit)
    return denied


def bank_features(values, questions, archive_rows, batches=True):
    import numpy as np
    from app.submission_stats import ConditionalTable
    tables=[ConditionalTable(values,archive_rows)]
    if batches: tables += [ConditionalTable(v,archive_rows) for v in np.array_split(values,5)]
    points=np.full((len(questions),len(tables)),np.nan);supports=np.zeros(points.shape,dtype='int64')
    for i,q in enumerate(questions):
        for j,table in enumerate(tables):
            answer=table.evaluate(q);supports[i,j]=answer['support']
            if answer['point'] is not None:points[i,j]=answer['point']
    return dict(point=points[:,0],support=supports[:,0],batch_point=points[:,1:],batch_support=supports[:,1:])


def extract_action(cohort, workload):
    import numpy as np
    denied=install_boundary();p=read(DEFS/'protocol.json');spec=p['cohorts'][cohort];qs=queries(workload)
    for seed,bank in spec['banks'].items():
        for kind,name in bank.items():
            path=feature_path(name,workload,kind=='native');meta=path.with_suffix('.json')
            if meta.exists():
                if sha(path)!=read(meta)['sha256']:raise ValueError('Feature cache changed')
                continue
            if sha(ROOT/name)!=p['retained_files'][name]:raise ValueError('Retained bank changed')
            progress(action='retained_features',cohort=cohort,workload=workload,seed=seed,kind=kind)
            values=np.load(ROOT/name,allow_pickle=False)['values']
            if values.shape!=(100000,8):raise ValueError('All methods require the registered 100k retained rows')
            arrays=bank_features(values,qs,spec['archive']['rows'],kind=='native')
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_name(path.stem+'.partial.npz');np.savez_compressed(tmp,**arrays);tmp.replace(path)
            write(meta,dict(sha256=sha(path),bank_sha256=sha(ROOT/name),questions_sha256=sha(ROOT/p['query_files'][workload]),
                raw_reads=0,label_reads=0,rows=len(values),batches=5 if kind=='native' else 0),exclusive=True)
    if denied:raise PermissionError(str(denied))


def summary_features(workload):
    import numpy as np
    denied=install_boundary();p=read(DEFS/'protocol.json');qs=queries(workload)
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    for dataset,paths in p['summaries'].items():
        for kind,name in paths.items():
            path=OUT/f'synopsis_features/{workload}/{dataset}_{kind}.json'
            if path.exists():continue
            engine=(HistogramSynopsis if kind=='histogram' else ConditionalSynopsis)(ROOT/name)
            results=[engine.evaluate(q) for q in qs]
            write(path,dict(rows=results,source=name,source_files={k:v for k,v in p['retained_files'].items() if k.startswith(name+'/')},
                questions_sha256=sha(ROOT/p['query_files'][workload]),raw_reads=0,label_reads=0),exclusive=True)
    if denied:raise PermissionError(str(denied))


def load_features(cohort,workload):
    import numpy as np
    p=read(DEFS/'protocol.json');spec=p['cohorts'][cohort];result={}
    for seed,bank in spec['banks'].items():
        result[seed]={}
        for kind,name in bank.items():
            path=feature_path(name,workload,kind=='native')
            if sha(path)!=read(path.with_suffix('.json'))['sha256']:raise ValueError('Feature seal changed')
            with np.load(path,allow_pickle=False) as data:result[seed][kind]={k:data[k].copy() for k in data.files}
    return result


def floor_array(qs):
    import numpy as np
    p=read(DEFS/'protocol.json')
    return np.asarray([p['serious_error']['floors'][q['family']] for q in qs])


def scores(features,seed,qs,floors):
    import numpy as np
    f=features[seed]['native'];point=f['point'];scale=np.maximum(.5*np.abs(point),floors)
    bp=f['batch_point'];valid=np.isfinite(bp);count=valid.sum(axis=1)
    mean=np.divide(np.nansum(bp,axis=1),count,out=np.zeros(len(qs)),where=count>0)
    variance=np.divide(np.nansum((bp-mean[:,None])**2,axis=1),count-1,out=np.full(len(qs),np.nan),where=count>1)
    variation=np.where(count>=2,np.sqrt(variance)/scale,1e6)
    support=f['batch_support'].mean(axis=1)
    other=[v['native']['point'] for k,v in features.items() if k!=seed]
    peers=np.stack(other,axis=1) if other else np.empty((len(qs),0))
    valid_peers=np.isfinite(peers).sum(axis=1)
    differences=np.where(np.isfinite(peers),np.abs(peers-point[:,None])/scale[:,None],-np.inf)
    disagreement=np.max(differences,axis=1) if peers.shape[1] else np.full(len(qs),1e6)
    disagreement=np.where(valid_peers>0,disagreement,1e6)
    distances={k:np.abs(features[seed][k]['point']-point)/scale for k in ('tvae','copula')}
    return dict(simple=-np.log10(1+support)+np.log1p(np.minimum(variation,1e6)),
                g2=-np.log10(1+support)+4*np.log1p(np.minimum(disagreement,1e6)),
                veto=np.maximum(distances['tvae'],distances['copula']),
                **distances,support=support,valid_batches=count,valid_peers=valid_peers)


def truth_for(dataset,workload,calibration_only=False):
    import numpy as np
    from scripts.paper_baselines import source
    from scripts.paper_conditional_run import independent,compare
    from app.submission_stats import ConditionalTable
    path=OUT/f'offline_labels/{workload}/{dataset}_{"calibration" if calibration_only else "all"}.json'
    if path.exists():return read(path)['rows']
    p=read(DEFS/'protocol.json');spec=p['cohorts']['cpu_'+dataset];qs=queries(workload)
    if calibration_only:qs=[q for q in qs if q['split']=='calibration']
    frame=source(spec);expected=independent(frame.to_numpy(),qs);table=ConditionalTable(frame.to_numpy(),len(frame))
    compare({q['id']:table.evaluate(q) for q in qs},expected,'cpu extension '+dataset)
    write(path,dict(rows=expected,independent_sql_checked=len(qs),calibration_only=calibration_only,utc=now()),exclusive=True)
    return expected


def truth_arrays(qs,truth):
    import numpy as np
    return dict(point=np.asarray([np.nan if truth[q['id']]['point'] is None else truth[q['id']]['point'] for q in qs]),
                support=np.asarray([truth[q['id']]['support'] for q in qs]),floor=floor_array(qs))


def unsafe_array(point,truth):
    import numpy as np
    finite=np.isfinite(point);defined=np.isfinite(truth['point'])
    return finite & (~defined | (np.abs(point-truth['point'])>np.maximum(.5*np.abs(truth['point']),truth['floor'])))


def choose_cut(values,wrong,blocks,gates):
    """Empirical calibration only; do not interpret as a formal risk bound."""
    import numpy as np
    finite=np.isfinite(values);values=np.asarray(values)[finite];wrong=np.asarray(wrong)[finite];blocks=np.asarray(blocks)[finite]
    cuts=sorted({float(np.quantile(values,x,method='higher')) for x in gates['calibration_quantiles']}) if len(values) else []
    attempts=[];viable=[]
    for cut in cuts:
        mask=values<=cut;n=int(mask.sum());nb=len(set(blocks[mask]));bad=int(wrong[mask].sum())
        risk=bad/n if n else None
        reasons=[]
        if n<gates['min_calibration_answers']:reasons.append('insufficient_answers')
        if nb<gates['min_calibration_blocks']:reasons.append('insufficient_context_blocks')
        if risk is None or risk>gates['calibration_target']:reasons.append('observed_risk_above_target')
        row=dict(cutoff=cut,answers=n,blocks=nb,unsafe_answers=bad,risk=risk,rejected_by=reasons)
        attempts.append(row)
        if not reasons:viable.append(row)
    chosen=max(viable,key=lambda x:(x['answers'],-x['cutoff'])) if viable else dict(cutoff=None,answers=0,blocks=0,risk=None)
    return dict(chosen=chosen,residual_candidates=len(values),candidate_blocks=len(set(blocks)),attempts=attempts,
                interpretation='Observed calibration target only; no formal risk guarantee')


def calibrate(cohort,workload,base):
    import numpy as np
    p=read(DEFS/'protocol.json');spec=p['cohorts'][cohort];qs=queries(workload)
    destination=OUT/f'calibration/{workload}/{cohort}_{base}.json'
    if destination.exists():return
    features=load_features(cohort,workload);summary=read(OUT/f'synopsis_features/{workload}/{spec["dataset"]}_{base}.json')['rows']
    cal=np.asarray([q['split']=='calibration' for q in qs]);truth=truth_for(spec['dataset'],workload,True)
    ids=np.flatnonzero(cal);calqs=[qs[i] for i in ids];ta=truth_arrays(calqs,truth)
    residual=np.asarray([not (g['certified'] or g['empty_certified']) for g in summary])
    positive=np.asarray([q['family'] in ('count','sum') or g['nonempty_certified'] for q,g in zip(qs,summary)])
    rules={}
    for seed in features:
        s=scores(features,seed,qs,floor_array(qs));point=features[seed]['native']['point']
        eligible=residual&positive&np.isfinite(point)&(s['support']>0)&np.isfinite(s['veto'])
        bad=unsafe_array(point[ids],ta);rules[seed]={}
        for family in sorted({q['family'] for q in qs}):
            take=np.asarray([qs[i]['family']==family for i in ids])&eligible[ids]
            rules[seed][family]=choose_cut(s['veto'][ids][take],bad[take],np.asarray([qs[i]['block'] for i in ids])[take],p['gates'])
    write(destination,dict(cohort=cohort,workload=workload,base=base,rules=rules,
        calibration_query_ids=[q['id'] for q in calqs],query_sha256=sha(ROOT/p['query_files'][workload]),
        calibration_truth_sha256=sha(OUT/f'offline_labels/{workload}/{spec["dataset"]}_calibration.json'),
        summary_features_sha256=sha(OUT/f'synopsis_features/{workload}/{spec["dataset"]}_{base}.json'),utc=now()),exclusive=True)


def select_arrays(qs,features,summary,rules,p,base,include_raw=True):
    import numpy as np
    n=len(qs);seeds=list(features)
    methods=(['primary_off','tvae_off','copula_off','simple_gate','cross_seed_gate'] if include_raw else [])
    methods += [base+'_summary']+[base+'_'+rule for rule in ('tvae','copula','both','calibrated','model_certificate')]
    points=np.full((len(seeds),len(methods),n),np.nan);status=np.zeros(points.shape,dtype='uint8');sources=np.zeros(points.shape,dtype='uint8')
    certified=np.asarray([g['certified'] for g in summary]);empty=np.asarray([g['empty_certified'] for g in summary]);base_shown=certified|empty
    positive=np.asarray([q['family'] in ('count','sum') or g['nonempty_certified'] for q,g in zip(qs,summary)])
    base_points=np.asarray([g['point'] if g['point'] is not None else np.nan for g in summary])
    floors=floor_array(qs)
    from app.submission_stats import ConditionalSynopsis
    for si,seed in enumerate(seeds):
        s=scores(features,seed,qs,floors);primary=features[seed]['native']['point'];present=np.isfinite(primary)&(s['support']>0)
        for mi,method in enumerate(methods):
            if method.endswith('_off'):
                kind={'primary_off':'native','tvae_off':'tvae','copula_off':'copula'}[method]
                points[si,mi]=features[seed][kind]['point'];status[si,mi]=np.isfinite(points[si,mi]);sources[si,mi]=3 if kind=='native' else 4 if kind=='tvae' else 5
                continue
            if method in ('simple_gate','cross_seed_gate'):
                key='simple' if method=='simple_gate' else 'g2';allow=np.zeros(n,dtype=bool)
                sufficient=s['valid_batches']>=p['gates']['min_defined_batches'] if key=='simple' else s['valid_peers']>=p['gates']['min_defined_native_peers']
                for family in sorted({q['family'] for q in qs}):
                    cal=np.asarray([q['split']=='calibration' and q['family']==family for q in qs])&np.isfinite(primary)
                    cut=float(np.quantile(s[key][cal],p['gates']['score_quantile'],method='higher')) if cal.any() else -np.inf
                    allow|=np.asarray([q['family']==family for q in qs])&present&sufficient&(s[key]<=cut)
                points[si,mi,allow]=primary[allow];status[si,mi,allow]=1;sources[si,mi,allow]=3
                continue
            points[si,mi]=base_points;status[si,mi]=np.where(empty,2,np.where(certified,1,0));sources[si,mi,base_shown]=1 if base=='grid' else 2
            if method==base+'_summary':continue
            rule=method[len(base)+1:];allow=present&positive&~base_shown
            if rule in ('tvae','copula'):allow&=np.isfinite(s[rule])&(s[rule]<=1)
            elif rule=='both':allow&=np.isfinite(s['veto'])&(s['veto']<=1)
            elif rule=='calibrated':
                cuts=np.asarray([rules[seed][q['family']]['chosen']['cutoff'] if rules[seed][q['family']]['chosen']['cutoff'] is not None else -np.inf for q in qs])
                allow&=np.isfinite(s['veto'])&(s['veto']<=cuts)
            elif rule=='model_certificate':
                allow &= np.asarray([ConditionalSynopsis.certify_model(None,q,g,nanfloat(x)) for q,g,x in zip(qs,summary,primary)])
            else:raise ValueError(rule)
            points[si,mi,allow]=primary[allow];status[si,mi,allow]=1;sources[si,mi,allow]=3
    return dict(points=points,status=status,sources=sources,methods=np.asarray(methods),seeds=np.asarray(seeds))


def decide_action(cohort,workload,base):
    import numpy as np
    denied=install_boundary();p=read(DEFS/'protocol.json');spec=p['cohorts'][cohort];qs=queries(workload)
    dest=OUT/f'serving/{workload}/{cohort}_{base}.npz';seal=dest.with_suffix('.json')
    if seal.exists():
        if sha(dest)!=read(seal)['sha256']:raise ValueError('Decision seal changed')
        return
    path=OUT/f'calibration/{workload}/{cohort}_{base}.json';calibration=read(path)
    if calibration['query_sha256']!=sha(ROOT/p['query_files'][workload]):raise ValueError('Rule/query mismatch')
    summary_path=OUT/f'synopsis_features/{workload}/{spec["dataset"]}_{base}.json'
    if calibration['summary_features_sha256']!=sha(summary_path):raise ValueError('Rule/summary mismatch')
    arrays=select_arrays(qs,load_features(cohort,workload),read(summary_path)['rows'],calibration['rules'],p,base,base=='grid')
    dest.parent.mkdir(parents=True,exist_ok=True);temp=dest.with_name(dest.stem+'.partial.npz');np.savez_compressed(temp,**arrays);temp.replace(dest)
    if denied:raise PermissionError(str(denied))
    write(seal,dict(sha256=sha(dest),rules_sha256=sha(path),query_sha256=sha(ROOT/p['query_files'][workload]),
        source_codes={'1':'grid','2':'histogram','3':'same_primary_model','4':'tvae','5':'copula'},raw_reads=0,label_reads=0,utc=now()),exclusive=True)


def decisions(workload,cohort,base):
    import numpy as np
    path=OUT/f'serving/{workload}/{cohort}_{base}.npz'
    seal=read(path.with_suffix('.json'))
    if sha(path)!=seal['sha256']:raise ValueError('Decisions changed before grading')
    if sha(OUT/f'calibration/{workload}/{cohort}_{base}.json')!=seal['rules_sha256']:raise ValueError('Calibration changed after decision seal')
    p=read(DEFS/'protocol.json')
    if sha(ROOT/p['query_files'][workload])!=seal['query_sha256']:raise ValueError('Questions changed after decision seal')
    with np.load(path,allow_pickle=False) as a:return {k:a[k].copy() for k in a.files}


def summarize(cohort,workload,base):
    import numpy as np
    p=read(DEFS/'protocol.json');spec=p['cohorts'][cohort];qs=queries(workload);a=decisions(workload,cohort,base)
    truths=truth_for(spec['dataset'],workload);ta=truth_arrays(qs,truths)
    summary=read(OUT/f'synopsis_features/{workload}/{spec["dataset"]}_{base}.json')['rows']
    for q,g in zip(qs,summary):
        t=truths[q['id']]
        if g['empty_certified'] and t['support']!=0:raise AssertionError('False empty certificate')
        if t['point'] is not None:
            if g['interval'] is None:raise AssertionError('Missing defined interval')
            lo,hi=g['interval']
            if not lo-1e-8<=t['point']<=hi+1e-8:raise AssertionError('Synopsis interval misses independent truth')
    ev=np.asarray([q['split']=='evaluation' for q in qs]);nonempty=ev&(ta['support']>0)
    residual=ev&np.asarray([not (g['certified'] or g['empty_certified']) for g in summary])
    rows=[];features=load_features(cohort,workload)
    for mi,method in enumerate(a['methods']):
        for name,index in [('all',ev),('nonempty',nonempty),('residual',residual),('nonempty_residual',residual&nonempty)]:
            part=evaluate_metric(a['points'][:,mi],a['status'][:,mi],ta,index)
            added=(a['sources'][:,mi]==3)&index[None,:] if method not in ('primary_off','simple_gate','cross_seed_gate') else np.zeros_like(a['sources'][:,mi],dtype=bool)
            bad=unsafe_array(a['points'][:,mi],ta)&added
            rows.append(dict(method=str(method),stratum=name,unique_questions=int(index.sum()),
                unique_positive_contexts=len({q['block'] for i,q in enumerate(qs) if index[i] and ta['support'][i]>0}),
                model_added_answers=int(added.sum()),model_added_unsafe=int(bad.sum()),
                model_added_risk=int(bad.sum())/int(added.sum()) if added.any() else None,**part))
        if method==base+'_summary' and unsafe_array(a['points'][:,mi],ta).any():raise AssertionError('Unsafe certified summary answer')
        if method.startswith(base+'_'):
            model=(a['sources'][:,mi]==3)
            for si,seed in enumerate(a['seeds']):
                if not np.array_equal(a['points'][si,mi][model[si]],features[str(seed)]['native']['point'][model[si]]):
                    raise AssertionError('Checker changed primary point')
    destination=OUT/f'evaluation/{workload}/{cohort}_{base}.json'
    write(destination,dict(cohort=cohort,dataset=spec['dataset'],primary_generator=spec['primary_generator'],seeds=a['seeds'].tolist(),
        base=base,scope=p['scope'],rows=rows,interval_checks=len(qs),serving_raw_reads=0,serving_label_reads=0,
        decision_seal_sha256=sha(OUT/f'serving/{workload}/{cohort}_{base}.json'),utc=now()),exclusive=True)


def run_comparison(workload,bases):
    p=read(DEFS/'protocol.json');child('summary',workload=workload)
    for cohort in p['cohorts']:
        child('extract',cohort=cohort,workload=workload)
        for base in bases:
            progress(action='calibrate_and_seal',cohort=cohort,workload=workload,base=base)
            calibrate(cohort,workload,base);child('decide',cohort=cohort,workload=workload,base=base)
    # Evaluation labels are constructed only after every cohort's decisions seal.
    for cohort in p['cohorts']:
        for base in bases:
            dest=OUT/f'evaluation/{workload}/{cohort}_{base}.json'
            if not dest.exists():summarize(cohort,workload,base)


def gate_diagnosis():
    rows=[]
    for path in sorted((OUT/'calibration/aligned').glob('*.json')):
        record=read(path)
        for seed,families in record['rules'].items():
            for family,rule in families.items():
                failures=Counter(reason for cut in rule['attempts'] for reason in cut['rejected_by'])
                rows.append(dict(cohort=record['cohort'],base=record['base'],seed=seed,family=family,
                    candidates=rule['residual_candidates'],candidate_blocks=rule['candidate_blocks'],chosen=rule['chosen'],
                    cutoff_failure_counts=dict(failures)))
    write(OUT/'analysis/03_gate_diagnosis.json',dict(rows=rows,target=.05,
        note='Diagnoses minimum-answer/minimum-block constraints separately from observed error; no thresholds relaxed.'),exclusive=True)


def fresh_inventory():
    p=read(DEFS/'protocol.json');qs=queries('fresh');groups={}
    for q in qs:groups.setdefault(q['block'],set()).add(q['split'])
    if any(len(v)!=1 for v in groups.values()):raise AssertionError('Calibration/evaluation parent leakage')
    report={}
    for dataset in p['summaries']:
        truths=truth_for(dataset,'fresh',True)
        report[dataset]=dict(calibration_questions=len(truths),calibration_nonempty=sum(t['support']>0 for t in truths.values()),
            positive_calibration_contexts=len({q['block'] for q in qs if q['split']=='calibration' and truths[q['id']]['support']>0}))
    write(OUT/'analysis/04_fresh_workload.json',dict(registered_utc=p['registered_utc'],query_count=len(qs),
        splits=dict(Counter(q['split'] for q in qs)),contexts=len(groups),context_splits_disjoint=True,
        query_sha256=sha(ROOT/p['query_files']['fresh']),cohorts=report,
        note='Fixed public-broad stress distribution; not a substitute for the original workload or an unseen-data claim.'),exclusive=True)


def off_on():
    rows=[]
    for workload in ('aligned','fresh'):
        for file in sorted((OUT/f'evaluation/{workload}').glob('*.json')):
            r=read(file)
            rows += [dict(workload=workload,cohort=r['cohort'],primary_generator=r['primary_generator'],seeds=r['seeds'],**row)
                     for row in r['rows'] if row['stratum'] in ('nonempty','nonempty_residual')]
    write(OUT/'analysis/06_off_on.json',dict(rows=rows,rule='Identical primary weights and retained samples within each cohort; no byte-head changes.',
        all_registered_cohorts_reported=True),exclusive=True)


def matched_comparison():
    import numpy as np
    p=read(DEFS/'protocol.json');rows=[]
    for workload in ('aligned','fresh'):
        qs=queries(workload);ev=np.asarray([q['split']=='evaluation' for q in qs])
        for cohort,spec in p['cohorts'].items():
            features=load_features(cohort,workload);ta=truth_arrays(qs,truth_for(spec['dataset'],workload))
            for base in ('grid','histogram'):
                a=decisions(workload,cohort,base);target=list(a['methods']).index(base+'_both')
                summary=read(OUT/f'synopsis_features/{workload}/{spec["dataset"]}_{base}.json')['rows']
                residual=np.asarray([not(g['certified'] or g['empty_certified']) for g in summary])
                positive=np.asarray([q['family'] in ('count','sum') or g['nonempty_certified'] for q,g in zip(qs,summary)])
                for si,seed in enumerate(a['seeds']):
                    point=features[str(seed)]['native']['point'];s=scores(features,str(seed),qs,floor_array(qs))
                    for score in ('simple','g2','veto','tvae','copula'):
                        selected=np.zeros(len(qs),dtype=bool)
                        for family in sorted({q['family'] for q in qs}):
                            fam=np.asarray([q['family']==family for q in qs])
                            k=int(((a['sources'][si,target]==3)&ev&fam).sum())
                            candidate=np.flatnonzero(ev&fam&residual&positive&np.isfinite(point)&(s['support']>0))
                            ranked=sorted(candidate,key=lambda i:(float(s[score][i]) if np.isfinite(s[score][i]) else 1e12,qs[i]['id']))
                            selected[ranked[:k]]=True
                        bad=unsafe_array(point,ta)&selected
                        rows.append(dict(workload=workload,cohort=cohort,base=base,seed=str(seed),score=score,
                            added=int(selected.sum()),unsafe=int(bad.sum()),risk=int(bad.sum())/int(selected.sum()) if selected.any() else None))
    frontiers=[]
    aggregate=read(OUT/'analysis/06_off_on.json')['rows']
    for workload in ('aligned','fresh'):
        for cohort in p['cohorts']:
            options=[r for r in aggregate if r['workload']==workload and r['cohort']==cohort and r['stratum']=='nonempty']
            for budget in (0.,.01,.05,.10,.20):
                feasible=[r for r in options if r['service_risk'] is not None and r['service_risk']<=budget]
                best=max(feasible,key=lambda r:r['service_coverage']) if feasible else None
                frontiers.append(dict(workload=workload,cohort=cohort,observed_risk_budget=budget,
                    frozen_method=str(best['method']) if best else None,coverage=best['service_coverage'] if best else None,
                    note='Descriptive frontier of already frozen methods, not an evaluation-selected serving policy.'))
    write(OUT/'analysis/07_matched_residual.json',dict(rows=rows,observed_risk_frontiers=frontiers,
        note='Descriptive matched-count rankings on evaluated candidates. Evaluation labels never rank/select answers. Not an online fixed policy or a new risk guarantee.',
        same_risk_view='Compare frozen-policy coverage/risk pairs in 06_off_on; no evaluation-optimized deployment threshold.'),exclusive=True)


def stability():
    import numpy as np
    p=read(DEFS/'protocol.json');rows=[];rng=np.random.default_rng(2026120608)
    for workload in ('aligned','fresh'):
        qs=queries(workload);ev=np.asarray([q['split']=='evaluation' for q in qs])
        for cohort,spec in p['cohorts'].items():
            ta=truth_arrays(qs,truth_for(spec['dataset'],workload));nonempty=ev&(ta['support']>0)
            for base in ('grid','histogram'):
                a=decisions(workload,cohort,base);ref=list(a['methods']).index(base+'_summary')
                groups=sorted({q['block'] for i,q in enumerate(qs) if nonempty[i]});draws=rng.integers(0,len(groups),(2000,len(groups))) if groups else None
                for mi,method in enumerate(a['methods']):
                    per_seed=[]
                    for si,seed in enumerate(a['seeds']):
                        added=(a['sources'][si,mi]==3)&nonempty if str(method).startswith(base+'_') else np.zeros(len(qs),dtype=bool)
                        bad=unsafe_array(a['points'][si,mi],ta)&added
                        per_seed.append(dict(seed=str(seed),model_added_answers=int(added.sum()),model_added_unsafe=int(bad.sum()),
                            **evaluate_metric(a['points'][si,mi],a['status'][si,mi],ta,nonempty)))
                    counts=[];leave=[]
                    wrong=unsafe_array(a['points'][:,mi],ta)
                    refwrong=unsafe_array(a['points'][:,ref],ta)
                    for group in groups:
                        take=nonempty&np.asarray([q['block']==group for q in qs]);n=int(take.sum())*len(a['seeds'])
                        counts.append([n,int(np.isfinite(a['points'][:,mi,take]).sum()),int(wrong[:,take].sum()),
                            int(np.isfinite(a['points'][:,ref,take]).sum()),int(refwrong[:,take].sum())])
                        leave.append(dict(omitted_context=group,**evaluate_metric(a['points'][:,mi],a['status'][:,mi],ta,nonempty&~take)))
                    ci=None
                    if groups:
                        sums=np.asarray(counts)[draws].sum(axis=1);coverage=sums[:,1]/sums[:,0];delta=(sums[:,1]-sums[:,3])/sums[:,0]
                        risk=np.divide(sums[:,2],sums[:,1],out=np.full(2000,np.nan),where=sums[:,1]>0);valid=risk[np.isfinite(risk)]
                        ci=dict(coverage_ci95=np.quantile(coverage,[.025,.975]).tolist(),coverage_delta_ci95=np.quantile(delta,[.025,.975]).tolist(),
                            risk_ci95=np.quantile(valid,[.025,.975]).tolist() if len(valid) else None)
                    rows.append(dict(workload=workload,cohort=cohort,base=base,method=str(method),positive_contexts=len(groups),per_seed=per_seed,block_bootstrap=ci,leave_one_positive_context_out=leave))
    write(OUT/'analysis/08_stability.json',dict(rows=rows,
        note='2000 context-block bootstrap draws conditional on an archive; repeated seeds not treated as independent trials. Overlapping predicates limit inferential interpretation.'),exclusive=True)


def auxiliary_ablation():
    data=read(OUT/'analysis/06_off_on.json');rows=[r for r in data['rows'] if any(r['method'].endswith('_'+k) for k in ('summary','tvae','copula','both','calibrated'))]
    write(OUT/'analysis/09_auxiliary_ablation.json',dict(rows=rows,primary_points_unchanged=True,
        interpretation='Single TVAE, single Copula, both, and calibrated vetoes retain the identical primary estimate; summary-only is the strong reference.'),exclusive=True)


def error_attribution():
    import numpy as np
    p=read(DEFS/'protocol.json');rows=[];examples=[]
    for workload in ('aligned','fresh'):
        qs=queries(workload);ev=np.asarray([q['split']=='evaluation' for q in qs])
        for cohort,spec in p['cohorts'].items():
            ta=truth_arrays(qs,truth_for(spec['dataset'],workload));features=load_features(cohort,workload)
            for base in ('grid','histogram'):
                a=decisions(workload,cohort,base)
                for mi,method in enumerate(a['methods']):
                    wrong=unsafe_array(a['points'][:,mi],ta)
                    for family in sorted({q['family'] for q in qs}):
                        take=ev&np.asarray([q['family']==family for q in qs])
                        rows.append(dict(workload=workload,cohort=cohort,base=base,method=str(method),family=family,
                            **evaluate_metric(a['points'][:,mi],a['status'][:,mi],ta,take)))
                    for si,seed in enumerate(a['seeds']):
                        for support_name,mask in [('empty',ta['support']==0),('rare_1_10',(ta['support']>0)&(ta['support']<=10)),('11_100',(ta['support']>10)&(ta['support']<=100)),('over100',ta['support']>100)]:
                            take=ev&mask
                            rows.append(dict(workload=workload,cohort=cohort,base=base,method=str(method),seed=str(seed),support_bucket=support_name,
                                **evaluate_metric(a['points'][si,mi],a['status'][si,mi],ta,take)))
                        bad=np.flatnonzero(ev&wrong[si])
                        for i in bad[:3]:
                            examples.append(dict(workload=workload,cohort=cohort,base=base,method=str(method),seed=str(seed),question=qs[i],
                                point=nanfloat(a['points'][si,mi,i]),reference=nanfloat(ta['point'][i]),reference_support=int(ta['support'][i]),
                                generated_support=int(features[str(seed)]['native']['support'][i]),
                                type='undefined_subset_answered' if not np.isfinite(ta['point'][i]) else 'numeric_error_budget_exceeded'))
    write(OUT/'analysis/10_error_attribution.json',dict(rows=rows,examples=examples,note='Offline failure examples only; not supplied to serving.'),exclusive=True)


def sample_action(cohort,seed,replicate):
    import numpy as np
    import torch
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    torch.set_num_threads(1)
    p=read(DEFS/'protocol.json');bank=p['cohorts'][cohort]['banks'][str(seed)]['native'];entry=p['sampling_bundles'][cohort][str(seed)];folder=ROOT/entry['path']
    destination=OUT/f'sampling/{cohort}/seed{seed}_draw{replicate}.npz';seal=destination.with_suffix('.json')
    if seal.exists():
        if sha(destination)!=read(seal)['sha256']:raise ValueError('Resampled bank changed')
        return
    generator=NativeBundleGenerator(folder,entry['manifest_sha256']);arrays=[]
    for b in range(5):
        generated=generator.sample(int(replicate)+b,20000)
        values=np.asarray([[row[c] for c in COLUMNS] for row in generated],dtype='int64')
        if values.shape!=(20000,8) or (values<0).any():raise ValueError('Invalid CPU resampling')
        arrays.append(values)
    destination.parent.mkdir(parents=True,exist_ok=True);np.savez_compressed(destination,values=np.concatenate(arrays))
    write(seal,dict(sha256=sha(destination),training_seed=seed,generation_seed=replicate,rows=100000,
        source_checkpoint_sha256=sha(folder/'model.pth'),source_manifest_sha256=sha(folder/'manifest.json'),device='cpu'),exclusive=True)


def sampling_replication():
    import numpy as np
    p=read(DEFS/'protocol.json');qs=queries('fresh');evalqs=[q for q in qs if q['split']=='evaluation'];rows=[]
    from app.submission_stats import ConditionalTable
    for cohort in p['sampling']['cohorts']:
        spec=p['cohorts'][cohort];truth=truth_for(spec['dataset'],'fresh');ta=truth_arrays(evalqs,truth)
        for seed in p['sampling']['seeds']:
            bank=spec['banks'][str(seed)]['native'];original=load_features(cohort,'fresh')[str(seed)]['native']['point']
            mask=np.asarray([q['split']=='evaluation' for q in qs]);original=original[mask]
            for replicate in p['sampling']['generation_seeds']:
                progress(action='cpu_resampling',cohort=cohort,seed=seed,generation_seed=replicate)
                child('sample',cohort=cohort,seed=seed,replicate=replicate)
                child('sampling-serve',cohort=cohort,seed=seed,replicate=replicate)
                routed=OUT/f'sampling_serving/{cohort}/seed{seed}_draw{replicate}.npz'
                if sha(routed)!=read(routed.with_suffix('.json'))['sha256']:raise ValueError('Resampling decision seal changed')
                with np.load(routed,allow_pickle=False) as a:route={k:a[k].copy() for k in a.files}
                path=OUT/f'sampling/{cohort}/seed{seed}_draw{replicate}.npz';table=ConditionalTable(np.load(path,allow_pickle=False)['values'],100000)
                points=np.asarray([np.nan if (a:=table.evaluate(q))['point'] is None else a['point'] for q in evalqs]);status=np.isfinite(points).astype('uint8')
                good=np.isfinite(points)&np.isfinite(original);delta=np.abs(points[good]-original[good])/np.maximum(.5*np.abs(original[good]),floor_array(evalqs)[good])
                rows.append(dict(cohort=cohort,training_seed=seed,generation_seed=replicate,
                    **evaluate_metric(points,status,ta),defined_point_changes=int((points[good]!=original[good]).sum()),
                    median_change_in_error_budget_units=float(np.median(delta)) if len(delta) else None,
                    frozen_policy_metrics=[dict(method=str(method),**evaluate_metric(route['points'][mi],route['status'][mi],ta)) for mi,method in enumerate(route['methods'])],
                    caveat='Sampling-repeat diagnostic on fixed weights. Other models and calibration rules fixed; no recalibration, new training replicate, or independent dataset.'))
    write(OUT/'analysis/11_sampling_replication.json',dict(rows=rows,cpu_only=True,new_banks=len(rows)),exclusive=True)


def sampling_serve_action(cohort,seed,replicate):
    import numpy as np
    denied=install_boundary();p=read(DEFS/'protocol.json');qs=queries('fresh');spec=p['cohorts'][cohort]
    destination=OUT/f'sampling_serving/{cohort}/seed{seed}_draw{replicate}.npz'
    if destination.with_suffix('.json').exists():
        if sha(destination)!=read(destination.with_suffix('.json'))['sha256']:raise ValueError('Resampling decision changed')
        return
    source=OUT/f'sampling/{cohort}/seed{seed}_draw{replicate}.npz'
    if sha(source)!=read(source.with_suffix('.json'))['sha256']:raise ValueError('Generated bank changed')
    features=load_features(cohort,'fresh')
    features[str(seed)]['native']=bank_features(np.load(source,allow_pickle=False)['values'],qs,100000,True)
    arrays=[];statuses=[];methods=[];ev=np.asarray([q['split']=='evaluation' for q in qs])
    for base in ('grid','histogram'):
        rules=read(OUT/f'calibration/fresh/{cohort}_{base}.json')['rules']
        summary=read(OUT/f'synopsis_features/fresh/{spec["dataset"]}_{base}.json')['rows']
        a=select_arrays(qs,features,summary,rules,p,base,False);si=list(a['seeds']).index(str(seed))
        for mi,method in enumerate(a['methods']):
            arrays.append(a['points'][si,mi,ev]);statuses.append(a['status'][si,mi,ev]);methods.append(str(method))
    destination.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(destination,points=np.stack(arrays),status=np.stack(statuses),methods=np.asarray(methods))
    if denied:raise PermissionError(str(denied))
    write(destination.with_suffix('.json'),dict(sha256=sha(destination),bank_sha256=sha(source),raw_reads=0,label_reads=0,
        calibration_changed=False,device='cpu',utc=now()),exclusive=True)


def richer_candidates(archive,destination):
    """Public refinements declared before any new scoring; no query input."""
    import numpy as np
    import shutil
    from scripts.paper_baselines import source
    from scripts.build_grid_synopsis import build,public_cuts
    from scripts.build_submission_synopses import total_bytes
    from app.grid_synopsis import GridSynopsis
    from app.paper_stats import COLUMNS
    if (destination/'selection.json').exists():return read(destination/'selection.json')
    frame=source(dict(archive=archive));values=frame[list(COLUMNS)].to_numpy();candidates=[]
    for level in (1,2,3):
        cuts=copy.deepcopy(public_cuts('fine'))
        for column in COLUMNS:
            if column=='PROTOCOL':continue
            existing=sorted(cuts[column]);added=[]
            for lo,hi in zip(existing,existing[1:]):
                added += [lo+(hi-lo)*k//(2**level) for k in range(1,2**level)]
            if column in ('L4_SRC_PORT','L4_DST_PORT'):
                added += list(range(0,1025,max(1,8//level)))+list(range(1024,65536,max(64,1024//(2**level))))
            cuts[column]=sorted(set(existing+added))
        folder=destination/f'refinement{level}';base=folder/'grid'
        if not (base/'fine_grid/metadata.json').exists():build(frame,cuts,base/'fine_grid',archive['sha256'])
        file=base/'fine_grid/cells.npz'
        with np.load(file,allow_pickle=False) as a:arrays={k:a[k].copy() for k in a.files}
        np.savez_compressed(file,**arrays);meta=read(base/'fine_grid/metadata.json');meta['cells_sha256']=sha(file);write(base/'fine_grid/metadata.json',meta)
        write(base/'bounds.json',dict(rows=len(frame),ranges={c:[int(frame[c].min()),int(frame[c].max())] for c in COLUMNS},archive_sha256=archive['sha256'],**FLAGS))
        grid=GridSynopsis(base/'fine_grid');codes=np.column_stack([np.searchsorted(meta['cuts'][c],values[:,i],side='right')-1 for i,c in enumerate(COLUMNS)])
        unique,inverse=np.unique(codes,axis=0,return_inverse=True)
        if not np.array_equal(unique,grid.codes):raise AssertionError('Rich histogram cell mismatch')
        full={field:np.unique(np.column_stack([inverse,frame[field].to_numpy()]),axis=0,return_counts=True) for field in ('IN_BYTES','FLOW_DURATION_MILLISECONDS')}
        ordering=np.lexsort((np.arange(len(grid.counts)),-grid.counts));prefixes=sorted(set([0,16,64,256,1024,len(ordering)]))
        candidates.append(dict(kind='grid',level=level,cells=0,path=str(base.relative_to(ROOT)),bytes=total_bytes(base)))
        for n in prefixes:
            n=min(n,len(ordering));target=folder/f'hist_{n}'
            if not (target/'histogram_metadata.json').exists():
                shutil.copytree(base,target,dirs_exist_ok=True);chosen=np.zeros(len(ordering),dtype=bool);chosen[ordering[:n]]=True;data={};fields={}
                for i,(field,(pairs,counts)) in enumerate(full.items()):
                    selected=chosen[pairs[:,0]];prefix='h'+str(i);fields[field]=prefix
                    data[prefix+'_cells']=pairs[selected,0].astype('int32');data[prefix+'_values']=pairs[selected,1].astype('int64');data[prefix+'_counts']=counts[selected].astype('int32')
                np.savez_compressed(target/'histograms.npz',**data)
                write(target/'histogram_metadata.json',dict(fields=fields,sha256=sha(target/'histograms.npz'),archive_sha256=archive['sha256'],
                    builder='Prespecified public-refinement, mass-ranked cell target histograms; no queries or labels',**FLAGS))
            candidates.append(dict(kind='histogram',level=level,cells=n,path=str(target.relative_to(ROOT)),bytes=total_bytes(target)))
    selected={}
    for budget in (65536,131072,262144,1048576):
        selected[str(budget)]={}
        for kind in ('grid','histogram'):
            feasible=[c for c in candidates if c['kind']==kind and c['bytes']<=budget]
            selected[str(budget)][kind]=max(feasible,key=lambda x:(x['level'],x['cells'])) if feasible else None
    result=dict(candidates=candidates,selected=selected,query_independent=True,archive_sha256=archive['sha256'],
        note='A fixed candidate family, not a claim of the optimal synopsis under a byte budget.')
    write(destination/'selection.json',result,exclusive=True);return result


def rich_serve_action(workload,cohort):
    from app.conditional_histogram import HistogramSynopsis
    from app.submission_stats import ConditionalSynopsis
    denied=install_boundary();qs=queries(workload);inventory=read(OUT/f'richer_synopses/{cohort}/selection.json');cache={}
    for choices in inventory['selected'].values():
        for kind,entry in choices.items():
            if entry and entry['path'] not in cache:
                engine=(HistogramSynopsis if kind=='histogram' else ConditionalSynopsis)(ROOT/entry['path'])
                cache[entry['path']]=[engine.evaluate(q) for q in qs]
    if denied:raise PermissionError(str(denied))
    write(OUT/f'retained_rich/{workload}_{cohort}.json',dict(rows=cache,raw_reads=0,label_reads=0),exclusive=True)


def richer_synopses():
    import numpy as np
    p=read(DEFS/'protocol.json');rows=[]
    for dataset in p['summaries']:
        spec=p['cohorts']['cpu_'+dataset];inventory=richer_candidates(spec['archive'],OUT/f'richer_synopses/{dataset}')
        for workload in ('aligned','fresh'):
            path=OUT/f'retained_rich/{workload}_{dataset}.json'
            if not path.exists():child('rich-serve',workload=workload,cohort=dataset)
            evidence=read(path)['rows'];qs=queries(workload);truth=truth_for(dataset,workload);ta=truth_arrays(qs,truth)
            ev=np.asarray([q['split']=='evaluation' for q in qs]);ne=ev&(ta['support']>0)
            for budget,choices in inventory['selected'].items():
                for kind,entry in choices.items():
                    if not entry:rows.append(dict(dataset=dataset,workload=workload,budget=int(budget),kind=kind,available=False));continue
                    answers=evidence[entry['path']];points=np.asarray([g['point'] if g['point'] is not None else np.nan for g in answers]);status=np.asarray([2 if g['empty_certified'] else 1 if g['certified'] else 0 for g in answers],dtype='uint8')
                    for i,(q,g) in enumerate(zip(qs,answers)):
                        if ta['support'][i]>0 or q['family'] in ('count','sum'):
                            lo,hi=g['interval']
                            if not lo-1e-8<=ta['point'][i]<=hi+1e-8:raise AssertionError('Rich synopsis interval failed')
                    if unsafe_array(points,ta).any():raise AssertionError('Rich synopsis certificate unsafe')
                    rows.append(dict(dataset=dataset,workload=workload,budget=int(budget),kind=kind,available=True,candidate=entry,
                        all=evaluate_metric(points,status,ta,ev),nonempty=evaluate_metric(points,status,ta,ne)))
    write(OUT/'analysis/12_richer_synopses.json',dict(rows=rows,all_certified_outputs_checked=True,query_independent_builders=True),exclusive=True)


def official_fidelity():
    import numpy as np
    from scripts.paper_baselines import source
    from scripts.paper_followup_analysis import fidelity
    p=read(DEFS/'protocol.json');done={};references={};rows=[]
    for cohort,spec in p['cohorts'].items():
        dataset=spec['dataset']
        if dataset not in references:references[dataset]=source(spec)
        for seed,bank in spec['banks'].items():
            for kind,name in bank.items():
                key=digest([dataset,p['retained_files'][name]])[:32];file=OUT/f'fidelity/{key}.json'
                if not file.exists():
                    progress(action='official_fidelity',cohort=cohort,seed=seed,kind=kind)
                    values=np.load(ROOT/name,allow_pickle=False)['values']
                    result=fidelity(values,references[dataset],spec['primary_generator'] if kind=='native' else kind,int(seed))
                    write(file,dict(result,bank_sha256=p['retained_files'][name],archive_sha256=spec['archive']['sha256']),exclusive=True)
                rows.append(dict(cohort=cohort,dataset=dataset,seed=seed,slot=kind,metrics_path=str(file.relative_to(ROOT))))
                done[key]=True
    write(OUT/'analysis/13_official_fidelity.json',dict(rows=rows,unique_banks=len(done),
        adaptation='Pinned upstream metric functions over eight non-private fields; not full official numerical or DP reproduction. Unsafe auto-bin entropy marked unavailable by the existing adapter.'),exclusive=True)


def modified_loss(original,continuous,categorical):
    tree=ast.parse(textwrap.dedent(inspect.getsource(original)));changed=[]
    class Replace(ast.NodeTransformer):
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if isinstance(node.op,ast.Mult) and isinstance(node.left,ast.Constant) and node.left.value==10 and isinstance(node.right,ast.Name) and node.right.id in ('corr_penalty','cat_corr_penalty'):
                changed.append(node.right.id);node.left.value=continuous if node.right.id=='corr_penalty' else categorical
            return node
    tree=Replace().visit(tree);ast.fix_missing_locations(tree)
    if sorted(changed)!=['cat_corr_penalty','corr_penalty']:raise ValueError('Loss AST changed')
    scope=dict(original.__globals__);exec(compile(tree,'<cpu-diagnostic-only-loss>','exec'),scope)
    return scope['loss']


def checkpoint_loss_diagnosis():
    import numpy as np
    import torch
    from app.native_bundle import NativeBundleGenerator
    p=read(DEFS/'protocol.json');torch.set_num_threads(1);checkpoints=[];gradients=[]
    for seed in (42,43,44):
        worker=ROOT/f'runs/paper_submission_gpu_2026-12-05/local/out/trajectory_seed{seed}'
        hashes={str(e):sha(worker/f'checkpoint_epoch{e}.pth') for e in (50,100,200,400)}
        bankhash={str(e):p['retained_files'][p['cohorts'][f'local_trajectory_{e}']['banks'][str(seed)]['native']] for e in (50,100,200,400)}
        checkpoints.append(dict(seed=seed,checkpoint_sha256=hashes,bank_sha256=bankhash,
            epoch50_100_identical_weights=hashes['50']==hashes['100'],epoch50_100_identical_bank=bankhash['50']==bankhash['100'],
            note='Best-reconstruction-so-far checkpoints under a single 400-epoch beta schedule. Not exact endpoint states.'))
        bank=p['cohorts']['cpu_ton100k']['banks'][str(seed)]['native'];entry=p['sampling_bundles']['cpu_ton100k'][str(seed)];folder=ROOT/entry['path']
        generator=NativeBundleGenerator(folder,entry['manifest_sha256']);model=generator.model
        values=np.load(ROOT/f'runs/paper_submission_gpu_2026-12-05/local/payload/inputs/seed{seed}.npz',allow_pickle=False)['values'][:128]
        x=torch.from_numpy(values);original=model.loss.__func__;vectors={};losses={}
        for continuous,categorical in ((10,10),(10,0),(0,10),(0,0)):
            model.loss=types.MethodType(modified_loss(original,continuous,categorical),model)
            torch.manual_seed(2026120614);model.zero_grad(set_to_none=True)
            xhat,mu,logsigma=model(x);total=model.loss(x,xhat,mu,logsigma,.01)[0]
            params=list(model.parameters());g=torch.autograd.grad(total,params,allow_unused=True)
            vector=torch.cat([(torch.zeros_like(t) if v is None else v).reshape(-1) for t,v in zip(params,g)]).detach()
            if not torch.isfinite(vector).all():raise AssertionError('Nonfinite diagnostic gradient')
            key=f'{continuous}_{categorical}';vectors[key]=vector;losses[key]=float(total.detach())
        gradients.append(dict(seed=seed,batch_rows=len(x),beta=.01,losses=losses,
            num_continuous=model.num_continuous,num_categories=list(model.num_categories),categorical_penalty_branch_active=sum(model.num_categories)>0,
            categorical_coefficient_gradient_delta_l2=float(torch.linalg.vector_norm(vectors['10_10']-vectors['10_0'])),
            continuous_coefficient_gradient_delta_l2=float(torch.linalg.vector_norm(vectors['10_10']-vectors['0_10'])),
            categorical_exactly_same_gradient=bool(torch.equal(vectors['10_10'],vectors['10_0'])),
            interpretation='One fixed encoded batch per trained seed with matched RNG. No optimizer/checkpoint change. Check whether the categorical branch is active before attributing zero effect to its argmax-based nondifferentiability.'))
    write(OUT/'analysis/14_checkpoint_loss_diagnosis.json',dict(checkpoints=checkpoints,gradients=gradients,no_training=True,device='cpu'),exclusive=True)


def third_dataset():
    import io
    import json
    import urllib.request
    import zipfile
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS
    from urllib.parse import urlsplit
    from scripts.build_submission_synopses import build_candidates
    from scripts.paper_conditional_run import independent
    from app.conditional_histogram import HistogramSynopsis
    from app.submission_stats import ConditionalSynopsis,ConditionalTable
    p=read(DEFS/'protocol.json');spec=p['external'];folder=OUT/'external';folder.mkdir(parents=True,exist_ok=True)
    def get(url):
        with urllib.request.urlopen(url,timeout=60) as response:return json.load(response)
    archive=folder/(spec['dataset']+'.zip');sourcefile=folder/'selected.csv';registration=folder/'registration.json'
    if not registration.exists():
        metadata=get('https://api.rdm.uq.edu.au/datasets/'+spec['uuid']+'/file-details')
        if metadata.get('accessType')!='OPEN':raise PermissionError('Dataset is not public')
        write(registration,dict(spec,license=metadata.get('datasetLicense'),metadata=metadata,utc=now()),exclusive=True)
    if not archive.exists():
        download=get('https://api.rdm.uq.edu.au/datasets/'+spec['uuid']+'/download');address=urlsplit(download['url'])
        if download.get('accessType')!='OPEN' or not download.get('canDownload') or download.get('packagingStatus')!=0:raise PermissionError('Public package unavailable')
        if address.scheme!='https' or address.hostname!='uq-rdm-datasets.s3.ap-southeast-2.amazonaws.com':raise ValueError('Unexpected official origin')
        partial=archive.with_suffix('.zip.partial')
        with urllib.request.urlopen(download['url'],timeout=120) as response,partial.open('wb') as stream:
            total=int(response.headers.get('Content-Length','0'))
            if total>spec['compressed_limit_bytes']:raise ValueError('Download exceeds registered size limit')
            count=0
            while block:=response.read(2**20):
                count+=len(block)
                if count>spec['compressed_limit_bytes']:raise ValueError('Download exceeds limit')
                stream.write(block);progress(action='third_source_download',bytes=count,total_bytes=total)
            if total and count!=total:raise IOError('Incomplete dataset download')
        partial.replace(archive)
    if not sourcefile.exists():
        selected_indices=np.sort(np.random.default_rng(spec['selection_seed']).choice(spec['expected_rows'],spec['selected_rows'],replace=False))
        selected=[];offset=0
        with zipfile.ZipFile(archive) as zipped:
            names=[n for n in zipped.namelist() if Path(n).name==spec['dataset']+'.csv']
            if len(names)!=1:raise ValueError('Expected exactly one named official CSV')
            if zipped.getinfo(names[0]).file_size>spec['expanded_limit_bytes']:raise ValueError('Expanded source exceeds limit')
            with zipped.open(names[0]) as raw:
                for chunk in pd.read_csv(raw,usecols=list(COLUMNS),chunksize=100000):
                    left=np.searchsorted(selected_indices,offset);right=np.searchsorted(selected_indices,offset+len(chunk))
                    indices=selected_indices[left:right]-offset
                    if len(indices):selected.append(chunk.iloc[indices][list(COLUMNS)])
                    offset+=len(chunk);progress(action='third_source_uniform_selection',scanned_rows=offset,expected_rows=spec['expected_rows'])
        if offset!=spec['expected_rows']:raise ValueError('Official row count mismatch')
        frame=pd.concat(selected,ignore_index=True);values=frame.to_numpy(dtype=float)
        if len(frame)!=spec['selected_rows'] or not np.isfinite(values).all() or (values<0).any() or (values>=2**63).any() or (values!=np.rint(values)).any():raise ValueError('Invalid eight-field source; no silent clipping')
        frame.astype('int64').to_csv(sourcefile,index=False);np.save(folder/'source_rows.npy',selected_indices)
    archive_spec=dict(path=str(sourcefile.relative_to(ROOT)),sha256=sha(sourcefile),rows=spec['selected_rows'],columns=list(COLUMNS))
    if not (folder/'synopses/selection.json').exists():build_candidates(archive_spec,folder/'synopses')
    child('external-serve')
    frame=pd.read_csv(sourcefile)[list(COLUMNS)].astype('int64');qs=queries('fresh');truth=independent(frame.to_numpy(),qs);ta=truth_arrays(qs,truth)
    ev=np.asarray([q['split']=='evaluation' for q in qs]);ne=ev&(ta['support']>0);outputs=read(folder/'retained_predictions.json');rows=[]
    for kind,answers in outputs['rows'].items():
        points=np.asarray([g['point'] if g['point'] is not None else np.nan for g in answers]);status=np.asarray([2 if g['empty_certified'] else 1 if g['certified'] else 0 for g in answers])
        for i,g in enumerate(answers):
            if np.isfinite(ta['point'][i]):
                lo,hi=g['interval']
                if not lo-1e-8<=ta['point'][i]<=hi+1e-8:raise AssertionError('Third-source bound misses truth')
            if g['empty_certified'] and ta['support'][i]>0:raise AssertionError('Third-source false empty')
        if unsafe_array(points,ta).any():raise AssertionError('Third-source certificate unsafe')
        rows.append(dict(kind=kind,all=evaluate_metric(points,status,ta,ev),nonempty=evaluate_metric(points,status,ta,ne)))
    write(OUT/'analysis/15_third_dataset.json',dict(dataset=spec['dataset'],official_page=spec['official_page'],license=read(registration)['license'],
        source_archive_sha256=sha(archive),selected_archive=archive_spec,source_rows_sha256=sha(folder/'source_rows.npy'),
        independent_sql_checks=len(qs),rows=rows,trained_models_evaluated=False,scope=spec['scope'],**FLAGS),exclusive=True)


def external_serve_action():
    from app.conditional_histogram import HistogramSynopsis
    from app.submission_stats import ConditionalSynopsis
    denied=install_boundary();folder=OUT/'external'
    if (folder/'retained_predictions.json').exists():return
    inventory=read(folder/'synopses/selection.json');qs=queries('fresh');rows={}
    def hook(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path in (folder/'selected.csv',folder/'source_rows.npy') or path.suffix in ('.zip','.partial'):
                denied.append(str(path));raise PermissionError('Third-source raw input denied')
    sys.addaudithook(hook)
    for kind in ('grid','histogram'):
        entry=inventory['selected']['1048576'][kind]
        if entry:
            engine=(HistogramSynopsis if kind=='histogram' else ConditionalSynopsis)(ROOT/entry['path']);rows[kind]=[engine.evaluate(q) for q in qs]
    if denied:raise PermissionError(str(denied))
    write(folder/'retained_predictions.json',dict(rows=rows,raw_reads=0,label_reads=0,utc=now()),exclusive=True)


def run_stage(number):
    funcs={1:lambda:run_comparison('aligned',['grid']),2:lambda:run_comparison('aligned',['histogram']),3:gate_diagnosis,
        4:fresh_inventory,5:lambda:run_comparison('fresh',['grid','histogram']),6:off_on,7:matched_comparison,8:stability,
        9:auxiliary_ablation,10:error_attribution,11:sampling_replication,12:richer_synopses,13:official_fidelity,
        14:checkpoint_loss_diagnosis,15:third_dataset}
    final={3:'03_gate_diagnosis',4:'04_fresh_workload',6:'06_off_on',7:'07_matched_residual',8:'08_stability',
           9:'09_auxiliary_ablation',10:'10_error_attribution',11:'11_sampling_replication',12:'12_richer_synopses',
           13:'13_official_fidelity',14:'14_checkpoint_loss_diagnosis',15:'15_third_dataset'}
    if number in final and (path:=OUT/'analysis'/(final[number]+'.json')).exists():
        read(path);return
    funcs[number]()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',type=int);parser.add_argument('--action');parser.add_argument('--cohort');parser.add_argument('--workload');parser.add_argument('--base');parser.add_argument('--seed',type=int);parser.add_argument('--replicate',type=int);args=parser.parse_args()
    if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('CPU worker requires CUDA_VISIBLE_DEVICES empty')
    if args.stage:run_stage(args.stage)
    elif args.action=='extract':extract_action(args.cohort,args.workload)
    elif args.action=='summary':summary_features(args.workload)
    elif args.action=='decide':decide_action(args.cohort,args.workload,args.base)
    elif args.action=='sample':sample_action(args.cohort,args.seed,args.replicate)
    elif args.action=='sampling-serve':sampling_serve_action(args.cohort,args.seed,args.replicate)
    elif args.action=='rich-serve':rich_serve_action(args.workload,args.cohort)
    elif args.action=='external-serve':external_serve_action()
    else:parser.error('A stage or action is required')
