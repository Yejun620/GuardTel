"""Saved-answer audits and finite CPU diagnostics; never launch CUDA."""
import argparse
import csv
import hashlib
import math
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.paper_closeout_common import *


def np_module():
    import numpy as np
    return np


def metric(points, status, truth, index=None, rho=.5, floors=None):
    """Independent recount, including undefined numbers and false empty claims."""
    np = np_module(); x = np.asarray(points); s = np.asarray(status)
    t = np.broadcast_to(truth['point'], x.shape); support = np.broadcast_to(truth['support'], x.shape)
    floor = np.broadcast_to(truth['floor'] if floors is None else floors, x.shape)
    if index is not None: x=x[...,index]; s=s[...,index]; t=t[...,index]; support=support[...,index]; floor=floor[...,index]
    numeric = np.isfinite(x); defined = np.isfinite(t); shown = s != 0
    wrong = numeric & defined & (abs(x-t) > np.maximum(rho*abs(t), floor))
    invalid = numeric & ~defined; empty = (s == 2) & (support > 0)
    n=x.size; a=int(numeric.sum()); d=int((numeric & defined).sum()); displayed=int(shown.sum())
    bad=int((wrong | invalid | empty).sum()); errors=int(wrong.sum())
    return dict(query_seed_pairs=n,numeric_answers=a,numeric_coverage=a/n if n else None,
        defined_numeric_coverage=d/int(defined.sum()) if defined.any() else None,
        serious_errors=errors,numeric_risk=errors/d if d else None,
        invalid_numeric_on_undefined=int(invalid.sum()),certified_empty_answers=int((s==2).sum()),
        service_answers=displayed,service_coverage=displayed/n if n else None,
        unsafe_answers=bad,service_risk=bad/displayed if displayed else None)


def arrays(path):
    np = np_module()
    seal = read(path.with_suffix('.json'))
    if sha(path) != seal['sha256']: raise ValueError('Decision seal changed: ' + str(path))
    with np.load(path,allow_pickle=False) as a: return {k:a[k].copy() for k in a.files}


def context():
    np = np_module(); qs = read(DEFS / 'queries.json')
    t = read(CIC / 'offline_labels/transfer/cic100k_all.json')['rows']
    p = read(DEFS / 'protocol.json')
    truth=dict(point=np.asarray([t[q['id']]['point'] if t[q['id']]['point'] is not None else np.nan for q in qs]),
        support=np.asarray([t[q['id']]['support'] for q in qs]),
        floor=np.asarray([p['serious_error']['floors'][q['family']] for q in qs]))
    ev = np.asarray([q['split']=='evaluation' for q in qs])
    return qs, truth, ev, ev & (truth['support']>0)


def decisions(base): return arrays(CIC / f'serving/transfer/cpu_cic100k_{base}.npz')
def evidence(base): return read(CIC / f'synopsis_features/transfer/cic100k_{base}.json')['rows']


def blocked():
    from scripts.paper_serving_worker import boundary
    denied = boundary(); p = read(DEFS / 'protocol.json'); archive = (ROOT / p['archive']['path']).resolve()
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path==archive or any(x in path.parts for x in ('offline_labels','evaluation','analysis')):
                denied.append(str(path));raise PermissionError('Closeout serving raw/labels denied')
    sys.addaudithook(audit); return denied


def child(action, *extra):
    subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--action',action,*map(str,extra)],
        cwd=ROOT,env=ENV,check=True)


