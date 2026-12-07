"""Registered submission CPU comparisons over fresh, grouped conditional queries."""
import argparse
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now
OUT=ROOT/'runs/paper_submission_cpu_2026-12-05'
DEFS=ROOT/'configs/paper_submission_cpu_2026-12-05'
BUDGETS=(65536,131072,262144,1048576)
EXTRA=['clipped_summary','guard_tvae_only','guard_copula_only','guard_both','guard_calibrated']
EXTRA += [f'budget_{b}_{kind}' for b in BUDGETS for kind in ('grid','histogram')]
EXTRA += ['strict_clipped','strict_histogram']


def workload():
    from scripts.paper_calibration_expand import workload as original
    queries=[copy.deepcopy(q) for q in original()]
    for q in queries:
        for atom in q['predicates']:
            if atom['column']=='FLOW_DURATION_MILLISECONDS':atom['value']={0:2,333:511,1227:1777}[atom['value']]
        q['group']=hashlib.sha256(json.dumps(q['predicates'],sort_keys=True).encode()).hexdigest()[:20]
        q.pop('id');q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24]
    return queries


def verify_bank(path,metadata,archive):
    import numpy as np
    from app.submission_stats import ConditionalTable
    if metadata['archive_sha256']!=archive['sha256'] or metadata['archive_rows']!=archive['rows']:
        raise ValueError('Retained bank belongs to another archive')
    if sha(path)!=metadata['sha256']:raise ValueError('Retained bank changed')
    values=np.load(path,allow_pickle=False)['values']
    if len(values)!=metadata['generated_rows']:raise ValueError('Retained row budget changed')
    return ConditionalTable(values,archive['rows'])


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);verify(p['offline_input_files']);verify(p['protected_files']);return p
    old=read(ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1/protocol.json')
    verify(old['files']);verify(old['protected_files']);verify(old['offline_input_files'])
    p=copy.deepcopy(old);queries=workload();write(DEFS/'queries.json',queries,exclusive=True)
    p.update(version='submission-conditional-cpu-v1',registered_utc=now(),query_count=len(queries),queries_sha256=sha(DEFS/'queries.json'),
        query_seed=2026120503,methods=old['methods']+EXTRA,
        scope='Prospective revised operator/policy comparison on new predicate signatures over previously explored archives; no blind-dataset claim',
        strict_tolerance=dict(relative=.1,floors=dict(count=1,sum=1024,quantile=1,frequency=.0001),
            interpretation='Prespecified sensitivity setting, not a universal application requirement'),
        retention_budgets=list(BUDGETS),retention_rule='Count complete serialized data metadata, grid and histogram artifacts; no query-dependent construction',
        safety_rule='Model quantiles and frequencies require retained positive count lower bound; COUNT/SUM empty-set semantics unchanged')
    files=[Path(__file__).resolve(),DEFS/'queries.json',ROOT/'scripts/build_submission_synopses.py',
        ROOT/'app/submission_stats.py',ROOT/'app/conditional_histogram.py',ROOT/'tests/test_app_submission_cpu.py',
        ROOT/'tests/test_app_submission_stats.py',ROOT/'tests/test_app_conditional_histogram.py']
    p['files'].update({str(f.relative_to(ROOT)):sha(f) for f in files})
    provenance={}
    for label,spec in p['sources'].items():
        spec['schema_path']='runs/paper_conditional_2026-12-04/summaries/'+spec['schema_source']
        spec['scope']=p['scope'];provenance[label]={}
        for seed,bank in spec['banks'].items():
            provenance[label][seed]={kind:dict(archive_sha256=spec['archive']['sha256'],archive_rows=spec['archive']['rows'],
                generated_rows=100000,sha256=sha(ROOT/name),origin_protocol_sha256=sha(ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1/protocol.json')) for kind,name in bank.items()}
    write(DEFS/'bank_provenance.json',provenance,exclusive=True);p['files'][str((DEFS/'bank_provenance.json').relative_to(ROOT))]=sha(DEFS/'bank_provenance.json')
    write(target,p,exclusive=True);return p


def bind():
    import scripts.paper_conditional_common as common
    common.OUT=OUT;common.DEFS=DEFS
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=server.OUT=OUT;runner.DEFS=server.DEFS=DEFS;runner.os=os
    runner.METHODS=list(common.METHODS)+EXTRA
    original_costs=runner.model_costs
    def costs(spec,p):
        result=original_costs(spec,p)
        label=next(k for k,v in p['sources'].items() if v is spec)
        inventory=read(OUT/f'synopses/{label}/selection.json')
        summary=sum(f.stat().st_size for f in (OUT/'summaries'/spec['schema_source']).rglob('*') if f.is_file())
        result['clipped_summary']=[summary]*len(spec['seeds'])
        for method in ('guard_tvae_only','guard_copula_only','guard_both','guard_calibrated'):
            kinds=['native']+(['tvae'] if method=='guard_tvae_only' else ['copula'] if method=='guard_copula_only' else ['tvae','copula'])
            result[method]=[summary+sum((ROOT/bank[k]).stat().st_size for k in kinds) for bank in spec['banks'].values()]
        for budget in BUDGETS:
            for kind in ('grid','histogram'):
                selected=inventory['selected'][str(budget)][kind]
                result[f'budget_{budget}_{kind}']=[selected['bytes'] if selected else 0]*len(spec['seeds'])
        result['strict_clipped']=[summary]*len(spec['seeds'])
        selected=inventory['selected']['1048576']['histogram']
        result['strict_histogram']=[selected['bytes'] if selected else 0]*len(spec['seeds'])
        return result
    runner.model_costs=costs
    return runner,server


def extra_features(p,queries):
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    provenance=read(DEFS/'bank_provenance.json');result={}
    for label,spec in p['sources'].items():
        for seed,bank in spec['banks'].items():
            for kind,name in bank.items():verify_bank(ROOT/name,provenance[label][seed][kind],spec['archive'])
        synopsis=ConditionalSynopsis(OUT/'summaries'/spec['schema_source'])
        inventory=read(OUT/f'synopses/{label}/selection.json')
        variants={};cache={}
        for budget in BUDGETS:
            for kind in ('grid','histogram'):
                entry=inventory['selected'][str(budget)][kind];method=f'budget_{budget}_{kind}'
                if entry is None:variants[method]=None;continue
                path=entry['path']
                if path not in cache:
                    engine=HistogramSynopsis(ROOT/path) if kind=='histogram' else ConditionalSynopsis(ROOT/path)
                    cache[path]=[engine.evaluate(q) for q in queries]
                variants[method]=cache[path]
        result[label]=dict(clipped=[synopsis.evaluate(q) for q in queries],budget=variants)
    return result


def strict_answer(q,evidence,p):
    from fractions import Fraction
    import numpy as np
    from app.submission_stats import certified_point
    if evidence['empty_certified']:return dict(point=None,status='EMPTY_CERTIFIED',source='SYNOPSIS',certified=True)
    if evidence['interval'] is None or (q['family'] in ('quantile','frequency') and not evidence['nonempty_certified']):
        return dict(point=None,status='ABSTAIN',source='SYNOPSIS',certified=False)
    lo,hi=evidence['interval'];lo=max(0.,float(np.nextafter(lo,-np.inf)));hi=float(np.nextafter(hi,np.inf))
    rule=p['strict_tolerance'];point=certified_point(Fraction(str(lo)),Fraction(str(hi)),rule['relative'],rule['floors'][q['family']])
    return dict(point=point,status='ANSWER' if point is not None else 'ABSTAIN',source='SYNOPSIS',certified=point is not None,
                requested_relative=rule['relative'],requested_absolute=rule['floors'][q['family']])


def select(method,q,row,evidence,features,p,cuts,calibrated,synopsis):
    from app.submission_stats import apply_nonempty_guard
    def summary(g):
        if g is None:return dict(point=None,status='ABSTAIN',source='BUDGET_UNAVAILABLE',certified=False)
        return dict(point=g['point'],status='EMPTY_CERTIFIED' if g['empty_certified'] else 'ANSWER' if g['certified'] else 'ABSTAIN',
                    source='SYNOPSIS',certified=g['certified'] or g['empty_certified'])
    if method=='clipped_summary':return summary(evidence)
    if method.startswith('budget_'):return summary(features['budget'][method])
    if method=='strict_clipped':return strict_answer(q,evidence,p)
    if method=='strict_histogram':
        g=features['budget']['budget_1048576_histogram']
        return strict_answer(q,g,p) if g is not None else summary(None)
    base=summary(evidence)
    if base['status']!='ABSTAIN':return base
    point=row['native']['point'];accepted=False
    if point is not None and row['support']>0:
        if method=='guard_calibrated':
            cut=calibrated[q['family']]['cutoff'];accepted=cut is not None and row['scores']['veto'] is not None and row['scores']['veto']<=cut
        else:
            kinds=['tvae'] if method=='guard_tvae_only' else ['copula'] if method=='guard_copula_only' else ['tvae','copula']
            accepted=all(row['distances'][kind] is not None and row['distances'][kind]<=1 for kind in kinds)
    answer=dict(point=point if accepted else None,status='ANSWER' if accepted else 'ABSTAIN',source='PRVTEL',certified=False)
    return apply_nonempty_guard(q,answer,evidence)


def serve(stage):
    runner,server=bind();p=read(DEFS/'protocol.json');queries=read(DEFS/'queries.json')
    denied=server.boundary();server.boundary=lambda:denied
    old_write=server.write
    if stage=='features':
        extras=extra_features(p,queries)
        def write_features(path,value,**kwargs):
            if Path(path)==OUT/'serving/features.json':
                for label,extra in extras.items():value['cohorts'][label]['submission']=extra
            return old_write(path,value,**kwargs)
        server.write=write_features;server.extract();return
    features=read(OUT/'serving/features.json')['cohorts'];rules=read(OUT/'calibration/rules.json')['cohorts']
    from app.submission_stats import ConditionalSynopsis
    def write_decisions(path,value,**kwargs):
        if Path(path)==OUT/'serving/decisions.json':
            for label,spec in p['sources'].items():
                engine=ConditionalSynopsis(OUT/'summaries'/spec['schema_source']);extra=features[label]['submission']
                for seed in spec['seeds']:
                    for i,q in enumerate(queries):
                        row=features[label]['seeds'][str(seed)][i]
                        at=dict(budget={method:items[i] if items else None for method,items in extra['budget'].items()})
                        for method in EXTRA:
                            answer=select(method,q,row,extra['clipped'][i],at,p,features[label]['cutoffs'][str(seed)],rules[label][str(seed)],engine)
                            value['cohorts'][label].append(dict(method=method,seed=seed,id=q['id'],family=q['family'],group=q['block'],
                                predicate_group=q['group'],split=q['split'],template=q['template'],**answer))
        return old_write(path,value,**kwargs)
    server.write=write_decisions;server.decide()


def child(stage):
    with (OUT/(stage+'.log')).open('a') as log:
        subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def verify_extra(p,features,queries):
    from scripts.paper_conditional_run import metrics
    strict=[]
    for label in p['sources']:
        truth=read(OUT/f'offline_labels/{label}_evaluation_truth.json')['rows']
        extra=features[label]['submission']
        variants={'clipped_summary':extra['clipped'],**extra['budget']}
        for name,items in variants.items():
            if items is None:continue
            for q,g in zip(queries,items):
                ref=truth[q['id']]
                if g['empty_certified'] and ref['support']!=0:raise AssertionError('False empty in new synopsis')
                if ref['point'] is not None:
                    lo,hi=g['interval']
                    if not lo-1e-8<=ref['point']<=hi+1e-8:raise AssertionError('New synopsis excludes reference')
        rows=read(OUT/f'evaluation/{label}_graded.json')['rows']
        for method in ('strict_clipped','strict_histogram'):
            selected=[]
            for row in rows:
                if row['method']!=method or row['split']!='evaluation' or row['study']!='cohorts':continue
                point=row['point'];reference=row['reference'];rule=p['strict_tolerance']
                wrong=point is not None and reference is not None and abs(point-reference)>max(rule['relative']*abs(reference),rule['floors'][row['family']])
                unsafe=bool(wrong or (point is not None and not row['reference_defined']))
                if unsafe:raise AssertionError('Strict tolerance certificate failed')
                selected.append(dict(row,numeric_serious=bool(wrong),unsafe=unsafe))
            strict.append(dict(cohort=label,method=method,**metrics(selected),nonempty=metrics([r for r in selected if r['reference_support']>0])))
    write(OUT/'evaluation/strict_tolerance_metrics.json',dict(rows=strict,tolerance=p['strict_tolerance'],**FLAGS),exclusive=True)


def run():
    import fcntl
    from scripts.build_submission_synopses import build_candidates
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();runner,server=bind();queries=read(DEFS/'queries.json')
    if (OUT/'completed.json').exists():return
    def state(step):write(OUT/'state.json',dict(status='running',step=step,pid=os.getpid(),utc=now(),**FLAGS))
    try:
        state('build_query_independent_budget_synopses')
        for label,spec in p['sources'].items():build_candidates(spec['archive'],OUT/'synopses'/label,BUDGETS)
        runner.build_summaries(p)
        files=read(OUT/'summary_manifest.json')['files']
        files.update({str(f.relative_to(ROOT)):sha(f) for f in (OUT/'synopses').rglob('*') if f.is_file()})
        write(OUT/'summary_manifest.json',dict(files=files,**FLAGS))
        state('retained_only_features');child('features')
        evidence=read(OUT/'serving/features.json')['cohorts']
        state('calibrate_fixed_original_rule');runner.calibrate(p,evidence,queries)
        state('seal_all_original_and_revised_answers');child('decisions')
        state('independent_sql_and_strict_tolerance_checks');runner.evaluate(p,evidence,queries);verify_extra(p,evidence,queries)
        verify(p['files']);verify(p['offline_input_files']);verify(p['protected_files']);verify(read(OUT/'summary_manifest.json')['files'])
        write(OUT/'completed.json',dict(status='completed',serving_raw_reads=0,serving_label_reads=0,utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    serve(args.stage) if args.stage else run()
