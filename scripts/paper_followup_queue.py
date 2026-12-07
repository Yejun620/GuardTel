"""Persistent A -> barrier -> B queue with global VRAM-aware admission."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_followup_common import *


def launch(command,label,gpu=False):
    dest=OUT/'logs';dest.mkdir(parents=True,exist_ok=True)
    env=dict(CPU_ENV,PYTHONUNBUFFERED='1')
    if gpu:env['CUDA_VISIBLE_DEVICES']='0'
    with (dest/(label+'.log')).open('a') as log:
        return subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();verify(p)
    prep=None
    if not (OUT/'data_ready.json').exists():prep=launch([PYTHON,'-B','scripts/paper_followup_prepare.py'],'prepare')
    active={};done=set();phase='A';analysis=None;last_memory=0
    for j in p['jobs']:
        if (OUT/'jobs'/j['id']/'completed.json').exists():done.add(j['id'])
        elif (OUT/'jobs'/j['id']/'started.json').exists():raise RuntimeError('Interrupted job preserved: '+j['id'])
    try:
        while True:
            if prep is not None and prep.poll() is not None:
                if prep.returncode:raise RuntimeError('Archive preparation failed; see prepare.log')
                prep=None
            for key,(proc,job) in list(active.items()):
                if proc.poll() is None:continue
                if proc.returncode:raise RuntimeError(f'{key} exited {proc.returncode}; output preserved')
                if not (OUT/'jobs'/key/'completed.json').exists():raise RuntimeError('Missing completion marker: '+key)
                done.add(key);del active[key]
            pending=[j for j in p['jobs'] if j['phase']==phase and j['id'] not in done and j['id'] not in active]
            for job in pending:
                if len(active)>=4:break
                if not prerequisites(job,done,(OUT/'data_ready.json').exists()):continue
                executable=BASELINE_PYTHON if job['family']=='tvae' else PYTHON
                proc=launch([executable,'-B','scripts/paper_followup_job.py','--id',job['id']],job['id'],True)
                active[job['id']]=(proc,job)
            phase_done=all(j['id'] in done for j in p['jobs'] if j['phase']==phase)
            if phase_done and not active:
                if analysis is None:
                    analysis=launch([BASELINE_PYTHON,'-B','scripts/paper_followup_analysis.py','--phase',phase],f'analysis_{phase}')
                elif analysis.poll() is not None:
                    if analysis.returncode:raise RuntimeError('CPU analysis '+phase+' failed; next phase blocked')
                    marker=OUT/f'phase_{phase}_completed.json'
                    if not marker.exists():raise RuntimeError('CPU analysis missing verified barrier')
                    if phase=='B':
                        write(OUT/'state.json',dict(status='completed',done=sorted(done),utc=now(),**FLAGS));break
                    phase='B';analysis=None
            # NVML process memory guard only signals this queue's own children.
            if time.monotonic()-last_memory>=10 and active:
                raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
                memories={int(a):int(b) for a,b in (row.split(',') for row in raw.splitlines())}
                for key,(proc,job) in active.items():
                    used=memories.get(proc.pid,0)
                    record=OUT/'jobs'/key/'memory.json';old=read(record) if record.exists() else {}
                    write(record,dict(pid=proc.pid,current_mib=used,peak_mib=max(used,old.get('peak_mib',0)),utc=now()))
                    if used>=job['process_limit_mib']:
                        os.killpg(proc.pid,signal.SIGTERM);raise MemoryError(key+' exceeded registered process budget')
                last_memory=time.monotonic()
            write(OUT/'state.json',dict(status='running',phase=phase,controller_pid=os.getpid(),
                active={k:v[0].pid for k,v in active.items()},done=sorted(done),
                analysis_pid=analysis.pid if analysis else None,utc=now(),**FLAGS))
            time.sleep(5)
    except BaseException as exc:
        for proc,_ in active.values():
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
        write(OUT/'state.json',dict(status='failed',phase=phase,error=repr(exc),done=sorted(done),utc=now(),**FLAGS))
        raise


if __name__=='__main__':main()