def audit():
    np=np_module(); p=read(DEFS/'protocol.json'); qs,t,ev,nonempty=context(); checked=0
    verify(p['inputs']); verify(p['protected_files'])
    from scripts.paper_cic_gpu_evaluate import adapter
    features=adapter().load_features('cpu_cic100k','transfer')
    for base in ('grid','histogram'):
        a=decisions(base); g=evidence(base)
        residual=ev & np.asarray([not(x['certified'] or x['empty_certified']) for x in g])
        rows=read(CIC/f'evaluation/transfer/cpu_cic100k_{base}.json')['rows']
        for mi,method in enumerate(a['methods']):
            for name,mask in [('all',ev),('nonempty',nonempty),('residual',residual),('nonempty_residual',residual&nonempty)]:
                expected=next(r for r in rows if r['method']==method and r['stratum']==name)
                actual=metric(a['points'][:,mi],a['status'][:,mi],t,mask)
                for key,value in actual.items():
                    old=expected[key]
                    if value is None or old is None:
                        if value!=old: raise AssertionError((base,str(method),name,key,value,old))
                    elif not math.isclose(value,old,rel_tol=1e-12,abs_tol=1e-12):
                        raise AssertionError((base,str(method),name,key,value,old))
                checked+=1
            for si,seed in enumerate(a['seeds']):
                take=a['sources'][si,mi]==3
                if not np.array_equal(a['points'][si,mi,take],features[str(seed)]['native']['point'][take],equal_nan=True):
                    raise AssertionError('Guard changed primary estimate')
        for i,result in enumerate(g):
            if result['empty_certified'] and t['support'][i]!=0: raise AssertionError('False empty certificate')
            if np.isfinite(t['point'][i]):
                lo,hi=result['interval']
                if not lo-1e-8<=t['point'][i]<=hi+1e-8: raise AssertionError('Interval misses existing independent truth')
    write(OUT/'analysis/01_independent_audit.json',dict(status='passed',metric_rows_checked=checked,
        interval_checks=2*len(qs),protected_files=len(p['protected_files']),source_files=len(p['inputs']),
        existing_sqlite_reference_reused=True,no_queries_rerun=True,utc=now(),**FLAGS),exclusive=True)


def breakdown():
    np=np_module();qs,t,ev,nonempty=context();rows=[];examples=[]
    for base in ('grid','histogram'):
        a=decisions(base)
        for mi,method in enumerate(a['methods']):
            for si,seed in enumerate(a['seeds']):
                for family in ('ALL','count','sum','quantile','frequency'):
                    mask=nonempty & np.asarray([family=='ALL' or q['family']==family for q in qs])
                    x=a['points'][si,mi];s=a['status'][si,mi]
                    added=(a['sources'][si,mi]==3)&mask if str(method).startswith(base+'_') else np.zeros(len(qs),bool)
                    m=metric(x,s,t,mask);am=metric(x,np.isfinite(x).astype('uint8'),t,added)
                    rows.append(dict(base=base,method=str(method),seed=str(seed),family=family,
                        questions=int(mask.sum()),positive_contexts=len({q['block'] for i,q in enumerate(qs) if mask[i]}),
                        model_added=am,**m))
                wrong=np.isfinite(a['points'][si,mi]) & ((~np.isfinite(t['point'])) |
                    (abs(a['points'][si,mi]-t['point'])>np.maximum(.5*abs(t['point']),t['floor'])))
                for i in np.flatnonzero(wrong&ev)[:3]:
                    examples.append(dict(base=base,method=str(method),seed=str(seed),question=qs[i],
                        point=float(a['points'][si,mi,i]),reference=float(t['point'][i]) if np.isfinite(t['point'][i]) else None,
                        reference_support=int(t['support'][i]),source=int(a['sources'][si,mi,i])))
    write(OUT/'analysis/02_seed_family_failures.json',dict(rows=rows,examples=examples,
        scope='Offline failure cases only; never inputs to serving.',utc=now()),exclusive=True)


