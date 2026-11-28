#!/usr/bin/env python3
"""Authorized CPU1->2->3 diagnostics on sealed exploratory evidence only."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT as PREVIOUS,FLAGS,CPU_ENV,read,write,sha,item,verify,now
OUT=ROOT/'runs/guard_followup_2026-11-28'
PARTS=('conditional_validation','mixed_validation')


def prepare():
    if OUT.exists():raise FileExistsError('Preserve existing followup run')
    prior=read(PREVIOUS/'completion_analysis_2026-11-28.json');verify(prior['sources'])
    protected=read(PREVIOUS/'design.json')['protected_files']
    protected.update(read(PREVIOUS/'controller_manifest.json')['files'])
    protected.update(read(PREVIOUS/'resume_2026-11-28/manifest.json')['files']);verify(protected)
    cases={};files={}
    def pin(p):files[str(p.relative_to(ROOT))]=sha(p)
    for seed in (42,43,44):
        for arm in ('backoff','independent','joint'):
            if arm=='backoff':
                feature=PREVIOUS/f'stage2/features/backoff_seed{seed}.json'
                runtime=ROOT/f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}'
            else:
                feature=PREVIOUS/f'stage10/seed{seed}/evaluation/features/{arm}.json'
                runtime=PREVIOUS/f'stage10/seed{seed}/runtime/{arm}'
            cases[f'{arm}_seed{seed}']=dict(seed=seed,arm=arm,features=item(feature),runtime=str(runtime.relative_to(ROOT)))
            pin(feature);index=runtime/'serving_index.json';pin(index)
            for v in (read(index)['pools'],*read(index)['references'].values(),read(index)['summary']):
                assert sha(ROOT/v['path'])==v['sha256'];files[v['path']]=v['sha256']
    cpath=ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json';c=read(cpath)
    for p in (cpath,PREVIOUS/'stage2/labels.json',PREVIOUS/'stage3/policy.json',PREVIOUS/'stage1/report.json',ROOT/c['archive_path']):pin(p)
    for spec in read(PREVIOUS/'stage1/report.json')['suites'].values():pin(ROOT/spec['path'])
    grids=dict(fine='runs/team_research_2026-11-26/grids/fine',medium='runs/team_research_2026-11-26/grids/medium',
               workload='runs/guard_automation_2026-11-27/stage7/candidates/medium_16')
    for p in grids.values():
        for name in ('metadata.json','cells.npz'):pin(ROOT/p/name)
    for name in ('scripts/run_guard_followup.py','scripts/guard_followup_math.py','scripts/guard_browser_check.py','tests/test_guard_followup.py',
                 'app/conditional_guard.py','app/grid_synopsis.py','app/refined_guard.py','scripts/serve_final_demo.py','scripts/start_final_demo.py',
                 'app/final_demo_service.py','app/final_demo_assets/index.html','app/final_demo_assets/demo.js','app/final_demo_assets/demo.css',
                 'docs/results/final_demo_2026-11-26.json'):pin(ROOT/name)
    bundle=ROOT/'artifacts/serving/final_demo_v1'
    pin(bundle/'manifest.json')
    for name,v in read(bundle/'manifest.json')['files'].items():
        assert sha(bundle/name)==v['sha256'];pin(bundle/name)
    OUT.mkdir(parents=True)
    m=dict(cases=cases,grids=grids,files=files,protected_files=protected,contract=c,
        parts=PARTS,stage_order=[1,2,3,4],risk_scores=['g2','interval_width','postrepair_logit','support'],
        ranking=dict(bootstrap_query_clusters=500,seed=2026112801,inclusive_score_ties=True,
            coverage_budgets=[.10,.25,.50,1.],oracle='Hindsight zero-error selection is a diagnostic ceiling, never a deployable policy'),
        tolerances=[.10,.25,.50],tolerance_scope='Fresh summary answer/abstain decisions; original absolute floors retained; no model calibration transported to changed tolerances',
        tail_diagnostics=dict(percentages=[.001,.01,.05],worst_tuning_sum_queries=20,rare_pair_count_max=20,
            scope='Tail contribution decomposition, not a new clipped generator; query choice uses tuning labels only'),
        gpu_training_registered=False,exploratory=True,**FLAGS)
    write(OUT/'manifest.json',m,True);write(OUT/'state.json',dict(state='running',phase='prepared',**FLAGS))
    return m


def suites():
    return {name:read(ROOT/spec['path'])['queries'] for name,spec in read(PREVIOUS/'stage1/report.json')['suites'].items()}


def load_features(m):return {case:read(ROOT/v['features']['path']) for case,v in m['cases'].items()}


def serious(p,t,fn,c,relative=.5):
    floor=c['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES']
    return abs(p-t)>max(relative*abs(t),floor)


def stage1(m):
    import numpy as np
    from app.refined_guard import project
    from app.conditional_guard import score
    from scripts.guard_followup_math import auc_interval,risk_curve,curve_at_budgets
    labels=read(PREVIOUS/'stage2/labels.json');policy=read(PREVIOUS/'stage3/policy.json');c=m['contract'];result={}
    for case,rows in load_features(m).items():
        result[case]={}
        for part in PARTS:
            full=[r for r in rows if r['query']['partition']==part]
            gaps=[r for r in full if r['summary']['estimate'] is None]
            summary_answered=len(full)-len(gaps);by_fn={}
            for fn in ('count','sum'):
                chosen=[r for r in gaps if r['query']['aggregate']['function']==fn]
                raw=[serious(r['model_estimate'],labels[r['query']['id']],fn,c) for r in chosen]
                errors=[serious(project(r['model_estimate'],r['summary']['interval']),labels[r['query']['id']],fn,c) for r in chosen]
                assert all(not e or r for e,r in zip(errors,raw))
                groups=[r['query']['cluster'] for r in chosen];methods={}
                for method in m['risk_scores']:
                    scores=[-math.log1p(r['signals']['support']) if method=='support' else score(r,c,method,policy['models'][fn]) for r in chosen]
                    curve=risk_curve(scores,errors)
                    methods[method]=dict(**auc_interval(scores,errors,groups,repeats=500),curve=curve,
                        at_coverage=curve_at_budgets(curve),direction='Lower risk score accepted first; direction frozen, not reversed after validation')
                selected=[i for i,r in enumerate(chosen) if r['g2_decision']=='ANSWER']
                by_fn[fn]=dict(gap_queries=len(chosen),raw_acceptable=len(raw)-sum(raw),projected_acceptable=len(errors)-sum(errors),
                    current_frozen_g2=dict(answered=len(selected),serious_errors=sum(errors[i] for i in selected)),
                    scores=methods)
            good=sum(v['projected_acceptable'] for v in by_fn.values())
            result[case][part]=dict(queries=len(full),summary_answered=summary_answered,gap_queries=len(gaps),
                hindsight_acceptable_additions=good,hindsight_zero_error_combined_coverage=(summary_answered+good)/len(full),
                model_gate_activated=False,aggregates=by_fn)
        print('Ranking diagnostics completed:',case,flush=True)
    write(OUT/'stage1/report.json',dict(state='completed',cases=result,
        scope='Stored validation diagnostic; oracle ceiling uses labels offline. Ranking AUC and risk curves are not calibrated safety guarantees.',
        bootstrap='Within each model and aggregate, resample complete predicate clusters; no pooled independent-model claim',**FLAGS),True)


def interval_worker():
    from scripts.guard_automation_worker import ROOT as UNUSED
    from scripts.guard_refinement_worker import boundary
    attempts=boundary()
    from app.grid_synopsis import GridSynopsis
    payload=json.load(sys.stdin);rows={}
    for name,path in payload['grids'].items():
        grid=GridSynopsis(ROOT/path);rows[name]={}
        for relative in payload['tolerances']:
            c=copy.deepcopy(payload['contract']);c['serious_error']['tau_rel']=relative
            rows[name][str(relative)]=[grid.ask(q,c) for q in payload['queries']]
    assert not attempts
    print(json.dumps(dict(rows=rows,forbidden_attempts=attempts,offline_imports=[v for v in ('guardtel.oracle','guardtel.offline') if v in sys.modules]),allow_nan=False))


def stage2(m):
    import numpy as np
    groups=suites();qs=[q for name in PARTS for q in groups[name]]
    payload=dict(grids=m['grids'],tolerances=m['tolerances'],contract=m['contract'],queries=qs)
    process=subprocess.run([sys.executable,'-B',__file__,'--interval-worker'],cwd=ROOT,env=CPU_ENV,input=json.dumps(payload),capture_output=True,text=True,check=True)
    data=json.loads(process.stdout);assert not data['forbidden_attempts'] and not data['offline_imports']
    write(OUT/'stage2/predictions.json',data,True)
    write(OUT/'stage2/commitment.json',dict(predictions=item(OUT/'stage2/predictions.json'),before_scoring=True,**FLAGS),True)
    labels=read(PREVIOUS/'stage2/labels.json');c=m['contract'];result={}
    for grid,policies in data['rows'].items():
        result[grid]={};previous={}
        for relative,rows in policies.items():
            result[grid][relative]={}
            for part in PARTS:
                chosen=[r for r in rows if r['query']['partition']==part];answers=[r for r in chosen if r['estimate'] is not None]
                bad=sum(serious(r['estimate'],labels[r['query']['id']],r['query']['aggregate']['function'],c,float(relative)) for r in answers)
                assert bad==0
                for r in chosen:assert r['interval'][0]<=labels[r['query']['id']]<=r['interval'][1]
                ids={r['query']['id'] for r in answers};assert previous.get(part,set())<=ids;previous[part]=ids
                detail={}
                for fn in ('count','sum'):
                    selected=[r for r in answers if r['query']['aggregate']['function']==fn]
                    errors=[abs(r['estimate']-labels[r['query']['id']]) for r in selected]
                    detail[fn]=dict(answered=len(selected),mae=float(np.mean(errors)) if errors else None,
                        p95_absolute_error=float(np.quantile(errors,.95)) if errors else None,
                        exact_answers=sum(r['estimate']==labels[r['query']['id']] for r in selected))
                result[grid][relative][part]=dict(queries=len(chosen),answered=len(answers),coverage=len(answers)/len(chosen),
                    serious_errors=bad,risk=bad/len(answers) if answers else None,aggregates=detail)
    write(OUT/'stage2/report.json',dict(state='completed',policies=result,
        scope=m['tolerance_scope'],serving_read_boundary_passed=True,primary_contract_modified=False,**FLAGS),True)


def profile_bytes(values):
    import numpy as np
    values=np.asarray(values);n=len(values);total=int(values.sum());order=np.argsort(values,kind='stable')
    return dict(rows=n,total_bytes=total,mean=float(values.mean()),maximum=int(values.max()),
        quantiles={str(q):float(np.quantile(values,q)) for q in (.5,.9,.95,.99,.999,.9999)},
        tail_mass={str(f):dict(rows=max(1,math.ceil(n*f)),byte_fraction=int(values[order[-max(1,math.ceil(n*f)):]].sum())/total if total else 0)
                   for f in (.001,.01,.05)})


def stage3(m):
    import numpy as np
    import pandas as pd
    from guardtel.executor import ColumnarTable
    c=m['contract'];source=ROOT/c['archive_path'];assert sha(source)==c['archive_sha256']
    frame=pd.read_csv(source,usecols=['PROTOCOL','L4_DST_PORT','IN_BYTES']);raw_bytes=frame['IN_BYTES'].to_numpy(dtype=np.int64)
    def keys(p,d):
        p=np.asarray(p,dtype=np.uint64);d=np.asarray(d,dtype=np.uint64)
        if p.max(initial=0)>=2**32 or d.max(initial=0)>=2**32:raise ValueError('Category exceeds pair encoding')
        return (p<<np.uint64(32))|d
    rawkeys=keys(frame['PROTOCOL'],frame['L4_DST_PORT']);known,inverse,frequency=np.unique(rawkeys,return_inverse=True,return_counts=True)
    sums=np.bincount(inverse,weights=raw_bytes);raw_mean=float(raw_bytes.mean());means=sums/frequency
    labels=read(PREVIOUS/'stage2/labels.json');features=load_features(m);result={}
    for case,spec in m['cases'].items():
        index=read(ROOT/spec['runtime']/'serving_index.json');pool=ROOT/index['pools']['path'];assert sha(pool)==index['pools']['sha256']
        with np.load(pool,allow_pickle=False) as bank:arrays={col:bank[col].astype(np.int64) for col in bank.files}
        byte=arrays['IN_BYTES'];n=len(byte);paired=keys(arrays['PROTOCOL'],arrays['L4_DST_PORT']);positions=np.searchsorted(known,paired)
        safe=np.minimum(positions,len(known)-1);supported=(positions<len(known))&(known[safe]==paired)
        marginals=np.isin(arrays['PROTOCOL'],frame['PROTOCOL'].unique())&np.isin(arrays['L4_DST_PORT'],frame['L4_DST_PORT'].unique())
        strata=dict(unsupported_marginal=~marginals,unseen_pair=marginals&~supported,
            rare_pair=supported&(frequency[safe]<=20),common_pair=supported&(frequency[safe]>20))
        assert np.all(sum(v.astype(int) for v in strata.values())==1)
        conditional=np.full(n,raw_mean);conditional[supported]=means[safe[supported]]
        strata_report={name:dict(rows=int(mask.sum()),row_fraction=float(mask.mean()),
            byte_mass_fraction=int(byte[mask].sum())/int(byte.sum()),
            mean_bytes=float(byte[mask].mean()) if mask.any() else None,
            training_conditional_expected_mean=float(conditional[mask].mean()) if mask.any() else None) for name,mask in strata.items()}
        top=np.zeros(n,bool);top[np.argsort(byte,kind='stable')[-math.ceil(n*.01):]]=True
        tuning=[r for r in features[case] if r['query']['partition']=='tuning' and r['query']['aggregate']['function']=='sum']
        worst=sorted(tuning,key=lambda r:(-abs(r['model_estimate']-labels[r['query']['id']]),r['query']['id']))[:20]
        table=ColumnarTable(arrays);details=[]
        for r in worst:
            q=r['query'];mask=table.mask(q);scale=c['archive_rows']/n;estimate=int(byte[mask].sum())*scale
            assert math.isclose(estimate,r['model_estimate'],rel_tol=1e-12,abs_tol=1e-5)
            contribution=int(byte[mask&top].sum())*scale;truth=labels[q['id']]
            details.append(dict(query_id=q['id'],estimate=estimate,truth=truth,top_one_percent_contribution=contribution,
                contribution_fraction=contribution/estimate if estimate else 0,error=abs(estimate-truth),
                error_omitting_contribution=abs(estimate-contribution-truth)))
        reference_mean=float(conditional.mean());mean=float(byte.mean())
        result[case]=dict(profile=profile_bytes(byte),mean_ratio_to_training=mean/raw_mean,strata=strata_report,
            bias_decomposition=dict(total_mean_bias=mean-raw_mean,context_composition=reference_mean-raw_mean,
                conditional_byte_excess=mean-reference_mean,unknown_pair_reference='Training global mean; descriptive fallback, not causal identification'),
            worst_tuning_sum_queries=details,training_input_used_online=False)
        print('Tail/context diagnostics completed:',case,flush=True)
    write(OUT/'stage3/report.json',dict(state='completed',training=profile_bytes(raw_bytes),cases=result,
        scope='Descriptive decomposition and tuning-only worst-query attribution; omitted tail contribution is not a valid replacement generator.',
        gpu_decision='No new GPU job registered: attribution alone does not identify a validated fix that beats existing backoff.',**FLAGS),True)


def main():
    m=prepare()
    def state(phase,**extra):
        value=dict(state='running',phase=phase,pid=os.getpid(),updated_at=now(),**FLAGS);value.update(extra)
        write(OUT/'state.json',value)
    try:
        for stage,work in ((1,stage1),(2,stage2),(3,stage3)):
            state(f'stage{stage}');verify(m['files']);verify(m['protected_files']);work(m)
            verify(m['files']);verify(m['protected_files'])
        state('cpu1_3_completed_browser_pending',completed=[1,2,3])
    except BaseException as error:
        state('failed',state='failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--interval-worker',action='store_true');a=p.parse_args()
    interval_worker() if a.interval_worker else main()
