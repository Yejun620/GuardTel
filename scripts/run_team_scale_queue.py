#!/usr/bin/env python3
"""Bounded matched 100k training queue. Wait for spare GPU; preserve all jobs.

Three seeds, then CPU development/calibration checks. Never scores any final.
Run requires a pinned execution manifest. Existing failed outputs are preserved.
"""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'runs/team_scale100k_2026-11-21'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def available(utilization,free_mib,allow_shared=False):
    return free_mib>=2048 and (allow_shared or utilization<=20)


def jobs():
    configs=ROOT/'configs/integration/team_resume_2026-11-21'
    yield 'smoke',42,configs/'native_scale100k_smoke.json',OUT/'smoke_seed42'
    for seed in (42,43,44):
        yield f'native_seed{seed}',seed,configs/f'native_scale100k_seed{seed}.json',OUT/f'native_seed{seed}'


def write_state(state):
    state['updated_at']=datetime.now(timezone.utc).isoformat()
    temporary=OUT/'queue_state.json.tmp';temporary.write_text(json.dumps(state,indent=2)+'\n')
    temporary.replace(OUT/'queue_state.json')


def preflight(manifest):
    for name,expected in manifest['files'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Pinned execution input changed: '+name)
    for label,seed,cfg,_ in jobs():
        result=subprocess.run([sys.executable,'-B','scripts/run_prvtel_native_reference.py',
            '--engine','scripts/run_prvtel_pilot.py','--config',str(cfg),
            '--out',str(OUT/f'validation_{label}'),'--validate-only'],cwd=ROOT,capture_output=True,text=True,check=True)
        if json.loads(result.stdout)['training_started']:raise AssertionError('Validation started training')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',action='store_true')
    p.add_argument('--allow-shared-gpu',action='store_true',
                   help='Start with enough free memory even when GPU compute is busy; explicitly user-requested mode')
    p.add_argument('--max-wait-hours',type=float,default=48)
    args=p.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((OUT/'execution_manifest.json').read_text());preflight(manifest)
    if not args.run:
        print(json.dumps(dict(preflight_passed=True,training_started=False,seeds=[42,43,44])));return
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    os.nice(10)
    state=dict(pid=os.getpid(),state='starting',completed_seeds=[],completed_jobs=[],current_seed=None,
               final_queries_executed=0,privacy_guarantee_claimed=False,
               gpu_scheduling='shared_user_requested' if args.allow_shared_gpu else 'wait_for_idle',
               training_memory_limit_gib=1.0)
    write_state(state)
    try:
        for label,seed,cfg,output in jobs():
            preflight(manifest)
            if output.exists():
                summary=output/'summary.json'
                if (not summary.exists() or not all(json.loads(summary.read_text())['checks'].values())
                    or json.loads((output/'progress.json').read_text())['state']!='completed'):
                    raise RuntimeError('Existing incomplete output preserved: '+str(output))
                state['completed_jobs'].append(label)
                if label!='smoke':state['completed_seeds'].append(seed)
                continue
            state.update(state='waiting_gpu',current_seed=seed,current_job=label)
            deadline=time.monotonic()+args.max_wait_hours*3600;stable=0
            while True:
                preflight(manifest)
                output_gpu=subprocess.check_output(['nvidia-smi','--id=0',
                    '--query-gpu=utilization.gpu,memory.free','--format=csv,noheader,nounits'],text=True,timeout=10)
                utilization,free=map(int,output_gpu.strip().split(','))
                stable=stable+1 if available(utilization,free,args.allow_shared_gpu) else 0
                state.update(gpu_utilization=utilization,gpu_free_mib=free,ready_observations=stable)
                write_state(state)
                if stable>=(1 if args.allow_shared_gpu else 2):break
                if time.monotonic()>deadline:raise TimeoutError('GPU remained busy; no jobs interrupted')
                time.sleep(20)
            state.update(state='training',started_seed=seed);write_state(state)
            env={**os.environ,'PYTHONHASHSEED':str(seed),'CUDA_VISIBLE_DEVICES':'0',
                'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
                'PYTHONUNBUFFERED':'1','GUARDTEL_TMUX_SESSION':'team-scale100k-v2'}
            with (OUT/f'{label}.queue.log').open('a') as log:
                subprocess.run([sys.executable,'-B','scripts/run_prvtel_native_reference.py',
                    '--engine','scripts/run_prvtel_pilot.py','--config',str(cfg),'--out',str(output)],
                    cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            summary=json.loads((output/'summary.json').read_text());resolved=json.loads(cfg.read_text())
            if (summary['training_rows']!=100000 or summary['epochs']!=resolved['training']['epochs']
                or summary['seed']!=seed or not all(summary['checks'].values())
                or json.loads((output/'progress.json').read_text())['state']!='completed'):
                raise RuntimeError('Training smoke/job checks failed')
            state['completed_jobs'].append(label)
            if label!='smoke':state['completed_seeds'].append(seed)
            write_state(state)
        preflight(manifest);state.update(state='cpu_postflight',current_seed=None);write_state(state)
        with (OUT/'postflight.log').open('a') as log:
            subprocess.run([sys.executable,'-B','scripts/team_scale_postflight.py'],cwd=ROOT,
                env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','CUDA_VISIBLE_DEVICES':''},
                stdout=log,stderr=subprocess.STDOUT,check=True)
        state.update(state='completed');write_state(state)
    except BaseException as error:
        state.update(state='failed',error=f'{type(error).__name__}: {error}');write_state(state);raise


if __name__=='__main__':main()
