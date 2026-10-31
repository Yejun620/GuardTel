"""Bounded CPU domain/accounting comparison followed by four sequential GPU jobs."""
from datetime import datetime
from zoneinfo import ZoneInfo
import argparse
import copy
import fcntl
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
SESSION='cse310-prvtel-v2-plan'
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'


def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def event(s):print(f'[{datetime.now(ZoneInfo("Asia/Seoul")):%Y-%m-%d %H:%M:%S}] [{SESSION}] {s}',flush=True)
def write(p,data):
    p=Path(p);temp=p.with_suffix(p.suffix+'.tmp');temp.write_text(json.dumps(data,indent=2)+'\n');temp.replace(p)


def check_frozen(plan):
    for name,value in plan['frozen_files'].items():
        if digest(ROOT/name)!=value:raise RuntimeError('Frozen code/config changed: '+name)
    final=ROOT/'configs/evaluation/query_split_v1/final_queries.json'
    if digest(final)!=plan['final_query_sha256']:raise RuntimeError('Final query archive changed.')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--plan',type=Path,required=True)
    args=parser.parse_args();plan=json.loads(args.plan.read_text());out=ROOT/plan['output']
    lock=out.with_suffix('.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if out.exists():raise RuntimeError('Output exists; refusing duplicate plan or overwrite.')
    check_frozen(plan);out.mkdir();(out/'cpu').mkdir();(out/'gpu').mkdir();(out/'private').mkdir()
    state=dict(state='running',stage='cpu_review',pid=os.getpid(),completed_jobs=[],cpu_results=[],privacy_guarantee_claimed=False)
    def status(**updates):
        state.update(updates,updated_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat());write(out/'status.json',state)
    def gpu_job(label,seed,epochs,case):
        check_frozen(plan)
        name=f'{label}_seed{seed}_e{epochs}';run=out/'gpu'/name;cfg_path=out/f'{name}.json'
        cfg=json.loads((ROOT/'configs/nf_unsw_nb15_v2/pilot_nonprivate.json').read_text())
        cfg.update(name=name,privacy='audited_postprocessing',seed=seed,
                   input=str((case/'preprocess/synthetic.csv').relative_to(ROOT)),
                   privacy_manifest=str((case/'preprocess/manifest.json').relative_to(ROOT)),
                   scope='Internal v2 research variant; raw-oracle tuning is outside any certified DP claim.')
        cfg['training'].update(epochs=epochs,gpu_memory_gib=1.0)
        cfg['generation']['rows']=20000
        write(cfg_path,cfg);status(stage=label,current_run=str(run))
        while True:
            free=int(subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True,timeout=10).strip())
            if free>=2048:break
            event('GPU free memory below 2048 MiB; waiting 1 min');time.sleep(15)
        event(label+' start')
        stop=out/(name+'.monitor-stop')
        monitor=subprocess.Popen(['/usr/bin/python3',str(ROOT/'scripts/monitor_prvtel_gpu.py'),'--out',str(run),'--stop',str(stop)])
        env=dict(os.environ,GUARDTEL_TMUX_SESSION=SESSION,PYTHONHASHSEED=str(seed),PYTHONUNBUFFERED='1',CUDA_VISIBLE_DEVICES='0')
        try:
            with (out/(name+'.log')).open('x') as log:
                result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_prvtel_pilot.py'),
                                       '--config',str(cfg_path),'--out',str(run)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode:
                print((out/(name+'.log')).read_text()[-7000:],flush=True)
                raise RuntimeError(f'{label} failed with exit {result.returncode}')
        finally:stop.touch();monitor.wait(timeout=25)
        report=json.loads((run/'summary.json').read_text())
        progress=json.loads((run/'progress.json').read_text())
        if progress['state']!='completed' or not all(report['checks'].values()) or report['blocked_raw_access_attempts']:
            raise RuntimeError(label+' failed validation')
        if report['seed']!=seed or report['python_hash_seed']!=str(seed) or report['source_sha256']!=digest(case/'preprocess/synthetic.csv'):
            raise RuntimeError('Unexpected training seed or sanitized-input mismatch.')
        # Separate CPU oracle: the training child has no access to these raw files.
        import pandas as pd
        from run_prvtel_preprocess_trial import diagnostics
        raw=pd.read_csv(case/'private/reference.csv');generated=pd.read_csv(run/'synthetic.csv')
        metrics=diagnostics(raw,generated)
        write(out/'private'/(name+'_queries.json'),metrics)
        gpu=json.loads((run/'gpu_monitor_summary.json').read_text())
        record=dict(run=name,label=label,seed=seed,epochs=epochs,rows=report['training_rows'],
                    source_sha256=report['source_sha256'],score=statistics.mean(r['relative_error'] for r in metrics),
                    query_errors={r['query']:r['relative_error'] for r in metrics},
                    elapsed_seconds=report['elapsed_seconds'],sampled_gpu_peak_mib=gpu['peak_process_memory_mib'],
                    checks=report['checks'],privacy_guarantee_claimed=False)
        status(completed_jobs=state['completed_jobs']+[record]);event(label+' done')
        return record
    try:
        status();event('CPU review start')
        results=[]
        for case in plan['cpu_cases']:
            check_frozen(plan);name=case['name'];case_out=out/'cpu'/name
            status(stage='cpu_review',current_cpu_case=name)
            event('CPU '+name+' start')
            with (out/(name+'.cpu.log')).open('x') as log:
                result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_prvtel_preprocess_trial.py'),
                    '--schema',str(ROOT/case['schema']),'--out',str(case_out),'--engine',case['engine']],
                    cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode:
                print((out/(name+'.cpu.log')).read_text()[-7000:],flush=True);raise RuntimeError('CPU trial failed: '+name)
            measured=json.loads((case_out/'result.json').read_text());measured.update(profile=case['profile'],case=name)
            results.append(measured);status(cpu_results=results);event('CPU '+name+' done')
        eligible=[r for r in results if r['engine']=='v2' and r['rows']==20000 and
           r['score']<plan['gpu_admission']['score_below'] and
           r['max_count_relative_error']<plan['gpu_admission']['max_count_error_below'] and
           r['sum_relative_error']<plan['gpu_admission']['sum_error_below']]
        if not eligible:
            write(out/'cpu_comparison.json',dict(results=results,admitted=False))
            raise RuntimeError('No predeclared candidate passed CPU utility gates; GPU jobs held.')
        selected=min(eligible,key=lambda r:r['score']);profile=selected['profile']
        smoke=next(r for r in results if r['profile']==profile and r['rows']==2048)
        selection=dict(profile=profile,main_case=selected['case'],smoke_case=smoke['case'],selection_score=selected['score'],
                       selection_rule=plan['selection_rule'],raw_oracle_tuning_used=True,privacy_guarantee_claimed=False,
                       main_source_sha256=selected['synthetic_sha256'],new_mechanism_runs=len(results),
                       new_analytical_allocations=sum(2 for _ in results),
                       plus_previous_v1_analytical_allocation=2+sum(2 for _ in results),
                       ledger_limitation='Conditional mechanism allocations only; oracle-based selection and historical non-DP artifacts preclude a certified global privacy claim.')
        write(out/'selection.json',selection);write(out/'cpu_comparison.json',dict(results=results,admitted=True,selection=selection))
        status(stage='cpu_completed',selection=selection);event('CPU review done')
        smoke_case=out/'cpu'/smoke['case'];main_case=out/'cpu'/selected['case']
        gpu_job('stage4_smoke',42,2,smoke_case)
        main=[]
        main.append(gpu_job('stage5_main',42,100,main_case))
        main.append(gpu_job('stage6_repeat43',43,100,main_case))
        main.append(gpu_job('stage6_repeat44',44,100,main_case))
        if len({r['source_sha256'] for r in main})!=1:raise RuntimeError('Seed repetitions used different privatized input.')
        comparison=dict(runs=main,mean_error=statistics.mean(r['score'] for r in main),
                        sample_std_error=statistics.stdev(r['score'] for r in main),
                        scope='Five development queries, three training seeds on ONE selected sanitized table; internal research variant; no certified DP or final-query claim.')
        write(out/'comparison.json',comparison)
        lines=['# V2 training seed comparison','','| Seed | Development relative error | Sampled GPU peak |','|---|---:|---:|']
        lines += [f"| {r['seed']} | {r['score']:.2%} | {r['sampled_gpu_peak_mib']} MiB |" for r in main]
        lines += ['',f"Mean {comparison['mean_error']:.2%}; sample SD {comparison['sample_std_error']:.2%}.",'',comparison['scope']]
        (out/'report.md').write_text('\n'.join(lines)+'\n')
        check_frozen(plan);status(state='completed',stage='completed',current_run=None);event('queue completed')
    except BaseException as error:
        status(state='failed',error=f'{type(error).__name__}: {error}');event(state['stage']+' FAILED');raise

if __name__=='__main__':main()
