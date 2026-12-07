#!/usr/bin/env python3
"""Run four CPU diagnostics and a paired three-seed GPU component study."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_extra_common import OUT,DEFS,TVAE,SEEDS,PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,now,freeze,verify
from scripts.paper_gpu_queue import snapshot,GATE,release_gate


def available(snapshot_,active,protocol,tvae_complete):
    cfg=protocol['scheduling'];cap=cfg['max_ablation_jobs'] if tvae_complete else cfg['max_before_tvae_training_completion']
    exclusive=len(snapshot_['own_gpu_processes'])==len(snapshot_['all_gpu_memory'])
    own_cap=cfg['own_exclusive_job_cap'] if exclusive else cfg['shared_own_job_cap']
    return active<cap and len(snapshot_['own_gpu_processes'])<own_cap and snapshot_['free_mib']>=cfg['min_free_mib']


def gpu_jobs(protocol,seeds,profile,state):
    active={}
    try:return _gpu_jobs(protocol,seeds,profile,state,active)
    finally:
        for job in active.values():
            proc=job['proc']
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=10)
                except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
            job['log'].close()
            if job['lease']:release_gate(job['lease'])


def _gpu_jobs(protocol,seeds,profile,state,active):
    pending=list(seeds);results=[]
    while pending or active:
        s=snapshot();state['gpu_snapshot']=s
        if pending and available(s,len(active),protocol,(TVAE/'training_completed.json').exists()):
            try:GATE.mkdir()
            except FileExistsError:pass
            else:
                inode=GATE.stat().st_ino
                if available(snapshot(),len(active),protocol,(TVAE/'training_completed.json').exists()):
                    seed=pending.pop(0);label='profile' if profile else f'seed{seed}'
                    if (OUT/f'gpu_measurements/{label}.json').exists():
                        results.append(read(OUT/f'gpu_measurements/{label}.json'));release_gate(inode);continue
                    if (OUT/f'correlation/{label}').exists():
                        release_gate(inode);raise FileExistsError('Partial component study output preserved')
                    log=(OUT/f'logs/correlation_{label}.log').open('a')
                    args=[PYTHON,'-B','-u','scripts/paper_corr_ablation.py','--seed',str(seed)]
                    if profile:args.append('--profile')
                    env=dict(CPU_ENV,CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED=str(seed),
                             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
                    proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)
                    active[label]=dict(proc=proc,log=log,peak=0,samples=0,started=time.monotonic(),lease=inode)
                else:release_gate(inode)
        for label,job in list(active.items()):
            proc=job['proc'];memory=s['all_gpu_memory'].get(proc.pid,0)
            job['peak']=max(job['peak'],memory);job['samples']+=bool(memory)
            if job['lease'] and memory:release_gate(job['lease']);job['lease']=None
            elif job['lease'] and GATE.exists() and GATE.stat().st_ino==job['lease']:os.utime(GATE,None)
            if job['peak']>=protocol['scheduling']['process_limit_mib']:
                os.killpg(proc.pid,signal.SIGTERM);raise MemoryError('Own ablation process exceeded measured <1GiB budget')
            if proc.poll() is not None:
                job['log'].close()
                if job['lease']:release_gate(job['lease'])
                if proc.returncode:raise RuntimeError('Ablation job failed: '+label)
                result=read(OUT/f'correlation/{label}/completed.json')
                if not job['samples']:raise ValueError('GPU memory measurements missing')
                record=dict(status='passed',peak_process_mib=job['peak'],gpu_samples=job['samples'],
                            elapsed_seconds=time.monotonic()-job['started'],training=result,**FLAGS)
                write(OUT/f'gpu_measurements/{label}.json',record,exclusive=True)
                results.append(record);del active[label]
        state['active_gpu']={k:dict(pid=j['proc'].pid,peak_process_mib=j['peak'],
            elapsed_seconds=time.monotonic()-j['started']) for k,j in active.items()}
        state['pending_gpu']=pending;state['updated_utc']=now();write(OUT/'state.json',state)
        time.sleep(1 if active else 10)
    return results


def main():
    OUT.mkdir(parents=True,exist_ok=True);(OUT/'logs').mkdir(exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    protocol=freeze();verify(protocol)
    state=dict(state='running_cpu_and_gpu',controller_pid=os.getpid(),started_utc=now(),**FLAGS)
    cpu={}
    for task in ('gate','intervals','field_domain','loading'):
        log=(OUT/f'logs/cpu_{task}.log').open('a')
        args=[BASELINE_PYTHON,'-B','-u','scripts/paper_extra_cpu.py','--task',task]
        env=dict(CPU_ENV,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
        proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)
        cpu[task]=(proc,log)
    state['cpu_pids']={k:p.pid for k,(p,_) in cpu.items()};write(OUT/'state.json',state)
    try:
        gpu_jobs(protocol,[42],True,state)
        gpu_results=gpu_jobs(protocol,SEEDS,False,state)
        write(OUT/'gpu_completed.json',dict(status='completed',jobs=gpu_results,**FLAGS),exclusive=True)
        with (OUT/'logs/ablation_fidelity.log').open('a') as log:
            subprocess.run([PYTHON,'-B','scripts/paper_corr_ablation.py','--evaluate'],cwd=ROOT,env=CPU_ENV,
                           stdout=log,stderr=log,check=True,timeout=7200)
        for task,(proc,log) in cpu.items():
            proc.wait();log.close()
            if proc.returncode:raise RuntimeError('CPU diagnostic failed: '+task)
        verify(protocol);state.update(state='completed',finished_utc=now())
    except BaseException as exc:
        state.update(state='failed',error=repr(exc),updated_utc=now());raise
    finally:write(OUT/'state.json',state)


if __name__=='__main__':main()