def matched_stability():
    np=np_module(); qs,t,ev,nonempty=context(); p=read(DEFS/'protocol.json');rng=np.random.default_rng(p['bootstrap_seed'])
    from scripts.paper_cic_gpu_evaluate import adapter
    w=adapter();features=w.load_features('cpu_cic100k','transfer');matched=[];stability=[]
    groups=sorted({q['block'] for i,q in enumerate(qs) if nonempty[i]})
    draws=rng.integers(0,len(groups),(p['bootstrap_draws'],len(groups)))
    for base in ('grid','histogram'):
        a=decisions(base);g=evidence(base);ref=list(a['methods']).index(base+'_summary')
        target=list(a['methods']).index(base+'_both')
        residual=np.asarray([not(x['certified'] or x['empty_certified']) for x in g])
        positive=np.asarray([q['family'] in ('count','sum') or x['nonempty_certified'] for q,x in zip(qs,g)])
        for si,seed in enumerate(a['seeds']):
            point=features[str(seed)]['native']['point'];scores=w.scores(features,str(seed),qs,t['floor'])
            for score in ('simple','g2','veto','tvae','copula'):
                chosen=np.zeros(len(qs),bool)
                for family in ('count','sum','quantile','frequency'):
                    fam=np.asarray([q['family']==family for q in qs]);k=int(((a['sources'][si,target]==3)&ev&fam).sum())
                    candidates=np.flatnonzero(ev&fam&residual&positive&np.isfinite(point)&(scores['support']>0))
                    ranked=sorted(candidates,key=lambda i:(float(scores[score][i]) if np.isfinite(scores[score][i]) else 1e12,qs[i]['id']))
                    if len(ranked)<k: raise AssertionError('Matched-count candidate shortage')
                    chosen[ranked[:k]]=True
                matched.append(dict(base=base,seed=str(seed),score=score,**metric(point,np.isfinite(point).astype('uint8'),t,chosen)))
        for mi,method in enumerate(a['methods']):
            counts=[];per_seed=[]
            for si,seed in enumerate(a['seeds']):
                per_seed.append(dict(seed=str(seed),**metric(a['points'][si,mi],a['status'][si,mi],t,nonempty)))
            for group in groups:
                mask=nonempty & np.asarray([q['block']==group for q in qs])
                m=metric(a['points'][:,mi],a['status'][:,mi],t,mask)
                r=metric(a['points'][:,ref],a['status'][:,ref],t,mask)
                counts.append([m['query_seed_pairs'],m['numeric_answers'],m['unsafe_answers'],r['numeric_answers']])
            sums=np.asarray(counts)[draws].sum(axis=1);coverage=sums[:,1]/sums[:,0]
            risk=np.divide(sums[:,2],sums[:,1],out=np.full(len(draws),np.nan),where=sums[:,1]>0)
            valid=risk[np.isfinite(risk)]
            stability.append(dict(base=base,method=str(method),positive_contexts=len(groups),per_seed=per_seed,
                coverage_ci95=np.quantile(coverage,[.025,.975]).tolist(),
                risk_ci95=np.quantile(valid,[.025,.975]).tolist() if len(valid) else None,
                coverage_delta_vs_synopsis_ci95=np.quantile((sums[:,1]-sums[:,3])/sums[:,0],[.025,.975]).tolist()))
    write(OUT/'analysis/03_matched_stability.json',dict(matched_count_rankings=matched,stability=stability,
        note='Post-hoc descriptive matched counts; evaluation labels never rank answers. Context bootstrap conditional on this archive, not independent queries/seeds or deployment guarantees.',utc=now()),exclusive=True)


def rich_serve():
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    denied=blocked();qs=read(DEFS/'queries.json');inventory=read(OUT/'rich_synopses/selection.json');rows={}
    for budget,entries in inventory['selected'].items():
        for kind,entry in entries.items():
            if not entry:continue
            key=budget+'_'+kind
            engine=(HistogramSynopsis if kind=='histogram' else ConditionalSynopsis)(ROOT/entry['path'])
            rows[key]=dict(entry=entry,predictions=[engine.evaluate(q) for q in qs])
    if denied:raise PermissionError(str(denied))
    write(OUT/'retained/rich_predictions.json',dict(rows=rows,raw_reads=0,label_reads=0,
        selection_sha256=sha(OUT/'rich_synopses/selection.json'),utc=now()),exclusive=True)


