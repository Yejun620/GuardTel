"""Native-core reference queue after v2, including conditional extra jobs, with explicit native-DP input gates."""
import argparse
from datetime import datetime
from zoneinfo import ZoneInfo
import fcntl
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from native_reference_contract import ROOT,native_input,digest

SESSION='cse310-prvtel-native-reference'
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'


def event(s):print(f'[{datetime.now(ZoneInfo("Asia/Seoul")):%Y-%m-%d %H:%M:%S}] [{SESSION}] {s}',flush=True)
def write(path,data):
    path=Path(path);tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(data,indent=2)+'\n');tmp.replace(path)


def frozen(plan):
    for p,sha in plan['frozen_files'].items():
        if digest(ROOT/p)!=sha:raise RuntimeError('Reference source/config changed: '+p)
    if digest(ROOT/plan['input'])!=plan['input_sha256']:raise RuntimeError('Reference input changed.')
    if digest(ROOT/'configs/evaluation/query_split_v1/final_queries.json')!=plan['final_query_sha256']:
        raise RuntimeError('Frozen final-query archive changed.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--plan',required=True,type=Path)
    args=p.parse_args();plan=json.loads(args.plan.read_text());out=ROOT/plan['output']
    lock=out.with_suffix('.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if out.exists():raise RuntimeError('Reference queue output exists; refusing duplicate queue.')
    out.mkdir();(out/'configs').mkdir();(out/'private').mkdir();state=dict(state='waiting',stage='dependency',completed_jobs=[],current_run=None)
    def status(**updates):
        state.update(updates,updated_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat());write(out/'status.json',state)
    try:
        frozen(plan);status();event('dependency wait start')
        dependency=ROOT/plan['dependency_status']
        while True:
            d=json.loads(dependency.read_text()) if dependency.exists() else {}
            if d.get('state')=='completed':break
            if d.get('state')=='failed':
                status(state='waiting',reason='v2 predecessor failed; reference queue held for diagnosis')
            else:status(state='waiting',reason='waiting for all preceding v2 GPU jobs to finish')
            time.sleep(15)
        event('dependency wait done')
        import pandas as pd
        source=ROOT/plan['input'];raw=pd.read_csv(source)
        if list(raw.columns)!=plan['columns'] or len(raw)!=20000:raise RuntimeError('Reference data schema/size changed.')
        small=out/'smoke_reference.csv'
        raw.sample(n=2048,random_state=42).sort_index().to_csv(small,index=False)
        for job in plan['jobs']:
            frozen(plan);label=job['id'];cfg=json.loads((ROOT/job['config']).read_text())
            if job['mode']=='native_dp_reference':
                status(state='waiting',stage='native_dp_input',current_run=None,waiting_job=label)
                last_reason=None
                while True:
                    frozen(plan)
                    try:
                        native_csv,native_review=native_input(ROOT/job['input_manifest'],cfg['native_input_contract']);break
                    except (ValueError,OSError,KeyError,json.JSONDecodeError) as error:
                        reason=str(error);status(state='waiting',reason=reason)
                        if reason!=last_reason:event('native DP input pending: '+reason);last_reason=reason
                    time.sleep(15)
                for previous in state['completed_jobs']:
                    if previous['mode']=='native_dp_reference' and previous['epsilon']==job['epsilon'] and previous['source_sha256']!=native_review['synthetic_sha256']:
                        raise RuntimeError('Native DP input changed between seed repetitions')
            else:
                if job.get('source_kind')=='full_archive':
                    from prepare_native_full_input import prepare
                    status(state='running',stage='prepare_full_input',current_run=None)
                    event('full archive preparation start')
                    actual=prepare(plan,out/'full_reference.csv')
                    event('full archive preparation done')
                elif job.get('source_kind')=='scale100k':
                    actual=ROOT/plan['scale100k_input']
                    if digest(actual)!=plan['scale100k_sha256']:raise RuntimeError('100k reference input changed.')
                else:actual=small if job['rows']==2048 else source
                cfg.update(input=str(actual.relative_to(ROOT)),input_sha256=digest(actual))
            config=out/'configs'/(label+'.json');write(config,cfg)
            run=out/label;status(state='waiting',stage=label,current_run=str(run),waiting_job=None,reason='waiting for GPU memory')
            while True:
                free=int(subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True,timeout=10).strip())
                if free>=2048:break
                event('GPU free memory below 2048 MiB; waiting 1 min');time.sleep(15)
            status(state='running',reason=None);event(label+' start')
            stop=out/(label+'.monitor-stop')
            monitor=subprocess.Popen(['/usr/bin/python3',str(ROOT/'scripts/monitor_prvtel_gpu.py'),'--out',str(run),'--stop',str(stop)])
            env=dict(os.environ,PYTHONHASHSEED=str(job['seed']),PYTHONUNBUFFERED='1',
                     GUARDTEL_TMUX_SESSION=SESSION,CUDA_VISIBLE_DEVICES='0')
            try:
                with (out/(label+'.log')).open('x') as log:
                    result=subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_prvtel_native_reference.py'),
                        '--engine',str(ROOT/'scripts/run_prvtel_pilot.py'),'--config',str(config),'--out',str(run)],
                        cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
                if result.returncode:
                    print((out/(label+'.log')).read_text()[-6000:],flush=True)
                    raise RuntimeError(label+' failed')
            finally:stop.touch();monitor.wait(timeout=25)
            summary=json.loads((run/'summary.json').read_text());progress=json.loads((run/'progress.json').read_text())
            if progress['state']!='completed' or not all(summary['checks'].values()) or summary['reference_mode']!=job['mode']:
                raise RuntimeError('Reference run failed validation.')
            if summary['training_rows']!=job['rows'] or summary['seed']!=job['seed'] or summary['python_hash_seed']!=str(job['seed']):
                raise RuntimeError('Reference rows/seed mismatch.')
            if summary['blocked_raw_access_attempts']:raise RuntimeError('DP reference model attempted a raw read.')
            if job['mode']=='native_dp_reference':
                from run_prvtel_preprocess_trial import diagnostics
                metrics=diagnostics(raw,pd.read_csv(run/'synthetic.csv'))
                reference='raw archive via separate parent oracle'
            else:
                metrics=[r for r in summary['query_diagnostics'] if r['query'] in ['tcp','udp','udp_destination_53','udp_in_bytes_under_1024','sum_in_bytes']]
                reference='raw reference input'
            write(out/'private'/(label+'_queries.json'),metrics)
            report=dict(job=label,mode=job['mode'],rows=job['rows'],seed=job['seed'],epochs=job['epochs'],epsilon=job['epsilon'],
                source_sha256=summary['source_sha256'],checks=summary['checks'],elapsed_seconds=summary['elapsed_seconds'],
                score=statistics.mean(r['relative_error'] for r in metrics),query_errors={r['query']:r['relative_error'] for r in metrics},
                diagnostic_reference=reference,correlation_ablation=summary.get('correlation_ablation'),
                gpu_memory=json.loads((run/'gpu_monitor_summary.json').read_text()),privacy_guarantee_claimed=False)
            status(completed_jobs=state['completed_jobs']+[report]);event(label+' done')
            write(out/'completed_jobs.json',state['completed_jobs'])
            for group,names in [('nonprivate',['native_nonprivate_seed42','native_nonprivate_seed43','native_nonprivate_seed44']),
                                ('dp_e2',['native_dp_e2_seed42','native_dp_e2_seed43','native_dp_e2_seed44'])]:
                members=[r for r in state['completed_jobs'] if r['job'] in names]
                if len(members)==3:
                    if len({r['source_sha256'] for r in members})!=1:raise RuntimeError('Reference seeds used different inputs')
                    write(out/(group+'_comparison.json'),dict(runs=members,
                        mean_error=statistics.mean(r['score'] for r in members),sample_std_error=statistics.stdev(r['score'] for r in members),
                        privacy_guarantee_claimed=False,scope='Five development queries only; current 8-field reference adaptation.'))
        status(state='completed',stage='completed',current_run=None,reason=None);event('queue completed')
    except BaseException as error:
        status(state='failed',error=f'{type(error).__name__}: {error}');event(state['stage']+' FAILED');raise

if __name__=='__main__':main()
