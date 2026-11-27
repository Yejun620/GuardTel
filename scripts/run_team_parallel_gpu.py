#!/usr/bin/env python3
"""Add seeds 43/44 beside a live seed42 within a monitored 5-GiB group budget.

Pauses only the old supervisor, preserving its seed42 child. Once all three runs
finish, resumes that supervisor for its existing CPU postflight. Other users'
processes are never paused or terminated. All reserved finals remain unscored.
"""
from datetime import datetime,timezone
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.team_scale_postflight import digest,write

OUT=ROOT/'runs/team_scale100k_2026-11-21'
BUDGET_MIB=5120


def allocation_mib(total_mib=5120,existing_allocator_mib=1024,workers=3,overhead_per_worker_mib=512):
    remaining=total_mib-existing_allocator_mib-workers*overhead_per_worker_mib
    pending=workers-1
    if pending<=0 or remaining<pending*256:raise ValueError('Insufficient group budget')
    return remaining//pending


def parse_usage(text,pids):
    result={pid:0 for pid in pids}
    for line in text.splitlines():
        columns=[v.strip() for v in line.split(',')]
        if len(columns)!=2:continue
        try:pid,mib=int(columns[0]),int(columns[1])
        except ValueError:continue
        if pid in result:result[pid]+=mib
    return result


def main():
    lock=(OUT/'parallel.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    previous=json.loads((OUT/'queue_state.json').read_text())
    parent=previous['pid'];progress_path=OUT/'native_seed42/progress.json'
    progress=json.loads(progress_path.read_text());existing=progress['pid']
    if previous['state']!='training' or previous['current_job']!='native_seed42' or progress['state']!='running':
        raise RuntimeError('Expected the original active seed42; no processes changed')
    for pid,fragment in [(parent,b'scripts/run_team_scale_queue.py'),(existing,b'scripts/run_prvtel_native_reference.py')]:
        if fragment not in Path(f'/proc/{pid}/cmdline').read_bytes():raise ValueError('Process identity mismatch')
    for seed in (43,44):
        if (OUT/f'native_seed{seed}').exists():raise FileExistsError(f'Existing seed{seed} output preserved')
    allocator=allocation_mib();processes={};handles=[];paused=False
    original=json.loads((OUT/'execution_manifest.json').read_text())
    pins={**original['files'],**{p:digest(ROOT/p) for p in
        ('scripts/run_team_parallel_gpu.py','scripts/run_team_parallel_job.py')}}
    def verify():
        for path,expected in pins.items():
            if digest(ROOT/path)!=expected:raise ValueError('Parallel input changed: '+path)
    state=dict(pid=os.getpid(),state='starting',supervisor_pid=parent,existing_seed42_pid=existing,
        total_budget_mib=BUDGET_MIB,new_worker_allocator_mib=allocator,existing_allocator_mib=1024,
        overhead_reserved_mib=3*512,final_queries_executed=0,privacy_guarantee_claimed=False,
        paper_numerical_reproduction_claimed=False,jobs={})
    def save():
        state['updated_at']=datetime.now(timezone.utc).isoformat();write(OUT/'parallel_state.json',state)
    def abort(signum,frame):raise RuntimeError('Parallel supervisor interrupted')
    signal.signal(signal.SIGTERM,abort)
    write(OUT/'parallel_execution_manifest.json',dict(files=pins,group_budget_mib=BUDGET_MIB,
        allocator_mib_new_workers=allocator,scientific_config_changed=False,final_scoring_enabled=False))
    try:
        verify();save()
        # Pause the coordinator PID only. Its live CUDA child keeps training.
        os.kill(parent,signal.SIGSTOP);paused=True
        if not Path(f'/proc/{existing}').exists():raise RuntimeError('Seed42 exited during handoff')
        for seed in (43,44):
            gpu=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=memory.free',
                '--format=csv,noheader,nounits'],text=True,timeout=10)
            if int(gpu.strip())<allocator+512:raise RuntimeError('Not enough free device memory for another worker')
            cfg=ROOT/f'configs/integration/team_resume_2026-11-21/native_scale100k_seed{seed}.json'
            env={**os.environ,'CUDA_VISIBLE_DEVICES':'0','PYTHONHASHSEED':str(seed),
                'PYTHONDONTWRITEBYTECODE':'1','PYTHONUNBUFFERED':'1','OMP_NUM_THREADS':'1',
                'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','GUARDTEL_TMUX_SESSION':f'team-parallel-seed{seed}'}
            log=(OUT/f'native_seed{seed}.parallel.log').open('a');handles.append(log)
            process=subprocess.Popen([sys.executable,'-B',str(ROOT/'scripts/run_team_parallel_job.py'),
                '--config',str(cfg),'--out',str(OUT/f'native_seed{seed}'),
                '--allocator-mib',str(allocator)],cwd=ROOT,env=env,stdin=subprocess.DEVNULL,
                stdout=log,stderr=subprocess.STDOUT)
            processes[seed]=process
        pids={42:existing,**{seed:p.pid for seed,p in processes.items()}}
        peak=0
        while True:
            verify()
            raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_gpu_memory',
                '--format=csv,noheader,nounits'],text=True,timeout=10)
            usage=parse_usage(raw,set(pids.values()));total=sum(usage.values());peak=max(peak,total)
            state.update(state='training_parallel',total_used_mib=total,peak_used_mib=peak)
            done=True
            for seed,pid in pids.items():
                path=OUT/f'native_seed{seed}/progress.json'
                live=json.loads(path.read_text()) if path.exists() else dict(state='starting',phase='initializing')
                code=processes[seed].poll() if seed in processes else None
                if code not in (None,0) or live['state']=='failed':raise RuntimeError(f'Seed{seed} failed; see its preserved log')
                finished=live['state']=='completed' and (seed==42 or code==0)
                done=done and finished
                state['jobs'][str(seed)]=dict(pid=pid,used_mib=usage.get(pid,0),
                    **{key:live.get(key) for key in ('state','phase','completed_epochs','total_epochs','current_epoch','batch','batches','elapsed_seconds')})
            save()
            if total>BUDGET_MIB:raise RuntimeError('Our training group exceeded its 5-GiB budget')
            if done:
                for seed in (42,43,44):
                    summary=json.loads((OUT/f'native_seed{seed}/summary.json').read_text())
                    if summary['epochs']!=200 or summary['seed']!=seed or not all(summary['checks'].values()):
                        raise ValueError('Completed training failed checks')
                break
            time.sleep(2)
        state.update(state='training_completed');save()
    except BaseException as error:
        state.update(state='failed',error=f'{type(error).__name__}: {error}');save()
        for process in processes.values():
            if process.poll() is None:process.terminate()
        raise
    finally:
        if paused:os.kill(parent,signal.SIGCONT)
        for handle in handles:handle.close()
    state.update(state='cpu_postflight_handoff');save()


if __name__=='__main__':main()
