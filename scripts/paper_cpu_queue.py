#!/usr/bin/env python3
"""Durable CPU1-5 -> wait for GPU6 -> CPU7-9, with immutable checkpoints."""
import argparse
import fcntl
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import (OUT,DEFS,PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,
                                SEEDS,read,write,sha,verify,now,protected_snapshot)


def child(label,args,timeout=28800):
    log=OUT/'logs'/f'{label}.log';log.parent.mkdir(parents=True,exist_ok=True)
    with log.open('a') as stream:
        stream.write('\nSTART '+now()+'\n');stream.flush()
        result=subprocess.run(args,cwd=ROOT,env=CPU_ENV,stdout=stream,stderr=subprocess.STDOUT,timeout=timeout)
    if result.returncode:raise RuntimeError(f'{label} failed ({result.returncode}); see {log}')


def unit_preflight():
    import numpy as np
    import pandas as pd
    from app.paper_stats import Table,COLUMNS,features,serious
    from scripts.paper_upstream import evaluator,count_sketch,positional_count_sketch
    # No reserved workloads or raw labels. Check the adapted query semantics
    # and unchanged upstream code on a tiny deterministic toy fixture.
    array=np.arange(1,801,dtype=np.int64).reshape(100,8)%79
    frame=pd.DataFrame(array,columns=COLUMNS)
    up=evaluator();ks=up.calculate_ks_test(frame,frame)
    if not np.allclose(ks.to_numpy(),0):raise AssertionError('Upstream identity KS failed')
    cross=up.calculate_cross_dim_metrics(frame,frame)
    if not np.allclose(cross.to_numpy(),0):raise AssertionError('Upstream identity cross-dimensional metrics failed')
    q=dict(id='toy',group='toy',family='count',predicates=[dict(column='PROTOCOL',operator='ge',value=10)])
    point,support=Table(array,100).evaluate(q)
    if point!=sum(int(r[2])>=10 for r in array):raise AssertionError('Count adapter failed')
    f=features(q,point,support,[point,point],[point,point])
    if f['disagreement']!=0 or serious(q,point,point):raise AssertionError('Protection semantics failed')
    CS=positional_count_sketch();cs=CS(2000,7,rho=None);cs.batch_update(pd.Series([1,1,1,2,2,3]))
    if not np.array_equal(cs.batch_query(pd.Series([1,2,3])),[3,2,1]):raise AssertionError('Upstream sketch fixture failed')
    original=count_sketch()(2000,7,rho=None);original.batch_update(pd.Series([1,1,1,2,2,3]))
    return dict(status='completed',toy_queries_only=True,upstream_metric_identity=True,sketch_fixture=True,
        positional_update_variant=[float(x) for x in cs.batch_query(pd.Series([1,2,3]))],
        unchanged_upstream=[float(x) for x in original.batch_query(pd.Series([1,2,3]))],
        upstream_defect='pd.Series alignment by bucket labels; source preserved, repaired variant separately labeled',**FLAGS)


