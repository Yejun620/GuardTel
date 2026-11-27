#!/usr/bin/env python3
"""Four-stage CPU refinement with fresh group splits and one-shot final scoring."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
OUT = ROOT/'runs/guard_refinement_2026-11-27'
DEFINITIONS = ROOT/'configs/integration/guard_refinement_2026-11-27'
ENV = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='',
           OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2')
SEEDS = (42,43,44)
ARMS = ('native','context_backoff')
FLAGS = dict(privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,
             automatic_promotion=False,new_gpu_training_runs=0)


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())


def write(path,value,exclusive=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    body = json.dumps(value,indent=2,allow_nan=False)+'\n'
    if exclusive:
        with path.open('x') as stream:stream.write(body)
    else:
        temporary = path.with_suffix(path.suffix+'.tmp');temporary.write_text(body);temporary.replace(path)


def verify(files):
    for path,expected in files.items():
        if sha(ROOT/path)!=expected:raise ValueError('Frozen file changed: '+path)


def runtime(arm,seed):
    return ROOT/(f'runs/team_seed_stability_2026-11-21/100k/seed{seed}' if arm=='native'
                 else f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}')


def prepare():
    if OUT.exists():raise FileExistsError('Existing refinement run is preserved')
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    from scripts.run_team_research_extension import load_manifest
    previous = load_manifest()
    from scripts.prepare_guard_refinement import prepare as prepare_definitions
    from scripts.run_team_strengthening import verify as verify_previous
    old = read(ROOT/'runs/team_strengthening_2026-11-27/manifest.json')
    verify_previous(old['files']);verify_previous(old['protected_files'])
    definitions = prepare_definitions(DEFINITIONS)
    for spec in definitions['suites'].values():spec['sha256']=sha(ROOT/spec['path'])
    contract = read(ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json')
    names = ['app/refined_guard.py','app/adaptive_synopsis.py','scripts/fit_refinement_gate.py',
             'scripts/build_adaptive_synopsis.py','scripts/build_refinement_assets.py',
             'scripts/prepare_guard_refinement.py','scripts/guard_refinement_worker.py',
             'scripts/run_guard_refinement.py','app/grid_synopsis.py','app/backend_api.py',
             'app/team_scale.py','app/team_hybrid_v2.py','app/summary_tail.py','studio/guard3.py',
             'scripts/build_grid_synopsis.py','scripts/audit_team_query_history.py','scripts/prepare_research_suites.py']
    files = {p:sha(ROOT/p) for p in names}
    files.update({v['path']:v['sha256'] for v in definitions['suites'].values()})
    cases = {}
    for arm in ARMS:
        for seed in SEEDS:
            path = runtime(arm,seed);index = read(path/'serving_index.json')
            files[str((path/'serving_index.json').relative_to(ROOT))]=sha(path/'serving_index.json')
            for spec in [index['pools'],index['summary'],*index['references'].values()]:
                assert sha(ROOT/spec['path'])==spec['sha256'];files[spec['path']]=spec['sha256']
            cases[f'{arm}_seed{seed}']=dict(arm=arm,seed=seed,runtime=str(path.relative_to(ROOT)))
    protected = dict(previous['protected_files'],**old['files'])
    for directory in (ROOT/'runs/team_final_2026-11-22',ROOT/'runs/team_research_2026-11-26/fresh_final'):
        for path in directory.rglob('*.json'):protected[str(path.relative_to(ROOT))]=sha(path)
    design = dict(contract=contract,definitions=definitions,cases=cases,files=files,protected_files=protected,
        budgets={v:previous['grids'][v]['cost']['common_deflate6_bytes'] for v in ('medium','fine')},
        synopsis_families=['public_medium','public_fine','adaptive_medium','adaptive_fine','augmented_medium','augmented_fine'],
        calibration=dict(quantiles=[v/10 for v in range(1,11)],family_size=720,empirical_target=.05,
                         binomial_upper_target=.10,minimum_accepted_groups=32,bonferroni_alpha=.05,
                         limitation='Screening assumes exchangeable groups; structured one-archive workload does not imply deployment guarantees'),
        selection=dict(service_min_family_coverage=.75,model_min_family_coverage=.60,max_dev_risk=.05,
                       min_model_coverage_gain=.01,max_model_bytes=3*1024**2,
                       service_objective='Minimum retained DEFLATE6 bytes meeting development coverage/risk on all three seeds',
                       model_objective='Maximum development acceptable answers; then retained cost; require additional coverage on every seed'),
        comparison_methods=['summary','g2_fallback','projected_g2','veto_g2','calibrated_projection'],
        synopsis_construction='Public cuts plus fixed midpoint/power-of-two cuts; data-adaptive aggregate boxes and cost-matched global-grid control; no query-label inputs',
        projection_and_veto_tests='Point projection cannot increase error within valid bounds; veto rejects only points bad for all possible truths',
        final_protocol='Freeze all sources, inputs, parameters and selections, consume both fresh sets once, seal all predictions before truth',
        final_queries_executed=0,**FLAGS)
    OUT.mkdir(parents=True);write(OUT/'design.json',design,True)
    write(OUT/'state.json',dict(phase='constructing_retained_summaries',final_queries_executed=0,**FLAGS))
    with (OUT/'asset_build.log').open('w') as log:
        p = subprocess.run([sys.executable,'-B','scripts/build_refinement_assets.py','--out',str(OUT)],
                           cwd=ROOT,env=ENV,stdout=log,stderr=subprocess.STDOUT)
    if p.returncode:raise RuntimeError('Asset construction failed; see asset_build.log')
    design['synopses']=read(OUT/'synopses.json')['synopses']
    for spec in design['synopses'].values():
        for name in ('metadata.json','cells.npz'):
            path=ROOT/spec['path']/name;files[str(path.relative_to(ROOT))]=sha(path)
    design['files']=files
    verify(files);verify(protected)
    write(OUT/'manifest.json',design,True);write(OUT/'manifest.sha256.json',dict(sha256=sha(OUT/'manifest.json')),True)
    return design


def suite(spec):
    if sha(ROOT/spec['path'])!=spec['sha256']:raise ValueError('Definition changed')
    return read(ROOT/spec['path'])['queries']


def invoke(m,key,queries,parameters=None):
    payload = dict(runtime=m['cases'][key]['runtime'],case=key,queries=queries,synopses=m['synopses'])
    if parameters:payload['parameters']=parameters
    p = subprocess.run([sys.executable,'-B','scripts/guard_refinement_worker.py'],cwd=ROOT,env=ENV,
                       input=json.dumps(payload),capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-5000:])
    result = json.loads(p.stdout)
    if result['forbidden_attempts'] or result['offline_modules_imported']:raise AssertionError('Boundary failed')
    return result['rows']


def predict(m,queries,directory,parameters=None):
    result,pins = {},{}
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {pool.submit(invoke,m,key,queries,parameters):key for key in m['cases']}
        for future in as_completed(jobs):
            key = jobs[future];result[key]=future.result()
            target=directory/(key+'.json');write(target,result[key],True)
            pins[str(target.relative_to(ROOT))]=sha(target)
            print('Serving complete:',key,'queries:',len(result[key]),flush=True)
    write(directory/'commitment.json',dict(files=pins,all_predictions_sealed_before_truth=True),True)
    return result


def truth(m,queries,directory):
    from guardtel.executor import ColumnarTable
    contract=m['contract'];path=ROOT/contract['archive_path']
    if sha(path)!=contract['archive_sha256']:raise ValueError('Offline archive changed')
    table=ColumnarTable.from_csv(path)
    labels={q['id']:table.execute(q,table.rows)['estimate'] for q in queries}
    write(directory/'offline_truth.json',labels,True)
    return labels


def bad(point,query,labels,contract):
    key='count' if query['aggregate']['function']=='count' else 'sum:IN_BYTES'
    t=labels[query['id']]
    return abs(point-t)>max(contract['serious_error']['tau_rel']*abs(t),contract['serious_error']['tau_abs'][key])


def measure(points,queries,labels,contract):
    errors=[bad(p,q,labels,contract) for p,q in zip(points,queries) if p is not None]
    return dict(queries=len(queries),answered=len(errors),serious_errors=sum(errors),
                acceptable_answers=len(errors)-sum(errors),coverage=len(errors)/len(queries),
                acceptable_answer_rate=(len(errors)-sum(errors))/len(queries),risk=sum(errors)/len(errors) if errors else None)


def metric_report(m,rows,suites,labels):
    from app.refined_guard import METHODS
    report = dict(suites={},interval_invariants=dict(projected_error_increases=0,veto_removes_acceptable=0,invalid_bounds=0),**FLAGS)
    for name,queries in suites.items():
        wanted={q['id'] for q in queries};cases={}
        for case,records in rows.items():
            chosen=[r for r in records if r['query']['id'] in wanted]
            assert [r['query']['id'] for r in chosen]==[q['id'] for q in queries]
            policies={}
            for synopsis in m['synopses']:
                for method in METHODS:
                    points=[r['decisions'][synopsis][method] for r in chosen]
                    metrics=measure(points,queries,labels,m['contract'])
                    metrics['families']={family:measure([p for p,q in zip(points,queries) if q['family']==family],
                        [q for q in queries if q['family']==family],labels,m['contract']) for family in sorted({q['family'] for q in queries})}
                    policies[synopsis+'/'+method]=metrics
                for r in chosen:
                    s=r['summaries'][synopsis];t=labels[r['query']['id']]
                    assert s['interval'][0]<=t<=s['interval'][1],(case,synopsis,r['query']['id'])
                    d=r['decisions'][synopsis]
                    if d['g2_fallback'] is not None:
                        assert d['projected_g2'] is not None
                        assert abs(d['projected_g2']-t)<=abs(d['g2_fallback']-t)
                        if d['veto_g2'] is None:assert bad(d['g2_fallback'],r['query'],labels,m['contract'])
                    else:assert d['projected_g2'] is None
            policies['legacy_hybrid']=measure([r['legacy_hybrid_estimate'] for r in chosen],queries,labels,m['contract'])
            policies['model_answer_all']=measure([r['model_estimate'] for r in chosen],queries,labels,m['contract'])
            cases[case]=policies
        report['suites'][name]=dict(queries=len(queries),cases=cases)
    return report


def calibrate(m,features,development,calibration,labels):
    import numpy as np
    from app.refined_guard import project
    from scripts.fit_refinement_gate import fit
    dev_ids={q['id'] for q in development};cal_ids={q['id'] for q in calibration}
    grids,cutoffs,diagnostics={},{},{}
    for case,rows in features.items():
        grids[case],cutoffs[case],diagnostics[case]={},{},{}
        for synopsis in m['synopses']:
            grids[case][synopsis],cutoffs[case][synopsis],diagnostics[case][synopsis]={},{},{}
            for function in ('count','sum'):
                eligible=lambda r:r['query']['aggregate']['function']==function and r['summaries'][synopsis]['estimate'] is None
                dev=[r['g2_score'] for r in rows if r['query']['id'] in dev_ids and eligible(r)]
                candidates=sorted(set(float(v) for v in np.quantile(dev,m['calibration']['quantiles'],method='inverted_cdf'))) if dev else []
                grids[case][synopsis][function]=candidates
    # The cutoff family uses development signals only and is saved before calibration fitting.
    write(OUT/'cutoff_candidates.json',grids,True)
    for case,rows in features.items():
        for synopsis in m['synopses']:
            for function in ('count','sum'):
                cal=[r for r in rows if r['query']['id'] in cal_ids and r['query']['aggregate']['function']==function
                     and r['summaries'][synopsis]['estimate'] is None]
                assert len({r['query']['group'] for r in cal})==len(cal)
                errors=[bad(project(r['model_estimate'],r['summaries'][synopsis]['interval']),r['query'],labels,m['contract']) for r in cal]
                fitted=fit([r['g2_score'] for r in cal],errors,grids[case][synopsis][function],m['calibration']['family_size'])
                diagnostics[case][synopsis][function]=fitted
                cutoffs[case][synopsis][function]=fitted['threshold']
    write(OUT/'calibration_analysis.json',diagnostics,True)
    write(OUT/'gate_parameters.json',dict(version='refinement-gate-v1',cutoffs=cutoffs,
          target=.10,empirical_target=.05,confidence_qualification=m['calibration']['limitation'],**FLAGS),True)
    return cutoffs


def apply_parameters(m,features,cutoffs):
    from app.refined_guard import decisions
    for case,rows in features.items():
        for r in rows:
            r['decisions']={s:decisions(r,v,m['contract'],cutoffs[case][s][r['query']['aggregate']['function']])
                            for s,v in r['summaries'].items()}


def retained_cost(m,case,synopsis):
    index_path=ROOT/m['cases'][case]['runtime']/'serving_index.json';index=read(index_path)
    paths=[index_path,OUT/'gate_parameters.json',ROOT/m['synopses'][synopsis]['path']/'cells.npz',
           ROOT/m['synopses'][synopsis]['path']/'metadata.json']
    paths += [ROOT/v['path'] for v in [index['pools'],index['summary'],*index['references'].values()]]
    paths=sorted(set(paths));target=OUT/'costs'/(case+'_'+synopsis+'.zip')
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for i,path in enumerate(paths):
            entry=zipfile.ZipInfo(f'{i:02d}/{path.name}',date_time=(1980,1,1,0,0,0))
            archive.writestr(entry,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return dict(raw_bytes=sum(p.stat().st_size for p in paths),common_deflate6_bytes=target.stat().st_size,
                files=[str(p.relative_to(ROOT)) for p in paths])


def select(m,report,costs):
    cases=report['suites']['development']['cases'];rule=m['selection']
    services,extensions=[],[]
    for synopsis,spec in m['synopses'].items():
        metrics=[cases[f'native_seed{s}'][synopsis+'/summary'] for s in SEEDS]
        if all(v['risk'] is not None and v['risk']<=rule['max_dev_risk'] and
               all(f['coverage']>=rule['service_min_family_coverage'] for f in v['families'].values()) for v in metrics):
            services.append(dict(kind='summary',synopsis=synopsis,cost=spec['cost']['common_deflate6_bytes'],
                                 acceptable_rate=metrics[0]['acceptable_answer_rate']))
        for arm in ARMS:
            group=[cases[f'{arm}_seed{s}'][synopsis+'/calibrated_projection'] for s in SEEDS]
            base=[cases[f'{arm}_seed{s}'][synopsis+'/summary'] for s in SEEDS]
            ledger=[costs[f'{arm}_seed{s}'][synopsis]['common_deflate6_bytes'] for s in SEEDS]
            if all(v['risk'] is not None and v['risk']<=rule['max_dev_risk'] and
                   all(f['coverage']>=rule['model_min_family_coverage'] for f in v['families'].values()) and
                   v['coverage']-b['coverage']>=rule['min_model_coverage_gain'] and cost<=rule['max_model_bytes']
                   for v,b,cost in zip(group,base,ledger)):
                extensions.append(dict(kind='model_extension',arm=arm,synopsis=synopsis,
                    acceptable_rate=sum(v['acceptable_answer_rate'] for v in group)/3,cost=sum(ledger)/3))
    primary=min(services,key=lambda v:(v['cost'],-v['acceptable_rate'],v['synopsis'])) if services else None
    extension=min(extensions,key=lambda v:(-v['acceptable_rate'],v['cost'],v['arm'],v['synopsis'])) if extensions else None
    return dict(primary_service=primary,primary_model_extension=extension,
                eligible_services=services,eligible_extensions=extensions,selection_uses_final=False,**FLAGS)


def consume_final(m,selection):
    directory=OUT/'final'
    if directory.exists():raise FileExistsError('Fresh final already exists; never rerun')
    verify(m['files']);verify(m['protected_files'])
    directory.mkdir()
    frozen=dict(manifest_sha256=sha(OUT/'manifest.json'),selection_sha256=sha(OUT/'selection.json'),
                parameters_sha256=sha(OUT/'gate_parameters.json'),files=m['files'],final_suites=m['definitions']['suites'])
    write(directory/'freeze.json',frozen,True)
    write(directory/'consumed.json',dict(freeze_sha256=sha(directory/'freeze.json')),True)
    specifications=m['definitions']['suites']
    suites={name:suite(specifications[name]) for name in ('reserved_public','reserved_midpoint')}
    queries=[q for rows in suites.values() for q in rows]
    parameters=dict(path=str((OUT/'gate_parameters.json').relative_to(ROOT)),sha256=sha(OUT/'gate_parameters.json'))
    rows=predict(m,queries,directory/'predictions',parameters)
    labels=truth(m,queries,directory)
    report=metric_report(m,rows,suites,labels);report['final_unique_queries']=len(queries)
    report['selected_before_scoring']=selection
    write(directory/'report.json',report,True)
    return report


def main():
    started=time.perf_counter()
    if OUT.exists():raise FileExistsError('Preserve completed or partial refinement runs')
    print('Preparing group-disjoint workloads and retained summaries',flush=True)
    try:
        m=prepare()
    except BaseException as error:
        if OUT.exists():write(OUT/'state.json',dict(phase='failed',error=f'{type(error).__name__}: {error}',**FLAGS))
        raise
    def state(phase,**extra):
        write(OUT/'state.json',dict(phase=phase,elapsed_seconds=time.perf_counter()-started,**FLAGS,**extra))
        print(phase,extra,flush=True)
    try:
        state('development_and_calibration_serving')
        specifications=m['definitions']['suites']
        development,calibration=suite(specifications['development']),suite(specifications['calibration'])
        features=predict(m,development+calibration,OUT/'development/features')
        labels=truth(m,development+calibration,OUT/'development')
        state('gate_calibration')
        cutoffs=calibrate(m,features,development,calibration,labels)
        apply_parameters(m,features,cutoffs)
        report=metric_report(m,features,dict(development=development,calibration=calibration),labels)
        write(OUT/'development/report.json',report,True)
        costs={case:{s:retained_cost(m,case,s) for s in m['synopses']} for case in m['cases']}
        write(OUT/'retained_costs.json',costs,True)
        selection=select(m,report,costs);write(OUT/'selection.json',selection,True)
        verify(m['files']);verify(m['protected_files'])
        state('frozen_final_serving',selected_service=selection['primary_service'],selected_model=selection['primary_model_extension'])
        final=consume_final(m,selection)
        verify(m['files']);verify(m['protected_files'])
        state('completed',final_queries_executed=final['final_unique_queries'],development_queries=len(development),
              calibration_queries=len(calibration),case_query_executions=6*(len(development)+len(calibration)+final['final_unique_queries']))
    except BaseException as error:
        state('failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':main()