def richer():
    np=np_module(); import scripts.paper_cpu_extension_worker as old
    p=read(DEFS/'protocol.json');old.richer_candidates(p['archive'],OUT/'rich_synopses')
    if not (OUT/'retained/rich_predictions.json').exists():child('rich-serve')
    qs,t,ev,nonempty=context();pred=read(OUT/'retained/rich_predictions.json');rows=[]
    for key,item in pred['rows'].items():
        point=np.asarray([x['point'] if x['point'] is not None else np.nan for x in item['predictions']])
        status=np.asarray([2 if x['empty_certified'] else 1 if x['certified'] else 0 for x in item['predictions']],dtype='uint8')
        m=metric(point,status,t,nonempty)
        if metric(point,status,t)['unsafe_answers']:raise AssertionError('Unsafe richer certificate')
        rows.append(dict(candidate=key,bytes=item['entry']['bytes'],**m))
    write(OUT/'analysis/04_cic_richer_synopses.json',dict(rows=rows,selected_inventory=read(OUT/'rich_synopses/selection.json')['selected'],
        original_histogram_bytes=49850,scope='Post-hoc transfer of the already fixed public-refinement candidate family; all feasible budgets reported, no optimized allocation or new holdout claim.',utc=now()),exclusive=True)


def fidelity_stage():
    np=np_module();from scripts.paper_baselines import source
    from scripts.paper_followup_analysis import fidelity
    p=read(DEFS/'protocol.json');raw=source(p);rows=[]
    for seed,bank in p['cohorts']['cpu_cic100k']['banks'].items():
        for kind,name in bank.items():
            result=fidelity(np.load(ROOT/name,allow_pickle=False)['values'],raw,kind,int(seed))
            rows.append(dict(training_or_sampling_seed=seed,kind=kind,bank_sha256=sha(ROOT/name),metrics=result))
    write(OUT/'analysis/05_cic_official_fidelity.json',dict(rows=rows,banks=len(rows),
        adaptation='Pinned upstream metric functions over the eight-field non-private adaptation. Not full benchmark or DP numerical reproduction. Unsafe automatic-bin entropy remains unavailable.',utc=now()),exclusive=True)


def sample_serve(job):
    np=np_module();denied=blocked();w=sampling_adapter();p=read(DEFS/'protocol.json');cohort=job['cohort'];seed=str(job['seed']);start=job['start']
    path=OUT/f'sampling/{cohort}/seed{seed}_draw{start}.npz'
    if sha(path)!=read(path.with_suffix('.json'))['sha256']:raise ValueError('Sampling bank changed')
    qs=read(DEFS/'queries.json');features=w.load_features(cohort,'fresh')
    features[seed]['native']=w.bank_features(np.load(path,allow_pickle=False)['values'],qs,100000,True)
    ev=np.asarray([q['split']=='evaluation' for q in qs]);points=[];statuses=[];methods=[]
    for base in ('grid','histogram'):
        rules=read(OUT/f'calibration/fresh/{cohort}_{base}.json')['rules'];dataset=p['cohorts'][cohort]['dataset']
        summary=read(OUT/f'synopsis_features/fresh/{dataset}_{base}.json')['rows']
        result=w.select_arrays(qs,features,summary,rules,p,base,base=='grid');si=list(result['seeds']).index(seed)
        points.extend([x[ev] for x in result['points'][si]])
        statuses.extend([x[ev] for x in result['status'][si]]);methods.extend(result['methods'].tolist())
    dest=OUT/f'sampling_serving/{cohort}/seed{seed}_draw{start}.npz';dest.parent.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(dest,points=np.stack(points),status=np.stack(statuses),methods=np.asarray(methods))
    if denied:raise PermissionError(str(denied))
    write(dest.with_suffix('.json'),dict(sha256=sha(dest),bank_sha256=sha(path),raw_reads=0,label_reads=0,
        calibration_changed=False,peers_and_auxiliaries_unchanged=True,device='cpu',utc=now()),exclusive=True)


