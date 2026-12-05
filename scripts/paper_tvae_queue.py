#!/usr/bin/env python3
"""Profile -> up to two TVAE jobs -> sealed evaluation -> audit -> IEEE draft."""
import argparse
import fcntl
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_tvae_common import OUT,DEFS,SEEDS,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,now,sha,freeze,verify
from scripts.paper_gpu_queue import snapshot,release_gate,GATE


def admission(s,active,cap,config):
    if active>=cap:return False
    exclusive=len(s['own_gpu_processes'])==len(s['all_gpu_memory'])
    limit=config['own_exclusive_job_cap'] if exclusive else config['shared_gpu_own_job_cap']
    return (len(s['own_gpu_processes'])<limit and
            s['free_mib']>=config['minimum_free_mib'])


def kill_own(proc):
    if proc.poll() is None:
        os.killpg(proc.pid,signal.SIGTERM)
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()


def jobs(seeds,profile,protocol,state):
    pending=list(seeds);active={};results=[]
    cap=1 if profile else protocol['scheduling']['max_tvae_jobs']
    def save():state['updated_utc']=now();write(OUT/'state.json',state)
    try:
        while pending or active:
            s=snapshot();state['snapshot']=s
            state['state']='profiling' if profile else 'training'
            if pending and admission(s,len(active),cap,protocol['scheduling']):
                try:GATE.mkdir()
                except FileExistsError:pass
                else:
                    inode=GATE.stat().st_ino
                    if admission(snapshot(),len(active),cap,protocol['scheduling']):
                        seed=pending.pop(0);label='profile' if profile else f'seed{seed}'
                        complete=OUT/f'models/{label}/completed.json'
                        measured=OUT/f'measurements/{label}.json'
                        if complete.exists() and measured.exists():
                            results.append(read(measured));release_gate(inode);continue
                        if (OUT/f'models/{label}').exists():
                            release_gate(inode);raise FileExistsError('Partial training output preserved: '+label)
                        log_path=OUT/f'logs/{label}.log';log_path.parent.mkdir(parents=True,exist_ok=True)
                        log=log_path.open('a')
                        env=dict(CPU_ENV,CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED=str(seed),
                                 LOKY_MAX_CPU_COUNT='2',NUMEXPR_MAX_THREADS='2',PYTHONUNBUFFERED='1')
                        args=[BASELINE_PYTHON,'-B','-u','scripts/paper_tvae_train.py','--seed',str(seed)]
                        if profile:args.append('--profile')
                        proc=subprocess.Popen(args,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)
                        active[label]=dict(proc=proc,log=log,started=time.monotonic(),peak=0,samples=0,seed=seed,lease=inode)
                        state['active']={k:dict(pid=v['proc'].pid,seed=v['seed'],peak_process_mib=v['peak']) for k,v in active.items()}
                    else:release_gate(inode)
            for label,job in list(active.items()):
                proc=job['proc'];memory=s['all_gpu_memory'].get(proc.pid,0)
                job['peak']=max(job['peak'],memory);job['samples']+=bool(memory)
                if job['lease'] and memory:
                    release_gate(job['lease']);job['lease']=None
                elif job['lease']:
                    if GATE.exists() and GATE.stat().st_ino==job['lease']:os.utime(GATE,None)
                if job['peak']>=protocol['scheduling']['job_process_memory_limit_mib']:
                    raise MemoryError('Own TVAE job exceeded process-memory budget: '+label)
                state.setdefault('active',{})[label]=dict(pid=proc.pid,seed=job['seed'],process_mib=memory,
                    peak_process_mib=job['peak'],elapsed_seconds=time.monotonic()-job['started'])
                progress=OUT/f'models/{label}/progress.json'
                if progress.exists():state['active'][label]['progress']=read(progress)
                if proc.poll() is not None:
                    job['log'].close()
                    if job['lease']:release_gate(job['lease']);job['lease']=None
                    if proc.returncode:raise RuntimeError(f'{label} failed; see logs/{label}.log')
                    completed=read(OUT/f'models/{label}/completed.json')
                    if not job['samples'] or completed['status']!='completed':raise ValueError('Missing GPU/completion proof')
                    expected=200 if profile else protocol['retained']['total_rows']
                    if completed['generated_rows']!=expected:raise ValueError('Generated row mismatch')
                    measurement=dict(status='passed',seed=job['seed'],profile=profile,
                        peak_process_mib=job['peak'],gpu_samples=job['samples'],
                        elapsed_seconds=time.monotonic()-job['started'],training=completed,**FLAGS)
                    write(OUT/f'measurements/{label}.json',measurement,exclusive=True)
                    results.append(measurement);del active[label];state['active'].pop(label,None)
                    state.setdefault('completed_seeds',[]).append(label)
            save();time.sleep(1 if active else 10)
        return results
    finally:
        for job in active.values():
            kill_own(job['proc']);job['log'].close()
            if job['lease']:release_gate(job['lease'])


def cpu(label,script):
    log=OUT/f'logs/{label}.log'
    with log.open('a') as stream:
        subprocess.run([BASELINE_PYTHON,'-B',script],cwd=ROOT,env=CPU_ENV,
                       stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=14400)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');parser.add_argument('--status',action='store_true')
    args=parser.parse_args()
    if args.status:
        print(read(OUT/'state.json') if (OUT/'state.json').exists() else 'Not started');return
    if not args.run:parser.error('--run or --status required')
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();state=dict(state='starting',controller_pid=os.getpid(),started_utc=now(),completed_seeds=[],**FLAGS)
    write(OUT/'state.json',state)
    try:
        profile=jobs([20261203],True,p,state)[0]
        state['profile']=profile
        # Both low memory and available VRAM must support simultaneous jobs.
        if profile['peak_process_mib']*2+2048>snapshot()['free_mib']:
            p=dict(p,scheduling=dict(p['scheduling'],max_tvae_jobs=1))
        completed=jobs(SEEDS,False,p,state)
        write(OUT/'training_completed.json',dict(status='completed',jobs=completed,**FLAGS),exclusive=True)
        state.update(state='waiting_analysis_manifest',active={},updated_utc=now());write(OUT/'state.json',state)
        while not (DEFS/'analysis_manifest.json').exists():time.sleep(10)
        verify(p)
        analysis=read(DEFS/'analysis_manifest.json')
        for name,expected in analysis['files'].items():
            if sha(ROOT/name)!=expected:raise ValueError('Analysis source changed before scoring: '+name)
        for label,script in [('evaluation','scripts/paper_tvae_evaluate.py'),
                             ('completion_audit','scripts/paper_completion_audit.py')]:
            state.update(state=label,updated_utc=now());write(OUT/'state.json',state);cpu(label,script)
        audit=read(OUT/'completion_audit.json')
        if not audit['ready_for_draft']:raise RuntimeError('Five completion criteria not met; draft not started')
        state.update(state='writing_ieee_draft',updated_utc=now());write(OUT/'state.json',state)
        cpu('ieee_draft','scripts/paper_write_draft.py')
        verify(p)
        state.update(state='completed',finished_utc=now(),ready_for_draft=True,paper_draft=str(OUT/'paper/main.tex'))
        write(OUT/'state.json',state)
    except BaseException as exc:
        state.update(state='failed',error=repr(exc),updated_utc=now());write(OUT/'state.json',state);raise


if __name__=='__main__':main()
