"""Detached serial CPU queue, numbered exactly as the user's 1--15 request."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import traceback
import shutil

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cpu_extension_common import *


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if os.environ.get('GUARDTEL_CPU_EXTENSION_SMOKE'):raise RuntimeError('Production queue cannot use smoke namespace')
    p=freeze();verify(p['inputs']);verify(p['archive_inputs']);verify(p['retained_files']);verify(p['offline_diagnostic_inputs'])
    journal=OUT/'journal.json'
    state=read(journal) if journal.exists() else dict(steps={},started_utc=now())
    current=None
    def save(status,**fields):
        state.update(status=status,pid=os.getpid(),utc=now(),**fields);write(journal,state)
        write(OUT/'state.json',dict(status=status,pid=os.getpid(),utc=now(),
            completed=[int(k) for k,v in state['steps'].items() if v['status']=='completed'],
            failed=[int(k) for k,v in state['steps'].items() if v['status']=='failed'],
            skipped=[int(k) for k,v in state['steps'].items() if v['status']=='dependency_failed'],
            total_steps=15,**fields,**FLAGS))
    def stop(signum,frame):
        if current is not None and current.poll() is None:
            os.killpg(current.pid,signal.SIGTERM)
        save('interrupted',signal=signum)
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    save('running',active_stage=None)
    for number,(name,deps) in enumerate(STAGES,1):
        previous=state['steps'].get(str(number),{})
        if previous.get('status')=='completed':continue
        failed=[d for d in deps if state['steps'].get(str(d),{}).get('status')!='completed']
        if failed:
            state['steps'][str(number)]=dict(name=name,status='dependency_failed',dependencies=failed,utc=now())
            save('running',active_stage=None);continue
        # Avoid memory contention; wait rather than killing another user's process.
        while True:
            available=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
            disk=shutil.disk_usage(ROOT).free
            if available>=4*2**30 and disk>=10*2**30:break
            save('waiting_for_resources',active_stage=number,memory_available_bytes=available,disk_free_bytes=disk)
            time.sleep(30)
        started=time.monotonic();success=False
        for attempt in (1,2):
            verify(p['code_files']);verify(p['protected_files']);verify(p['inputs'])
            if number in (11,14):verify(p['offline_diagnostic_inputs'])
            state['steps'][str(number)]=dict(name=name,status='running',attempt=attempt,started_utc=now())
            save('running',active_stage=number,active_name=name)
            logfile=OUT/'logs'/f'{number:02d}_{name}.log';logfile.parent.mkdir(parents=True,exist_ok=True)
            command=[PYTHON,'-B',str(ROOT/'scripts/paper_cpu_extension_worker.py'),'--stage',str(number)]
            with logfile.open('a') as stream:
                stream.write(f'\nATTEMPT {attempt} {now()}\n');stream.flush()
                current=subprocess.Popen(command,cwd=ROOT,env=ENV,stdout=stream,stderr=stream,start_new_session=True)
                state['steps'][str(number)]['worker_pid']=current.pid;save('running',active_stage=number,active_name=name)
                code=current.wait();current=None
            if code==0:
                verify(p['protected_files']);verify(p['code_files'])
                state['steps'][str(number)]=dict(name=name,status='completed',attempt=attempt,seconds=time.monotonic()-started,finished_utc=now(),log=str(logfile.relative_to(ROOT)))
                success=True;break
            state['steps'][str(number)]=dict(name=name,status='failed',attempt=attempt,returncode=code,seconds=time.monotonic()-started,utc=now(),log=str(logfile.relative_to(ROOT)))
            save('running',active_stage=number,active_name=name)
            if attempt==1:time.sleep(10)
        save('running',active_stage=None)
    verify(p['code_files']);verify(p['protected_files']);verify(p['inputs']);verify(p['retained_files']);verify(p['offline_diagnostic_inputs'])
    failures=[k for k,v in state['steps'].items() if v['status']!='completed']
    result=dict(status='completed' if not failures else 'completed_with_failures',finished_utc=now(),steps=state['steps'],
        failed_or_dependent_stages=failures,gpu_training_started=0,gpu_recommendation='Deferred to review of completed CPU evidence; no automatic GPU submission.',
        protocol_sha256=sha(DEFS/'protocol.json'),protected_files_verified=len(p['protected_files']),**FLAGS)
    write(OUT/'completed.json',result);save(result['status'],active_stage=None)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if args.freeze:
        p=freeze();print(__import__('json').dumps(dict(protocol=str(DEFS/'protocol.json'),steps=len(p['stages']),cohorts=len(p['cohorts']),fresh_queries=len(fresh_queries()),cpu_only=True)))
    else:
        if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('Launch with CUDA_VISIBLE_DEVICES empty')
        os.nice(10)
        try:run()
        except BaseException as exc:
            if not isinstance(exc,SystemExit):
                write(OUT/'fatal_error.json',dict(error=repr(exc),traceback=traceback.format_exc(),utc=now()))
            raise