def sampling_stage():
    np=np_module();p=read(DEFS/'protocol.json');rows=[]
    for index,job in enumerate(p['sampling_jobs']):
        cohort=job['cohort'];seed=job['seed'];start=job['start']
        write(OUT/'sampling_progress.json',dict(completed=index,total=len(p['sampling_jobs']),active=job,utc=now()))
        bank=OUT/f'sampling/{cohort}/seed{seed}_draw{start}.npz'
        if not bank.with_suffix('.json').exists():child('sample',index)
        route=OUT/f'sampling_serving/{cohort}/seed{seed}_draw{start}.npz'
        if not route.with_suffix('.json').exists():child('sample-serve',index)
        a=arrays(route);w,_,workload=original(cohort);spec=p['cohorts'][cohort]
        # Only reuse the existing sealed offline reference; do not rerun any final query.
        directory=CIC if cohort=='cpu_cic100k' else OLD
        truth=read(directory/f'offline_labels/{workload}/{spec["dataset"]}_all.json')['rows']
        qs=[q for q in read(DEFS/'queries.json') if q['split']=='evaluation']
        ta=dict(point=np.asarray([truth[q['id']]['point'] if truth[q['id']]['point'] is not None else np.nan for q in qs]),
            support=np.asarray([truth[q['id']]['support'] for q in qs]),
            floor=np.asarray([p['serious_error']['floors'][q['family']] for q in qs]))
        nonempty=ta['support']>0
        for mi,method in enumerate(a['methods']):
            rows.append(dict(**job,method=str(method),stratum='nonempty',**metric(a['points'][mi],a['status'][mi],ta,nonempty)))
    write(OUT/'analysis/06_disjoint_sampling.json',dict(rows=rows,banks=len(p['sampling_jobs']),distinct_batch_seeds=120,
        scope=p['sampling_scope'],original_overlapping_attempts_preserved=True,utc=now()),exclusive=True)


def sensitivity_serve():
    np=np_module();from app.submission_stats import certified_point
    denied=blocked();p=read(DEFS/'protocol.json');qs=read(DEFS/'queries.json')
    candidates={base:evidence(base) for base in ('grid','histogram')}
    candidates.update({k:v['predictions'] for k,v in read(OUT/'retained/rich_predictions.json')['rows'].items()})
    rows={}
    for setting in p['sensitivity']:
        for key,predictions in candidates.items():
            point=[];status=[]
            for q,g in zip(qs,predictions):
                if g['empty_certified'] and g['interval'] is None: point.append(np.nan);status.append(2);continue
                if g['interval'] is None or (q['family'] in ('quantile','frequency') and not g['nonempty_certified']):
                    point.append(np.nan);status.append(0);continue
                lo,hi=g['interval'];x=certified_point(lo,hi,setting['rho'],setting['floors'][q['family']])
                point.append(np.nan if x is None else x);status.append(0 if x is None else 1)
            rows[setting['name']+'__'+key]=dict(point=point,status=status)
    # JSON has no NaN: transport absent points as null.
    for item in rows.values():item['point']=[float(x) if np.isfinite(x) else None for x in item['point']]
    if denied:raise PermissionError(str(denied))
    write(OUT/'retained/sensitivity_predictions.json',dict(rows=rows,raw_reads=0,label_reads=0,utc=now()),exclusive=True)