def preflight_protection():
    import numpy as np
    from app.paper_stats import Table,COLUMNS,features,hybrid,serious,cutoff
    array=np.arange(1,801,dtype=np.int64).reshape(100,8)%79
    table=Table(array,100)
    results=[]
    for threshold in (3,13,33,63):
        q=dict(id=str(threshold),group=str(threshold),family='count',
               predicates=[dict(column='PROTOCOL',operator='ge',value=threshold)])
        point,support=table.evaluate(q)
        f=features(q,point,support,[point,point],[point,point])
        decision,_=hybrid(point,True,None,q)
        if decision!=point or serious(q,decision,point):raise AssertionError('OFF/ON underlying estimate changed')
        results.append(dict(id=q['id'],point=point,**f))
    return dict(status='completed',same_sample_off_on=True,preflight='Toy-only; new real evaluation waits for all five checkpoints',**FLAGS)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');parser.add_argument('--status',action='store_true')
    args=parser.parse_args()
    if args.status:
        for name in ('cpu_state.json','gpu_state.json'):
            if (OUT/name).exists():print(name,read(OUT/name))
        return
    if not args.run:parser.error('--run or --status required')
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'cpu_queue.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    state=dict(state='running',controller_pid=os.getpid(),completed_stages=[],started_utc=now(),**FLAGS)
    def status(stage,label):
        state.update(stage=stage,detail=label,updated_utc=now());write(OUT/'cpu_state.json',state)
        print(now(),stage,label,flush=True)
    def done(stage,result):
        write(OUT/f'stage{stage}/completed.json',result)
        state['completed_stages'].append(stage);write(OUT/'cpu_state.json',state)
    try:
        if (OUT/'failure.json').exists():raise RuntimeError('Prior failure preserved; explicit audited repair required')
        status(1,'Freeze new benchmark, source pins and original protection inventory')
        from scripts.paper_protocol import freeze
        p=freeze();state['completed_stages'].append(1)
        # Pin all execution code before any labels, including the final grader.
        files=[Path(__file__),ROOT/'scripts/paper_common.py',ROOT/'scripts/paper_baselines.py',
               ROOT/'scripts/paper_serving_worker.py',ROOT/'scripts/paper_retained_worker.py',
               ROOT/'scripts/paper_evaluate.py',ROOT/'scripts/paper_gpu_queue.py',
               ROOT/'tests/test_app_paper.py']
        control_path=DEFS/'execution_manifest.json'
        if control_path.exists():control=read(control_path)
        else:
            control=dict(files={str(f.relative_to(ROOT)):sha(f) for f in files},protocol_sha256=sha(DEFS/'protocol.json'))
            write(control_path,control,exclusive=True)
        verify(control['files']);verify(p['pinned_inputs']);verify(p['protected_files'])
        for stage,label,task in ((2,'Official evaluator adapter + toy identity checks',unit_preflight),
                                 (3,'Same-sample OFF/ON and simple-Gate preflight',preflight_protection)):
            status(stage,label)
            if not (OUT/f'stage{stage}/completed.json').exists():done(stage,task())
            else:state['completed_stages'].append(stage)
        status(4,'Build non-private official CountSketch and public-grid summary offline')
        if not (OUT/'stage4/completed.json').exists():
            from scripts.paper_baselines import source,sketches
            from scripts.build_grid_synopsis import build,public_cuts
            frame=source(p);sk=sketches(frame,OUT/'sketch')
            summary=build(frame,public_cuts('medium'),OUT/'summary',p['archive']['sha256'])
            done(4,dict(status='completed',sketch=sk,summary_cells=summary['observed_cells'],**FLAGS))
        else:state['completed_stages'].append(4)
        status(5,'Probe then fit SDV GaussianCopula and prepare five fixed sample banks')
        if not (OUT/'stage5/completed.json').exists():
            if not (OUT/'copula_probe/completed.json').exists():
                child('copula_probe',[BASELINE_PYTHON,'-B','scripts/paper_baselines.py','--copula','--probe'],3600)
            probe=read(OUT/'copula_probe/completed.json')
            write(OUT/'stage5/resource_probe.json',probe)
            if not (OUT/'copula/completed.json').exists():
                child('copula_full',[BASELINE_PYTHON,'-B','scripts/paper_baselines.py','--copula'],28800)
            full=read(OUT/'copula/completed.json')
            if full['versions']['sdv']!=p['copula']['version']:raise ValueError('Unexpected SDV version')
            verify(control['files']);verify(p['protected_files'])
            done(5,dict(status='completed',copula=full,probe_peak_rss_mib=probe['peak_rss_mib'],**FLAGS))
        else:state['completed_stages'].append(5)
        status(6,'Waiting for fresh native seeds48/49 GPU queue (shared TITAN, <1GiB each)')
        state['state']='waiting_gpu';write(OUT/'cpu_state.json',state)
        while not (OUT/'stage6/completed.json').exists():
            if (OUT/'failure.json').exists():raise RuntimeError('Dependent GPU queue failed')
            if (OUT/'gpu_state.json').exists() and read(OUT/'gpu_state.json')['state']=='failed':
                raise RuntimeError('GPU controller failed')
            time.sleep(10)
        state['completed_stages'].append(6);state['state']='running'
        verify(control['files']);verify(p['pinned_inputs']);verify(p['protected_files'])
        status(7,'Generate equal-size CPU sample banks from all five native checkpoints')
        if not (OUT/'stage7/completed.json').exists():
            for seed in SEEDS:
                child(f'native_seed{seed}',[PYTHON,'-B','scripts/paper_retained_worker.py','--seed',str(seed)])
            retained=[]
            retained += [OUT/f'retained/seed{s}/bank.npz' for s in SEEDS]
            retained += [OUT/f'copula/seed{s}.npz' for s in SEEDS]
            retained += [OUT/'sketch/sketches.npz',OUT/'sketch/metadata.json',OUT/'summary/metadata.json',OUT/'summary/cells.npz']
            done(7,dict(status='completed',rows_per_bank=100000,native_seeds=SEEDS,
                 retained_files={str(f.relative_to(ROOT)):sha(f) for f in retained},
                 retained_bytes=sum(f.stat().st_size for f in retained),**FLAGS))
        else:state['completed_stages'].append(7)
        status(8,'Seal retained-only predictions; then score new queries + official fidelity')
        if not (OUT/'stage8/completed.json').exists():
            if not (OUT/'serving/seal.json').exists():
                child('serving',[PYTHON,'-B','scripts/paper_serving_worker.py'])
            if not (OUT/'evaluation/graded.json').exists():
                child('new_query_score',[PYTHON,'-B','scripts/paper_evaluate.py','score'])
            if not (OUT/'evaluation/official_fidelity.json').exists():
                child('official_fidelity',[PYTHON,'-B','scripts/paper_evaluate.py','fidelity'])
            done(8,dict(status='completed',predictions_sha256=sha(OUT/'serving/predictions.json'),
                graded_sha256=sha(OUT/'evaluation/graded.json'),metrics_sha256=sha(OUT/'evaluation/metrics.json'),
                official_fidelity_sha256=sha(OUT/'evaluation/official_fidelity.json'),**FLAGS))
        else:state['completed_stages'].append(8)
        status(9,'Error-threshold sensitivity, matched coverage, paired cluster bootstrap and independent checks')
        if not (OUT/'stage9/completed.json').exists():
            if not (OUT/'statistics/results.json').exists():
                child('statistics',[PYTHON,'-B','scripts/paper_evaluate.py','statistics'])
            result=read(OUT/'statistics/results.json')
            verify(control['files']);verify(p['pinned_inputs']);verify(p['protected_files'])
            done(9,dict(status='completed',independent_checks=result['independent_label_checks'],
                statistics_sha256=sha(OUT/'statistics/results.json'),
                protected_existing_files_verified=len(p['protected_files']),
                previously_missing_files_preserved=p['previously_missing_files'],**FLAGS))
        else:state['completed_stages'].append(9)
        state.update(state='completed',finished_utc=now(),elapsed_seconds=None)
        write(OUT/'cpu_state.json',state);print('ALL PAPER EXPERIMENT STAGES COMPLETED',flush=True)
    except Exception as exc:
        state.update(state='failed',error=repr(exc),updated_utc=now())
        write(OUT/'cpu_state.json',state);write(OUT/'failure.json',dict(queue='cpu',**state))
        raise


if __name__=='__main__':main()
