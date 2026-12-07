#!/usr/bin/env python3
"""Stages2/3: frozen tuning cutoffs, independent conditional calibration, OOF risk."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,item,invoke,metric,bad,verify


def suites():
    report=read(OUT/'stage1/report.json');result={}
    for name,spec in report['suites'].items():
        assert sha(ROOT/spec['path'])==spec['sha256']
        result[name]=read(ROOT/spec['path'])['queries']
    return result


def contract():return read(ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json')


def score_report(features,qs,labels,c,policy):
    from app.conditional_guard import answer,METHODS
    from app.refined_guard import project,veto
    result={}
    for case,rows in features.items():
        selected={q['id'] for q in qs};rows=[r for r in rows if r['query']['id'] in selected]
        assert [r['query']['id'] for r in rows]==[q['id'] for q in qs]
        points=dict(summary=[r['summary']['estimate'] for r in rows],legacy_hybrid=[r['legacy_hybrid_estimate'] for r in rows],
                    projected_g2=[r['summary']['estimate'] if r['summary']['estimate'] is not None else
                                  project(r['model_estimate'],r['summary']['interval']) if r['g2_decision']=='ANSWER' else None for r in rows])
        for method in METHODS:
            points[method]=[answer(r,c,method,policy['cutoffs'][case][method][r['query']['aggregate']['function']],
                                  policy.get('models',{}).get(r['query']['aggregate']['function'])) for r in rows]
        values={name:metric(p,qs,labels,c) for name,p in points.items()}
        for name,p in points.items():
            additions=[(point,q) for point,q,r in zip(p,qs,rows) if r['summary']['estimate'] is None and point is not None]
            errors=sum(bad(point,q,labels,c) for point,q in additions)
            values[name]['model_additions']=dict(answered=len(additions),serious_errors=errors,risk=errors/len(additions) if additions else None)
        result[case]=values
    return result


def extract_base():
    directory=OUT/'stage2';directory.mkdir(parents=True,exist_ok=True)
    if (directory/'commitment.json').exists():
        record=read(directory/'commitment.json');verify(record['files'])
        return {case:read(ROOT/spec['path']) for case,spec in record['features'].items()}
    groups=suites();qs=[q for rows in groups.values() for q in rows]
    snapshot={};result={};pins={}
    for seed in (42,43,44):
        case=f'backoff_seed{seed}';index=ROOT/f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}/serving_index.json'
        snapshot[case]=dict(runtime=str(index.parent.relative_to(ROOT)),index_sha256=sha(index))
    if (directory/'source_cases.json').exists():
        if read(directory/'source_cases.json')!=snapshot:raise ValueError('Partial extraction sources changed')
    else:write(directory/'source_cases.json',snapshot,True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(invoke,dict(runtime=v['runtime'],synopsis='runs/team_research_2026-11-26/grids/fine',queries=qs)):case for case,v in snapshot.items()}
        for future in as_completed(jobs):
            case=jobs[future];result[case]=future.result();target=directory/'features'/(case+'.json');write(target,result[case],True)
            pins[str(target.relative_to(ROOT))]=sha(target);print('Prepared features:',case,len(result[case]),flush=True)
    write(directory/'commitment.json',dict(files=pins,features={case:item(directory/'features'/(case+'.json')) for case in result},before_truth=True,**FLAGS),True)
    return result


def labels():
    directory=OUT/'stage2';path=directory/'labels.json'
    if path.exists():return read(path)
    # Serving predictions for all cases have been committed already.
    assert (directory/'commitment.json').exists()
    from guardtel.executor import ColumnarTable
    c=contract();source=ROOT/c['archive_path'];assert sha(source)==c['archive_sha256']
    raw=ColumnarTable.from_csv(source);qs=[q for rows in suites().values() for q in rows]
    result={q['id']:raw.execute(q,raw.rows)['estimate'] for q in qs}
    write(path,result,True);write(directory/'archive_stats.json',dict(rows=raw.rows,total_bytes=int(raw.arrays['IN_BYTES'].sum())),True)
    return result


def fit_one(method,features,truth,c,models=None,oof=None):
    from app.conditional_guard import score
    from app.refined_guard import project
    from scripts.fit_conditional_guard import choose_cutoff,check_fixed
    cutoffs,diagnostics={},{}
    for case,rows in features.items():
        cutoffs[case],diagnostics[case]={},{}
        for fn in ('count','sum'):
            tuning=[r for r in rows if r['query']['partition']=='tuning' and r['query']['calibration_eligible'] and r['query']['aggregate']['function']==fn]
            cal=[r for r in rows if r['query']['partition']=='calibration' and r['query']['calibration_eligible'] and r['query']['aggregate']['function']==fn]
            model=(models or {}).get(fn)
            scores=[oof[(case,r['query']['id'])] if oof is not None else score(r,c,method,model) for r in tuning]
            errors=lambda selected:[bad(project(r['model_estimate'],r['summary']['interval']),r['query'],truth,c) for r in selected]
            candidate=choose_cutoff(scores,errors(tuning))
            checked=check_fixed(candidate['threshold'],[score(r,c,method,model) for r in cal],errors(cal),54)
            cutoffs[case][fn]=checked['threshold'];diagnostics[case][fn]=dict(tuning=candidate,calibration=checked)
    return cutoffs,diagnostics


def stage2():
    features=extract_base();truth=labels();c=contract()
    cutoffs,diagnostics=fit_one('g2',features,truth,c)
    policy=dict(version='conditional-guard-v1',models={},cutoffs={case:{'g2':v,'interval_width':{'count':None,'sum':None},
          'postrepair_logit':{'count':None,'sum':None}} for case,v in cutoffs.items()},calibration_family=54,**FLAGS)
    write(OUT/'stage2/policy.json',policy,True)
    report=dict(state='completed',diagnostics=diagnostics,suites={},candidate_cutoff_selected_on_tuning_only=True,calibration_cutoff_search=False,**FLAGS)
    for name,qs in suites().items():report['suites'][name]=score_report(features,qs,truth,c,policy)
    write(OUT/'stage2/report.json',report,True)


def stage3():
    from app.conditional_guard import features as descriptor
    from app.refined_guard import project
    from scripts.fit_conditional_guard import grouped_oof
    features=extract_base();truth=labels();c=contract();models={};oof={}
    for fn in ('count','sum'):
        rows=[(case,r) for case,records in features.items() for r in records
              if r['query']['partition']=='tuning' and r['query']['calibration_eligible'] and r['query']['aggregate']['function']==fn]
        x=[descriptor(r,c) for case,r in rows];y=[bad(project(r['model_estimate'],r['summary']['interval']),r['query'],truth,c) for case,r in rows]
        models[fn],prediction=grouped_oof(x,y,[r['query']['cluster'] for case,r in rows])
        for (case,r),p in zip(rows,prediction):oof[(case,r['query']['id'])]=float(p)
    policy=read(OUT/'stage2/policy.json');policy['models']=models;diagnostics={}
    for method in ('interval_width','postrepair_logit'):
        cutoffs,diagnostics[method]=fit_one(method,features,truth,c,models,oof if method=='postrepair_logit' else None)
        for case in policy['cutoffs']:policy['cutoffs'][case][method]=cutoffs[case]
    policy['transfer_cutoffs']={method:{fn:min(v for case in policy['cutoffs'] for v in (policy['cutoffs'][case][method][fn],) if v is not None)
             if any(policy['cutoffs'][case][method][fn] is not None for case in policy['cutoffs']) else None for fn in ('count','sum')}
             for method in ('g2','interval_width','postrepair_logit')}
    write(OUT/'stage3/policy.json',policy,True)
    report=dict(state='completed',diagnostics=diagnostics,suites={},training='Pooled three models; grouped OOF keeps every query cluster and model replica in one fold',
                transfer_qualification='Cutoffs transported to other models/archives are descriptive, not independently calibrated',**FLAGS)
    for name,qs in suites().items():report['suites'][name]=score_report(features,qs,truth,c,policy)
    write(OUT/'stage3/report.json',report,True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',type=int,choices=(2,3),required=True);args=p.parse_args()
    (stage2 if args.stage==2 else stage3)()