def sensitivity():
    np=np_module();p=read(DEFS/'protocol.json');qs,t,ev,nonempty=context();frozen=[];recertified=[]
    if not (OUT/'retained/sensitivity_predictions.json').exists():child('sensitivity-serve')
    for setting in p['sensitivity']:
        floors=np.asarray([setting['floors'][q['family']] for q in qs])
        for base in ('grid','histogram'):
            a=decisions(base)
            for mi,method in enumerate(a['methods']):
                frozen.append(dict(setting=setting['name'],method=str(method),
                    **metric(a['points'][:,mi],a['status'][:,mi],t,nonempty,rho=setting['rho'],floors=floors)))
        pred=read(OUT/'retained/sensitivity_predictions.json')['rows']
        for key,item in pred.items():
            name,candidate=key.split('__',1)
            if name!=setting['name']:continue
            points=np.asarray([np.nan if x is None else x for x in item['point']]);status=np.asarray(item['status'])
            m=metric(points,status,t,nonempty,rho=setting['rho'],floors=floors)
            if metric(points,status,t,rho=setting['rho'],floors=floors)['unsafe_answers']:
                raise AssertionError('Recertification unsafe')
            recertified.append(dict(setting=name,candidate=candidate,**m))
    write(OUT/'analysis/07_error_sensitivity.json',dict(frozen_answers=frozen,recertified_synopses=recertified,
        note='Frozen model/gate decisions are rescored, not retuned. Synopsis recertification uses only retained intervals and nonempty evidence; strict criteria do not retroactively calibrate empirical gates.',utc=now()),exclusive=True)


def publish():
    p=read(DEFS/'protocol.json');verify(p['code_files']);verify(p['inputs']);verify(p['protected_files'])
    dest=ROOT/'docs/results'/NAME;dest.mkdir(parents=True,exist_ok=True);files={}
    for source in sorted((OUT/'analysis').glob('*.json')):
        target=dest/source.name;target.write_bytes(source.read_bytes());files[target.name]=sha(target)
    summaries=read(CIC/'evaluation/summary.json')
    nonempty=[r for r in summaries['rows'] if r['stratum']=='nonempty']
    csvfile=dest/'cic_method_summary.csv'
    fields=['method','unique_questions','query_seed_pairs','numeric_answers','serious_errors','numeric_coverage','numeric_risk','model_added_answers','model_added_unsafe']
    with csvfile.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=fields,extrasaction='ignore');writer.writeheader();writer.writerows(nonempty)
    files[csvfile.name]=sha(csvfile)
    write(dest/'manifest.json',dict(files=files,status='completed',protocol_sha256=sha(DEFS/'protocol.json'),
        scope=p['scope'],sampling_scope=p['sampling_scope'],source_results=str((CIC/'evaluation/summary.json').relative_to(ROOT)),
        all_frozen_files_unchanged=True,utc=now(),**FLAGS))
    write(OUT/'analysis/08_publish_verify.json',dict(status='passed',public_manifest=str((dest/'manifest.json').relative_to(ROOT)),
        files=len(files),protected_files=len(p['protected_files']),utc=now()),exclusive=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stage',type=int);parser.add_argument('--action');parser.add_argument('index',type=int,nargs='?')
    args=parser.parse_args()
    if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('CPU worker must have CUDA disabled')
    p=read(DEFS/'protocol.json');verify(p['code_files'])
    if args.action:
        if args.action=='rich-serve':rich_serve()
        elif args.action=='sensitivity-serve':sensitivity_serve()
        elif args.action=='sample':sampling_adapter().sample_action(**dict(cohort=p['sampling_jobs'][args.index]['cohort'],seed=p['sampling_jobs'][args.index]['seed'],replicate=p['sampling_jobs'][args.index]['start']))
        elif args.action=='sample-serve':sample_serve(p['sampling_jobs'][args.index])
        else:raise ValueError(args.action)
        return
    stage={1:audit,2:breakdown,3:matched_stability,4:richer,5:fidelity_stage,6:sampling_stage,7:sensitivity,8:publish}[args.stage]
    stage()


if __name__=='__main__':main()
